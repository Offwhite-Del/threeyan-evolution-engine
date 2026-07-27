# External OSS canary: preflight report

> Status: reproduction preflight passed; product-gain experiment not yet run.

## Candidate

The first candidate is the public SWE-bench Lite development instance
`marshmallow-code__marshmallow-1359`, derived from
[marshmallow issue #1357](https://github.com/marshmallow-code/marshmallow/issues/1357)
and fixed by
[marshmallow commit f7e8062](https://github.com/marshmallow-code/marshmallow/commit/f7e8062c5855818fe70786ef46cbfcf8a1d7c365).

The failure affects a `DateTime` field nested inside `List` or `Tuple`. The
container was treated as if it had schema options, causing an `AttributeError`.

Selection reasons:

- real public issue and merged fix;
- fix commit is the direct child of the frozen base commit;
- one-line production change and focused regression test;
- deterministic, local, and free of account/network dependencies at runtime;
- blind task can omit the patch, hints, and hidden test;
- expected behavior is machine-checkable.

## Frozen evidence

| Item | Value |
|---|---|
| Dataset | `princeton-nlp/SWE-bench_Lite`, `default/dev` |
| Instance | `marshmallow-code__marshmallow-1359` |
| Canonical dataset-row SHA-256 | `9da5ef6064682ee5b7efb24f71f8d1336d50364baea1019bc4f76537c4f059fc` |
| Pre-fix commit | `b40a0f4e33823e6d0f341f7e8684e359a99060d1` |
| Pre-fix tree | `56ab4168ce6d8c0cc990e6c2ae4f4c605ef2c6ef` |
| Fix commit | `f7e8062c5855818fe70786ef46cbfcf8a1d7c365` |
| Fix tree | `d830d251097cd6fc1467c325e23b7b170e68081d` |
| Pre-fix `fields.py` SHA-256 | `e6e21feffd02ece1ca6fe7503cf930a347368ae44a58a743feb0ece583d412c4` |
| Fixed `fields.py` SHA-256 | `7b47fcc5d17fb08f2e7c4179789d49c20edbee926ffe040fba7bff877b46ca88` |
| Verification runtime | Python 3.11 |

The machine-readable receipt is
[`evidence/canary-preflight-2026-07-27.json`](evidence/canary-preflight-2026-07-27.json).

## Reproduction result

At the frozen base commit, a minimal schema with
`fields.List(fields.DateTime())` produced:

```text
AttributeError: 'List' object has no attribute 'opts'
```

The pre-fix reproducer used exit code `23` to mark the expected failure.

At the direct fix commit, the same construction succeeded. Additional
assertions confirmed that nested `List` and `Tuple` date-time fields inherited
the schema's `iso8601` format. The post-fix check exited `0`.

This establishes that the candidate can distinguish the adjacent pre-fix and
post-fix trees. It does not establish that ThreeYan's proposed compiler can
build the asset better or faster than a maintainer.

## Blind/Oracle boundary

The solver-visible task may contain:

- the public problem statement;
- the frozen pre-fix repository;
- the observed exception;
- allowed test commands and environment.

It must not contain:

- the gold patch;
- the SWE-bench `test_patch`;
- hints that name `self.root.opts`;
- the fix commit;
- hidden assertions;
- the Oracle result fields.

The dataset row contains both the gold patch and detailed hints, so the compiler
must split and redact it before any solver receives the task.

## Product-gain experiment

Build the same regression asset three ways:

| Arm | Method |
|---|---|
| A | Maintainer/manual construction from the public issue and repository |
| B | Evidence-to-Eval assisted construction |
| C | Generic issue-to-test template without evidence-specific compilation |

Freeze the source, environment, acceptance checks, reviewer instructions, and
timing rules before beginning. The author of one arm must not silently reuse
the hidden patch or Oracle while another arm remains blind.

Measure:

- elapsed authoring and review time;
- manual edits after generation;
- evidence fields captured and missed;
- leakage and unsupported-claim count;
- deterministic gate failures;
- semantic reviewer acceptance;
- pre-fix/post-fix and negative-control behavior;
- whether the exported test is acceptable to an external maintainer.

## Acceptance gate

This canary passes only if the assisted arm:

1. produces an asset that reliably fails pre-fix and passes post-fix;
2. has zero patch or Oracle leakage;
3. passes an unrelated-change negative control;
4. is accepted by an independent reviewer;
5. requires less human authoring time than the manual arm without increasing
   semantic errors.

One passing canary proves workflow feasibility only. It cannot prove general
quality improvement or product-market fit.

## Current verdict

`candidate_reproduction_passed_product_gain_unproven`

The next implementation step is the smallest general compiler slice needed to
create Arm B. Do not add cloud deployment, autonomous loops, or a knowledge
graph before this experiment is complete.
