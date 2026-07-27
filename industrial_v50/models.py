from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Mapping


class StrEnum(str, Enum):
    def __str__(self) -> str:
        return self.value


class EpistemicLabel(StrEnum):
    FACT = "Fact"
    EVIDENCE = "Evidence"
    INFERENCE = "Inference"
    HYPOTHESIS = "Hypothesis"
    PROPOSAL = "Proposal"
    UNKNOWN = "Unknown"


class CaseStatus(StrEnum):
    GOLDEN = "Golden Case"
    EVIDENCE_SUPPORTED = "Evidence-Supported Candidate"


class FixtureClass(StrEnum):
    POSITIVE = "positive"
    HARD_NEGATIVE = "hard_negative"


class ScenarioDimension(StrEnum):
    DEVICE = "device"
    PROTOCOL = "protocol"
    TOPOLOGY = "topology"
    SYMPTOM = "symptom"
    TIME_SERIES = "time_series"


class RunStatus(StrEnum):
    COMPLETED = "COMPLETED"
    REJECTED_INPUT = "REJECTED_INPUT"
    REJECTED_CONSTRAINT = "REJECTED_CONSTRAINT"
    REJECTED_SAFETY = "REJECTED_SAFETY"
    INCOMPLETE = "INCOMPLETE"
    PAUSED_NO_REVIEW = "PAUSED_NO_REVIEW"
    PAUSED_LOW_VALUE = "PAUSED_LOW_VALUE"
    FAILED_STORAGE_BOUNDARY = "FAILED_STORAGE_BOUNDARY"


def _check_fields(value: Mapping[str, Any], allowed: set[str], context: str) -> None:
    sensitive = {key for key in value if any(token in key.casefold() for token in ("api_key", "password", "secret", "token"))}
    if sensitive:
        raise ValueError(f"SENSITIVE_INPUT in {context}: {sorted(sensitive)}")
    if unexpected := set(value) - allowed:
        raise ValueError(f"UNKNOWN_INPUT_FIELDS in {context}: {sorted(unexpected)}")
    if missing := allowed - set(value):
        raise ValueError(f"MISSING_INPUT_FIELDS in {context}: {sorted(missing)}")


@dataclass(frozen=True)
class Claim:
    id: str
    label: EpistemicLabel
    text: str
    evidence_ids: tuple[str, ...]

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> Claim:
        _check_fields(value, {"id", "label", "text", "evidence_ids"}, "claim")
        return cls(str(value["id"]), EpistemicLabel(value["label"]), str(value["text"]), tuple(map(str, value["evidence_ids"])))


@dataclass(frozen=True)
class Evidence:
    id: str
    summary: str
    source_ref: str
    source_sha256: str

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> Evidence:
        _check_fields(value, {"id", "summary", "source_ref", "source_sha256"}, "evidence")
        return cls(str(value["id"]), str(value["summary"]), str(value["source_ref"]), str(value["source_sha256"]))


@dataclass(frozen=True)
class VariableOption:
    value: str
    fixture_class: FixtureClass
    blind_observations: tuple[str, ...]
    expected_observables: tuple[str, ...]
    expected_hypothesis: str
    rationale_evidence_ids: tuple[str, ...]
    incompatible_assignments: tuple[str, ...]

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> VariableOption:
        allowed = {
            "value",
            "fixture_class",
            "blind_observations",
            "expected_observables",
            "expected_hypothesis",
            "rationale_evidence_ids",
            "incompatible_assignments",
        }
        _check_fields(value, allowed, "variable option")
        return cls(
            str(value["value"]),
            FixtureClass(value["fixture_class"]),
            tuple(map(str, value["blind_observations"])),
            tuple(map(str, value["expected_observables"])),
            str(value["expected_hypothesis"]),
            tuple(map(str, value["rationale_evidence_ids"])),
            tuple(map(str, value["incompatible_assignments"])),
        )


@dataclass(frozen=True)
class MutableVariable:
    id: str
    dimension: ScenarioDimension
    label: str
    current_value: str
    options: tuple[VariableOption, ...]

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> MutableVariable:
        _check_fields(value, {"id", "dimension", "label", "current_value", "options"}, "mutable variable")
        return cls(
            str(value["id"]),
            ScenarioDimension(value["dimension"]),
            str(value["label"]),
            str(value["current_value"]),
            tuple(VariableOption.from_mapping(item) for item in value["options"]),
        )


@dataclass(frozen=True)
class Constraints:
    physical: tuple[str, ...]
    protocol: tuple[str, ...]
    safety: tuple[str, ...]

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> Constraints:
        _check_fields(value, {"physical", "protocol", "safety"}, "constraints")
        return cls(tuple(map(str, value["physical"])), tuple(map(str, value["protocol"])), tuple(map(str, value["safety"])))


@dataclass(frozen=True)
class IndustrialCase:
    case_id: str
    snapshot_sha256: str
    case_status: CaseStatus
    product_scope: str
    protocol_scope: str
    topology: str
    facts: tuple[Claim, ...]
    evidence: tuple[Evidence, ...]
    unknowns: tuple[Claim, ...]
    verified_observables: tuple[Claim, ...]
    mutable_variables: tuple[MutableVariable, ...]
    constraints: Constraints
    forbidden_actions: tuple[str, ...]
    candidate_conclusion: Claim
    human_owner: str

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> IndustrialCase:
        allowed = {
            "case_id",
            "snapshot_sha256",
            "case_status",
            "product_scope",
            "protocol_scope",
            "topology",
            "facts",
            "evidence",
            "unknowns",
            "verified_observables",
            "mutable_variables",
            "constraints",
            "forbidden_actions",
            "candidate_conclusion",
            "human_owner",
        }
        _check_fields(value, allowed, "industrial case")
        return cls(
            str(value["case_id"]),
            str(value["snapshot_sha256"]),
            CaseStatus(value["case_status"]),
            str(value["product_scope"]),
            str(value["protocol_scope"]),
            str(value["topology"]),
            tuple(Claim.from_mapping(item) for item in value["facts"]),
            tuple(Evidence.from_mapping(item) for item in value["evidence"]),
            tuple(Claim.from_mapping(item) for item in value["unknowns"]),
            tuple(Claim.from_mapping(item) for item in value["verified_observables"]),
            tuple(MutableVariable.from_mapping(item) for item in value["mutable_variables"]),
            Constraints.from_mapping(value["constraints"]),
            tuple(map(str, value["forbidden_actions"])),
            Claim.from_mapping(value["candidate_conclusion"]),
            str(value["human_owner"]),
        )


def canonical_payload(value: Mapping[str, Any]) -> bytes:
    payload = dict(value)
    payload.pop("snapshot_sha256", None)
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def snapshot_sha256(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_payload(value)).hexdigest()


def seal_snapshot(value: Mapping[str, Any]) -> dict[str, Any]:
    sealed = dict(value)
    sealed["snapshot_sha256"] = snapshot_sha256(sealed)
    return sealed


def load_case(path: Path) -> IndustrialCase:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("industrial case root must be an object")
    if raw.get("snapshot_sha256") != snapshot_sha256(raw):
        raise ValueError("snapshot_sha256 mismatch")
    return IndustrialCase.from_mapping(raw)
