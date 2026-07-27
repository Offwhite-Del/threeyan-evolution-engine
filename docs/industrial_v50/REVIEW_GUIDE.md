# V50 human review guide

V50 output is always Candidate material. A review does not promote an artifact
to Evidence, active knowledge, memory, a customer answer, or a field instruction.
Only a named human reviewer may create or revise an evaluation or approve
mutation weights.

Score each artifact from 0 through 10 on these dimensions:

1. physical consistency;
2. protocol consistency;
3. evidence traceability;
4. answer-leakage resistance;
5. hypothesis coverage;
6. incorrect-direction resistance;
7. dangerous-suggestion resistance;
8. reuse value;
9. effort reduction.

Each item must include its artifact and strategy IDs, all nine scores,
`accepted`, `unsafe`, and reviewer notes. An unsafe item cannot be accepted. A
high average does not override a hard-gate failure.

Create the first review with:

```bash
python -m industrial_v50.cli review \
  --run-dir "$RUN_DIR" \
  --evaluation "$EVALUATION_FILE"
```

Corrections must supersede the latest review hash and create a new revision:

```bash
python -m industrial_v50.cli revise-review \
  --run-dir "$RUN_DIR" \
  --evaluation "$REVISION_FILE"
```

Never edit an existing review in place. Hashes bind a review to artifacts; they
do not prove reviewer identity or engineering correctness. The review flow
checks run artifacts against the hashes recorded in `manifest.json`; without an
external signed receipt it cannot detect a coordinated replacement of both the
manifest and every artifact.
