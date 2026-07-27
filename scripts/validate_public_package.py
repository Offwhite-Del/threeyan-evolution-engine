from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ALLOWED_TOP_LEVEL = {
    ".github",
    ".gitignore",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "README.md",
    "README.zh-CN.md",
    "SECURITY.md",
    "THIRD_PARTY.md",
    "VERSION.json",
    "docs",
    "examples",
    "industrial_v50",
    "public-files.txt",
    "pyproject.toml",
    "scripts",
    "tests",
}
FORBIDDEN_MARKERS = (
    "HB" + "-6301",
    "EV" + "-2026",
    "knowledge-asset" + "-snapshot",
    "/Users" + "/",
    "feishu" + "_watchdog",
    "进化引擎" + "_v49",
    "memory" + "_curator",
    "HB" + "-6301",
    "Mod" + "bus",
    "C" + "RC",
    "check" + "sum",
    "serial" + " gateway",
)
SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{16,}"),
    re.compile(r"api_key\s*=\s*['\"][^'\"]{8,}", re.IGNORECASE),
)
TEXT_SUFFIXES = {".json", ".md", ".py", ".toml", ".txt", ".yml", ".yaml"}
IGNORED_PARTS = {".git", "__pycache__"}


def fail(message: str) -> None:
    raise SystemExit(f"public-package validation failed: {message}")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    actual = {path.name for path in ROOT.iterdir() if path.name != ".git"}
    if unexpected := actual - ALLOWED_TOP_LEVEL:
        fail(f"unexpected top-level entries: {sorted(unexpected)}")
    if missing := ALLOWED_TOP_LEVEL - actual:
        fail(f"missing required top-level entries: {sorted(missing)}")

    expected_files = {
        line.strip()
        for line in (ROOT / "public-files.txt").read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    actual_files = {
        path.relative_to(ROOT).as_posix()
        for path in ROOT.rglob("*")
        if path.is_file()
        and not (set(path.relative_to(ROOT).parts) & IGNORED_PARTS)
        and path.suffix != ".pyc"
        and not any(part.endswith(".egg-info") for part in path.relative_to(ROOT).parts)
    }
    if expected_files != actual_files:
        fail(f"file allowlist mismatch: missing={sorted(expected_files-actual_files)} extra={sorted(actual_files-expected_files)}")

    for path in ROOT.rglob("*"):
        if ".git" in path.parts or path.is_dir():
            continue
        if path.is_symlink():
            fail(f"symlink is not allowed: {path.relative_to(ROOT)}")
        if path.suffix not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8")
        for marker in FORBIDDEN_MARKERS:
            if marker in text:
                fail(f"private marker {marker!r} in {path.relative_to(ROOT)}")
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                fail(f"credential-like text in {path.relative_to(ROOT)}")
        if path.suffix == ".json":
            json.loads(text)

    example_path = ROOT / "examples" / "industrial_v50" / "synthetic_case.json"
    example = json.loads(example_path.read_text(encoding="utf-8"))
    if not str(example.get("case_id", "")).startswith("SYNTHETIC-"):
        fail("public example case_id must be synthetic")
    for evidence in example.get("evidence", []):
        if not str(evidence.get("source_ref", "")).startswith("synthetic://"):
            fail("public example evidence must use synthetic:// source references")
    source_note = ROOT / "examples" / "industrial_v50" / "source_note.txt"
    if example["evidence"][0]["source_sha256"] != sha256(source_note):
        fail("public example evidence hash does not match source_note.txt")

    legacy_receipt = json.loads(
        (ROOT / "docs" / "evidence" / "legacy-output-audit-2026-07-27.json").read_text(
            encoding="utf-8"
        )
    )
    legacy_script = ROOT / legacy_receipt["implementation"]["path"]
    if legacy_receipt["implementation"]["sha256"] != sha256(legacy_script):
        fail("legacy audit script hash does not match its evidence receipt")

    canary_receipt = json.loads(
        (ROOT / "docs" / "evidence" / "canary-preflight-2026-07-27.json").read_text(
            encoding="utf-8"
        )
    )
    canary_script = ROOT / canary_receipt["verification"]["script"]
    if canary_receipt["verification"]["script_sha256"] != sha256(canary_script):
        fail("canary verification script hash does not match its evidence receipt")
    if (
        canary_receipt.get("eligible_for_future_blind_product_gain_experiment")
        is not False
    ):
        fail("the disclosed canary must not be marked eligible for a blind experiment")

    evidence_manifest = json.loads(
        (ROOT / "docs" / "evidence" / "PUBLIC-EVIDENCE-MANIFEST.json").read_text(
            encoding="utf-8"
        )
    )
    if evidence_manifest.get("package_contains_customer_or_private_field_data") is not False:
        fail("public evidence manifest must reject customer or private field data")
    evidence_entries = evidence_manifest.get("entries", [])
    expected_evidence_ids = {
        "legacy-output-shape-audit-2026-07-27",
        "marshmallow-public-preflight-2026-07-27",
    }
    if {entry.get("id") for entry in evidence_entries} != expected_evidence_ids:
        fail("public evidence manifest entry IDs do not match the published receipts")
    for entry in evidence_entries:
        for field in (
            "raw_source_redistributed",
            "contains_private_path",
            "contains_secret",
            "contains_personal_data",
            "contains_gold_patch",
            "contains_test_patch",
        ):
            if entry.get(field) is not False:
                fail(f"public evidence entry {entry.get('id')!r} must set {field}=false")

    package_files = {path.name for path in (ROOT / "industrial_v50").glob("*.py")}
    if "provider.py" in package_files:
        fail("provider.py is outside the public candidate boundary")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for claim in (
        "V50 Candidate / Canary",
        "not deployed",
        "not prove",
        "human review",
        "zero model calls",
        "Implemented",
        "Proposed only",
        "Experiment not run",
    ):
        if claim.casefold() not in readme.casefold():
            fail(f"README is missing required limitation: {claim}")

    chinese_readme = (ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
    for claim in ("已实现", "仅提案", "实验尚未运行", "尚未部署", "人工审阅"):
        if claim not in chinese_readme:
            fail(f"Chinese README is missing required limitation: {claim}")

    print("public-package validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
