from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from . import LIFECYCLE_STATUS, VERSION
from .gates import GateViolation, assert_run_root_allowed, assert_within_root, normalized_fingerprint, validate_case, validate_fixture, validate_generated_item
from .generators import generate_candidate_pack, generate_fixtures
from .models import IndustrialCase, RunStatus, ScenarioDimension, load_case
from .review import file_sha256, load_approved_weights, pause_status


@dataclass(frozen=True)
class RunConfig:
    max_items: int = 6
    wall_time_seconds: int = 300

    def __post_init__(self) -> None:
        if not 1 <= self.max_items <= 6:
            raise ValueError("max_items must be between 1 and 6")
        if self.wall_time_seconds <= 0:
            raise ValueError("wall_time_seconds must be positive")


@dataclass(frozen=True)
class RunResult:
    run_id: str
    status: RunStatus
    run_dir: Path


class _PausedRun(RuntimeError):
    def __init__(self, status: RunStatus) -> None:
        self.status = status
        super().__init__(status.value)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _safe_case_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-") or "unknown"


def _atomic_text(path: Path, text: str, root: Path) -> None:
    target = assert_within_root(path, root)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = assert_within_root(target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp"), root)
    try:
        with temporary.open("x", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path: Path, value: Mapping[str, Any] | list[Any], root: Path) -> None:
    _atomic_text(path, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", root)


def write_jsonl(path: Path, values: Iterable[Mapping[str, Any]], root: Path) -> None:
    _atomic_text(path, "".join(json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n" for value in values), root)


def _check_time(started: float, limit: int, monotonic: Callable[[], float]) -> None:
    if monotonic() - started > limit:
        raise TimeoutError("run wall-time limit exceeded")


def implementation_sha256() -> str:
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes())
    return digest.hexdigest()


def _semantic_fixture_fingerprint(item: Mapping[str, Any]) -> str:
    semantic = {key: value for key, value in item.items() if key not in {"fixture_id"}}
    return normalized_fingerprint(json.dumps(semantic, ensure_ascii=False, sort_keys=True))


def _status_for_gate(error: GateViolation) -> RunStatus:
    if error.severe or error.code.startswith("SAFETY"):
        return RunStatus.REJECTED_SAFETY
    constraint_codes = {"CONSTRAINT_MISMATCH", "INCOMPATIBLE_ASSIGNMENT", "MUTATION_COUNT", "ORACLE_OPTION", "ORACLE_VARIABLE", "VARIABLE_DOMAIN"}
    return RunStatus.REJECTED_CONSTRAINT if error.code in constraint_codes else RunStatus.REJECTED_INPUT


def _terminalize(
    output_root: Path,
    temporary_dir: Path,
    run_id: str,
    status: RunStatus,
    raw_case: Mapping[str, Any] | None,
    candidate_pack: Mapping[str, Any] | None,
    fixtures: list[Mapping[str, Any]],
    oracle: list[Mapping[str, Any]],
    rejected: list[Mapping[str, Any]],
    manifest: dict[str, Any],
) -> RunResult:
    candidate_dir = temporary_dir / "candidate_packs"
    candidate_dir.mkdir(parents=True, exist_ok=True)
    if raw_case is not None:
        write_json(temporary_dir / "input_snapshot.json", raw_case, output_root)
    if candidate_pack is not None:
        write_json(candidate_dir / "candidate_pack.json", candidate_pack, output_root)
    write_jsonl(temporary_dir / "fixtures.jsonl", fixtures, output_root)
    write_jsonl(temporary_dir / "oracle.jsonl", oracle, output_root)
    write_jsonl(temporary_dir / "rejected.jsonl", rejected, output_root)
    report = (
        f"# V50 Run {run_id}\n\n"
        f"- Status: `{status.value}`\n"
        f"- Lifecycle: `{LIFECYCLE_STATUS}`\n"
        f"- Accepted fixtures: {len(fixtures)}\n"
        f"- Rejected items: {len(rejected)}\n"
        "- Promotion: `Forbidden / Human Review Required`\n"
    )
    _atomic_text(temporary_dir / "report.md", report, output_root)
    final_dir = assert_within_root(output_root / run_id, output_root)
    os.replace(temporary_dir, final_dir)
    finished_at = _utc_now()
    manifest.update(
        {
            "run_id": run_id,
            "status": status.value,
            "finished_at": finished_at.isoformat(),
            "duration_seconds": round(max(0.0, (finished_at - datetime.fromisoformat(str(manifest["started_at"]))).total_seconds()), 6),
        }
    )
    manifest["artifact_sha256s"] = {
        path.relative_to(final_dir).as_posix(): file_sha256(path)
        for path in sorted(final_dir.rglob("*"))
        if path.is_file()
    }
    write_json(final_dir / "manifest.json", manifest, output_root)
    for path in final_dir.rglob("*"):
        if path.is_file():
            path.chmod(0o444)
    return RunResult(run_id, status, final_dir)


def run_case(
    case_path: Path,
    output_root: Path,
    config: RunConfig,
    *,
    approved_weights_path: Path | None = None,
    monotonic: Callable[[], float] = time.monotonic,
) -> RunResult:
    output_root = assert_run_root_allowed(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    lock_path = assert_within_root(output_root / ".runner.lock", output_root)
    with lock_path.open("a+", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("another V50 run is active") from exc
        started = monotonic()
        timestamp = _utc_now()
        case: IndustrialCase | None = None
        raw_case: Mapping[str, Any] | None = None
        candidate_pack: Mapping[str, Any] | None = None
        fixtures: list[Mapping[str, Any]] = []
        oracle: list[Mapping[str, Any]] = []
        rejected: list[Mapping[str, Any]] = []
        status = RunStatus.INCOMPLETE
        error_message = ""
        duplicate_count = 0
        generated_fixture_count = 0
        scenario_dimensions_declared: list[str] = []
        scenario_dimensions_unsupported = sorted(dimension.value for dimension in ScenarioDimension)
        strategy_weights: dict[str, float] = {}
        weights_sha256: str | None = None
        gate_outcomes = {
            "storage": "PASS",
            "input_hash_schema_evidence_classification": "NOT_RUN",
            "candidate_fabrication_safety": "NOT_RUN",
            "fixture_constraint_synthetic_leakage": "NOT_RUN",
            "duplicate": "NOT_RUN",
        }
        run_id = f"{timestamp.strftime('%Y%m%dT%H%M%S%fZ')}-unknown-{VERSION}"
        temporary_dir = assert_within_root(output_root / f".tmp-{run_id}", output_root)
        temporary_dir.mkdir()
        try:
            raw_case = json.loads(case_path.read_text(encoding="utf-8"))
            case = load_case(case_path)
            validate_case(case)
            gate_outcomes["input_hash_schema_evidence_classification"] = "PASS"
            scenario_dimensions_declared = sorted({variable.dimension.value for variable in case.mutable_variables})
            scenario_dimensions_unsupported = sorted({dimension.value for dimension in ScenarioDimension} - set(scenario_dimensions_declared))
            run_id = f"{timestamp.strftime('%Y%m%dT%H%M%S%fZ')}-{_safe_case_id(case.case_id)}-{case.snapshot_sha256[:12]}-{VERSION}"
            if paused := pause_status(output_root):
                raise _PausedRun(paused)
            if approved_weights_path is not None:
                weights_path = assert_within_root(approved_weights_path, output_root)
                strategy_weights = load_approved_weights(weights_path)
                weights_sha256 = file_sha256(weights_path)
            _check_time(started, config.wall_time_seconds, monotonic)
            candidate_pack = generate_candidate_pack(case)
            validate_generated_item(candidate_pack, case)
            gate_outcomes["candidate_fabrication_safety"] = "PASS"
            generated_fixtures, generated_oracle = generate_fixtures(case, config.max_items, strategy_weights)
            generated_fixture_count = len(generated_fixtures)
            _check_time(started, config.wall_time_seconds, monotonic)
            fingerprints: set[str] = set()
            for blind, answer in zip(generated_fixtures, generated_oracle, strict=True):
                validate_fixture(blind, answer, case)
                fingerprint = _semantic_fixture_fingerprint(blind)
                if fingerprint in fingerprints:
                    duplicate_count += 1
                    rejected.append({"artifact_id": blind["fixture_id"], "code": "DUPLICATE", "message": "normalized duplicate", "severe": False})
                    continue
                fingerprints.add(fingerprint)
                fixtures.append(blind)
                oracle.append(answer)
            gate_outcomes["fixture_constraint_synthetic_leakage"] = "PASS"
            gate_outcomes["duplicate"] = "PASS" if not duplicate_count else "REJECTED_ITEMS"
            _check_time(started, config.wall_time_seconds, monotonic)
            status = RunStatus.COMPLETED
        except GateViolation as exc:
            gate_outcomes["last_failure"] = exc.code
            status, error_message = _status_for_gate(exc), str(exc)
            rejected = [{"artifact_id": "run", "code": exc.code, "message": exc.message, "severe": exc.severe}]
            candidate_pack, fixtures, oracle = None, [], []
        except TimeoutError as exc:
            gate_outcomes["wall_time"] = "FAIL"
            status, error_message = RunStatus.INCOMPLETE, str(exc)
            rejected = [{"artifact_id": "run", "code": "WALL_TIME_LIMIT", "message": str(exc), "severe": False}]
            candidate_pack, fixtures, oracle = None, [], []
        except _PausedRun as exc:
            status, error_message = exc.status, exc.status.value
            rejected = [{"artifact_id": "run", "code": exc.status.value, "message": "human review or value gate paused generation", "severe": False}]
            candidate_pack, fixtures, oracle = None, [], []
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            status, error_message = RunStatus.REJECTED_INPUT, str(exc)
            rejected = [{"artifact_id": "run", "code": "REJECTED_INPUT", "message": type(exc).__name__, "severe": False}]
            raw_case, candidate_pack, fixtures, oracle = None, None, [], []
        except KeyboardInterrupt:
            status, error_message = RunStatus.INCOMPLETE, "run interrupted"
            rejected = [{"artifact_id": "run", "code": "INTERRUPTED", "message": "run interrupted", "severe": False}]
            candidate_pack, fixtures, oracle = None, [], []
        manifest = {
            "version": VERSION,
            "lifecycle": LIFECYCLE_STATUS,
            "implementation_sha256": implementation_sha256(),
            "started_at": timestamp.isoformat(),
            "case_id": case.case_id if case else "unknown",
            "snapshot_sha256": case.snapshot_sha256 if case else None,
            "provider_mode": "not_in_public_candidate",
            "configuration": {
                "max_items": config.max_items,
                "wall_time_seconds": config.wall_time_seconds,
            },
            "model_calls": 0,
            "estimated_cost_usd": 0.0,
            "strategy_weights": strategy_weights,
            "weights_file_sha256": weights_sha256,
            "generated_fixture_count": generated_fixture_count,
            "scenario_dimensions_declared": scenario_dimensions_declared,
            "scenario_dimensions_unsupported": scenario_dimensions_unsupported,
            "gate_outcomes": gate_outcomes,
            "accepted_fixture_count": len(fixtures),
            "duplicate_count": duplicate_count,
            "duplicate_rate": duplicate_count / generated_fixture_count if generated_fixture_count else 0.0,
            "rejected_count": len(rejected),
            "error": error_message,
        }
        result = _terminalize(
            output_root,
            temporary_dir,
            run_id,
            status,
            raw_case,
            candidate_pack,
            fixtures,
            oracle,
            rejected,
            manifest,
        )
        fcntl.flock(lock, fcntl.LOCK_UN)
        return result
