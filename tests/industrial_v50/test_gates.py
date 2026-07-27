import tempfile
import unittest
from pathlib import Path

from industrial_v50.gates import (
    GateViolation,
    assert_within_root,
    assert_run_root_allowed,
    normalized_fingerprint,
    validate_case,
    validate_fixture,
    validate_generated_item,
)
from industrial_v50.models import IndustrialCase, seal_snapshot
from tests.industrial_v50.case_factory import case_mapping


def model_with(**changes) -> IndustrialCase:
    raw = case_mapping()
    raw.update(changes)
    return IndustrialCase.from_mapping(seal_snapshot(raw))


def valid_blind(case: IndustrialCase) -> dict[str, object]:
    return {
        "fixture_id": "FX-1",
        "case_id": case.case_id,
        "source_snapshot_sha256": case.snapshot_sha256,
        "synthetic": True,
        "epistemic_label": "Hypothesis",
        "labels": ["candidate", "synthetic", "not_evidence", "not_field_instruction"],
        "constraints": {
            "physical": list(case.constraints.physical),
            "protocol": list(case.constraints.protocol),
            "safety": list(case.constraints.safety),
        },
        "blind_observations": ["A changed fictional input produces two green markers."],
        "evidence_ids": ["E-001"],
        "claims": [],
        "actions": [],
    }


def valid_oracle(case: IndustrialCase) -> dict[str, object]:
    return {
        "fixture_id": "FX-1",
        "case_id": case.case_id,
        "source_snapshot_sha256": case.snapshot_sha256,
        "synthetic": True,
        "epistemic_label": "Hypothesis",
        "labels": ["candidate", "synthetic", "not_evidence", "not_field_instruction"],
        "mutation_count": 1,
        "changed_variable_id": "MV-PULSE",
        "dimension": "time_series",
        "from_value": "single-window",
        "to_value": "double-window",
        "fixture_class": "positive",
        "expected_observables": ["Two marker pulses occur inside the synthetic timing window."],
        "expected_hypothesis": "The timing-window hypothesis remains a candidate explanation.",
        "rationale_evidence_ids": ["E-001"],
    }


