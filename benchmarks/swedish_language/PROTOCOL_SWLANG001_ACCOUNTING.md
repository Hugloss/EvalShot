# SWLANG001 · Offline attempt accounting v1

Freeze this design against EvalShot `c171d2176f3585ac5c8decf7de73bdcee8dffd7e`
before the synthetic fixtures. This first step for [#85](https://github.com/Hugloss/EvalShot/issues/85)
counts planned, observed and gradeable presentations. The public development
matrix expects complete files. This audit instead starts from the original
campaign assignments, retaining attempts without answers.

## Private inputs

Call `benchmarks.swedish_language.accounting.audit` with a loaded frozen
`suite`, a quiescent private native campaign directory `results_root` and
the independently pinned `expected_campaign_id`. The caller must supply
an immutable snapshot. The audit never launches a trial or loads a model.

- Use the full suite inventory with 2–12 distinct agent conditions, each
  with identical explicit replicate IDs. Conditions identify comparison
  slots. Their model identities require separate verification.
- Each task represents one presentation. Set `family` to
  `swlang001-choice`. Use the existing structured semantic command oracle.
  Supply `oracle.configuration.swlang001` with exactly `case_id` (an opaque
  lowercase SHA-256), `arm` (`original` or `swapped`) and `track` from the
  [eight-track plan](../linguistic_meaning/SWEDISH_LANGUAGE_EVALUATION.md).
  Every case requires both orders in one track. Single-order boundary
  tasks require a separate denominator and are outside this profile.
- Check the campaign pin, suite identity, exact selection, authority epochs,
  launch claims and interrupted predecessors with the existing harness.
  Verify all published bundles with their claims, v3 replicate evidence
  and sealed terminal outcome. Reject foreign, duplicate, corrupt or legacy
  evidence and incomparable conditions. Reject invalid inputs with a fixed
  error and no partial report.

## Counting rules

Each model condition × case × order × replicate is one planned assignment.
Account separately for unlaunched assignments, interrupted assignments without
a final bundle, and each published PASS, FAIL, INCOMPLETE, INVALID or
CONTAMINATED outcome. Count archived interruptions separately from current
claims. They never increase the assignment denominator. Identify agent
timeouts only from a sealed agent process observation on INCOMPLETE trials.

Require PASS or FAIL and an explicit valid, gradeable boolean semantic
decision from the sealed oracle. The normalized answer is a `choice_id`
of `a`, `b` or explicit JSON `null` for abstention. Preserve ungradeable
outcomes separately. Never infer abstention from a missing response.
For each track count case × replicate × unordered condition pair opportunities.
All four presentations must be gradeable to credit one complete comparison.
Two cases, two conditions and one replicate with one timeout give eight
planned presentations, seven gradeable and one of two gradeable comparisons.

Return only aggregate counts, fixed track names and evidence limitations.
Keep receipt fields, IDs, answers, prompts, paths and diagnostics private.
This audit counts structural coverage only. It never authenticates the
provider or reviewer, joins live host assertions, computes proficiency,
reports statistical significance or promotes a campaign. All reports
stay `UNQUALIFIED`. Keep outcome grading, measured effects and corrected
uncertainty for a separately admitted campaign.
