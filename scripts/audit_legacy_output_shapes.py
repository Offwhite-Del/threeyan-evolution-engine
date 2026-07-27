from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import statistics
from pathlib import Path


NUMBER_RE = re.compile(r"(?<![A-Za-z_])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
LONG_HEX_RE = re.compile(r"\b[0-9a-fA-F]{8,}\b")
TIMESTAMP_RE = re.compile(
    r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}"
    r"(?:[T ]\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?"
    r"(?:Z|[+-]\d{2}:?\d{2})?)?\b"
)
WHITESPACE_RE = re.compile(r"\s+")


def normalize_structure(text: str) -> str:
    normalized = text.lower()
    normalized = TIMESTAMP_RE.sub("<time>", normalized)
    normalized = LONG_HEX_RE.sub("<hex>", normalized)
    normalized = NUMBER_RE.sub("<n>", normalized)
    return WHITESPACE_RE.sub(" ", normalized).strip()


def evenly_spaced_indices(population: int, sample_size: int) -> list[int]:
    if population <= 0:
        return []
    count = min(population, sample_size)
    if count == 1:
        return [0]
    return sorted(
        {round(index * (population - 1) / (count - 1)) for index in range(count)}
    )


def audit(root: Path, pattern: str, sample_size: int) -> dict[str, object]:
    paths: list[Path] = []
    for directory, directory_names, file_names in os.walk(root):
        directory_names.sort()
        file_names.sort()
        for file_name in file_names:
            if Path(file_name).match(pattern):
                paths.append(Path(directory, file_name))
    paths.sort(key=lambda path: path.as_posix())

    indices = evenly_spaced_indices(len(paths), sample_size)
    exact_counts: collections.Counter[str] = collections.Counter()
    normalized_counts: collections.Counter[str] = collections.Counter()
    sizes: list[int] = []
    unreadable = 0

    for index in indices:
        try:
            payload = paths[index].read_bytes()
        except OSError:
            unreadable += 1
            continue
        text = payload.decode("utf-8", errors="replace")
        sizes.append(len(payload))
        exact_counts[hashlib.sha256(payload).hexdigest()] += 1
        normalized = normalize_structure(text).encode("utf-8")
        normalized_counts[hashlib.sha256(normalized).hexdigest()] += 1

    readable = len(indices) - unreadable
    if not sizes or readable <= 0:
        raise SystemExit("no readable matching files")

    ordered_sizes = sorted(sizes)
    top_variants = [
        {
            "count": count,
            "sample_share": round(count / readable, 6),
            "normalized_sha256": digest,
        }
        for digest, count in normalized_counts.most_common(5)
    ]
    return {
        "schema_version": 1,
        "root_disclosed": False,
        "pattern": pattern,
        "population": len(paths),
        "sample": len(indices),
        "sampling": "lexicographically_sort_paths_then_select_evenly_spaced_indices",
        "unreadable": unreadable,
        "exact_unique": len(exact_counts),
        "normalized_unique": len(normalized_counts),
        "normalized_duplicate_share": round(
            1 - len(normalized_counts) / readable, 6
        ),
        "size_bytes": {
            "min": min(sizes),
            "median": statistics.median(sizes),
            "p95": ordered_sizes[int(0.95 * (len(ordered_sizes) - 1))],
            "max": max(sizes),
        },
        "top_normalized_variants": top_variants,
        "semantic_quality_judge": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit structural duplication in a legacy output directory."
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--pattern", default="o_*.md")
    parser.add_argument("--sample-size", type=int, default=10_000)
    args = parser.parse_args()
    if args.sample_size <= 0:
        parser.error("--sample-size must be positive")
    print(
        json.dumps(
            audit(args.root.resolve(), args.pattern, args.sample_size),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
