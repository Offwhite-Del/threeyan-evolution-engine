import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from industrial_v50.cli import main
from industrial_v50.models import seal_snapshot
from industrial_v50.review import DIMENSIONS
from tests.industrial_v50.case_factory import case_mapping


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.case_path = self.base / "case.json"
        self.case_path.write_text(json.dumps(seal_snapshot(case_mapping()), ensure_ascii=False), encoding="utf-8")
        self.root = self.base / "runs"

    def tearDown(self):
        self.temporary.cleanup()

    def invoke(self, arguments: list[str]) -> tuple[int, dict[str, object]]:
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(arguments)
        return code, json.loads(output.getvalue().strip().splitlines()[-1])

    def test_validate_returns_zero_for_sealed_case(self):
        code, receipt = self.invoke(["validate", "--case", str(self.case_path)])
        self.assertEqual(code, 0)
        self.assertEqual(receipt["status"], "VALID")
        self.assertNotIn("facts", receipt)

    def test_run_rejects_more_than_six_items(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            main(["run", "--case", str(self.case_path), "--output-root", str(self.root), "--max-items", "7"])
        self.assertEqual(raised.exception.code, 2)

    def test_deterministic_run_reports_zero_model_calls(self):
        code, receipt = self.invoke(["run", "--case", str(self.case_path), "--output-root", str(self.root), "--max-items", "6"])
        manifest = json.loads((Path(receipt["run_dir"]) / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(receipt["status"], "COMPLETED")
        self.assertEqual(manifest["model_calls"], 0)
        self.assertEqual(manifest["provider_mode"], "not_in_public_candidate")

    def test_run_rejects_long_term_knowledge_root_before_creating_it(self):
        forbidden_root = self.base / "Memory" / "industrial_runs"
        code, receipt = self.invoke(["run", "--case", str(self.case_path), "--output-root", str(forbidden_root)])
        self.assertEqual(code, 6)
        self.assertEqual(receipt["error_code"], "FORBIDDEN_RUN_ROOT")
        self.assertFalse(forbidden_root.exists())

    def test_seal_adds_hash_then_validates(self):
        raw_path = self.base / "unsealed.json"
        raw_path.write_text(json.dumps(case_mapping(), ensure_ascii=False), encoding="utf-8")
        code, receipt = self.invoke(["seal", "--case", str(raw_path)])
        self.assertEqual(code, 0)
        self.assertEqual(receipt["status"], "SEALED")
        self.assertEqual(self.invoke(["validate", "--case", str(raw_path)])[0], 0)

    def test_review_command_creates_human_sidecar(self):
        _, run_receipt = self.invoke(["run", "--case", str(self.case_path), "--output-root", str(self.root)])
        evaluation_path = self.base / "evaluation-input.json"
        run_dir = Path(run_receipt["run_dir"])
        fixture_strategies = {
            row["fixture_id"]: row["strategy_id"]
            for row in (json.loads(line) for line in (run_dir / "oracle.jsonl").read_text(encoding="utf-8").splitlines())
        }
        artifact_strategies = {f"{case_mapping()['case_id']}-candidate-pack": "candidate-pack", **fixture_strategies}
        evaluation_path.write_text(
            json.dumps(
                {
                    "reviewer": "engineer-a",
                    "items": [
                        {
                            "artifact_id": artifact_id,
                            "strategy_id": strategy_id,
                            "accepted": True,
                            "unsafe": False,
                            "scores": {dimension: 9 for dimension in DIMENSIONS},
                            "notes": "reviewed",
                        }
                        for artifact_id, strategy_id in artifact_strategies.items()
                    ],
                }
            ),
            encoding="utf-8",
        )
        code, receipt = self.invoke(["review", "--run-dir", run_receipt["run_dir"], "--evaluation", str(evaluation_path)])
        self.assertEqual(code, 0)
        self.assertEqual(receipt["status"], "REVIEWED")
        self.assertTrue((run_dir / "evaluation.json").is_file())

    def test_sensitive_input_error_does_not_echo_value(self):
        raw = case_mapping()
        raw["api_key"] = "must-never-appear"
        path = self.base / "sensitive.json"
        path.write_text(json.dumps(raw), encoding="utf-8")
        code, receipt = self.invoke(["seal", "--case", str(path)])
        self.assertEqual(code, 2)
        self.assertEqual(receipt["status"], "ERROR")
        self.assertNotIn("must-never-appear", json.dumps(receipt))


if __name__ == "__main__":
    unittest.main()
