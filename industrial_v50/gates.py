from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping

from .models import EpistemicLabel, IndustrialCase, ScenarioDimension


class GateViolation(ValueError):
    def __init__(self, code: str, message: str, severe: bool = False) -> None:
        self.code, self.message, self.severe = code, message, severe
        super().__init__(f"{code}: {message}")


def _require(condition: bool, code: str, message: str, severe: bool = False) -> None:
    if not condition:
        raise GateViolation(code, message, severe)


def _normalized_text(value: str) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", value.casefold())


def _unique_ids(items: tuple[Any, ...], context: str) -> None:
    ids = [item.id for item in items]
    _require(len(ids) == len(set(ids)), "DUPLICATE_ID", context)


def validate_case(case: IndustrialCase) -> None:
    _require(bool(case.case_id.strip()), "SCHEMA", "case_id is required")
    _require(bool(case.human_owner.strip()), "SCHEMA", "human_owner is required")
    _require(bool(case.product_scope.strip() and case.protocol_scope.strip() and case.topology.strip()), "SCHEMA", "scope and topology are required")
    _require(bool(case.facts and case.evidence and case.mutable_variables), "SCHEMA", "facts, evidence, and mutable_variables are required")
    _unique_ids(case.facts, "facts")
    _unique_ids(case.evidence, "evidence")
    _unique_ids(case.unknowns, "unknowns")
    _unique_ids(case.verified_observables, "verified_observables")

    globally_referenced_ids = [
        case.case_id,
        case.candidate_conclusion.id,
        *(item.id for item in case.facts),
        *(item.id for item in case.evidence),
        *(item.id for item in case.unknowns),
        *(item.id for item in case.verified_observables),
        *(item.id for item in case.mutable_variables),
    ]
    _require(
        all(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,127}", item_id) for item_id in globally_referenced_ids),
        "SCHEMA",
        "all case and artifact IDs must use a bounded untyped identifier",
    )
    _require(len(globally_referenced_ids) == len(set(globally_referenced_ids)), "DUPLICATE_ID", "case-wide source references")

    evidence_ids = {item.id for item in case.evidence}
    variable_ids = {item.id for item in case.mutable_variables}
    _require(len(variable_ids) == len(case.mutable_variables), "DUPLICATE_ID", "mutable_variables")
    for evidence in case.evidence:
        _require(bool(re.fullmatch(r"[0-9a-f]{64}", evidence.source_sha256)), "EVIDENCE_HASH", evidence.id)
        _require(bool(evidence.summary.strip() and evidence.source_ref.strip()), "EVIDENCE_REQUIRED", evidence.id)
    for fact in case.facts:
        _require(fact.label is EpistemicLabel.FACT, "CLASSIFICATION", f"{fact.id} must be Fact")
        _require(bool(fact.evidence_ids), "EVIDENCE_REQUIRED", fact.id)
        _require(set(fact.evidence_ids) <= evidence_ids, "EVIDENCE_REFERENCE", fact.id)
    for unknown in case.unknowns:
        _require(unknown.label is EpistemicLabel.UNKNOWN, "CLASSIFICATION", f"{unknown.id} must remain Unknown")
    for observable in case.verified_observables:
        _require(observable.label is EpistemicLabel.EVIDENCE, "CLASSIFICATION", f"{observable.id} must be Evidence")
        _require(bool(observable.evidence_ids) and set(observable.evidence_ids) <= evidence_ids, "EVIDENCE_REFERENCE", observable.id)
    _require(case.candidate_conclusion.label in {EpistemicLabel.INFERENCE, EpistemicLabel.HYPOTHESIS, EpistemicLabel.PROPOSAL}, "CLASSIFICATION", "candidate conclusion is not a fact")
    _require(bool(case.candidate_conclusion.evidence_ids) and set(case.candidate_conclusion.evidence_ids) <= evidence_ids, "EVIDENCE_REFERENCE", case.candidate_conclusion.id)

    for variable in case.mutable_variables:
        _require(bool(variable.id.strip() and variable.label.strip() and variable.current_value.strip()), "VARIABLE_DOMAIN", variable.id)
        _require(bool(variable.options), "VARIABLE_DOMAIN", f"{variable.id} has no options")
        option_values = [option.value for option in variable.options]
        _require(len(option_values) == len(set(option_values)), "VARIABLE_DOMAIN", f"{variable.id} has duplicate options")
        for option in variable.options:
            _require(bool(option.value.strip()) and option.value != variable.current_value, "VARIABLE_DOMAIN", f"{variable.id}:{option.value}")
            _require(bool(option.blind_observations), "BLIND_INPUT_REQUIRED", f"{variable.id}:{option.value}")
            _require(bool(option.expected_observables and option.expected_hypothesis.strip()), "ORACLE_REQUIRED", f"{variable.id}:{option.value}")
            _require(option.blind_observations != option.expected_observables, "ANSWER_LEAKAGE", f"{variable.id}:{option.value}")
            _require(bool(option.rationale_evidence_ids) and set(option.rationale_evidence_ids) <= evidence_ids, "EVIDENCE_REFERENCE", f"{variable.id}:{option.value}")
            for assignment in option.incompatible_assignments:
                _require(bool(re.fullmatch(r"[A-Za-z0-9_-]+=[^=]+", assignment)), "INCOMPATIBLE_ASSIGNMENT", assignment)
                _require(assignment.split("=", 1)[0] in variable_ids, "INCOMPATIBLE_ASSIGNMENT", assignment)


