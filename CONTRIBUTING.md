# Contributing

Keep changes small and preserve the safety boundary: generated content is
candidate material, not Evidence or a field instruction.

Before opening a pull request, run:

```bash
python -m unittest discover -s tests/industrial_v50 -t . -v
python scripts/validate_public_package.py
python -m compileall -q industrial_v50 tests/industrial_v50
```

Do not submit customer data, field records, private repository paths, secrets,
real infrastructure details, or examples derived from identifiable incidents.
New examples must be fully synthetic and use `synthetic://` source references.

Changes to safety gates require tests for both the accepted case and the
failure mode. A passing model or reviewer opinion does not replace deterministic
validation.
