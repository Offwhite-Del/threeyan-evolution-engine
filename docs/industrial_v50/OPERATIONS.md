# V50 local operations

V50 is `Candidate / Canary`. It is not deployed and this guide does not
authorize field use, cloud deployment, scheduling, or knowledge promotion.

Use a Python 3.10-or-newer interpreter. Validate the public boundary and test
suite first:

```bash
python scripts/validate_public_package.py
python -m unittest discover -s tests/industrial_v50 -t . -v
python -m compileall -q industrial_v50 tests/industrial_v50
python -m industrial_v50.cli validate \
  --case examples/industrial_v50/synthetic_case.json
```

Run only into a disposable local directory:

```bash
RUN_ROOT="$(mktemp -d)/industrial-runs"
python -m industrial_v50.cli run \
  --case examples/industrial_v50/synthetic_case.json \
  --output-root "$RUN_ROOT" \
  --max-items 6
```

Check `manifest.json` for `COMPLETED`, no more than six fixtures, zero model
calls, zero estimated cost, and no safety or storage failure.

## Using another case

Only use an explicitly authorized, redacted case. Remove customer names,
addresses, credentials, private paths, production endpoints, and proprietary
payloads. Keep unresolved points as `Unknown`. Evidence references must resolve
inside the authorized review bundle.

Seal a prepared case in place:

```bash
python -m industrial_v50.cli seal --case path/to/redacted-case.json
python -m industrial_v50.cli validate --case path/to/redacted-case.json
```

The seal proves input integrity, not truth. A named human remains responsible
for evidence quality and all downstream decisions.

## Stop conditions

Stop on any safety, storage, integrity, leakage, duplicate, or schema failure.
Do not retry by weakening a gate. Retain the failed run as evidence and create a
new, explicitly reviewed input if the problem is corrected.

Rollback for this local candidate means stopping new runs and retaining prior
artifacts for review. It does not activate any legacy system.
