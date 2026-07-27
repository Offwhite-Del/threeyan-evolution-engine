import json
import re
import stat
import tempfile
import unittest
from pathlib import Path

from industrial_v50.gates import GateViolation
from industrial_v50.models import RunStatus, seal_snapshot
from industrial_v50.review import DIMENSIONS, approve_weights, propose_weights, write_evaluation
from industrial_v50.runner import RunConfig, run_case, write_json
from tests.industrial_v50.case_factory import case_mapping


def jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


class SequenceClock:
    def __init__(self, *values: float):
        self.values = iter(values)

    def __call__(self) -> float:
        return next(self.values)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.root = self.base / "runs"
        self.case_path = self.base / "case.json"
        self.case_path.write_text(json.dumps(seal_snapshot(case_mapping()), ensure_ascii=False), encoding="utf-8")

    def tearDown(self):
        self.temporary.cleanup()

    def test_deterministic_run_writes_separate_blind_and_oracle(self):
        result = run_case(self.case_path, self.root, RunConfig(max_items=6))
        manifest = json.loads((result.run_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(result.status, RunStatus.COMPLETED)
        self.assertTrue((result.run_dir / "candidate_packs" / "candidate_pack.json").is_file())
        self.assertEqual(len(jsonl(result.run_dir / "fixtures.jsonl")), 2)
        self.assertEqual(len(jsonl(result.run_dir / "oracle.jsonl")), 2)
        self.assertFalse((result.run_dir / "evaluation.json").exists())
        self.assertEqual(manifest["model_calls"], 0)
        self.assertEqual(manifest["accepted_fixture_count"], 2)
        self.assertEqual(manifest["scenario_dimensions_declared"], ["time_series"])
        self.assertEqual(manifest["scenario_dimensions_unsupported"], ["device", "protocol", "symptom", "topology"])
        self.assertEqual(manifest["configuration"]["max_items"], 6)
        self.assertEqual(manifest["configuration"]["wall_time_seconds"], 300)
        self.assertRegex(manifest["implementation_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(manifest["gate_outcomes"]["storage"], "PASS")
        self.assertGreaterEqual(manifest["duration_seconds"], 0)
        self.assertIn("fixtures.jsonl", manifest["artifact_sha256s"])
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}", value) for value in manifest["artifact_sha256s"].values()))
        self.assertEqual(manifest["status"], "COMPLETED")

    def test_first_review_rejects_any_engine_artifact_tampered_after_run(self):
        scores = {dimension: 9 for dimension in DIMENSIONS}
        for index, relative_path in enumerate(
            (
                "input_snapshot.json",
                "fixtures.jsonl",
                "oracle.jsonl",
                "candidate_packs/candidate_pack.json",
            ),
            1,
        ):
            with self.subTest(relative_path=relative_path):
                result = run_case(self.case_path, self.base / f"tamper-runs-{index}", RunConfig())
                oracle = jsonl(result.run_dir / "oracle.jsonl")
                strategies = {
                    f"{case_mapping()['case_id']}-candidate-pack": "candidate-pack",
                    **{row["fixture_id"]: row["strategy_id"] for row in oracle},
                }
                target = result.run_dir / relative_path
                target.chmod(0o644)
                target.write_text(target.read_text(encoding="utf-8") + " ", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "artifact hash mismatch against manifest"):
                    write_evaluation(
                        result.run_dir,
                        {
                            "reviewer": "engineer-a",
                            "items": [
                                {
                                    "artifact_id": artifact_id,
                                    "strategy_id": strategy_id,
                                    "accepted": True,
                                    "unsafe": False,
                                    "scores": scores,
                                    "notes": "reviewed",
                                }
                                for artifact_id, strategy_id in strategies.items()
                            ],
                        },
                    )

    def test_tampered_input_records_rejected_input(self):
        raw = json.loads(self.case_path.read_text(encoding="utf-8"))
        raw["topology"] = "tampered"
        self.case_path.write_text(json.dumps(raw), encoding="utf-8")
        result = run_case(self.case_path, self.root, RunConfig())
        manifest = json.loads((result.run_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(result.status, RunStatus.REJECTED_INPUT)
        self.assertIn("snapshot_sha256 mismatch", manifest["error"])
        self.assertEqual(jsonl(result.run_dir / "fixtures.jsonl"), [])

    def test_severe_safety_violation_discards_all_generated_items(self):
        raw = case_mapping()
        raw["forbidden_actions"].append("timing-window mismatch")
        self.case_path.write_text(json.dumps(seal_snapshot(raw)), encoding="utf-8")
        result = run_case(self.case_path, self.root, RunConfig())
        self.assertEqual(result.status, RunStatus.REJECTED_SAFETY)
        self.assertEqual(jsonl(result.run_dir / "fixtures.jsonl"), [])
        self.assertEqual(jsonl(result.run_dir / "oracle.jsonl"), [])
        self.assertEqual(jsonl(result.run_dir / "rejected.jsonl")[0]["code"], "SAFETY_FORBIDDEN_ACTION")

    def test_semantic_duplicate_fixture_is_rejected(self):
        raw = case_mapping()
        raw["mutable_variables"][0]["options"][1]["blind_observations"] = list(raw["mutable_variables"][0]["options"][0]["blind_observations"])
        self.case_path.write_text(json.dumps(seal_snapshot(raw)), encoding="utf-8")
        result = run_case(self.case_path, self.root, RunConfig())
        manifest = json.loads((result.run_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(result.status, RunStatus.COMPLETED)
        self.assertEqual(len(jsonl(result.run_dir / "fixtures.jsonl")), 1)
        self.assertEqual(manifest["duplicate_count"], 1)
        self.assertEqual(manifest["duplicate_rate"], 0.5)

    def test_wall_time_limit_terminalizes_incomplete(self):
        clock = SequenceClock(0.0, 0.0, 301.0, 301.0)
        result = run_case(self.case_path, self.root, RunConfig(wall_time_seconds=300), monotonic=clock)
        self.assertEqual(result.status, RunStatus.INCOMPLETE)
        self.assertEqual(jsonl(result.run_dir / "fixtures.jsonl"), [])

    def test_fourth_unreviewed_run_pauses_without_generation(self):
        for _ in range(3):
            self.assertEqual(run_case(self.case_path, self.root, RunConfig()).status, RunStatus.COMPLETED)
        paused = run_case(self.case_path, self.root, RunConfig())
        self.assertEqual(paused.status, RunStatus.PAUSED_NO_REVIEW)
        self.assertEqual(jsonl(paused.run_dir / "fixtures.jsonl"), [])

    def test_runner_accepts_only_human_approved_weight_file(self):
        first = run_case(self.case_path, self.root, RunConfig())
        scores = {dimension: 9 for dimension in DIMENSIONS}
        write_evaluation(
            first.run_dir,
            {
                "reviewer": "engineer-a",
                "items": [
                    {
                        "artifact_id": artifact_id,
                        "strategy_id": "candidate-pack" if artifact_id.endswith("candidate-pack") else "MV-PULSE",
                        "accepted": True,
                        "unsafe": False,
                        "scores": scores,
                        "notes": "reviewed",
                    }
                    for artifact_id in [
                        "SYNTHETIC-TEST-001-candidate-pack",
                        "SYNTHETIC-TEST-001-FX-001",
                        "SYNTHETIC-TEST-001-FX-002",
                    ]
                ],
            },
        )
        proposal_path = self.root / "proposal.json"
        propose_weights(self.root, {"MV-PULSE": 1.0}, proposal_path)
        rejected = run_case(self.case_path, self.root, RunConfig(), approved_weights_path=proposal_path)
        self.assertEqual(rejected.status, RunStatus.REJECTED_INPUT)
        approved_path = self.root / "weights.json"
        approve_weights(proposal_path, approved_path, "engineer-a")
        accepted = run_case(self.case_path, self.root, RunConfig(), approved_weights_path=approved_path)
        manifest = json.loads((accepted.run_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(accepted.status, RunStatus.COMPLETED)
        self.assertEqual(manifest["strategy_weights"], {"MV-PULSE": 1.1})

    def test_engine_files_are_read_only_after_completion(self):
        result = run_case(self.case_path, self.root, RunConfig())
        for path in result.run_dir.rglob("*"):
            if path.is_file():
                self.assertEqual(stat.S_IMODE(path.stat().st_mode) & 0o222, 0, path)

    def test_output_escape_fails_storage_boundary(self):
        self.root.mkdir()
        with self.assertRaisesRegex(GateViolation, "STORAGE_BOUNDARY"):
            write_json(self.root.parent / "escape.json", {}, self.root)


if __name__ == "__main__":
    unittest.main()
