# Product direction: Evidence-to-Eval

> Status: proposal. The implemented public product remains the bounded
> industrial V50 candidate.

## One-sentence definition

Evidence-to-Eval compiles a real, reproducible AI or agent failure into a
versioned, blind, executable, and human-reviewed regression asset that can run
in an existing CI or evaluation system.

The public project is named **CaseSeed**. The capability must be described as
turning sealed cases into review-gated regression candidates, not as an agent
that evolves itself.

## Target user

The first user is an OSS maintainer or agent-platform engineer who:

- maintains an AI coding agent, LLM workflow, or tool-using automation;
- already has issues, pull requests, CI logs, traces, and human review;
- changes models, prompts, tools, or harness versions regularly;
- sees the same class of agent failure more than once;
- knows evals are valuable but finds high-quality test-case creation expensive.

This is not initially for every developer, every production incident, or users
who primarily want an autonomous model optimizer.

## Job to be done

> When an agent fails on a real repository task, help me turn the issue, trace,
> failed patch, CI result, and human judgment into a blind regression case with
> less manual work, so future model or harness changes can be checked against
> the failure.

## User value

1. **Lower eval-authoring cost** — extract structure from messy evidence rather
   than starting with an empty test template.
2. **Prevent recurrence** — test future changes against real failures, not only
   aggregate benchmarks.
3. **Preserve provenance** — record the source issue, commit, environment,
   Oracle, reviewer, and revisions.
4. **Reduce self-grading** — separate the solver-visible task from the hidden
   Oracle and prefer deterministic evaluators.
5. **Remain tool-neutral** — export assets to existing CI/eval systems rather
   than replacing them.

## Market boundary

The current ecosystem already covers most downstream execution and analysis:

| Category | Existing capability | Evidence-to-Eval boundary |
|---|---|---|
| [`pytest`](https://docs.pytest.org/) | Direct, executable regression tests with fixtures, assertions, and CI integration | If a maintainer can write the reproducer and Oracle in under 30 minutes, use pytest directly. |
| [Promptfoo](https://www.promptfoo.dev/docs/intro/) | Local LLM evaluation, red-team generation, assertions, CI | Export cases to it; do not rebuild its runner or red-team catalog. |
| [LangSmith](https://docs.langchain.com/langsmith/evaluate-llm-application) | Versioned datasets, evaluators, experiments, traces, comparisons, and trace-to-dataset workflows | Test whether stricter reproduction, environment binding, and blind/Oracle separation add enough value upstream. |
| [Langfuse](https://langfuse.com/docs/evaluation/core-concepts) | Trace observability, datasets, offline/online evaluation, human annotation, and production feedback | Test whether portable pre-fix/post-fix/near-miss contracts add value beyond its existing trace-to-dataset flow. |
| [Braintrust](https://www.braintrust.dev/docs/evaluate) | Versioned datasets, experiments, production feedback, scorers, and CI | Test stricter source lineage and reproduction gates; do not claim it lacks trace-to-dataset workflows. |
| [OpenAI Evals](https://github.com/openai/evals) | Evaluation framework and benchmark registry | Support local/private export or integration; public contribution is a separate upstream process. |
| [SWE-bench](https://github.com/SWE-bench/SWE-bench) | Curated real GitHub issues, reproducible containers, patch evaluation | Learn from its task construction; target a smaller workflow for a maintainer's own failures. |
| [GitHub Actions](https://docs.github.com/en/actions/get-started/continuous-integration) | Executes tests on commits and pull requests | Supply the regression test and its provenance; GitHub remains the execution gate. |

The product is viable only if it performs the missing upstream work:

```text
messy real failure
→ reproducible evidence package
→ blind task + hidden Oracle + evaluator
→ existing eval runner / CI
```

## Differentiation hypothesis

The product is not differentiated by a new YAML format. Its only defensible
hypothesis is:

> It can turn messy agent failures into accepted, executable regression assets
> at materially lower cost than a maintainer starting manually, while retaining
> evidence lineage and preventing answer leakage.

If users must manually provide the root cause, Oracle, reproducer, negative
controls, and evaluator before the tool can work, the product is only ceremony
around writing a test.

## When not to use this product

Use an existing test or evaluation platform directly when:

- a plain `pytest` reproducer and assertion can be written in under 30 minutes;
- there is no hidden Oracle, patch-leakage, or reviewer-independence risk;
- the case does not require a frozen external repository and environment;
- the existing platform already preserves the necessary trace, source, and
  human judgment.

The proposed wedge is therefore narrow: reproducible source lineage,
environment binding, blind/Oracle separation, pre-fix/post-fix/near-miss
verification, and a portable test contract. Whether that wedge saves enough
work remains an experiment, not a product fact.

## Non-goals

- autonomous code or prompt modification;
- automatic knowledge promotion;
- a long-running cloud agent;
- a general observability platform;
- another evaluation dashboard;
- model fine-tuning or prompt optimization;
- claiming that synthetic variation is new knowledge;
- using generations, graph size, or internal fitness as product KPIs.

## Success metrics

Do not make a general value claim before at least ten external, real failures.

| Metric | Initial gate |
|---|---:|
| Assets that reliably fail pre-fix and pass post-fix | at least 90% |
| Semantic rejection after independent review | at most 10% |
| Median authoring-time reduction versus manual baseline | at least 30% |
| Oracle leakage | 0 |
| External maintainers accepting an asset | at least 2 |
| External project adding an asset to real CI | at least 1 |
| Baseline/candidate comparisons with frozen conditions | 100% |

## Stop conditions

Stop or reduce the project to templates if, after ten external failures:

- fewer than eight assets reliably distinguish pre-fix from post-fix;
- authoring time improves by less than 30%;
- users still write most of the Oracle and reproduction logic manually;
- normalized outputs remain mostly parameterized copies of a few templates;
- no external maintainer accepts the output;
- no generated asset enters real CI;
- the only positive evidence is an internal score or output count.

Before those gates pass, do not add cron, autonomous loops, automatic
promotion, knowledge graphs, memory hierarchies, or unbounded generation.
