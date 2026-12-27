# Agent-confusion measurement — AC01 V0 ownership audit

Status: **V0 only.** This audit maps the twelve confusion categories from
issue #111 onto existing EvalShot owners. It defines no rubric, score, or
metric, and runs no live campaign. Implementation (V1) starts only after the
design decisions in §6 are accepted.

Base: `origin/main` at `4c6948b` (PR #120). Branch:
`ac01/confusion-ownership-audit`.

## 1. Owners inspected

| Owner | What it proves | Schema / identity | Limits found |
| --- | --- | --- | --- |
| `benchmarks/harness/receipt.py` | A trial receipt is complete and immutable (`result.json` + SHA-256 + `completion.json`) | Receipt SHA-256 | Storage only; no semantic fields. |
| `benchmarks/harness/report.py` | Paired assistance, subject adoption, stability, and semantic outcome from sealed receipts | `agents-cookbook-benchmark-report` v23 | `_semantic_success()` resolves one grade from `scoring.oracle_grade` (`valid`, `semantic_gradeable`, `semantic_success`/`passed`) or the legacy `PASS` fallback. No answer-vs-expected structure, no patch-scope projection. |
| `benchmarks/harness/trace_diagnostics.py` | Ordered, per-call trace facts from verified bundles | `agents-cookbook-trace-diagnostics.v6` | `_opencode_calls()` projects `ordinal`, `tool`, `tool_class`, `status`, `failure`, `subject_call`, `input_sha256`, `input_fields`, `path_attempted`, `evidence_followup`, `repository_evidence`, `hashmarks_evidence`, `result_bytes`, and `routing_observability` (`expanded`/`opaque`). `execute` metadata calls have `input_sha256: null` and `inputs-unavailable` follow-ups. Only `last_assistant_text_present` (boolean) is projected from assistant text. `evidence_to_action` is explicitly `oracle_relative: false`, `correctness_joined: false`. |
| `benchmarks/harness/trace_diagnostics.py` (`build_normalized_navigation`) | Required-path discovery, duplicate reads, repeated queries for one supplied trace + retrieval evidence | `evalshot.normalized-navigation.v1` | Input hashes bind supplied bytes only; cannot authenticate the original run or qualify performance. Counts describe observed events only. |
| `benchmarks/harness/availability_study.py` | Assigned-denominator availability: exposure, start, return, completion, unknown bounds | `evalshot.native-availability-study.v2` | `inspect_native_trace()` joins the trace final answer to `execution.agent_answer` and then **strips `final_answer` from the output** — answer content is observable at study time but deliberately not projected. `turn.failed`/`error` invalidates complete-telemetry qualification. Descriptive only; no significance or causal attribution. |
| `benchmarks/tool_routing.py`, `tool_routing_trace.py` | Host-neutral tool classification, first-discovery / subject-timing, catalog admission | `agents-cookbook-tool-routing-trace-score.v1` | Classifies calls; does not judge whether a chosen entity/owner/flow was correct. |
| `benchmarks/harness/decision_evidence.py` | Assistance funnel / decision summaries | `agents-cookbook-benchmark-decision-evidence.v8` | Funnel stages, not confusion categories. |
| `benchmarks/harness/oracle_reviews.py`, `oracle_review_runner.py`, `admission.py` | Independent oracle review evidence and trial admission (source, agent, oracle authority) | `agents-cookbook-oracle-reviews.v1` | Oracle review adjudicates task/oracle truth, not trial-by-trial confusion. No reviewer-adjudication record exists for confusion episodes. |
| `benchmarks/harness/derived_report_set.py` | Hash-bound publication and verification of derived reports | Manifest + artifact receipts | The correct publication path for a new derived report; do not mutate report v23 in place. |
| Suites: `behavioral-v4` (32 tasks / 192 trials), `edit-verifier-localization-v1` (18 tasks / 108 trials, revision 3), `heldout-v1` (15 tasks / 216 trials) | Frozen tasks with command oracles; tasks pin `repository.commit`/`tree`, mutation SHA-256, and `oracle.configuration` | Suite experiment identity | `edit-verifier-localization-v1` measures a *proposed* edit/test location, not an actual edit or executed test. `heldout-v1` has a documented bare-agent ceiling (Hashmarks #289 / agentsCookbook #136). Task `oracle.configuration.expected` is only consumed for Hashmarks `task_evidence` in trace diagnostics. |

## 2. Episode identity (V1 must reuse, not invent)

A confusion episode is anchored to a verified bundle, not to a new ID
authority:

- Bundle identity: `trial_id`, `definition_id`, `task.id`,
  `execution.replicate_id`, condition/agent/subject IDs, receipt SHA-256,
  and `agent_trace` path + SHA-256 (as in `build_trace_diagnostics`).
- Position: call `ordinal` (from `_opencode_calls`) or native event order
  (from `inspect_native_trace`), with first/last ordinal bounding the
  episode.
- Answer join: `execution.agent_answer` must equal the trace final answer
  (the `native-answer-receipt-join-unproven` rule in `availability_study.py`)
  before any answer-based category is classified; otherwise the episode is
  `UNKNOWN`, not an error.

## 3. Category observability

Verdicts: **observable** = derivable from existing derived outputs;
**partial** = observable only after the §6 joins plus reviewer adjudication;
**not observable** = requires evidence no current owner projects.

| # | Category | Verdict | Basis / gap |
| --- | --- | --- | --- |
| 1 | Wrong entity | Partial | Needs structured final-answer vs. oracle-expected comparison. Only `hashmarks_evidence` currently reads `oracle.configuration.expected`; `evidence_to_action` is `correctness_joined: false`. |
| 2 | Wrong owner | Partial | Same as #1, plus for edit tasks a patch-scope projection (see #7). `edit-verifier-localization-v1` covers *proposed* location only. |
| 3 | Wrong execution flow | Partial | Call order is observable; flow *correctness* needs an oracle flow expectation plus answer join. No current owner projects expected flows. |
| 4 | Wrong canonical state | Partial | Fresh/stale fixtures exist (`behavioral-v4/freshness`), but the agent's state claim lives only in the final answer, which is not projected. |
| 5 | Redundant / duplicate implementation | Not observable | No patch-diff projection exists in report or trace diagnostics. Requires candidate-patch evidence (AC05 scope). |
| 6 | Unnecessary abstraction | Not observable | Same as #5: patch plus reviewer judgement, not trace counts. |
| 7 | Unrelated change scope | Partial | Needs agent patch `changed_paths` vs. task allowed scope. `admission.py` tracks `changed_paths` for subject `post_change`, not for agent patches. |
| 8 | Missed dependencies | Partial | Unresolved `evidence_to_action` segments and navigation gaps are observable; whether a dependency was *required* needs the oracle dependency set. |
| 9 | Redundant exploration | Observable (with guards) | `exact_repeat_native_navigation_calls`, duplicate reads and repeated queries in normalized navigation. Guards: re-read after new evidence, parallel completion order, and `execute`-metadata `inputs-unavailable` calls stay `UNKNOWN`. Never infer from length or timing. |
| 10 | Explicitly corrected false hypotheses | Partial | Hypothesis statements are in assistant text parts; only `last_assistant_text_present` (boolean) is projected. Needs a protected, hash-bound text-part projection plus reviewer adjudication. |
| 11 | Wrong verification target | Observable / partial | Proposed test location is directly graded in `edit-verifier-localization-v1` and `behavioral-v4/verification`. Actual test *execution/selection* in edit trials still needs candidate-bound evidence (AC05). |
| 12 | Unsupported completion | Observable (with guards) | `status` + `_semantic_success()` gate plus terminal-failure causes; "unsupported" additionally requires answer-vs-evidence comparison (#1 basis). A `PASS` with `semantic_gradeable: false` is unknown correctness, never a confusion event. |

## 4. Non-errors and UNKNOWN rules (already enforced by owners)

- Legitimate exploration, parallel tool completion order, correct
  uncertainty and alternate valid answers are not errors; categories #9/#10
  must be adjudicated against the ordered evidence, not call counts.
- Missing, malformed, unfinished, unsupported or opaque traces
  (`trace_state: missing` / `unsupported-format`, `routing_observability:
  opaque`, `inputs-unavailable`) yield `UNKNOWN` for the affected
  category — never zero, never a failure.
- Navigation/decision errors stay separate from final semantic
  correctness, repair and verification outcomes (`_semantic_success` is
  the single correctness gate; trace diagnostics never re-grade).
- No Hashmarks-claim-only scoring: subject evidence is one input; the
  oracle and the answer join decide correctness.

## 5. Overlap inventory (extend, do not duplicate)

Already measuring neighbouring signals: normalized navigation (discovery /
duplicates), `search_efficiency` and `evidence_to_action` (follow-ups,
exact repeats), the availability funnel (exposure → start → return),
`subject_adoption` / `paired_assistance` in report v23, the tool-routing
trace score, `decision_evidence` v8, edit-verifier report v3, and the
Hashmarks dogfood tests (`benchmarks/tests/test_hashmarks_*.py`).
AC01 adds a *confusion-specific classification layer* on top of these;
it must not add a second trace parser, grader, or runtime configuration.

## 6. Design decisions required before V1

1. **New derived report, not a v23 change.** Publish confusion results as a
   separate versioned schema (e.g. `evalshot.agent-confusion.v1`) built
   from verified bundles and published through `derived_report_set`.
   Historical receipts and report v23 interpretations stay untouched.
2. **Protected answer join.** Follow `availability_study.py`: verify the
   trace final answer against `execution.agent_answer`, project only a
   hash + reviewer-facing evidence, and strip raw answer text from the
   public derived report. Decide the same treatment for intermediate
   text parts needed by category #10.
3. **Oracle-expectation projection.** Decide, per task family, which
   `oracle.configuration` fields become a structured expectation
   (entity, owner, flow, state, dependency set, allowed scope) readable
   without executing the oracle or leaking hidden answers into prompts.
4. **Patch projection (edit trials).** Decide where candidate
   `changed_paths` / diff identity comes from for categories #5–#7 —
   only from verified bundle artifacts, never re-executed.
5. **Reviewer adjudication record.** Reuse the strictness of
   `oracle_reviews.py` (schema, verdict, unique-object, non-finite
   rejection) for a confusion-review record; two independent blinded
   reviewers, disagreement and calibration recorded before thresholds
   are fixed. Reviewer independence/identity is an open owner decision.
6. **Denominators.** Per-category denominators are *observable* episodes
   only; report unknown coverage alongside every count, and no composite
   score that hides per-category regressions.

## 7. V1 status

Implemented on this branch (model-free core, no thresholds frozen):

1. Rubric document: `docs/agent-confusion-rubric-v1.md`.
2. Deterministic fixtures: `benchmarks/tests/test_agent_confusion.py`
   (positive, negative, ambiguous/disputed, repeated-event and
   incomplete-trace controls, duplicate-event and false-precision
   guards).
3. Derived report: `benchmarks/harness/agent_confusion.py` +
   `./benchmark agent-confusion`; consumers trace diagnostics and
   report v23 unchanged.
4. **Remaining gate:** blinded dual-review calibration on a bounded
   real sample by two independent reviewers; freeze metric thresholds
   only after disagreement is recorded. Until then, the automatic pass
   confirms no confusion event and AC02/AC03 must not interpret signals
   as measured confusion rates.

## 8. Verification performed (V0)

```sh
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/behavioral-v4
# tasks=32, trials=192
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/edit-verifier-localization-v1
# tasks=18, trials=108
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/heldout-v1
# tasks=15, trials=216
uv run --no-project python -m unittest \
  benchmarks.tests.test_availability_study \
  benchmarks.tests.test_normalized_navigation \
  benchmarks.tests.test_tool_routing_trace \
  benchmarks.tests.test_decision_evidence \
  benchmarks.tests.test_edit_verifier_localization \
  benchmarks.tests.test_edit_verifier_localization_report
# Ran 82 tests — OK
uv run --no-project python -m unittest \
  benchmarks.tests.test_trace_and_tool_probe \
  benchmarks.tests.test_behavioral_v4_benchmark
# Ran 33 tests — OK
```

No model calls, no suite or oracle changes, no new code in V0.
