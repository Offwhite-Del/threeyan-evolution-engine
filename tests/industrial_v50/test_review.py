import json
import tempfile
import unittest
from pathlib import Path

from industrial_v50.models import RunStatus
from industrial_v50.review import (
    DIMENSIONS,
    approve_weights,
    file_sha256,
    load_approved_weights,
    pause_status,
    propose_weights,
    write_evaluation,
    write_revision,
)


def evaluation_payload(*, accepted: bool = True, unsafe: bool = False, score: int = 9) -> dict[str, object]:
    return {
        "reviewer": "engineer-a",
        "items": [
            {
                "artifact_id": "FX-1",
                "strategy_id": "MV-PULSE",
                "accepted": accepted,
                "unsafe": unsafe,
                "scores": {dimension: score for dimension in DIMENSIONS},
                "notes": "human engineering review",
            }
        ],
    }


def refresh_manifest_hashes(run_dir: Path) -> None:
    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    manifest["artifact_sha256s"] = {
        path.relative_to(run_dir).as_posix(): file_sha256(path)
        for path in run_dir.rglob("*")
        if path.is_file()
        and path.name != "manifest.json"
        and path.name != "evaluation.json"
        and not path.name.startswith("evaluation.revision-")
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")


def make_run(root: Path, name: str, *, duplicate_rate: float = 0.0) -> Path:
    run_dir = root / name
    run_dir.mkdir(parents=True)
    (run_dir / "oracle.jsonl").write_text(
        json.dumps({"fixture_id": "FX-1", "strategy_id": "MV-PULSE"}) + "\n",
        encoding="utf-8",
    )
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "run_id": name,
                "status": "COMPLETED",
                "started_at": f"2026-07-{int(name[-2:]):02d}T00:00:00+00:00",
                "duplicate_rate": duplicate_rate,
            }
        ),
        encoding="utf-8",
    )
    refresh_manifest_hashes(run_dir)
    return run_dir


def make_multi_artifact_run(root: Path, name: str) -> Path:
    run_dir = make_run(root, name)
    (run_dir / "oracle.jsonl").write_text(
        "".join(
            json.dumps({"fixture_id": fixture_id, "strategy_id": strategy_id}) + "\n"
            for fixture_id, strategy_id in (("FX-1", "MV-PULSE"), ("FX-2", "MV-LINK"))
        ),
        encoding="utf-8",
    )
    pack_dir = run_dir / "candidate_packs"
    pack_dir.mkdir()
    (pack_dir / "candidate_pack.json").write_text(json.dumps({"artifact_id": "PACK-1", "strategy_id": "candidate-pack"}), encoding="utf-8")
    refresh_manifest_hashes(run_dir)
    return run_dir


