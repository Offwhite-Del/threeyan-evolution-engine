from __future__ import annotations

import argparse
import json
import os
import uuid
from pathlib import Path
from typing import Any, Sequence

from .gates import GateViolation, validate_case
from .models import IndustrialCase, RunStatus, load_case, seal_snapshot
from .review import approve_weights, propose_weights, write_evaluation, write_revision
from .runner import RunConfig, run_case


def _bounded_items(value: str) -> int:
    number = int(value)
    if not 1 <= number <= 6:
        raise argparse.ArgumentTypeError("max-items must be between 1 and 6")
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="threeyan-v50")
    commands = parser.add_subparsers(dest="command", required=True)

    seal = commands.add_parser("seal")
    seal.add_argument("--case", type=Path, required=True)

    validate = commands.add_parser("validate")
    validate.add_argument("--case", type=Path, required=True)

    run = commands.add_parser("run")
    run.add_argument("--case", type=Path, required=True)
    run.add_argument("--output-root", type=Path, required=True)
    run.add_argument("--max-items", type=_bounded_items, default=6)
    run.add_argument("--approved-weights", type=Path)

    review = commands.add_parser("review")
    review.add_argument("--run-dir", type=Path, required=True)
    review.add_argument("--evaluation", type=Path, required=True)

    revise = commands.add_parser("revise-review")
    revise.add_argument("--run-dir", type=Path, required=True)
    revise.add_argument("--evaluation", type=Path, required=True)

    propose = commands.add_parser("propose-weights")
    propose.add_argument("--output-root", type=Path, required=True)
    propose.add_argument("--current-weights", type=Path, required=True)
    propose.add_argument("--output", type=Path, required=True)

    approve = commands.add_parser("approve-weights")
    approve.add_argument("--proposal", type=Path, required=True)
    approve.add_argument("--output", type=Path, required=True)
    approve.add_argument("--reviewer", required=True)
    return parser


def _print_receipt(**values: Any) -> None:
    print(json.dumps(values, ensure_ascii=False, sort_keys=True))


def _read_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON root must be an object")
    return value


def _write_case_atomic(path: Path, value: dict[str, Any]) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _status_code(status: RunStatus) -> int:
    if status is RunStatus.COMPLETED:
        return 0
    if status in {RunStatus.PAUSED_NO_REVIEW, RunStatus.PAUSED_LOW_VALUE}:
        return 3
    if status in {RunStatus.REJECTED_CONSTRAINT, RunStatus.REJECTED_SAFETY}:
        return 4
    if status is RunStatus.FAILED_STORAGE_BOUNDARY:
        return 6
    return 2


def main(arguments: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(arguments)
    try:
        if args.command == "seal":
            sealed = seal_snapshot(_read_object(args.case))
            case = IndustrialCase.from_mapping(sealed)
            validate_case(case)
            _write_case_atomic(args.case, sealed)
            _print_receipt(command="seal", status="SEALED", path=str(args.case), snapshot_sha256=case.snapshot_sha256)
            return 0
        if args.command == "validate":
            case = load_case(args.case)
            validate_case(case)
            _print_receipt(command="validate", status="VALID", case_id=case.case_id, snapshot_sha256=case.snapshot_sha256)
            return 0
        if args.command == "run":
            result = run_case(
                args.case,
                args.output_root,
                RunConfig(max_items=args.max_items),
                approved_weights_path=args.approved_weights,
            )
            _print_receipt(command="run", status=result.status.value, run_id=result.run_id, run_dir=str(result.run_dir))
            return _status_code(result.status)
        if args.command in {"review", "revise-review"}:
            payload = _read_object(args.evaluation)
            evaluation = write_evaluation(args.run_dir, payload) if args.command == "review" else write_revision(args.run_dir, payload)
            _print_receipt(command=args.command, status="REVIEWED", run_id=evaluation["run_id"], evaluation_sha256=evaluation["evaluation_sha256"])
            return 0
        if args.command == "propose-weights":
            proposal = propose_weights(args.output_root, _read_object(args.current_weights), args.output)
            _print_receipt(command=args.command, status="PROPOSED", path=str(args.output), proposal_sha256=proposal["proposal_sha256"])
            return 0
        if args.command == "approve-weights":
            approved = approve_weights(args.proposal, args.output, args.reviewer)
            _print_receipt(command=args.command, status="APPROVED", path=str(args.output), approved_sha256=approved["approved_sha256"])
            return 0
        raise ValueError(f"unsupported command: {args.command}")
    except GateViolation as exc:
        _print_receipt(command=args.command, status="ERROR", error_code=exc.code, error_type=type(exc).__name__)
        if exc.code in {"FORBIDDEN_RUN_ROOT", "STORAGE_BOUNDARY"}:
            return 6
        return 4 if exc.severe else 2
    except (FileExistsError, FileNotFoundError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        _print_receipt(command=args.command, status="ERROR", error_code="INVALID_INPUT", error_type=type(exc).__name__)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
