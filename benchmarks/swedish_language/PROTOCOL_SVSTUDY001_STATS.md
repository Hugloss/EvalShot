# SVSTUDY001 · Paired family statistics v1

Freeze before implementation and synthetic controls, against EvalShot
`94535e501567d9738c5930f161fe224941b10604`. This extends the analysis
available to [#103](https://github.com/Hugloss/EvalShot/issues/103) and
[#104](https://github.com/Hugloss/EvalShot/issues/104).
The [native counts](PROTOCOL_SVTEST001_REPORT.md) retain per-decision
discordances. The [Harbor bootstrap](../harness/evaluation_assurance.py)
uses different clusters and support rules. Neither can infer which Swedish
items share a family from an aggregate score.

## Independent unit and effect

For one planned outcome and ordered slot pair, use the complete mapping
of case IDs to [connected components](../linguistic_meaning/PROTOCOL_LING002_COHORT.md).
Treat independence between components as an assumption requiring external
review. Each supplied case has a nonempty tuple of binary decisions per
slot. The caller aligns all planned contexts and replicates and requires
correctness in both orders, or the single original for a boundary. Omit
incomplete cases from the affected slot only. Reject foreign keys,
unequal paired lengths and non-boolean decisions.

A component contributes only if every case for this outcome is complete in
both slots. Average decisions within each case, cases within a component,
then components equally. Report both matched macro accuracies and the
second minus first difference in proportion units. Give counts for planned,
complete and missing components. Without complete components the point
estimates are null. For the planned population of N components with M
incomplete and complete differences summing to S, give the range
`[(S-M)/N, (S+M)/N]`, or null for N zero. This allows any missing
component to contribute from −1 to +1, ignoring any partial observations.
It measures missingness sensitivity, separately from sampling uncertainty.

Withhold interval and p-value for any missing component or fewer than the
preregistered minimum complete components. Always require at least two.
Keep counts and available estimates for incomplete and low-support outcomes.

## Pointwise interval for the macro difference

Use a [cluster bootstrap](https://journal.r-project.org/articles/RJ-2023-015/)
at the component level. Sort the paired component differences. With a
local Python `random.Random(0)`, sample N indices uniformly with replacement
per draw using `choices(range(N), k=N)`. Take the mean on both the sorted
and reverse-sorted differences with these same indices. Repeat 1,000
times for 2,000 percentile replicates. This paired sampling makes the
interval reproducible under relabeling and reflects the endpoints when
the slots are exchanged. Never split the contexts or replicates. Take
the 50th and 1,951st ordered means (one-based) for a descriptive 95%
pointwise interval. Suppress constant effects and zero-width intervals.
Coverage can be poor for sparse or heterogeneous samples. These intervals
are neither simultaneous nor evidence of causal attribution.

## Separate family-level binary comparison

A family is perfect in a slot when all its decisions are correct. Count
both perfect, neither perfect, second only (gains) and first only (losses)
among complete families. This endpoint differs from the macro difference
and is sensitive to family size. Under the null of equally likely directions
for independent discordant families, use the
[exact conditional McNemar test](https://pmc.ncbi.nlm.nih.gov/articles/PMC3716987/).
For D discordances and K the smaller directional count, cap at one twice
the lower binomial tail through K with D trials and probability 0.5.
No discordances gives one. Compute the sum with integers. If conversion
would yield zero, report the smallest positive binary64 value as an upper
bound and flag the underflow.

Apply [Holm adjustment](https://stat.ethz.ch/R-manual/R-devel/library/stats/help/p.adjust.html)
over the complete prespecified comparison list. With m planned tests, sort
available p-values ascending. At one-based rank i use the running maximum
of `(m-i+1) × p[i]`, capped at one. Restore original order. Unavailable
tests remain null and count in m. Never drop outcomes after observing
support or results. Emit no significance decision, winner, private ID,
per-case result or permission to publish.