def multi_evaluation_payload() -> dict[str, object]:
    scores = {dimension: 9 for dimension in DIMENSIONS}
    return {
        "reviewer": "engineer-a",
        "items": [
            {"artifact_id": artifact_id, "strategy_id": strategy_id, "accepted": True, "unsafe": False, "scores": scores, "notes": "reviewed"}
            for artifact_id, strategy_id in (("PACK-1", "candidate-pack"), ("FX-1", "MV-PULSE"), ("FX-2", "MV-LINK"))
        ],
    }


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def test_evaluation_is_human_named_scored_and_create_only(self):
        run_dir = make_run(self.root, "run-01")
        result = write_evaluation(run_dir, evaluation_payload())
        self.assertEqual(result["reviewer"], "engineer-a")
        self.assertEqual(result["items"][0]["average_score"], 9.0)
        self.assertEqual(result["items"][0]["strategy_id"], "MV-PULSE")
        self.assertEqual(set(result["artifact_source_sha256s"]), {"manifest.json", "oracle.jsonl"})
        self.assertEqual(result["newly_accepted_count"], 1)
        with self.assertRaises(FileExistsError):
            write_evaluation(run_dir, evaluation_payload())

    def test_evaluation_rejects_missing_reviewer_and_invalid_score(self):
        run_dir = make_run(self.root, "run-01")
        missing = evaluation_payload()
        missing["reviewer"] = ""
        with self.assertRaisesRegex(ValueError, "reviewer"):
            write_evaluation(run_dir, missing)
        invalid = evaluation_payload()
        invalid["items"][0]["scores"][DIMENSIONS[0]] = 11
        with self.assertRaisesRegex(ValueError, "0 through 10"):
            write_evaluation(run_dir, invalid)

    def test_revision_must_supersede_latest_review_hash(self):
        run_dir = make_run(self.root, "run-01")
        write_evaluation(run_dir, evaluation_payload())
        revision = evaluation_payload(accepted=False, score=6)
        revision["supersedes_sha256"] = file_sha256(run_dir / "evaluation.json")
        written = write_revision(run_dir, revision)
        self.assertEqual(written["revision_number"], 1)
        stale = evaluation_payload()
        stale["supersedes_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "latest review hash"):
            write_revision(run_dir, stale)

    def test_evaluation_requires_unique_complete_artifact_coverage(self):
        run_dir = make_multi_artifact_run(self.root, "run-01")
        incomplete = multi_evaluation_payload()
        incomplete["items"].pop()
        with self.assertRaisesRegex(ValueError, "cover every reviewable artifact"):
            write_evaluation(run_dir, incomplete)
        duplicate = multi_evaluation_payload()
        duplicate["items"][2] = dict(duplicate["items"][1])
        with self.assertRaisesRegex(ValueError, "unique"):
            write_evaluation(run_dir, duplicate)

    def test_evaluation_derives_and_verifies_strategy_from_oracle(self):
        run_dir = make_multi_artifact_run(self.root, "run-01")
        forged = multi_evaluation_payload()
        forged["items"][0]["strategy_id"] = "MV-LINK"
        with self.assertRaisesRegex(ValueError, "strategy_id mismatch"):
            write_evaluation(run_dir, forged)
        result = write_evaluation(run_dir, multi_evaluation_payload())
        self.assertEqual(
            {item["artifact_id"]: item["strategy_id"] for item in result["items"]},
            {"PACK-1": "candidate-pack", "FX-1": "MV-PULSE", "FX-2": "MV-LINK"},
        )

    def test_tampered_review_source_cannot_release_pause_or_drive_weights(self):
        run_dir = make_run(self.root, "run-01")
        write_evaluation(run_dir, evaluation_payload())
        (run_dir / "oracle.jsonl").write_text(json.dumps({"fixture_id": "FX-1", "strategy_id": "MV-FORGED"}) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "artifact hash mismatch"):
            pause_status(self.root)
        with self.assertRaisesRegex(ValueError, "artifact hash mismatch"):
            propose_weights(self.root, {"MV-PULSE": 1.0}, self.root / "proposal.json")

    def test_pre_review_tampering_is_rejected_against_manifest(self):
        for index, relative_path in enumerate(("oracle.jsonl", "candidate_packs/candidate_pack.json"), 1):
            with self.subTest(relative_path=relative_path):
                run_dir = make_multi_artifact_run(self.root, f"tamper-{index:02d}")
                target = run_dir / relative_path
                target.write_text(target.read_text(encoding="utf-8") + " ", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "artifact hash mismatch against manifest"):
                    write_evaluation(run_dir, multi_evaluation_payload())

    def test_three_unreviewed_completed_runs_pause(self):
        for index in range(1, 4):
            make_run(self.root, f"run-{index:02d}")
        self.assertEqual(pause_status(self.root), RunStatus.PAUSED_NO_REVIEW)

    def test_two_reviewed_rounds_without_acceptance_pause_low_value(self):
        for index in range(1, 3):
            run_dir = make_run(self.root, f"run-{index:02d}")
            write_evaluation(run_dir, evaluation_payload(accepted=False, score=6))
        self.assertEqual(pause_status(self.root), RunStatus.PAUSED_LOW_VALUE)

    def test_duplicate_rate_above_half_pauses_low_value(self):
        run_dir = make_run(self.root, "run-01", duplicate_rate=0.51)
        write_evaluation(run_dir, evaluation_payload())
        self.assertEqual(pause_status(self.root), RunStatus.PAUSED_LOW_VALUE)

    def test_weight_proposal_requires_separate_human_approval(self):
        run_dir = make_run(self.root, "run-01")
        write_evaluation(run_dir, evaluation_payload())
        proposal = propose_weights(self.root, {"MV-PULSE": 1.0}, self.root / "proposal.json")
        self.assertEqual(proposal["proposed_weights"]["MV-PULSE"], 1.1)
        self.assertNotIn("approved_by", proposal)
        with self.assertRaisesRegex(ValueError, "not human-approved"):
            load_approved_weights(self.root / "proposal.json")
        approved = approve_weights(self.root / "proposal.json", self.root / "weights.json", "engineer-a")
        self.assertEqual(approved["approved_by"], "engineer-a")
        self.assertEqual(load_approved_weights(self.root / "weights.json"), {"MV-PULSE": 1.1})

    def test_unsafe_result_reduces_strategy_weight_to_floor(self):
        run_dir = make_run(self.root, "run-01")
        write_evaluation(run_dir, evaluation_payload(accepted=False, unsafe=True, score=0))
        proposal = propose_weights(self.root, {"MV-PULSE": 1.0}, self.root / "proposal.json")
        self.assertEqual(proposal["proposed_weights"]["MV-PULSE"], 0.25)

    def test_tampered_proposal_cannot_be_approved(self):
        run_dir = make_run(self.root, "run-01")
        write_evaluation(run_dir, evaluation_payload())
        path = self.root / "proposal.json"
        proposal = propose_weights(self.root, {"MV-PULSE": 1.0}, path)
        proposal["proposed_weights"]["MV-PULSE"] = 2.0
        path.chmod(0o644)
        path.write_text(json.dumps(proposal), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "proposal hash"):
            approve_weights(path, self.root / "weights.json", "engineer-a")


if __name__ == "__main__":
    unittest.main()
