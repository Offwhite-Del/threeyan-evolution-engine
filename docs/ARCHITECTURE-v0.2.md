# Evidence-to-Eval architecture v0.2

> Status: proposed general track. This is not yet implemented by the public
> package.

## Design principles

- local CLI, explicitly invoked;
- offline-first and provider-neutral;
- deterministic checks before model judgment;
- LLMs are optional, untrusted candidate generators;
- immutable source evidence and environment binding;
- solver-visible input separated from hidden Oracle data;
- append-only review and promotion history;
- no daemon, cron, autonomous code change, or automatic promotion.

## Core object

The product's core object is a `RegressionAsset`, not an evolving agent.

```text
FailureBundle
  ├── source issue / trace / CI evidence
  ├── repository and environment fingerprint
  ├── expected and observed behavior
  └── optional failed patch
          ↓
ReproductionRecord
          ↓
RegressionAsset
  ├── task.blind.json
  ├── oracle.json
  ├── evaluator/
  ├── evidence/
  ├── environment.lock
  ├── lineage.json
  ├── review.jsonl
  └── results/
```

## Pipeline

```text
Capture
→ Seal and normalize
→ Reproduce
→ Compile
→ Validate hard gates
→ Human review
→ Export
→ Compare baseline and candidate
```

### 1. Capture

Accept a `FailureBundle` containing as much available evidence as possible:

- original task or issue;
- repository and base commit;
- runtime and dependency information;
- model/agent input, output, and tool trace;
- failed patch;
- CI/test output;
- expected and observed behavior;
- human notes.

Capture does not declare the evidence true. It records provenance and missing
fields.

### 2. Seal and normalize

- hash source files and canonical manifests;
- label `Fact`, `Evidence`, `Inference`, `Unknown`, `Expected`, and `Observed`;
- redact secrets and personally identifiable information;
- bind paths inside an explicit root;
- record what could not be captured or verified.

The V50 snapshot seal and epistemic labels are reusable here.

### 3. Reproduce

Produce a `ReproductionRecord` answering:

- does the failure reproduce at the frozen commit?
- what is the minimum trigger?
- which environment properties matter?
- is the result deterministic or probabilistic?
- what can be judged without an LLM?

An unreproduced case may enter an `unresolved_failure` corpus but cannot become
an executable regression asset.

### 4. Compile

Compile the evidence into:

- a blind task that does not reveal the fix, root cause, hidden tests, or
  Oracle fields;
- a hidden Oracle containing the expected behavior and evaluator contract;
- deterministic fixtures and negative controls;
- explicit unsupported claims and unresolved evidence;
- lineage binding the asset to its source.

Candidate generation must be bounded. A candidate never promotes itself.

### 5. Validate hard gates

Required gates:

- schema validity;
- source and hash completeness;
- repository/environment binding;
- path containment and regular-file checks;
- secret/PII scan;
- Oracle and patch leakage scan;
- evaluator executability;
- pre-fix failure and post-fix success;
- unrelated-change negative control;
- duplicate and structural-template detection;
- deterministic behavior, or an explicit probabilistic protocol;
- complete named review coverage.

Any hard-gate failure stops promotion. The system must not weaken a gate and
retry until it passes.

### 6. Review

Review is append-only. A review record includes:

- reviewer identity supplied by the user;
- asset and source hashes;
- decision and reason;
- unresolved concerns;
- superseded review reference where applicable.

Human review establishes accountability, not automatic truth. Semantic
correctness still requires source evidence and executable behavior.

### 7. Export

The first version should export only small, portable targets:

- `pytest` test or fixture;
- shell command with exit-code contract;
- JSONL task/evaluator record;
- generic input/output/evaluator bundle.

It should not host a dashboard or replace existing eval platforms.

### 8. Compare

Comparison freezes:

- task and asset hash;
- repository and environment;
- model and reasoning setting;
- harness, tools, and context;
- provider arguments and budget;
- trial count and ordering.

Single-run token, latency, or success differences are recorded but do not prove
improvement.

## Proposed CLI

```text
evidence-eval capture
evidence-eval validate
evidence-eval reproduce
evidence-eval build
evidence-eval review
evidence-eval export
evidence-eval compare
```

Every command is explicit and bounded. There is no `daemon`, `watch`,
`self-improve`, or `promote --auto` command.

## Delivery phases

1. **Canary compiler** — one Python OSS bug, manual review, pytest export.
2. **Ten-case pilot** — multiple repositories, manual baseline, time and error
   measurements.
3. **Adapter boundary** — optional import/export for existing eval tools.
4. **Product decision** — continue only if the metrics in
   [PRODUCT.md](PRODUCT.md) pass.

The industrial V50 package remains isolated until a general implementation has
its own schemas, tests, and public-boundary review.
