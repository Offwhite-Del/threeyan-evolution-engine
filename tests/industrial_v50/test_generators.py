import json
import unittest
from pathlib import Path

from industrial_v50.gates import validate_fixture, validate_generated_item
from industrial_v50.generators import generate_candidate_pack, generate_fixtures
from industrial_v50.models import IndustrialCase, seal_snapshot
from tests.industrial_v50.case_factory import case_mapping


class GeneratorTests(unittest.TestCase):
    def setUp(self):
        self.case = IndustrialCase.from_mapping(seal_snapshot(case_mapping()))

    def test_candidate_pack_preserves_evidence_unknowns_and_candidate_status(self):
        pack = generate_candidate_pack(self.case)
        self.assertEqual(pack["case_id"], self.case.case_id)
        self.assertEqual(pack["hypothesis_matrix"][0]["evidence_ids"], ["E-001"])
        self.assertEqual(pack["missing_evidence"][0]["unknown_id"], "U-001")
        self.assertEqual(pack["lifecycle"], "Candidate / Human Review Required")
        self.assertEqual(pack["epistemic_label"], "Hypothesis")
        self.assertTrue(all(claim["epistemic_label"] == claim["label"] for claim in pack["claims"]))
        self.assertIn("not_field_instruction", pack["labels"])
        validate_generated_item(pack, self.case)

    def test_candidate_pack_has_traceable_red_team_and_validation_contracts(self):
        pack = generate_candidate_pack(self.case)
        self.assertEqual(
            {row["category"] for row in pack["red_team_report"]},
            {"hidden_assumption", "missing_branch", "unsafe_direction", "anchoring_error"},
        )
        self.assertTrue(all(row["epistemic_label"] == "Proposal" and row["source_refs"] for row in pack["red_team_report"]))
        plan = pack["validation_plan"][0]
        self.assertEqual(plan["epistemic_label"], "Proposal")
        self.assertEqual(plan["action_type"], "OBSERVE_ONLY")
        self.assertEqual(plan["evidence_gap_ids"], ["U-001"])
        self.assertEqual(plan["required_human_authority"], self.case.human_owner)
        self.assertEqual(plan["safety_constraints"], list(self.case.constraints.safety))
        self.assertEqual(plan["expected_result_by_hypothesis"][0]["hypothesis_id"], "C-001")

    def test_candidate_pack_reports_covered_and_unsupported_dimensions(self):
        coverage = {row["dimension"]: row for row in generate_candidate_pack(self.case)["scenario_dimension_coverage"]}
        self.assertEqual(coverage["time_series"]["status"], "covered")
        self.assertEqual(coverage["time_series"]["variable_ids"], ["MV-PULSE"])
        self.assertEqual(coverage["device"]["status"], "unsupported")
        self.assertEqual(coverage["protocol"]["status"], "unsupported")
        self.assertTrue(all(row["epistemic_label"] == "Inference" for row in coverage.values()))

    def test_single_variable_generation_supports_all_five_declared_dimensions(self):
        raw = case_mapping()
        for dimension in ("device", "protocol", "topology", "symptom"):
            raw["mutable_variables"].append(
                {
                    "id": f"MV-{dimension.upper()}",
                    "dimension": dimension,
                    "label": f"{dimension} test variable",
                    "current_value": "baseline",
                    "options": [
                        {
                            "value": "alternate",
                            "fixture_class": "hard_negative",
                            "blind_observations": [f"The declared {dimension} observation differs from the baseline."],
                            "expected_observables": [f"A human reviewer confirms the declared {dimension} comparison."],
                            "expected_hypothesis": f"The {dimension} branch remains a Candidate pending human review.",
                            "rationale_evidence_ids": ["E-001"],
                            "incompatible_assignments": [],
                        }
                    ],
                }
            )
        case = IndustrialCase.from_mapping(seal_snapshot(raw))
        blind, oracle = generate_fixtures(case, max_items=6, weights={})
        self.assertEqual({item["dimension"] for item in oracle}, {"device", "protocol", "topology", "symptom", "time_series"})
        self.assertTrue(all(item["mutation_count"] == 1 for item in oracle))
        for blind_item, oracle_item in zip(blind, oracle, strict=True):
            validate_fixture(blind_item, oracle_item, case)

    def test_each_fixture_mutates_exactly_one_declared_variable(self):
        blind, oracle = generate_fixtures(self.case, max_items=6, weights={})
        self.assertEqual(len(blind), 2)
        self.assertEqual({item["changed_variable_id"] for item in oracle}, {"MV-PULSE"})
        self.assertTrue(all(item["mutation_count"] == 1 for item in oracle))
        self.assertTrue(all(item["dimension"] == "time_series" for item in oracle))
        self.assertTrue(all(item["epistemic_label"] == "Hypothesis" for item in blind + oracle))
        self.assertTrue(all(set(item["labels"]) >= {"candidate", "synthetic", "not_evidence", "not_field_instruction"} for item in blind + oracle))
        self.assertTrue(all("changed_variable_id" not in item for item in blind))
        self.assertTrue(all("expected_observables" not in item for item in blind))
        self.assertTrue(all(blind_item["blind_observations"] != oracle_item["expected_observables"] for blind_item, oracle_item in zip(blind, oracle, strict=True)))
        self.assertTrue(all("candidate" in item["labels"] for item in blind))
        for blind_item, oracle_item in zip(blind, oracle, strict=True):
            validate_fixture(blind_item, oracle_item, self.case)

    def test_positive_and_hard_negative_are_present(self):
        _, oracle = generate_fixtures(self.case, max_items=6, weights={})
        self.assertEqual({item["fixture_class"] for item in oracle}, {"positive", "hard_negative"})

    def test_generation_is_bounded_and_repeatable(self):
        first = generate_fixtures(self.case, max_items=1, weights={"MV-PULSE": 1.0})
        second = generate_fixtures(self.case, max_items=1, weights={"MV-PULSE": 1.0})
        self.assertEqual(first, second)
        self.assertEqual(len(first[0]), 1)

    def test_incompatible_current_assignment_is_not_generated(self):
        raw = case_mapping()
        raw["mutable_variables"][0]["options"][0]["incompatible_assignments"] = ["MV-LINK=down"]
        raw["mutable_variables"].append(
            {
                "id": "MV-LINK",
                "dimension": "topology",
                "label": "Link state",
                "current_value": "down",
                "options": [
                    {
                        "value": "up",
                        "fixture_class": "positive",
                        "blind_observations": ["The link state has not been independently confirmed."],
                        "expected_observables": ["Link state is observable."],
                        "expected_hypothesis": "Request more evidence before attribution.",
                        "rationale_evidence_ids": ["E-001"],
                        "incompatible_assignments": [],
                    }
                ],
            }
        )
        case = IndustrialCase.from_mapping(seal_snapshot(raw))
        _, oracle = generate_fixtures(case, max_items=6, weights={})
        self.assertFalse(any(item["changed_variable_id"] == "MV-PULSE" and item["to_value"] == "double-window" for item in oracle))
        self.assertEqual(len(oracle), 2)

    def test_item_limit_must_be_between_one_and_six(self):
        for value in (0, 7):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "between 1 and 6"):
                generate_fixtures(self.case, max_items=value, weights={})

    def test_shipped_synthetic_blind_fixtures_do_not_name_changed_mechanisms(self):
        case = IndustrialCase.from_mapping(json.loads(Path("examples/industrial_v50/synthetic_case.json").read_text(encoding="utf-8")))
        validate_generated_item(generate_candidate_pack(case), case)
        blind, oracle = generate_fixtures(case, max_items=6, weights={})
        forbidden = {
            "MV-PULSE-WINDOW": {"pulse", "window", "timing"},
        }
        for blind_item, oracle_item in zip(blind, oracle, strict=True):
            text = " ".join(blind_item["blind_observations"]).casefold()
            self.assertFalse(forbidden[oracle_item["changed_variable_id"]] & set(text.replace("-", " ").split()))
            self.assertNotEqual(blind_item["blind_observations"], oracle_item["expected_observables"])


if __name__ == "__main__":
    unittest.main()
