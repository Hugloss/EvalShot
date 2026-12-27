# AC07 — Held-out qualification: pre-registration DRAFT

Status: **DRAFT, not frozen, not registered.** Freezing requires
the AC03 pilot disposition and qualified AC04/AC05 scopes plus
eligible AC06 arms. This document fixes the shape of the
pre-registration and the held-out reserve protocol so no decision
is invented after outcomes are seen. Base: branch
`ac07/pre-registration-draft` at `3e02b5f`.

## 1. Provisional targets (discussion only, not thresholds)

From issue #117, to be justified or replaced before freezing:

- 20% fewer observed confusion events
- 25% fewer wrong-owner selections
- meaningful difficult-task improvement
- no material easy-task or correctness regression
- no material overall tokens-per-verified-success increase

None of these is a threshold yet. "Material" is undefined, no base
rates exist (no qualified pilot has run), and no sample size can be justified
without paired transition rates from AC03.

## 2. Hypothesis skeleton (metrics bound to existing owners)

| ID | Claim | Primary metric | Owner |
| --- | --- | --- | --- |
| H1 | Hashmarks reduces observable confusion | Confirmed confusion events per assigned trial, per category | `evalshot.agent-confusion.v3` (confirmed = two blinded reviewers only) |
| H2 | Hashmarks reduces wrong-owner selections | Confirmed `wrong_owner` episodes per assigned trial | Adjudicated confusion report + oracle join |
| H3 | No material correctness regression | Paired `_semantic_success` transitions, per family | `report._semantic_success`, availability assigned denominator |
| H4 | No material economic regression | Tokens/bytes/time per verified success | Availability + report usage summaries |

H1 and H2 remain blocked. Report observable coverage separately for
each arm. A signal based on subject-returned candidates is unavailable
in a bare arm and cannot establish a reduction. Revision 3 can nominate
wrong-owner answers for review. Independent calibration and
matched held-out evidence remain outstanding.

Secondary outcomes include per-family results, scope/architectural violations,
verified completion, invocation-separated descriptive diagnostics.
No aggregate may hide per-family tradeoffs.

## 3. Decisions that must be frozen before confirmation

| Decision | Needs | Status |
| --- | --- | --- |
| Held-out reserve: task count, family coverage, authorship | AC04/AC05 dev cases frozen first | open |
| Sample size / power | AC03 paired base rates and transition rates | open — no number invented here |
| Material regression bounds (absolute, per family) | AC03 variance + pilot easy-task baseline | open |
| Comparison conditions (arms, models, hosts) | AC06 eligibility re-audit | open |
| Uncertainty method (e.g. paired interval / bootstrap) | Chosen and recorded before outcomes | open |
| Exclusion/blocked cells for all 30 definitions | AC04/AC05 coverage map outcome | open |

## 4. Held-out reserve protocol

Every public branch exposes its contents. Keep the reserve in
authorized private storage controlled by the independent evaluator.
Freeze the reserve and analysis plan before candidate tuning.

1. Record the AC03 disposition and freeze the development cases.
2. Restrict prompts, answers, task identities and reviewer records to
   the evaluation team. Publish only an opaque commitment to the
   frozen manifest. Verify the original manifest against it before
   confirmation. Replace exposed cases before freezing the reserve.
3. **Independent oracle reviews** with task digests, following
   the heldout-v1 `qualification/oracle-reviews.json` precedent
   (two independent reviewers, unique/ambiguous decisions).
4. **Commit-only materialization** for target repositories
   (`repository.history: "commit-only"`, as in
   edit-verifier-localization-v1) so later evaluator answers
   cannot leak through Git refs or objects.
5. **One confirmation run**, executed by the independent
   reviewer from the frozen candidate + analysis plan. No
   tuning, oracle edits, or re-runs against held-out outcomes;
   a failed confirmation is reported as negative/inconclusive,
   not repaired.
6. Publish only approved, redacted results and the evidence-to-claim
   mapping. Retain private originals under the agreed retention policy.
   Retire any disclosed cases from future hidden evaluations.

## 5. Conclusion rules

- Positive, negative, or inconclusive — all three are valid
  closures with independently accepted evidence.
- Small sample is inconclusive, not positive proof.
- No superiority claim from a configured-but-unused tool,
  model-free tests, or low-powered experiments.
- Feedback goes only to the canonical Hashmarks owner
  (Hashmarks #289) for reproducible capability/presentation/cost
  deficiencies; negative candidate results are preserved and
  affected scopes are re-run, never the full campaign by default.

## 6. Freeze checklist

1. AC03 disposition recorded; AC04/AC05 qualified scopes named.
2. AC06 eligible arms/models/hosts frozen.
3. Private reserve frozen and independently reviewed before tuning.
   Verify access restrictions and the public commitment.
4. Thresholds, regression bounds, sample size and uncertainty
   method justified from pilot data and recorded in this
   document (new commit, marked FROZEN).
5. Operator budget approval for the confirmation run.

## 7. Verification performed (draft phase)

```sh
grep -rn 'held.?out\|heldout\|commit-only' benchmarks/suites/repository-intelligence/heldout-v1/ benchmarks/harness/source.py
# heldout-v1 oracle-reviews.json: digest-bound dual-reviewer precedent
# source.py/workspace.py: commit-only materialization precedent
```

No model calls, no suite, oracle or task changes in this phase.
