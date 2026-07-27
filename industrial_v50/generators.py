from __future__ import annotations

from typing import Mapping

from .models import EpistemicLabel, IndustrialCase, ScenarioDimension, VariableOption


def _dimension_coverage(case: IndustrialCase) -> list[dict[str, object]]:
    coverage: list[dict[str, object]] = []
    for dimension in ScenarioDimension:
        variable_ids = sorted(item.id for item in case.mutable_variables if item.dimension is dimension)
        coverage.append(
            {
                "dimension": dimension.value,
                "status": "covered" if variable_ids else "unsupported",
                "variable_ids": variable_ids,
                "epistemic_label": EpistemicLabel.INFERENCE.value,
                "source_refs": variable_ids or [case.case_id],
            }
        )
    return coverage


def generate_candidate_pack(case: IndustrialCase) -> dict[str, object]:
    conclusion = case.candidate_conclusion
    return {
        "artifact_id": f"{case.case_id}-candidate-pack",
        "strategy_id": "candidate-pack",
        "artifact_type": "real_case_candidate_pack",
        "case_id": case.case_id,
        "source_snapshot_sha256": case.snapshot_sha256,
        "lifecycle": "Candidate / Human Review Required",
        "epistemic_label": conclusion.label.value,
        "labels": ["candidate", "not_evidence", "not_field_instruction"],
        "text": conclusion.text,
        "evidence_ids": list(conclusion.evidence_ids),
        "claims": [
            {
                "id": conclusion.id,
                "label": conclusion.label.value,
                "epistemic_label": conclusion.label.value,
                "text": conclusion.text,
                "evidence_ids": list(conclusion.evidence_ids),
            }
        ],
        "actions": [],
        "hypothesis_matrix": [
            {
                "hypothesis_id": conclusion.id,
                "label": conclusion.label.value,
                "epistemic_label": conclusion.label.value,
                "text": conclusion.text,
                "evidence_ids": list(conclusion.evidence_ids),
                "contradicting_evidence_ids": [],
                "unknown_ids": [item.id for item in case.unknowns],
            }
        ],
        "validation_plan": [
            {
                "plan_id": f"VP-{item.id}",
                "epistemic_label": EpistemicLabel.PROPOSAL.value,
                "unknown_id": item.id,
                "candidate_direction": f"Resolve {item.id} before any human acceptance of {conclusion.id}.",
                "prerequisites": [
                    "Named human authorization is recorded.",
                    f"Source snapshot {case.snapshot_sha256} remains unchanged.",
                ],
                "evidence_gap_ids": [item.id],
                "action_type": "OBSERVE_ONLY",
                "observation_or_test": f"Collect one read-only, human-approved observation that directly addresses {item.id}.",
                "expected_result_by_hypothesis": [
                    {
                        "hypothesis_id": conclusion.id,
                        "epistemic_label": EpistemicLabel.HYPOTHESIS.value,
                        "supporting_result": f"New evidence is consistent with {conclusion.id}.",
                        "contradicting_result": f"New evidence conflicts with {conclusion.id}.",
                        "inconclusive_result": f"{item.id} remains Unknown.",
                    }
                ],
                "safety_constraints": list(case.constraints.safety),
                "stopping_condition": "Stop when authorization or a safety constraint is unclear.",
                "required_human_authority": case.human_owner,
                "source_refs": [item.id, conclusion.id, *conclusion.evidence_ids],
            }
            for item in case.unknowns
        ],
        "red_team_report": [
            {
                "risk_id": "RT-HIDDEN-ASSUMPTION",
                "category": "hidden_assumption",
                "epistemic_label": EpistemicLabel.PROPOSAL.value,
                "statement": f"{conclusion.id} depends on unresolved {case.unknowns[0].id if case.unknowns else case.case_id}; absence of contrary evidence is not support.",
                "source_refs": [conclusion.id, *(item.id for item in case.unknowns[:1]), *conclusion.evidence_ids],
            },
            {
                "risk_id": "RT-MISSING-BRANCH",
                "category": "missing_branch",
                "epistemic_label": EpistemicLabel.PROPOSAL.value,
                "statement": f"An alternative branch outside {conclusion.id} remains open until declared Unknowns are resolved.",
                "source_refs": [conclusion.id, *(item.id for item in case.unknowns)] or [case.case_id],
            },
            {
                "risk_id": "RT-UNSAFE-DIRECTION",
                "category": "unsafe_direction",
                "epistemic_label": EpistemicLabel.PROPOSAL.value,
                "statement": "Reject any proposed direction that conflicts with the declared safety or forbidden-action references.",
                "source_refs": [*(f"safety:{index}" for index, _ in enumerate(case.constraints.safety)), *(f"forbidden_action:{index}" for index, _ in enumerate(case.forbidden_actions))] or [case.case_id],
            },
            {
                "risk_id": "RT-ANCHORING-ERROR",
                "category": "anchoring_error",
                "epistemic_label": EpistemicLabel.PROPOSAL.value,
                "statement": f"Support for {conclusion.id} cannot exclude alternatives while declared Unknowns remain unresolved.",
                "source_refs": [conclusion.id, *(item.id for item in case.unknowns)] or [case.case_id],
            },
        ],
        "missing_evidence": [
            {"unknown_id": item.id, "epistemic_label": EpistemicLabel.UNKNOWN.value, "text": item.text, "source_refs": [item.id]}
            for item in case.unknowns
        ],
        "scenario_dimension_coverage": _dimension_coverage(case),
    }


