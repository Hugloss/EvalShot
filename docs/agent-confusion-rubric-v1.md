# Agent-confusion rubric v1 (AC01)

This historical rubric applies to the [first draft](https://github.com/Hugloss/EvalShot/tree/4175a96ee3af8bdc96d021d063463b6acbd07c30).
Use [revision 2](agent-confusion-rubric-v2.md) for new reports.

Implements the V0 ownership audit
(`docs/agent-confusion-ac01-ownership-audit.md`) as a model-free derived
report: `evalshot.agent-confusion.v1`, built by
`benchmarks/harness/agent_confusion.py` from verified result bundles via
`./benchmark agent-confusion --results <verified-bundles>`.

This rubric measures **observable mistakes in code understanding**, not
hidden reasoning, raw file-read counts, lengths, or timings. It makes no
claim about Hashmarks effectiveness: signals are never scored from
Hashmarks claims alone, and no composite score exists.

## Episode identity

An episode is anchored to a verified bundle: `trial_id`,
`definition_id`, task/agent/subject/condition IDs, `replicate_id`,
receipt SHA-256 and trace SHA-256, positioned by call `ordinal`
(first/last ordinal bounds the episode). Answer-based categories require
the trace final answer to equal `execution.agent_answer`; otherwise the
episode is `unknown`. No new ID authority is introduced.

## Statuses

| Status | Meaning |
| --- | --- |
| `signal_observed` | An owner-observable signal is present. **Not** a confirmed confusion event. |
| `no_signal_observed` | Observable trace, no signal. Not proof of no confusion. |
| `unknown` | Trace or gate input not observable (missing, unsupported, opaque, ungradeable). Never zero, never a failure. |
| `not_adjudicated` | Category needs an answer/patch/text join that the automatic pass does not perform. |
| `confirmed` | Two distinct blinded reviewers both verdict `confusion` on a `signal_observed` episode. |
| `disputed` | Reviewers disagree (`confusion` vs `not_confusion`/`ambiguous`). |
| `single_reviewer` | Only one reviewer verdict; not counted. |
| `rejected` | Reviewers verdict `not_confusion`/`ambiguous` only. |

A category is confirmed **only** through adjudication. The automatic
pass confirms nothing.

## Categories

Signal categories (automatic pass, from `trace-diagnostics.v6`):

- **redundant_exploration** — `exact_repeat_native_navigation_calls`
  from input-hash signatures only. A repeat after new evidence may be
  legitimate exploration; adjudication decides.
- **missed_dependencies** — subject-returned candidate segments with
  `no-observed-native-followup`. Answering directly from subject
  evidence may be legitimate; whether a dependency was required needs
  the oracle dependency set.

Not auto-adjudicated (reason recorded per trial in the report):

- `wrong_entity`, `wrong_owner` — structured final-answer vs
  oracle-expected join.
- `wrong_execution_flow` — oracle flow expectation plus answer join.
- `wrong_canonical_state` — final-answer state claim vs oracle.
- `redundant_or_duplicate_implementation`, `unnecessary_abstraction`,
  `unrelated_change_scope` — candidate patch evidence.
- `explicitly_corrected_false_hypothesis` — protected assistant
  text-part projection.
- `wrong_verification_target` — answer vs oracle verification-target
  join.
- `unsupported_completion` — answer vs evidence join; a `PASS` with
  `semantic_gradeable: false` is `unknown` correctness, never confusion.

## Non-errors

Legitimate exploration, parallel tool completion order, correct
uncertainty, and alternate valid answers are not errors. Navigation
and decision signals stay separate from final semantic correctness
(the single gate is `report._semantic_success`), repair, and
verification outcomes.

## Adjudication records

Schema `evalshot.agent-confusion-adjudication.v1`: episode
(`trial_id`, `category`, `first_ordinal`, `last_ordinal`), `reviewer_id`,
`blinded: true`, `verdict` (`confusion` / `not_confusion` /
`ambiguous`), and sorted unique `evidence_ordinals` within the episode.
Strict parsing rejects duplicate JSON keys, non-finite numbers, unknown
categories, duplicate reviewer verdicts per episode, and adjudications
targeting non-signal or unknown episodes. Calibration (disagreement
rates on a bounded blinded sample) must be recorded before any metric
threshold is frozen; that human step remains a gate before AC02
thresholds or AC03 interpretation.

## Denominators

Per category: `observable_denominator` counts trials in
`signal_observed` / `no_signal_observed` / adjudicated states;
`unknown_trials` and `not_adjudicated_trials` are reported separately.
Scope is OpenCode-export traces only; other trace states are unknown,
not zero. No aggregate hides per-category regressions.

## Calibration tooling

`benchmarks/harness/confusion_calibration.py` /
`./benchmark agent-confusion-calibration` builds blinded packets
(treatment, agent and outcome hidden; order reversed per reviewer)
from verified bundles and scores two-reviewer agreement
(`agree_confusion`, `agree_not_confusion`, `disagree`,
`ambiguous_involved`, `incomplete`). It never fabricates verdicts.
Run it once real campaign traces exist; until then there is nothing
to calibrate on.

## V1 verification

Deterministic fixture tests in `benchmarks/tests/test_agent_confusion.py`
cover positive, negative, ambiguous (disputed), repeated-event and
incomplete-trace controls, duplicate-event handling, false-precision
guards (ungradeable PASS, opaque/missing traces), and adjudication
strictness. No live campaign is required for this gate.