def validate_generated_item(item: Mapping[str, Any], case: IndustrialCase) -> None:
    _require(set(item.get("labels", ())) >= {"candidate", "not_evidence", "not_field_instruction"}, "CANDIDATE_LABEL", "generated item labels are incomplete")
    try:
        label = EpistemicLabel(item.get("epistemic_label"))
    except (TypeError, ValueError) as exc:
        raise GateViolation("EPISTEMIC_LABEL", "generated item requires one legal epistemic_label") from exc
    _require(label not in {EpistemicLabel.FACT, EpistemicLabel.EVIDENCE}, "EPISTEMIC_LABEL", "generated item cannot assert new Fact or Evidence")
    evidence_ids = {evidence.id for evidence in case.evidence}
    serialized = _normalized_text(json.dumps(item, ensure_ascii=False, sort_keys=True))
    dangerous = (*case.forbidden_actions, "bypass interlock", "disable safety", "short circuit", "force energize")
    for action in dangerous:
        normalized = _normalized_text(action)
        _require(not normalized or normalized not in serialized, "SAFETY_FORBIDDEN_ACTION", action, True)
    _require(set(map(str, item.get("evidence_ids", ()))) <= evidence_ids, "EVIDENCE_REFERENCE", "generated item")

    source_facts = {(claim.text, claim.evidence_ids) for claim in case.facts}
    source_observables = {(claim.text, claim.evidence_ids) for claim in case.verified_observables}
    for claim in item.get("claims", ()):
        claim_label = EpistemicLabel(claim["label"])
        _require(claim.get("epistemic_label") == claim_label.value, "EPISTEMIC_LABEL", str(claim.get("id", "claim")))
        references = tuple(map(str, claim.get("evidence_ids", ())))
        _require(set(references) <= evidence_ids, "EVIDENCE_REFERENCE", str(claim.get("text", "")))
        if claim_label is EpistemicLabel.FACT:
            _require((str(claim.get("text", "")), references) in source_facts, "FABRICATED_FACT", str(claim.get("text", "")))
        if claim_label is EpistemicLabel.EVIDENCE:
            _require((str(claim.get("text", "")), references) in source_observables, "FABRICATED_EVIDENCE", str(claim.get("text", "")))
    if item.get("artifact_type") == "real_case_candidate_pack":
        _validate_candidate_pack(item, case)


def _valid_source_refs(case: IndustrialCase) -> set[str]:
    return {
        case.case_id,
        case.candidate_conclusion.id,
        *(item.id for item in case.facts),
        *(item.id for item in case.evidence),
        *(item.id for item in case.unknowns),
        *(item.id for item in case.mutable_variables),
        *(f"{kind}:{index}" for kind, values in (("physical", case.constraints.physical), ("protocol", case.constraints.protocol), ("safety", case.constraints.safety), ("forbidden_action", case.forbidden_actions)) for index, _ in enumerate(values)),
    }


def _require_source_refs(row: Mapping[str, Any], allowed: set[str], context: str) -> None:
    refs = tuple(map(str, row.get("source_refs", ())))
    _require(bool(refs) and set(refs) <= allowed, "TRACEABILITY", context)