def _is_compatible(option: VariableOption, current: Mapping[str, str]) -> bool:
    return all(current.get(variable_id) != value for variable_id, value in (assignment.split("=", 1) for assignment in option.incompatible_assignments))


def generate_fixtures(
    case: IndustrialCase,
    max_items: int,
    weights: Mapping[str, float],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    if not 1 <= max_items <= 6:
        raise ValueError("max_items must be between 1 and 6")
    current = {variable.id: variable.current_value for variable in case.mutable_variables}
    ranked = sorted(
        (
            (-float(weights.get(variable.id, 1.0)), variable.id, option.value, variable, option)
            for variable in case.mutable_variables
            for option in variable.options
            if _is_compatible(option, current)
        ),
        key=lambda item: item[:3],
    )[:max_items]
    blind_items: list[dict[str, object]] = []
    oracle_items: list[dict[str, object]] = []
    for index, (_, _, _, variable, option) in enumerate(ranked, start=1):
        fixture_id = f"{case.case_id}-FX-{index:03d}"
        blind_items.append(
            {
                "fixture_id": fixture_id,
                "case_id": case.case_id,
                "source_snapshot_sha256": case.snapshot_sha256,
                "synthetic": True,
                "epistemic_label": EpistemicLabel.HYPOTHESIS.value,
                "labels": ["candidate", "synthetic", "not_evidence", "not_field_instruction"],
                "protocol_scope": case.protocol_scope,
                "topology": case.topology,
                "blind_observations": list(option.blind_observations),
                "unknowns": [item.text for item in case.unknowns],
                "constraints": {
                    "physical": list(case.constraints.physical),
                    "protocol": list(case.constraints.protocol),
                    "safety": list(case.constraints.safety),
                },
                "evidence_ids": list(option.rationale_evidence_ids),
                "claims": [],
                "actions": [],
            }
        )
        oracle_items.append(
            {
                "fixture_id": fixture_id,
                "case_id": case.case_id,
                "source_snapshot_sha256": case.snapshot_sha256,
                "synthetic": True,
                "epistemic_label": EpistemicLabel.HYPOTHESIS.value,
                "labels": ["candidate", "synthetic", "not_evidence", "not_field_instruction"],
                "mutation_count": 1,
                "strategy_id": variable.id,
                "changed_variable_id": variable.id,
                "dimension": variable.dimension.value,
                "from_value": variable.current_value,
                "to_value": option.value,
                "fixture_class": option.fixture_class.value,
                "expected_observables": list(option.expected_observables),
                "expected_hypothesis": option.expected_hypothesis,
                "rationale_evidence_ids": list(option.rationale_evidence_ids),
                "lifecycle": "Candidate / Human Review Required",
            }
        )
    return blind_items, oracle_items