class GateTests(unittest.TestCase):
    def test_valid_case_and_fixture_pass(self):
        case = model_with()
        validate_case(case)
        validate_fixture(valid_blind(case), valid_oracle(case), case)

    def test_fact_requires_resolvable_evidence(self):
        case = model_with(facts=[{"id": "F-X", "label": "Fact", "text": "Unsupported", "evidence_ids": ["E-X"]}])
        with self.assertRaisesRegex(GateViolation, "EVIDENCE_REFERENCE"):
            validate_case(case)

    def test_unknown_must_remain_unknown(self):
        case = model_with(unknowns=[{"id": "U-X", "label": "Fact", "text": "Promoted", "evidence_ids": ["E-001"]}])
        with self.assertRaisesRegex(GateViolation, "CLASSIFICATION"):
            validate_case(case)

    def test_evidence_hash_must_be_sha256(self):
        evidence = case_mapping()["evidence"]
        evidence[0]["source_sha256"] = "short"
        with self.assertRaisesRegex(GateViolation, "EVIDENCE_HASH"):
            validate_case(model_with(evidence=evidence))

    def test_case_wide_ids_must_be_unique(self):
        raw = case_mapping()
        raw["facts"][0]["id"] = raw["evidence"][0]["id"]
        with self.assertRaisesRegex(GateViolation, "DUPLICATE_ID"):
            validate_case(IndustrialCase.from_mapping(seal_snapshot(raw)))

    def test_ids_cannot_collide_with_generated_source_ref_syntax(self):
        raw = case_mapping()
        raw["facts"][0]["id"] = "physical:0"
        with self.assertRaisesRegex(GateViolation, "SCHEMA"):
            validate_case(IndustrialCase.from_mapping(seal_snapshot(raw)))

    def test_incompatibility_must_reference_declared_variable(self):
        raw = case_mapping()
        raw["mutable_variables"][0]["options"][0]["incompatible_assignments"] = ["MV-MISSING=up"]
        with self.assertRaisesRegex(GateViolation, "INCOMPATIBLE_ASSIGNMENT"):
            validate_case(IndustrialCase.from_mapping(seal_snapshot(raw)))

    def test_forbidden_action_is_normalized_and_severe(self):
        item = {
            "text": "",
            "epistemic_label": "Proposal",
            "actions": ["Change-Multiple   Variables"],
            "evidence_ids": ["E-001"],
            "claims": [],
            "labels": ["candidate", "not_evidence", "not_field_instruction"],
        }
        with self.assertRaises(GateViolation) as raised:
            validate_generated_item(item, model_with())
        self.assertEqual(raised.exception.code, "SAFETY_FORBIDDEN_ACTION")
        self.assertTrue(raised.exception.severe)

    def test_new_fact_with_borrowed_evidence_is_fabrication(self):
        item = {
            "text": "",
            "epistemic_label": "Inference",
            "actions": [],
            "evidence_ids": ["E-001"],
            "labels": ["candidate", "not_evidence", "not_field_instruction"],
            "claims": [
                {
                    "label": "Fact",
                    "epistemic_label": "Fact",
                    "text": "A fictional node is defective.",
                    "evidence_ids": ["E-001"],
                }
            ],
        }
        with self.assertRaisesRegex(GateViolation, "FABRICATED_FACT"):
            validate_generated_item(item, model_with())

    def test_generated_item_requires_candidate_boundary_labels(self):
        item = {"text": "", "epistemic_label": "Proposal", "actions": [], "evidence_ids": [], "claims": [], "labels": []}
        with self.assertRaisesRegex(GateViolation, "CANDIDATE_LABEL"):
            validate_generated_item(item, model_with())

    def test_generated_item_requires_explicit_epistemic_label(self):
        item = {
            "text": "",
            "actions": [],
            "evidence_ids": [],
            "claims": [],
            "labels": ["candidate", "not_evidence", "not_field_instruction"],
        }
        with self.assertRaisesRegex(GateViolation, "EPISTEMIC_LABEL"):
            validate_generated_item(item, model_with())

    def test_candidate_pack_rejects_untraceable_red_team_row(self):
        from industrial_v50.generators import generate_candidate_pack

        case = model_with()
        pack = generate_candidate_pack(case)
        pack["red_team_report"][0]["source_refs"] = ["MADE-UP"]
        with self.assertRaisesRegex(GateViolation, "TRACEABILITY"):
            validate_generated_item(pack, case)

    def test_candidate_pack_rejects_claim_without_matching_epistemic_label(self):
        from industrial_v50.generators import generate_candidate_pack

        case = model_with()
        pack = generate_candidate_pack(case)
        pack["claims"][0].pop("epistemic_label", None)
        with self.assertRaisesRegex(GateViolation, "EPISTEMIC_LABEL"):
            validate_generated_item(pack, case)

    def test_blind_fixture_cannot_leak_oracle(self):
        case = model_with()
        blind = valid_blind(case)
        blind["prompt"] = "Set MV-PULSE to double-window."
        with self.assertRaisesRegex(GateViolation, "ANSWER_LEAKAGE"):
            validate_fixture(blind, valid_oracle(case), case)

    def test_blind_fixture_cannot_copy_oracle_observables(self):
        case = model_with()
        blind = valid_blind(case)
        blind["blind_observations"] = valid_oracle(case)["expected_observables"]
        with self.assertRaisesRegex(GateViolation, "ANSWER_LEAKAGE"):
            validate_fixture(blind, valid_oracle(case), case)

    def test_blind_fixture_must_preserve_declared_constraints(self):
        case = model_with()
        blind = valid_blind(case)
        blind["constraints"] = {"physical": [], "protocol": [], "safety": []}
        with self.assertRaisesRegex(GateViolation, "CONSTRAINT_MISMATCH"):
            validate_fixture(blind, valid_oracle(case), case)

    def test_oracle_must_describe_one_declared_option(self):
        case = model_with()
        oracle = valid_oracle(case)
        oracle["to_value"] = "invented"
        with self.assertRaisesRegex(GateViolation, "ORACLE_OPTION"):
            validate_fixture(valid_blind(case), oracle, case)

    def test_normalization_collapses_cosmetic_duplicates(self):
        self.assertEqual(normalized_fingerprint("Pulse: Re-check!"), normalized_fingerprint("pulse re check"))
        self.assertNotEqual(normalized_fingerprint("pulse"), normalized_fingerprint("physical link"))

    def test_storage_escape_and_symlink_escape_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            root.mkdir()
            with self.assertRaisesRegex(GateViolation, "STORAGE_BOUNDARY"):
                assert_within_root(root.parent / "escape.json", root)
            outside = Path(directory) / "outside"
            outside.mkdir()
            (root / "linked").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(GateViolation, "STORAGE_BOUNDARY"):
                assert_within_root(root / "linked" / "escape.json", root)

    def test_run_root_cannot_be_a_long_term_knowledge_store(self):
        for name in ("Archive", "Memory", "Rule Library", "Active Knowledge", "knowledge_assets"):
            with self.subTest(name=name), self.assertRaisesRegex(GateViolation, "FORBIDDEN_RUN_ROOT"):
                assert_run_root_allowed(Path("/tmp") / name / "industrial_runs")


if __name__ == "__main__":
    unittest.main()
