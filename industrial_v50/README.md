# `industrial_v50` package

This package contains the deterministic core of ThreeYan Evolution Engine V50.
It validates a sealed industrial case, generates a bounded candidate pack and
synthetic fixtures, and stores review artifacts separately from engine output.

The package is deliberately narrow:

- lifecycle is `Candidate / Canary`;
- the package contains no provider or network adapter and makes zero model calls;
- generated material is never Evidence or a field instruction;
- every run requires a named human owner;
- output roots that resemble knowledge, memory, rules, or archives are rejected.

Use the repository-level [README](../README.md) for the synthetic quick start and
the [human review guide](../docs/industrial_v50/REVIEW_GUIDE.md) before evaluating
generated artifacts.
