import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from industrial_v50.models import (
    CaseStatus,
    EpistemicLabel,
    FixtureClass,
    ScenarioDimension,
    load_case,
    seal_snapshot,
    snapshot_sha256,
)
from tests.industrial_v50.case_factory import case_mapping


class IndustrialCaseModelTests(unittest.TestCase):
    def test_models_import_when_stdlib_strenum_is_unavailable(self):
        result = subprocess.run(
            [sys.executable, "-c", "import enum; hasattr(enum, 'StrEnum') and delattr(enum, 'StrEnum'); import industrial_v50.models"],
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hash_omits_its_own_field_and_is_stable(self):
        raw = case_mapping()
        first = snapshot_sha256(raw)
        raw["snapshot_sha256"] = "0" * 64
        self.assertEqual(first, snapshot_sha256(raw))
        self.assertEqual(first, snapshot_sha256(dict(reversed(list(raw.items())))))

    def test_seal_and_load_case(self):
        sealed = seal_snapshot(case_mapping())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.json"
            path.write_text(json.dumps(sealed, ensure_ascii=False), encoding="utf-8")
            case = load_case(path)
        self.assertEqual(case.case_status, CaseStatus.EVIDENCE_SUPPORTED)
        self.assertEqual(case.facts[0].label, EpistemicLabel.FACT)
        self.assertEqual(case.mutable_variables[0].dimension, ScenarioDimension.TIME_SERIES)
        self.assertEqual(case.mutable_variables[0].options[1].fixture_class, FixtureClass.HARD_NEGATIVE)
        self.assertEqual(case.snapshot_sha256, sealed["snapshot_sha256"])
        with self.assertRaises(FrozenInstanceError):
            case.case_id = "changed"

    def test_changed_payload_fails_hash_verification(self):
        sealed = seal_snapshot(case_mapping())
        sealed["topology"] = "tampered"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.json"
            path.write_text(json.dumps(sealed), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "snapshot_sha256 mismatch"):
                load_case(path)

    def test_sensitive_input_field_is_rejected(self):
        raw = case_mapping()
        raw["api_key"] = "not-a-real-key"
        sealed = seal_snapshot(raw)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.json"
            path.write_text(json.dumps(sealed), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SENSITIVE_INPUT"):
                load_case(path)

    def test_unknown_top_level_field_is_rejected(self):
        raw = case_mapping()
        raw["unreviewed_context"] = "must not be silently accepted"
        sealed = seal_snapshot(raw)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.json"
            path.write_text(json.dumps(sealed), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "UNKNOWN_INPUT_FIELDS"):
                load_case(path)

    def test_scenario_dimension_is_closed(self):
        raw = case_mapping()
        raw["mutable_variables"][0]["dimension"] = "marketing_story"
        sealed = seal_snapshot(raw)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.json"
            path.write_text(json.dumps(sealed), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_case(path)


if __name__ == "__main__":
    unittest.main()
