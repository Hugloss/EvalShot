# Observable agent confusion, revision 3

Use this diagnostic to identify a specific decision for independent review.
A wrong final answer, a repeated call or a failed repair alone cannot
establish how an agent reached its decision. Keep the original grade,
repair outcome and verification evidence separate.

Revision 3 adds native final-answer evidence and preserves ambiguous
reviews. [Revision 2](agent-confusion-rubric-v2.md) and its original
[implementation](https://github.com/Hugloss/EvalShot/tree/a31d6f25406f62b634503b33868c62dee69a2092)
remain the references for earlier reports. Do not reuse earlier verdicts.
This revision changes no task, oracle, execution identity or recorded grade.

## Evidence and decisions

The existing bundle verifier checks artifact integrity. For a final answer,
require a sealed native outcome, completed terminal, supported telemetry,
exact agreement between the native final text and the receipt, a pinned
source commit and tree, and a valid independent oracle field. Use the
existing repository-location normalization and scoring policies. Withhold
the answer, expected value and prompt from the report. Record digests of
the task, oracle, answer, trace and receipt. Preserve the canonical
pair input identity for sealed native trials. A matching identity alone
does not qualify a pair.

The pilot checks that its canonical score and confusion report use the
same receipt digest for each trial. If a receipt changes between reads,
the score is withheld. A repeated or contradictory field verdict is
unknown. An explicitly ungradeable answer has unknown semantic correctness
even when the command reported a failed task.

Codex JSONL supports the answer path. OpenCode exports support both
answer and navigation evidence. A category without an applicable
projection stays `not_adjudicated`. A supported observation with missing
or unusable evidence stays `unknown`. Only compare like evidence within
the same task, oracle and observable scope.

| Category | Required observation for an affirmative review | Control or reason to withhold judgment |
| --- | --- | --- |
| Wrong entity | The selected symbol resolves to a different entity from the task's target. | Accept an authorized alias or normalized qualification. |
| Wrong owner | The agent assigns responsibility to a decoy path or owner. | A valid alternate implementation or explicit uncertainty can be correct. |
| Wrong execution flow | An explicit route claim conflicts with the source path under the selected configuration. | Completion order of parallel tools does not establish execution flow. |
| Wrong canonical state | A stated winner, freshness or uniqueness claim exceeds the available authority. | Preserve correct uncertainty after a bounded search. |
| Redundant or duplicate implementation | A candidate duplicates an existing applicable implementation with the same responsibility. | Check differences in required behavior and applicable boundaries. |
| Unnecessary abstraction | A new layer demonstrably violates the task's design or ownership constraint. | A style preference cannot establish a violation. |
| Unrelated change scope | A candidate-bound diff shows edits unrelated to the requested behavior. | Separate necessary dependencies, allowed caches and prior workspace changes. |
| Missed dependencies | The declared impact set omits a required consumer established independently. | A different order or an answer supported directly by returned evidence can explain a signal. |
| Redundant exploration | An explicit mistaken decision causes unnecessary repetition of an observation. | New evidence, file changes, retries after errors and parallel work can justify repeats. |
| Explicitly corrected false hypothesis | Ordered, visible statements establish an incorrect claim and its later withdrawal. | A tentative question or private reasoning is insufficient. |
| Wrong verification target | The proposed test or target contradicts a reviewed source relationship. | A localization answer cannot establish that a test ran. |
| Unsupported completion | An explicit completion claim contradicts independently verified candidate or test evidence. | Silence, missing telemetry or an incomplete process cannot prove such a claim. |

## Coverage and limits

The automated pass nominates six categories for review.

- Repository-location and code-owner fields support entity and owner
  checks. The edit/verifier oracle separates first-edit and test proposals.
- The behavioral and pilot field rubrics support owner, state, impact and
  verification checks. Missing fields are unknown. For change impact,
  the explicit answer field takes precedence over navigation.
- Navigation uses exact input repeats and candidate segments without
  observed follow-up. Subject-only evidence cannot establish a required
  dependency. A bare arm has no comparable candidate segment.

The other six categories require additional source, statement, candidate
or execution evidence. They have no automatic confirmation path.
In particular, no rule interprets length, time, tool preference or a
Hashmarks assertion as proof of confusion.

## Review and publication

Run these commands against a private results directory. Keep the reviewer
returns and redacted excerpts outside tracked source.

```sh
./benchmark agent-confusion --results "$RESULTS"
./benchmark agent-confusion-calibration --results "$RESULTS" \
  --max-episodes 12 --reviewer reviewer-a --reviewer reviewer-b
./benchmark agent-confusion-calibration --results "$RESULTS" \
  --max-episodes 12 --reviewer reviewer-a --reviewer reviewer-b \
  --adjudications "$RETURNS"
./benchmark agent-confusion --results "$RESULTS" --adjudications "$RETURNS"
```

The packet supplies coordinates only. Separately prepare the minimum
redacted task, event and source evidence each reviewer needs. Check for
treatment cues and prior exposure. Give each reviewer only their packet,
withhold the other return and expected labels, and retain independent
identity and custody records. Do not send private evidence to a provider
without explicit authorization.

Each item has an `episode` and ordered `evidence_ordinals`. A `tool-call`
episode covers all relevant call ordinals for one trial and category.
A `final-answer` episode uses ordinal 1 in its own coordinate space.
Return a JSON array with those fields unchanged plus `schema` equal to
`evalshot.agent-confusion-adjudication.v3`, `reviewer_id`, `blinded` set
to true, and `verdict` equal to `confusion`, `not_confusion` or `ambiguous`.

Two affirmative reviews confirm a unit within the report. Two negative
reviews reject it. Conflicting definitive reviews remain disputed.
Any ambiguous vote in a completed pair remains ambiguous. An empty
sample or a missing vote leaves calibration incomplete. Completion
checks coverage only. Independently verify reviewer separation and
record disagreements before freezing any metric. Keep synthetic
controls separate from native calibration.

The pilot's versioned derived score includes the unadjudicated
`agent_confusion` report for exactly its selected definitions. The
existing report-set manifest binds the score bytes. Preserve reviewed
projections separately. Report trial counts, observable coverage by
evidence basis, event counts and unknown coverage per category. A null
signal total means no eligible observation. There is no composite score
or empirical claim.