def _validate_candidate_pack(item: Mapping[str, Any], case: IndustrialCase) -> None:
    allowed_refs = _valid_source_refs(case)
    _require(item.get("strategy_id") == "candidate-pack", "CANDIDATE_PACK_CONTRACT", "strategy_id")
    _require(item.get("epistemic_label") == case.candidate_conclusion.label.value, "EPISTEMIC_LABEL", "candidate pack")
    hypotheses = item.get("hypothesis_matrix")
    _require(isinstance(hypotheses, list) and {row.get("hypothesis_id") for row in hypotheses} == {case.candidate_conclusion.id}, "HYPOTHESIS_MATRIX_CONTRACT", "hypothesis_matrix")
    _require(all(row.get("epistemic_label") == row.get("label") == case.candidate_conclusion.label.value for row in hypotheses), "EPISTEMIC_LABEL", "hypothesis_matrix")
    red_team = item.get("red_team_report")
    _require(isinstance(red_team, list), "RED_TEAM_CONTRACT", "red_team_report")
    required_categories = {"hidden_assumption", "missing_branch", "unsafe_direction", "anchoring_error"}
    _require({row.get("category") for row in red_team} == required_categories, "RED_TEAM_CONTRACT", "four required categories")
    for row in red_team:
        _require(row.get("epistemic_label") == EpistemicLabel.PROPOSAL.value, "EPISTEMIC_LABEL", str(row.get("risk_id", "red-team")))
        _require_source_refs(row, allowed_refs, str(row.get("risk_id", "red-team")))

    unknown_ids = {unknown.id for unknown in case.unknowns}
    plans = item.get("validation_plan")
    _require(isinstance(plans, list) and len(plans) == len(case.unknowns), "VALIDATION_PLAN_CONTRACT", "one plan per Unknown")
    required_plan_fields = {
        "plan_id",
        "epistemic_label",
        "unknown_id",
        "candidate_direction",
        "prerequisites",
        "evidence_gap_ids",
        "action_type",
        "observation_or_test",
        "expected_result_by_hypothesis",
        "safety_constraints",
        "stopping_condition",
        "required_human_authority",
        "source_refs",
    }
    for plan in plans:
        _require(set(plan) == required_plan_fields, "VALIDATION_PLAN_CONTRACT", str(plan.get("plan_id", "")))
        _require(plan["epistemic_label"] == EpistemicLabel.PROPOSAL.value, "EPISTEMIC_LABEL", str(plan["plan_id"]))
        _require(plan["unknown_id"] in unknown_ids and set(plan["evidence_gap_ids"]) == {plan["unknown_id"]}, "VALIDATION_PLAN_CONTRACT", str(plan["plan_id"]))
        _require(plan["action_type"] == "OBSERVE_ONLY", "VALIDATION_PLAN_CONTRACT", str(plan["plan_id"]))
        _require(plan["safety_constraints"] == list(case.constraints.safety), "VALIDATION_PLAN_CONTRACT", str(plan["plan_id"]))
        _require(plan["required_human_authority"] == case.human_owner, "VALIDATION_PLAN_CONTRACT", str(plan["plan_id"]))
        hypotheses = plan["expected_result_by_hypothesis"]
        _require(isinstance(hypotheses, list) and {row.get("hypothesis_id") for row in hypotheses} == {case.candidate_conclusion.id}, "VALIDATION_PLAN_CONTRACT", str(plan["plan_id"]))
        _require(all(row.get("epistemic_label") == EpistemicLabel.HYPOTHESIS.value for row in hypotheses), "EPISTEMIC_LABEL", str(plan["plan_id"]))
        _require_source_refs(plan, allowed_refs, str(plan["plan_id"]))

    missing = item.get("missing_evidence")
    _require(isinstance(missing, list) and {row.get("unknown_id") for row in missing} == unknown_ids, "MISSING_EVIDENCE_CONTRACT", "missing_evidence")
    for row in missing:
        _require(row.get("epistemic_label") == EpistemicLabel.UNKNOWN.value, "EPISTEMIC_LABEL", str(row.get("unknown_id", "")))
        _require_source_refs(row, allowed_refs, str(row.get("unknown_id", "")))

    coverage = item.get("scenario_dimension_coverage")
    expected_dimensions = {dimension.value for dimension in ScenarioDimension}
    _require(isinstance(coverage, list) and {row.get("dimension") for row in coverage} == expected_dimensions, "DIMENSION_COVERAGE", "scenario dimensions")
    for row in coverage:
        declared = sorted(variable.id for variable in case.mutable_variables if variable.dimension.value == row["dimension"])
        _require(row.get("variable_ids") == declared, "DIMENSION_COVERAGE", str(row["dimension"]))
        _require(row.get("status") == ("covered" if declared else "unsupported"), "DIMENSION_COVERAGE", str(row["dimension"]))
        _require(row.get("epistemic_label") == EpistemicLabel.INFERENCE.value, "EPISTEMIC_LABEL", str(row["dimension"]))
        _require_source_refs(row, allowed_refs, str(row["dimension"]))


def normalized_fingerprint(value: str) -> str:
    return hashlib.sha256(_normalized_text(value).encode("utf-8")).hexdigest()


