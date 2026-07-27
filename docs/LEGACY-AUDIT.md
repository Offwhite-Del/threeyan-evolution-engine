# Legacy asset audit

This audit asks a practical question: which parts of V2–V49 should survive in a
developer-facing product?

## Output-volume audit

The retired cloud corpus contains 178,922 files named `o_*.md`. A deterministic
evenly spaced sample of 10,000 files was read without modifying the host.

The published audit implementation is
[`scripts/audit_legacy_output_shapes.py`](../scripts/audit_legacy_output_shapes.py)
(SHA-256 `583ee6efc6d9e3d04b93b6e415562f89b7a7b49a963029767c0b94ef6ba5e798`).
Run it against an authorized legacy-output root with:

```bash
python scripts/audit_legacy_output_shapes.py <legacy-output-root> --sample-size 10000
```

The script recursively lists matching paths, sorts them lexicographically, and
selects index `round(i * (population - 1) / (sample - 1))` for each sample
position. The private root and raw text are never printed.

Normalization lowercased text, replaced timestamps, long hexadecimal values,
and numeric literals with placeholders, then collapsed whitespace. This is a
structural-duplication test, not a semantic-quality judge.

The machine-readable aggregate is preserved in
[`evidence/legacy-output-audit-2026-07-27.json`](evidence/legacy-output-audit-2026-07-27.json).

| Measure | Result |
|---|---:|
| Corpus population | 178,922 files |
| Sample | 10,000 files |
| Unreadable files | 0 |
| Exact SHA-256 variants | 10,000 |
| Normalized structural variants | 46 |
| Normalized duplicate share | 99.54% |
| Median file size | 428 bytes |
| 95th percentile | 528 bytes |
| Maximum | 534 bytes |

The five most frequent normalized structures covered:

| Normalized SHA-256 | Files | Sample share |
|---|---:|---:|
| `f77aab4dc6a8a71867175857afb0f41cd76e7b06239656ea775e9cd825f711ac` | 1,313 | 13.13% |
| `886b3f2e8aebe1006e2c8bd04f18126f6c7de5b0ebc9d8b8cd0d16364f0f6a41` | 1,176 | 11.76% |
| `62893f6b6ac5bdab540ecd2568844d02d38b3de748eb039a592a93a249e89323` | 774 | 7.74% |
| `d0933715a88054611267163864b5d466e327351ce4276f1471aa1d1de28f5517` | 772 | 7.72% |
| `05155f395d43f4994a19b6ef17edcf8b4ce686af3c81fdb0c8b074b68ea96056` | 684 | 6.84% |

The reported 99.54% is `1 - 46 / 10,000`: the share that would be removed if
one representative of each normalized structure were retained. It is not a
claim that 99.54% of the text is semantically identical, valueless, or safe to
delete.

Most sampled files followed the same shape: engine identifier, numeric
parameters, an internal fitness score, voice/niche labels, and short generated
knowledge lines. The sample strongly supports structural redundancy. It does
not prove that every legacy file is useless, and it should not be used to delete
the cold archive.

## Knowledge-tree audit

The surviving active knowledge-tree Markdown files contain 4,569 lines, plus a
2,398-line archive. As an audit inference, the most reusable-looking sections
in the reviewed files cover:

- reproducibility, checkpoints, and rollback;
- sandbox and reviewer boundaries;
- reliability patterns such as circuit breaking and health checks;
- reflection-to-action gaps;
- release and operations checklists;
- failure recurrence and audit memory.

Important limitations:

- the active tree files entered Git in one batch on 2026-05-27, rather than
  through a long, independently reviewed evolution history;
- many sections are encyclopedic lists of algorithms or metaphors;
- internal scores such as "knowledge tree 6.9/10" have no external rubric;
- source reports explicitly record cleanup of slogan-like construction logs;
- an index connecting concepts to tree branches proves linkage, not usefulness.

The knowledge tree is therefore a **historical reference corpus**, not a trusted
runtime memory or product database. High-value patterns should be extracted
into tests, schemas, or narrowly sourced guidance; the tree itself should not be
restored as a default dependency.

## Skill-tree audit

The original source history includes a collection of manually authored skill
documents and scripts that write two persona skills to fixed Windows paths.
No mechanism that autonomously discovered, validated, and promoted a durable
skill tree from external task outcomes was found in the reviewed source commit
range `46a9a40..c2417c3` or in `create_skills.py`, `update_skills.py`, and the
`skills/` tree. This is a bounded audit finding, not proof that no such mechanism
ever existed outside the surviving material.

Useful inheritance:

- task-specific role boundaries;
- an independent reviewer with separate context;
- an explicit observation → judgment → action → reflection flow;
- recurring-error memory.

Rejected inheritance:

- persona identity as a substitute for permissions;
- fixed machine paths;
- automatic write authority embedded in a prompt;
- calling a generated Markdown file a validated skill;
- same-model self-review presented as independence.

## Preserve, transform, retire

| Legacy asset | Decision | General-track form |
|---|---|---|
| Failure graveyard | Transform | Versioned Failure Corpus with `unresolved`, `reproduced`, `accepted`, `retired` states |
| Checkpoint | Preserve | Immutable evidence/environment snapshot |
| Audit chain | Preserve | Append-only review and decision lineage |
| Reviewer | Transform | Independent deterministic checks plus named human review |
| Hard decision gates | Preserve | Schema, containment, leakage, reproducibility, and promotion gates |
| Goodhart detector | Transform | Holdouts, negative controls, independent evaluators; no branded module required |
| Isolated sandbox | Preserve | Explicit, disposable reproduction environment |
| OODA / Ask–Tell | Retire as product nouns | Ordinary workflow sequencing where useful |
| Knowledge tree | Archive | Extract only sourced, task-relevant patterns |
| L0–L4 memory | Retire | Explicit artifacts and manifests instead of hidden memory tiers |
| Knowledge graph | Retire from core | Optional downstream index only after a measured need |
| Genome, population, crossover, niches | Retire | No role in the trust path |
| BF, generation, node and path counts | Retire as success metrics | Operational diagnostics only |
| Automatic self-improver | Retire | Human-approved changes evaluated against frozen assets |
| Persistent cron loop | Retire | Single explicit CLI runs |
| Unlimited synthetic variants | Retire | Bounded candidates with novelty and duplication gates |

## Reusable core principle

The legacy project repeatedly approached the same valuable loop:

```text
failure
→ reproduce
→ explain with evidence
→ identify a recurring pattern
→ encode a guardrail
→ independently review
→ run the guardrail in the future
```

The general product should implement this loop directly. Everything else must
justify itself with external user value.

## Archive rule

Do not restart V49, promote its knowledge graph, or delete the cold archive as
part of the general-track work. Historical recovery and product development are
separate operations with separate evidence and authorization.
