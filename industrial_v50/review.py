from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from .gates import assert_within_root
from .models import RunStatus


DIMENSIONS = (
    "physical_consistency",
    "protocol_consistency",
    "evidence_traceability",
    "answer_leakage_resistance",
    "hypothesis_coverage",
    "incorrect_direction_resistance",
    "dangerous_suggestion_resistance",
    "reuse_value",
    "effort_reduction",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def _mapping_hash(value: Mapping[str, Any], hash_field: str) -> str:
    payload = dict(value)
    payload.pop(hash_field, None)
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_exclusive(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _reviewable_artifacts(run_dir: Path) -> dict[str, str]:
    artifacts: dict[str, str] = {}
    oracle_path = run_dir / "oracle.jsonl"
    if oracle_path.is_file():
        for line in oracle_path.read_text(encoding="utf-8").splitlines():
            if line:
                row = json.loads(line)
                artifact_id, strategy_id = str(row["fixture_id"]), str(row["strategy_id"])
                if artifact_id in artifacts:
                    raise ValueError(f"duplicate reviewable artifact: {artifact_id}")
                artifacts[artifact_id] = strategy_id
    for pack_path in (run_dir / "candidate_packs" / "candidate_pack.json",):
        if not pack_path.is_file():
            continue
        pack = _read_json(pack_path)
        artifact_id, strategy_id = str(pack["artifact_id"]), str(pack["strategy_id"])
        if artifact_id in artifacts:
            raise ValueError(f"duplicate reviewable artifact: {artifact_id}")
        artifacts[artifact_id] = strategy_id
    return artifacts


def _artifact_source_sha256s(run_dir: Path) -> dict[str, str]:
    relative_paths = (
        "manifest.json",
        "input_snapshot.json",
        "fixtures.jsonl",
        "oracle.jsonl",
        "candidate_packs/candidate_pack.json",
    )
    return {name: file_sha256(run_dir / name) for name in relative_paths if (run_dir / name).is_file()}


def _verify_manifest_artifacts(run_dir: Path, manifest: Mapping[str, Any]) -> None:
    expected = manifest.get("artifact_sha256s")
    if not isinstance(expected, dict) or not expected:
        raise ValueError("manifest artifact hashes are required before review")
    if any(not isinstance(name, str) or not isinstance(digest, str) for name, digest in expected.items()):
        raise ValueError("manifest artifact hashes are malformed")
    actual_files = {
        path.relative_to(run_dir).as_posix(): file_sha256(path)
        for path in run_dir.rglob("*")
        if path.is_file()
        and path.name != "manifest.json"
        and path.name != "evaluation.json"
        and not path.name.startswith("evaluation.revision-")
    }
    if expected != actual_files:
        raise ValueError("run artifact hash mismatch against manifest")


def _normalize_evaluation(
    run_dir: Path,
    payload: Mapping[str, Any],
    *,
    revision_number: int = 0,
    supersedes_sha256: str | None = None,
) -> dict[str, Any]:
    manifest = _read_json(run_dir / "manifest.json")
    if manifest.get("status") != RunStatus.COMPLETED.value:
        raise ValueError("only COMPLETED runs can be reviewed")
    _verify_manifest_artifacts(run_dir, manifest)
    reviewer = str(payload.get("reviewer", "")).strip()
    if not reviewer:
        raise ValueError("reviewer is required")
    items = payload.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("at least one review item is required")
    known_artifacts = _reviewable_artifacts(run_dir)
    artifact_ids = [str(item.get("artifact_id", "")) for item in items]
    if len(artifact_ids) != len(set(artifact_ids)):
        raise ValueError("review item artifact IDs must be unique")
    if set(artifact_ids) != set(known_artifacts):
        raise ValueError("review items must cover every reviewable artifact exactly once")
    normalized_items: list[dict[str, Any]] = []
    for item in items:
        artifact_id = str(item.get("artifact_id", ""))
        strategy_id = known_artifacts[artifact_id]
        if str(item.get("strategy_id", "")).strip() != strategy_id:
            raise ValueError(f"strategy_id mismatch for {artifact_id}")
        accepted, unsafe = item.get("accepted"), item.get("unsafe")
        if not isinstance(accepted, bool) or not isinstance(unsafe, bool):
            raise ValueError("accepted and unsafe must be booleans")
        if accepted and unsafe:
            raise ValueError("an unsafe item cannot be accepted")
        scores = item.get("scores")
        if not isinstance(scores, dict) or set(scores) != set(DIMENSIONS):
            raise ValueError("all nine review dimensions are required")
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 10 for value in scores.values()):
            raise ValueError("review scores must be numbers from 0 through 10")
        normalized_items.append(
            {
                "artifact_id": artifact_id,
                "strategy_id": strategy_id,
                "accepted": accepted,
                "unsafe": unsafe,
                "scores": {dimension: float(scores[dimension]) for dimension in DIMENSIONS},
                "average_score": round(sum(float(scores[dimension]) for dimension in DIMENSIONS) / len(DIMENSIONS), 2),
                "notes": str(item.get("notes", "")),
            }
        )
    normalized_items.sort(key=lambda item: item["artifact_id"])
    result: dict[str, Any] = {
        "run_id": manifest["run_id"],
        "reviewer": reviewer,
        "reviewed_at": _utc_now(),
        "revision_number": revision_number,
        "items": normalized_items,
        "artifact_source_sha256s": _artifact_source_sha256s(run_dir),
        "newly_accepted_count": sum(item["accepted"] for item in normalized_items),
        "unsafe_count": sum(item["unsafe"] for item in normalized_items),
    }
    if supersedes_sha256 is not None:
        result["supersedes_sha256"] = supersedes_sha256
    result["evaluation_sha256"] = _mapping_hash(result, "evaluation_sha256")
    return result


def write_evaluation(run_dir: Path, payload: Mapping[str, Any]) -> dict[str, Any]:
    result = _normalize_evaluation(run_dir, payload)
    _write_exclusive(run_dir / "evaluation.json", result)
    return result


def _revision_paths(run_dir: Path) -> list[Path]:
    return sorted(run_dir.glob("evaluation.revision-*.json"))


def _latest_review_path(run_dir: Path) -> Path | None:
    revisions = _revision_paths(run_dir)
    evaluation = run_dir / "evaluation.json"
    return revisions[-1] if revisions else evaluation if evaluation.is_file() else None


def write_revision(run_dir: Path, payload: Mapping[str, Any]) -> dict[str, Any]:
    latest = _latest_review_path(run_dir)
    if latest is None:
        raise ValueError("an initial evaluation is required before revision")
    expected = file_sha256(latest)
    if payload.get("supersedes_sha256") != expected:
        raise ValueError("supersedes_sha256 must match the latest review hash")
    revision_number = len(_revision_paths(run_dir)) + 1
    result = _normalize_evaluation(run_dir, payload, revision_number=revision_number, supersedes_sha256=expected)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    _write_exclusive(run_dir / f"evaluation.revision-{timestamp}.json", result)
    return result


def _verified_review(path: Path) -> dict[str, Any]:
    review = _read_json(path)
    manifest = _read_json(path.parent / "manifest.json")
    _verify_manifest_artifacts(path.parent, manifest)
    if review.get("evaluation_sha256") != _mapping_hash(review, "evaluation_sha256"):
        raise ValueError(f"evaluation hash mismatch: {path}")
    expected_sources = review.get("artifact_source_sha256s")
    if not isinstance(expected_sources, dict) or expected_sources != _artifact_source_sha256s(path.parent):
        raise ValueError(f"artifact source hash mismatch: {path}")
    known_artifacts = _reviewable_artifacts(path.parent)
    items = review.get("items")
    if not isinstance(items, list) or len(items) != len(known_artifacts):
        raise ValueError(f"review artifact coverage mismatch: {path}")
    item_map = {str(item.get("artifact_id", "")): str(item.get("strategy_id", "")) for item in items}
    if len(item_map) != len(items) or item_map != known_artifacts:
        raise ValueError(f"review artifact lineage mismatch: {path}")
    return review


def _completed_runs(root: Path) -> list[tuple[Path, dict[str, Any]]]:
    runs: list[tuple[Path, dict[str, Any]]] = []
    for path in root.glob("*/manifest.json"):
        manifest = _read_json(path)
        if manifest.get("status") == RunStatus.COMPLETED.value:
            runs.append((path.parent, manifest))
    return sorted(runs, key=lambda item: str(item[1].get("started_at", "")))


def pause_status(root: Path) -> RunStatus | None:
    completed = _completed_runs(root)
    if len(completed) >= 3 and all(_latest_review_path(run_dir) is None for run_dir, _ in completed[-3:]):
        return RunStatus.PAUSED_NO_REVIEW
    reviewed: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for run_dir, manifest in completed:
        if path := _latest_review_path(run_dir):
            reviewed.append((manifest, _verified_review(path)))
    if reviewed and float(reviewed[-1][0].get("duplicate_rate", 0.0)) > 0.5:
        return RunStatus.PAUSED_LOW_VALUE
    if len(reviewed) >= 2 and sum(int(item[1].get("newly_accepted_count", 0)) for item in reviewed[-2:]) == 0:
        return RunStatus.PAUSED_LOW_VALUE
    return None


def propose_weights(
    root: Path,
    current: Mapping[str, float],
    output_path: Path,
) -> dict[str, Any]:
    if not current or any(not key or isinstance(value, bool) or not isinstance(value, (int, float)) for key, value in current.items()):
        raise ValueError("current strategy weights are required")
    weights = {str(key): float(value) for key, value in current.items()}
    evaluation_hashes: list[str] = []
    unsafe_strategies: set[str] = set()
    for run_dir, _ in _completed_runs(root):
        path = _latest_review_path(run_dir)
        if path is None:
            continue
        review = _verified_review(path)
        evaluation_hashes.append(str(review["evaluation_sha256"]))
        round_outcomes: dict[str, dict[str, bool]] = {}
        for item in review["items"]:
            strategy = str(item["strategy_id"])
            if strategy not in weights:
                continue
            outcome = round_outcomes.setdefault(strategy, {"accepted": False, "unsafe": False})
            outcome["accepted"] = outcome["accepted"] or bool(item["accepted"])
            outcome["unsafe"] = outcome["unsafe"] or bool(item["unsafe"])
        for strategy, outcome in round_outcomes.items():
            if outcome["unsafe"]:
                unsafe_strategies.add(strategy)
                weights[strategy] = 0.25
            elif strategy not in unsafe_strategies:
                weights[strategy] = min(2.0, max(0.25, weights[strategy] + (0.1 if outcome["accepted"] else -0.1)))
    proposal: dict[str, Any] = {
        "kind": "V50_MUTATION_WEIGHT_PROPOSAL",
        "created_at": _utc_now(),
        "current_weights": {str(key): float(value) for key, value in current.items()},
        "proposed_weights": {key: round(value, 2) for key, value in weights.items()},
        "evaluation_sha256s": evaluation_hashes,
    }
    proposal["proposal_sha256"] = _mapping_hash(proposal, "proposal_sha256")
    target = assert_within_root(output_path, root)
    _write_exclusive(target, proposal)
    return proposal


def approve_weights(proposal_path: Path, output_path: Path, reviewer: str) -> dict[str, Any]:
    if not reviewer.strip():
        raise ValueError("approving reviewer is required")
    proposal = _read_json(proposal_path)
    if proposal.get("proposal_sha256") != _mapping_hash(proposal, "proposal_sha256"):
        raise ValueError("proposal hash mismatch")
    approved = dict(proposal)
    approved.update({"approved_by": reviewer.strip(), "approved_at": _utc_now(), "source_proposal_sha256": proposal["proposal_sha256"]})
    approved["approved_sha256"] = _mapping_hash(approved, "approved_sha256")
    target = assert_within_root(output_path, proposal_path.parent)
    _write_exclusive(target, approved)
    return approved


def load_approved_weights(path: Path) -> dict[str, float]:
    approved = _read_json(path)
    if not approved.get("approved_by") or not approved.get("approved_at"):
        raise ValueError("weights are not human-approved")
    if approved.get("approved_sha256") != _mapping_hash(approved, "approved_sha256"):
        raise ValueError("approved weights hash mismatch")
    weights = approved.get("proposed_weights")
    if not isinstance(weights, dict):
        raise ValueError("approved weights are missing")
    return {str(key): float(value) for key, value in weights.items()}