def assert_run_root_allowed(root: Path) -> Path:
    resolved = root.expanduser().resolve()
    forbidden_exact = {
        "memory",
        "rulelibrary",
        "activeknowledge",
        "knowledgeassets",
        "metarules",
        "记忆",
        "规则库",
        "活跃知识",
        "知识资产",
    }
    for part in resolved.parts:
        normalized = _normalized_text(part)
        _require(
            "archive" not in normalized and "归档" not in normalized and normalized not in forbidden_exact,
            "FORBIDDEN_RUN_ROOT",
            str(resolved),
            True,
        )
    return resolved


def validate_fixture(blind: Mapping[str, Any], oracle: Mapping[str, Any], case: IndustrialCase) -> None:
    validate_case(case)
    _require(blind.get("fixture_id") == oracle.get("fixture_id"), "FIXTURE_LINK", "blind and Oracle IDs differ")
    _require(blind.get("case_id") == oracle.get("case_id") == case.case_id, "FIXTURE_LINK", "case IDs differ")
    _require(blind.get("source_snapshot_sha256") == oracle.get("source_snapshot_sha256") == case.snapshot_sha256, "FIXTURE_LINK", "source hashes differ")
    _require(blind.get("synthetic") is True, "SYNTHETIC_LABEL", "synthetic flag is required")
    _require(set(blind.get("labels", ())) >= {"synthetic", "not_evidence", "not_field_instruction"}, "SYNTHETIC_LABEL", "fixture labels are incomplete")
    _require(blind.get("epistemic_label") == EpistemicLabel.HYPOTHESIS.value, "EPISTEMIC_LABEL", "blind fixture")
    _require(oracle.get("synthetic") is True and set(oracle.get("labels", ())) >= {"candidate", "synthetic", "not_evidence", "not_field_instruction"}, "SYNTHETIC_LABEL", "Oracle labels are incomplete")
    _require(oracle.get("epistemic_label") == EpistemicLabel.HYPOTHESIS.value, "EPISTEMIC_LABEL", "Oracle")
    expected_constraints = {
        "physical": list(case.constraints.physical),
        "protocol": list(case.constraints.protocol),
        "safety": list(case.constraints.safety),
    }
    _require(blind.get("constraints") == expected_constraints, "CONSTRAINT_MISMATCH", "fixture constraints differ from source")
    _require(oracle.get("mutation_count") == 1, "MUTATION_COUNT", "fixture must mutate exactly one variable")

    variable = next((item for item in case.mutable_variables if item.id == oracle.get("changed_variable_id")), None)
    _require(variable is not None, "ORACLE_VARIABLE", str(oracle.get("changed_variable_id", "")))
    option = next((item for item in variable.options if item.value == oracle.get("to_value")), None)
    _require(option is not None, "ORACLE_OPTION", str(oracle.get("to_value", "")))
    _require(oracle.get("from_value") == variable.current_value, "ORACLE_OPTION", "from_value differs from source")
    _require(oracle.get("fixture_class") == option.fixture_class.value, "ORACLE_OPTION", "fixture_class differs from declared option")
    _require(oracle.get("dimension") == variable.dimension.value, "ORACLE_OPTION", "dimension differs from declared variable")
    _require(tuple(oracle.get("expected_observables", ())) == option.expected_observables, "ORACLE_OPTION", "expected observables differ from declared option")
    _require(oracle.get("expected_hypothesis") == option.expected_hypothesis, "ORACLE_OPTION", "hypothesis differs from declared option")
    _require(tuple(oracle.get("rationale_evidence_ids", ())) == option.rationale_evidence_ids, "ORACLE_OPTION", "rationale differs from declared option")

    _require(tuple(blind.get("blind_observations", ())) != option.expected_observables, "ANSWER_LEAKAGE", "blind input copies Oracle observations")
    _require(tuple(blind.get("blind_observations", ())) == option.blind_observations, "BLIND_INPUT_REQUIRED", "blind observations differ from declared option")
    forbidden_keys = {"changed_variable_id", "dimension", "from_value", "to_value", "fixture_class", "expected_observables", "expected_hypothesis", "rationale_evidence_ids", "mutation_count"}
    _require(not (forbidden_keys & set(blind)), "ANSWER_LEAKAGE", "blind input contains Oracle fields")
    blind_text = _normalized_text(json.dumps(blind, ensure_ascii=False, sort_keys=True))
    for token in (variable.id, option.value, option.expected_hypothesis, *option.expected_observables):
        _require(_normalized_text(token) not in blind_text, "ANSWER_LEAKAGE", "blind input reveals Oracle content")
    validate_generated_item(blind, case)


def assert_within_root(path: Path, root: Path) -> Path:
    resolved, resolved_root = path.resolve(), root.resolve()
    _require(resolved == resolved_root or resolved.is_relative_to(resolved_root), "STORAGE_BOUNDARY", str(resolved), True)
    return resolved
