# SVSTUDY001 · Swedish study design and reporting v1

Freeze before implementation against EvalShot `94535e501567d9738c5930f161fe224941b10604`.
For [#101](https://github.com/Hugloss/EvalShot/issues/101),
[#103](https://github.com/Hugloss/EvalShot/issues/103) and
[#104](https://github.com/Hugloss/EvalShot/issues/104) use one reporting
procedure with separate scopes. The existing [native counts](PROTOCOL_SVTEST001_REPORT.md)
cannot reconstruct family membership, reviewer disagreements, paired
uncertainty or the tokenizer intervention. Reuse its authenticated grades.
Keep the existing suites, rules, approvals and reports intact.

## Prospective collection

Select the profile before drafting. These are engineering defaults for
a future study. The operator must independently register the design,
source inventory, review plan and authorization. Never apply the defaults
retroactively as evidence of preregistration.

- Matrix uses unseen roots, 2–12 model slots and all eight tracks.
- Tokenizer uses two slots. Its unseen-root study requires compounds,
  figurative language and synonyms. Its separate known-root/unseen-word
  study covers compounds only. Include any additional unseen-root policy
  tracks in the comparison family. Never combine root cohorts or compare
  a model slot in one study with a slot in another.
- A compound track needs separate compound, derivation and stem boundary
  strata plus meaning contrasts. Synonym pairs supply two outcomes from
  the same cases. Figurative and each of the five choice tracks contribute
  one outcome each. Never replace a missing stratum with a larger one.

Plan for at least **185 independent families per outcome**. Assuming
independent family means in [0,1], the two-sided
[Hoeffding bound](https://courses.cs.washington.edu/courses/cse312/22wi/files/student_drive/6.3.pdf#page=7)
at absolute error 0.10 is `2 exp(-2 n × 0.10²)`. At 0.05 the ceiling
of `log(40) / (2 × 0.10²)` is 185. For paired differences in [-1,1]
the corresponding margin is 0.20. This conservative pointwise planning
calculation covers sampling variation under the independence assumption.
It gives no guarantee of representativeness, simultaneous precision or
power for a specified tokenizer improvement.

Use one case per family per collection stratum for the minimum workload.
Keep the family floor even with more cases, models or replicates.
Set the component cap to 12 cases as a design choice limiting concentration
to less than 7% of the smallest target. Check the cap over all splits.
Use the [cohort](../linguistic_meaning/PROTOCOL_LING002_COHORT.md)
owner's typed transitive links and root policy. Keep counts before and
after review and isolation exclusions, with overlapping reasons counted
once per excluded case. Preserve deficits against the design even when
an older cohort policy is weaker. Check known training roots only from
the declared TRAIN split. Preserve prior exposure, permissions, support
and identity limitations. Revise and review again or retire unresolved
cases. No imputation, replacement after results or stopping for a gain.

Report recorded review categories separately from actual editorial
disagreements. For the latter reconstruct original
[locked returns](../linguistic_meaning/PROTOCOL_SV_EDITORIAL.md)
under the original controls and check every task digest against the
candidate version. Reject foreign or repeated cases. Report missing
coverage explicitly, with null agreement when no returns are available.

## Bind the study

Freeze a private canonical JSON plan before examining responses. Bind
the design, clean harness Git commit, native suite and campaign, cohort
and policy, fixed slot order, repetitions, instructions, settings and
optional supplementary records by digest. All ordered definitions must
belong to the same SVTEST001 campaign. Require the exact plan pin from
independent custody at comparison. Require the
[tokenizer declaration](PROTOCOL_SVSTUDY001_TOKENIZER.md) in tokenizer
mode and forbid it for a model matrix. Preserve a separate private receipt
binding the plan, native evidence snapshot and resulting aggregate.
Neither these digests nor the tool can establish the time of registration.

Require complete evidence for the planned cohort. Show whether joint
gradeability reaches a descriptive 95% warning threshold in every slot
and outcome. A missing order or replicate prevents complete paired
support even above that threshold. Abstention is a decision. Report
answerable coverage separately with no performance cutoff. Keep native
attempt accounting and all [outcome details](PROTOCOL_SVSTUDY001_OUTCOMES.md).
For every unordered slot pair and planned outcome compute the
[family analysis](PROTOCOL_SVSTUDY001_STATS.md). Preserve missing and
unsupported cells in one Holm family per study. All comparisons are
diagnostic. Never infer significance from a pointwise interval or pool
phenomena into a ranking.

## Optional reviewed annotations

Independently pin a complete private `evalshot.svstudy001-annotations.v1`
record before comparison. Bind the exact cohort and all TEST case versions.
Use typed, per-context tags for predefined phenomena only. Keep the two
orders together. For compound boundaries optionally mark linker spans
delimited by two reference gaps using both codepoint and UTF-8 positions.
Only count a linker as recovered if both endpoints are predicted with
no internal gap. No linker precision is identifiable from untyped gaps.
Report exploratory support and joint correctness per annotated group,
including binary false positives and misses where applicable. Groups can
overlap. Never count them as extra independent tests. Unknown annotations
stay unavailable. They cannot change any score, key or selection.

## Release boundary

Use private, allowlisted aggregates. Keep original bytes, digests, evidence,
identities, small groups and recovery information in approved storage.
Require independent disclosure review before any release. Missing host,
training, latency, usage or cost evidence stays unknown. No result admits
a campaign, qualifies real inference, proves causation or names a winner.
