# Project lineage

This document separates verifiable history from interpretation. It does not
treat generation count, internal fitness, graph size, or output volume as proof
of user value.

## Evidence classes

- **Public fact** — independently visible in the public repositories.
- **Source-history fact** — verified in the private source repository and Git
  history used to extract V50, but not independently reproducible from this
  public package.
- **Cloud observation** — aggregate read-only observation from the retired
  legacy host. No service was restarted during the audit.
- **User testimony** — a stated motivation that is not fully recoverable from
  the surviving repositories.
- **Inference** — the narrowest explanation supported by the evidence.

## Reviewed scope

The source-history audit covered the surviving commit range
`46a9a40..c2417c3` and reviewed representative version manifests,
architecture notes, engine entry points, checkpoint/audit code, knowledge and
skill trees, benchmark reports, V50 design/implementation, and cutover
receipts. Public aggregate evidence is listed in
[`evidence/PUBLIC-EVIDENCE-MANIFEST.json`](evidence/PUBLIC-EVIDENCE-MANIFEST.json).
This scope can support a reconstruction of the surviving history; it cannot
prove that every intermediate machine state or deleted artifact was recovered.

## Why the project started

The [original public repository](https://github.com/sanyan-project/evolution-engine)
described an industrial field application engineer repeatedly answering similar
troubleshooting questions and asking whether an AI system could retain and use
the diagnostic lessons. That is the strongest public statement of the original
problem.

The user also recalls model hallucinations and friction in the Reasonix coding
environment as direct triggers. Surviving source history supports the broader
failure mode—long sessions, unreliable tools, repeated mistakes, and weak
verification—but does not independently prove a single-model origin story.

The most defensible original goal is therefore:

> Make a real failure leave behind a reusable constraint, so the same class of
> error is less likely to recur.

## Reconstructed timeline

The final column is retrospective **Inference**, not a contemporaneous fact.

The source repository contains 245 commits and multiple Git roots created by
machine and repository migrations. It has no release tags. Commit order is
stronger evidence than version labels embedded in later summary files.

| Period | Versions | What appeared | Evidence status | Retrospective judgment |
|---|---:|---|---|---|
| 2026-05-21 | V2–V8 | Parameter evolution, cross-disciplinary concepts, failure graveyard, Goodhart checks, OODA-like loops, PID-style fitness | Source-history fact | The failure-memory idea was useful; most biological and control metaphors were not tied to external tasks. |
| 2026-05-21 | V15, V18, V19–V22 | Checkpoints, shared strategies, productive-failure experiments, knowledge base, early self-improver | Source-history fact | Reproducibility and failure retention improved, but fitness still measured mostly internal behavior. |
| 2026-05-22 | V26–V32 | Reviewer, concept lifecycle, monitoring, diversity, Ask–Tell scheduler, L0–L4 memory | Source-history fact | The architecture expanded faster than the evidence that it improved a real agent. |
| 2026-05-24–25 | V33–V41 | Isolated sandbox, predictive audit, hard decision gates, episodic replay, 38-concept system | Source-history fact | Audit and rollback mechanisms were valuable; concept counts and self-scores became distracting proxies. |
| 2026-05-26–28 | V42–V46 | Cloud monitor, knowledge tree, niches, meta-weights, brain actions, automated restarts | Source-history fact | Long-running automation increased output and complexity. Reports later admitted critical mechanisms had silently done nothing for hundreds of generations. |
| 2026-06-24 | V47 | Five stability fixes, recorded G109127 and BF 6.03 | Source-history fact | A stable legacy runtime, not proof of external quality improvement. |
| 2026-06-23–07-12 | V49 | V47 renamed and operated as the legacy cloud track | Source-history fact + cloud observation | Operationally real, but dominated by internal metrics and templated artifacts. |
| 2026-07-12 | V50 | Sealed evidence, epistemic labels, bounded candidates, blind/Oracle separation, hard gates, append-only human review | Public fact | A deliberate reset toward a small trust kernel. It is a candidate, not a deployed service. |

Versions V9–V14, V16–V17, and V23–V25 are not recoverable as distinct,
well-evidenced releases in the surviving Git history. This document does not
invent milestones for them.

## The cloud boundary

Read-only inspection found that the legacy runtime was intentionally stopped on
2026-07-12. Its legacy scheduling entries were removed, and no V49/V50 engine
process, service, or container was running at the time of the audit.

The final legacy receipt reported approximately the following values. They were
not independently recounted as a complete corpus during this audit:

- generation `G120421`;
- 15.6 GB of output data;
- 220,000 paths;
- 54,000 knowledge-graph nodes;
- 200 million graph edges.

V50 was tested on the host but was never deployed as a long-running service.
The correct recovery action is therefore **not** to restart V49.

## What changed at V50

V50 rejected three assumptions of the legacy line:

1. More generations are not evidence of improvement.
2. A model or rule system must not generate, grade, and promote its own work
   without independent gates.
3. Synthetic variation is a candidate-generation technique, not new knowledge.

The current public implementation keeps evidence sealing, bounded generation,
hard validation, blind/Oracle separation, and named human review. The proposed
general track builds on those mechanisms but changes the product object from an
"evolving agent" to a **versioned regression asset**.

## Current status

- The industrial V50 package remains the only implemented public track.
- The general Evidence-to-Eval direction is a proposal and canary program.
- No production, field-accuracy, or agent-improvement claim has been proven.
- The next valid evidence is an external OSS canary, not another generation
  counter or synthetic benchmark.
