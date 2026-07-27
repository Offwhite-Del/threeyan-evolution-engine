## Outcome

Describe the user-visible or safety-relevant outcome.

## Evidence and validation

- [ ] `python -m unittest discover -s tests/industrial_v50 -t . -v`
- [ ] `python scripts/validate_public_package.py`
- [ ] New or changed gates include failure-mode tests.

## Risk and boundary

- [ ] No customer, field, credential, private-path, or real-incident data is included.
- [ ] Generated material remains Candidate / Canary and human-review gated.
- [ ] Rollback or safe-stop behavior is described when applicable.
