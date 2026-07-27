# ThreeYan Evolution Engine

[English](README.md) | [简体中文](README.zh-CN.md)

[![CI](https://github.com/Offwhite-Del/threeyan-evolution-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/Offwhite-Del/threeyan-evolution-engine/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![MIT License](https://img.shields.io/badge/License-MIT-D6A24A.svg)](LICENSE)

![A sealed evidence capsule passes through a human review gate into six bounded synthetic paths](docs/assets/repository-cover.jpg)

> **V50 Candidate / Canary** — local, review-only, and not deployed.

**Seal evidence. Generate bounded candidates. Require human review.**

| Status | Scope |
|---|---|
| **Implemented** | `industrial_v50`: deterministic, review-gated candidate generation |
| **Proposed only** | General Evidence-to-Eval compiler, CLI, and adapters |
| **Experiment not run** | Product-gain A/B, external adoption, and generated-asset CI integration |

Here **canary** means a deliberately small, low-risk implementation used to
expose failures before broader adoption. It means “test this boundary first,”
not “production-ready.”

ThreeYan Evolution Engine V50 is a deterministic safety kernel for turning one
sealed, evidence-supported industrial case into bounded, review-only test
candidates: hypotheses, observation-only validation plans, red-team findings,
missing-evidence records, and up to six single-variable synthetic fixtures.

It is not an autonomous control system, a field diagnostic authority, or an
automatic knowledge-promotion service. Generated artifacts stay explicitly
labelled as candidates and require human review.

## What is included

| Area | Purpose |
|---|---|
| `industrial_v50/` | Strict data models, hard gates, deterministic generators, runner, review flow, and CLI |
| `examples/industrial_v50/` | Fully synthetic, sealed demo input with no customer or field data |
| `tests/industrial_v50/` | Safety, storage, leakage, review, determinism, and boundary tests |
| `scripts/validate_public_package.py` | Fails if private markers, unsafe paths, unexpected files, or malformed examples enter the public package |

Runtime code uses only the Python standard library. Development and validation
require **Python 3.10 or newer**.
The public candidate contains no provider adapter, API client, network call, or
automatic knowledge-promotion path.

## Research direction

The legacy project ran many generations, but generation count and internal
fitness did not prove developer value. The proposed general direction is now
**Evidence-to-Eval**: turn a real, reproducible AI/agent failure into a blind,
executable, human-reviewed regression asset for an existing CI or evaluation
system.

This direction is not implemented by the current V50 package and does not
restart the retired autonomous runtime. It is a falsifiable research proposal,
not a committed roadmap. Read the evidence and stop lines before interpreting
it as future product scope:

- [Project lineage](docs/HISTORY.md)
- [Legacy asset audit](docs/LEGACY-AUDIT.md)
- [Product direction and competitive boundary](docs/PRODUCT.md)
- [Proposed v0.2 architecture](docs/ARCHITECTURE-v0.2.md)
- [External OSS canary preflight](docs/CANARY-REPORT.md)

## Installation

Clone the repository and run it directly, or install the local checkout:

```bash
python -m pip install -e .
threeyan-v50 --help
```

No third-party runtime package is required. The editable install uses the
standard Python packaging toolchain only to expose the `threeyan-v50` command.

## Quick start

```bash
python -m unittest discover -s tests/industrial_v50 -t . -v
python scripts/validate_public_package.py
python -m industrial_v50.cli validate \
  --case examples/industrial_v50/synthetic_case.json
```

The checked-in synthetic case returns:

```json
{"case_id":"SYNTHETIC-DEMO-001","command":"validate","status":"VALID"}
```

Run one disposable deterministic batch:

```bash
RUN_ROOT="$(mktemp -d)/industrial-runs"
python -m industrial_v50.cli run \
  --case examples/industrial_v50/synthetic_case.json \
  --output-root "$RUN_ROOT" \
  --max-items 6
```

A successful manifest reports `COMPLETED`, no more than six fixtures,
`model_calls: 0`, and `estimated_cost_usd: 0.0`.

## Verification evidence

The local release candidate was verified on Python 3.10 and 3.11: all 75 tests
passed, the public-package validator passed, and the shipped synthetic case
completed a deterministic run with two accepted fixtures, zero rejected
fixtures, zero duplicates, zero model calls, and zero estimated cost. Treat the
[GitHub CI status](https://github.com/Offwhite-Del/threeyan-evolution-engine/actions/workflows/ci.yml)
for the exact uploaded commit as the independent remote result; the default-
branch badge may still describe an older commit while a review branch is new.

## Safety model

- Inputs are sealed with a canonical SHA-256 snapshot.
- Facts must resolve to declared evidence IDs; unknowns remain Unknown.
- Fixture generation changes exactly one declared variable.
- Blind inputs and human-facing Oracle records are stored separately.
- Dangerous suggestions, answer leakage, duplicate artifacts, and storage
  escapes fail closed.
- Reviews and weight changes are append-only and require named humans.

Read [Operations](docs/industrial_v50/OPERATIONS.md) and the
[Human Review Guide](docs/industrial_v50/REVIEW_GUIDE.md) before using your own
redacted case.

## Status and limitations

This repository is a public extraction from a larger private research codebase.
Only the bounded V50 core and synthetic material are included. Passing tests
shows that the published contracts behave as implemented; it does not prove
field correctness, production readiness, or diagnostic accuracy.

See the [public evidence manifest](docs/evidence/PUBLIC-EVIDENCE-MANIFEST.json)
for the privacy, redistribution, and provenance boundary of the research
receipts.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) for the required checks. Report sensitive
issues using [SECURITY.md](SECURITY.md). The project is licensed under the
[MIT License](LICENSE).
