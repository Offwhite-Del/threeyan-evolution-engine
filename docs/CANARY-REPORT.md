# External OSS canary: public methodology report

> **Public methodology example only.** Reproduction passed, but the issue,
> root-cause clues, and fix are now public. This case is no longer eligible for
> a future blinded product-gain experiment.

“Canary” is used in its engineering sense: a deliberately small first case that
should reveal workflow failures before broader use. Passing it proves only that
this narrow path works under the recorded conditions.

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
| Verification script | `scripts/verify_marshmallow_preflight.py` |
| Script SHA-256 | `a2daac4138bd26be289cf161ad04aaa270acbe35727a7259d0bf093fe1792730` |
| Verification runtime | Python 3.11.15, macOS 26.5.2, Darwin 25.5.0 arm64 |

The machine-readable receipt is
[`evidence/canary-preflight-2026-07-27.json`](evidence/canary-preflight-2026-07-27.json).

## Reproduction result

The same published verification script was run against both adjacent trees with
the checkout's `src` directory on `PYTHONPATH`:

```bash
git checkout b40a0f4e33823e6d0f341f7e8684e359a99060d1
PYTHONPATH="$CHECKOUT/src" python3.11 "$THREEYAN_ROOT/scripts/verify_marshmallow_preflight.py"

git checkout f7e8062c5855818fe70786ef46cbfcf8a1d7c365
PYTHONPATH="$CHECKOUT/src" python3.11 "$THREEYAN_ROOT/scripts/verify_marshmallow_preflight.py"
```

At the frozen base commit, construction failed deterministically with:

```text
pre-fix failure reproduced: 'Tuple' object has no attribute 'opts'
```

The expected-failure exit code was `23`; stdout SHA-256 was
`cc4b782eaaa792443a7bd25eed3926b6a1e22a9ff2ca3088963dbea88752e507`
and stderr was empty.

At the direct fix commit, the same script printed `post-fix behavior verified`
and exited `0`; stdout SHA-256 was
`800da7f5ef385755f6c46f7ddad6b39bcca9625b0910c881cfb97033cb92b2cf`
and stderr was empty. Additional
assertions confirmed that nested `List` and `Tuple` date-time fields inherited
the schema's `iso8601` format. Empty stderr in both runs had SHA-256
`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

The fix commit is the direct child of the base commit, so this is a clean
adjacent-tree reproduction rather than a comparison across unrelated history.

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

## Why this case cannot measure product gain

The public report now reveals the repository, issue, fix commit, failure mode,
and evaluator. A solver or author can therefore recover the answer through
ordinary repository history or this document. Keeping it as a blind benchmark
would create answer leakage. It remains useful only as a reproducible example
of the method and evidence contract.

## Future product-gain experiment

Use a different, undisclosed failure candidate and only two arms:

| Arm | Method |
|---|---|
| A | Maintainer/manual construction |
| B | Evidence-to-Eval assisted construction |

Before either arm starts, freeze an identical allowed-input manifest,
repository snapshot without remotes, environment, evaluator hash, acceptance
checks, reviewer instructions, and timing rules. Keep the gold patch, fix
identity, root-cause hints, and Oracle outside both author contexts. Run the
same evaluator on pre-fix, post-fix, and a near-miss negative control. Blind the
reviewer to arm identity and randomize author order when one person builds both
arms.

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

The future undisclosed canary passes only if the assisted arm:

1. produces an asset that reliably fails pre-fix and passes post-fix;
2. has zero patch or Oracle leakage;
3. passes an unrelated-change negative control;
4. is accepted by an independent reviewer;
5. requires less human authoring time than the manual arm without increasing
   semantic errors.

One passing canary proves workflow feasibility only. It cannot prove general
quality improvement or product-market fit.

## Current verdict

`public_methodology_example_reproduction_passed_product_gain_unproven`

The next implementation step is the smallest general compiler slice needed to
create Arm B for a new undisclosed candidate. Do not reuse this public example
to claim product gain, and do not add cloud deployment, autonomous loops, or a
knowledge graph before the blinded experiment is complete.
