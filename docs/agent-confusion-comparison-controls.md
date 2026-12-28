# Comparison and confirmation checks after the pilot

The [six local pairs](agent-confusion-ac03-wave1.md) had zero verified
successes in either arm. All six are observed failure-to-failure
transitions. No assisted assignment invoked Hashmarks. The separate
hosted interruption supplied no complete pair. These observations cannot
justify expansion, a powered sample size or a regression margin.

## Comparison design for issue 116

[Comparison diagnostics](../benchmarks/ac06_comparison.py) operate on
operator-supplied projections. The [four-arm design](agent-confusion-ac06-comparison-design.md)
remains blocked. Each paired contrast must identify the same suite, task,
input, replicate, host, engine revision, settings, budget and native tools.
Record the planned pins on both sides and verify actual presence separately.
A missing presence check, a call to an absent tool or a diagonal contrast
blocks comparison. Unknown invocation stays unknown.

| Factor | Pairs | Required observation |
| --- | --- | --- |
| Hashmarks | A/C and B/D | Clean source commit, executable digest and exposure |
| Ruff | A/B and C/D | Executable digest, version, options, configuration identity or explicit absence |

Use the bounded version probe only on a trusted executable. Its output
alone establishes neither provenance nor target configuration. For Python
modification and verification cases, establish relevance per case.
Read-only reasoning is diagnostic. Exclude Ruff arms for non-Python
targets and record the reason. A binary on the operator's PATH does not
prove presence inside a trial. No host currently has a verified four-arm
comparison here.

For a rectangular block multiply case, replicate, engine revision, host
and arm counts. Sum separately authorized blocks for different eligibility
sets. The earlier twelve assignments grant no new budget. The readiness
checklist cannot validate the source of a declaration or authorize work.

Use the [availability study](native-availability-study.md) and verified
receipts for assignment and outcome authority. Preserve assigned
non-users. Only supply complete matched rows from a single comparable
scope. Break down costs by revision, host and arm. Incomplete usage
withholds the affected metric. Include failures in the numerator of total
cost per verified success. Report exposure and return bytes separately.
An observed tool output cannot establish request inclusion or interpretation.
Compare presentation variants in a separate versioned study.

## Confirmation design for issue 117

[Preregistration diagnostics](../benchmarks/ac07_preregistration.py)
check the [30 definitions](agent-confusion-ac04-ac05-coverage-map.md).
None is qualified by inventory. The [draft targets](agent-confusion-ac07-pre-registration-draft.md)
remain provisional. The sample-size approximation uses discordant paired
proportions and assumes independent pairs. Do not feed it repeated runs
as independent tasks. The interval diagnostic groups replicates by task
within a single family, host and revision. It uses the existing descriptive
cluster bootstrap and withholds sparse or degenerate intervals. It cannot
establish statistical power.

Before a single confirmation run, independently verify eligible scopes,
private custody, two independent oracle reviews per case, isolation from
tuning, candidate identity, paired rates, thresholds, sample size,
per-family bounds, uncertainty method and budget. Neither a checklist
nor an absence of measured improvement settles the conclusion. Preserve
unresolved outcomes and an inconclusive verdict where evidence is weak.

## Offline verification

```sh
python -m unittest benchmarks.tests.test_ac06_comparison benchmarks.tests.test_ac07_preregistration
```

These checks do not run trials, create hidden cases or confer admission.
