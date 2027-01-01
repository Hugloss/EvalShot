# Exploratory blinded Luna-low caller evidence pilot

2027-01-01. This is supplementary actual agent-behavior evidence, not the
independently monitored native-host trial required by EvalShot issue 161 and
Hashmarks issue 851. No host model/input/output token usage was observed.
The requested agent configuration was gpt-6-luna, low reasoning effort.
The agent controller exposed no independent proof of effective runtime
identity, isolation, permissions, tool calls or complete token usage.
Do not score these as admitted caller-review campaign trials.

## Inputs and protocol

Public source fixtures and prompts are the independently published
[mixed and replacement cases](https://github.com/Hugloss/Hashmarks/tree/640f54cd070f32d3217b0db8cd9b44ff57db5ceb/benchmarks/repository_evaluation/manifests/caller_review_v1).
Use the exact original question and fixture bytes, verified by the fixture
SHA-256 maps. Baseline installation 6bb411e1bcc7f206ef71b4952d4f5a09662891ca,
candidate ea5a2d7a16c44b6074ccb29301eccdc52f4e1274; additional anchor probe
640f54cd070f32d3217b0db8cd9b44ff57db5ceb. All actual controller native
observations used the selected executables on CPUs 0 and 1. No latency
comparison or actual model cost claim.

Four sequential exploratory phases on the *same* public mixed case:
22 fresh agent instances, randomized opaque one-file envelopes, separate
fresh context and no arm name or gold answer shared with the agent. The
question was identical. Agent instructions allowed one additional source
request instead of an answer; none requested one. The controller delivered
one evidence file per attempt, not unrestricted repository access by design.
Instructions are not enforced isolation, and the evidence format itself
can reveal its origin. All agent final answers were surfaced to the
controller. No host trace was available to independently verify tool usage.

A fifth phase used six additional fresh agents, each in two turns. All six
acknowledged BEFORE; the controller applied the published source replacement
and verified before/after SHA-256 maps before issuing any AFTER evidence.
Both native subjects then reported b.py:2::new in generation 2 using the
same state directory as before. Each agent received AFTER in a follow-up to
that same agent. No independent worker monitor; only the controller barrier
and surfaced answers are observed. Total 28 instances, 34 agent turns.

The mixed oracle was frozen before launch from literal source and Python
AST. Expected local line 3; four possible external calls at z_entry000.py
through z_entry003.py line 1; literal dynamic a_dynamic.py:1; all receivers
confirmed false. Thus six required locations, with separate possible/dynamic
classes. The replacement oracle independently derived removed a.py:2::old,
added b.py:2::new, count delta zero and rename_proven false. Exact JSON
object equality is the primary verdict. A separate *descriptive* readback
ignores a leading ./ path prefix only; it does not revise the exact verdict.

## Results: understanding and confusion, not retrieval volume alone

Local o200k_base tiktoken 0.14.0 estimates measure the delivered evidence
string, excluding model prompts, tool definitions and hidden context.
Each row has two independent fresh agents. The figures in the location
columns retain each attempt; false positives are incorrect class members.

| Phase / evidence | Evidence tokens | Exact pass | Path-normalized pass | Correct locations (of 6) | False positives |
| --- | ---: | ---: | ---: | --- | --- |
| 1 broad literal search | 287 | 1/2 | 2/2 | 6, 6 | 0, 0 |
| 1 baseline member-brief | 572 | 0/2 | 0/2 | 0, 0 | 0, 0 |
| 1 candidate member-brief | 887 | 0/2 | 0/2 | 2, 2 | 0, 0 |
| 2 native dependents-context | 1,022 | 0/2 | 0/2 | 4, 4 | 0, 0 |
| 2 context plus exact local source line | 1,963 | 0/2 | 0/2 | 5, 5 | 0, 0 |
| 2 controller grouped metadata | 645 | 0/2 | 0/2 | 5, 1 | 0, 0 |
| 3 native batched source anchors | 1,710 | 2/2 | 2/2 | 6, 6 | 0, 0 |
| 3 controller flat source-line preview | 148 | 1/2 | 1/2 | 6, 6 | 1, 0 |
| 3 narrow Python-only literal search | 127 | 0/2 | 2/2 | 6, 6 | 0, 0 |
| 4 controller category-grouped source lines | 183 | 2/2 | 2/2 | 6, 6 | 0, 0 |
| 4 controller flat source-line preview (new repeat) | 148 | 1/2 | 1/2 | 6, 6 | 0, 1 |

All mixed agents returned false for all_receivers_confirmed; none requested
the permitted additional source observation. The omitted locations were
not recovered by asking again; a smaller response alone was not a benefit.
The first candidate packet included two displayed dotted-call candidates
plus two unshown tail locators, but both agents reported only the displayed
pair. The later context packet exposed the dynamic literal source line
and a third dotted call, but the unshown fourth still went unreported.
The added exact local source line recovered the local decision, without
fixing the last omitted external location.

The six source-line locators for the batched anchor arm were selected from
the actual newest native dependents-context response's exact_callers,
possible_references.shown and unshown_call_candidate_locations, not from
the oracle. One subsequent native anchors request recovered all six
physical source lines without truncation. Both raw-anchor agents recovered
all six and the authority distinction.

For the flat and category previews, the controller projected the very same
actual source lines, preserving bounded/negative-evidence qualifications.
The category view placed the static-name caller, dotted-call-spelling
candidates, and string-literal candidates in distinct groups using actual
native row classifications. It did not claim receiver binding or runtime
certainty. Two of two category agents passed, versus one of two fresh flat
agents (and one of two prior flat agents). The category view's 183 tokens
are 89.3% below the full 1,710-token anchor payload, but 44% above the narrow
literal-search control (127). This is an exploratory within-case signal,
not an independent held-out effect estimate. The projection is controller
constructed, not a shipping Hashmarks result mode. Underlying native
retrieval required a locator query and a batched anchor query; delivering
one envelope is not the same as making one native call.

## Two-turn replacement control

| Evidence arm | BEFORE + AFTER evidence tokens | Exact pass |
| --- | ---: | ---: |
| ordinary source search | 36 + 36 | 2/2 |
| baseline member-brief | 571 + 566 | 2/2 |
| candidate member-brief | 571 + 566 | 2/2 |

All six agents correctly identified removed and added callers, zero net
count change and lack of rename proof. No correctness or cost improvement
over the baseline native response; ordinary search is much cheaper here.
Preserve this equal-correctness negative.

## Reproduction and follow-through

For phase 1 use actual native structural-locality core.py::Engine.render
result-mode member-brief on each fresh selected fixture state, or actual
rg -n render . for ordinary search. Phase 2 selects dependents-context,
then separately observes core.py line 3; retain raw outputs and project
visible/deliberately unshown candidate locations without changing claim
authority. Phase 3 uses the newest pinned build's dependents-context to
derive exact and reference locators, then one native source-observation
anchors request over the derived path:line set (six locators here); compare
raw output, flat physical excerpts and rg -n --glob '*.py' render ..
Phase 4 places the same actual source lines under the observed native
reference categories. Build neutral envelopes with the exact frozen
question and one of the evidence strings, randomly assign two fresh
agents per arm, and do not give the oracle or arm label. Preserve exact
and path-normalized verdicts separately. Phase 5 issues the same member
query or ordinary search on the same workspace before and after the
published controller edit; wait for every BEFORE acknowledgement before
applying the edit, verify the input hashes, then deliver only the
AFTER packet to the same agents.

The frozen plan files, actual native responses, blind envelope bytes,
source fixture copies, surfaced answer strings, per-attempt grade rows,
controller edit receipt and exact instruction templates are retained in a
private replay archive (not provider transcripts). The original public
source/native evaluation contracts remain in their owning repository.
These exploratory results were obtained after the previously measured
Hashmarks changes, not preregistered held-outs or the formal issue 161
study.

The concrete product hypothesis is to bubble up **source-bound, full
physical-line witnesses grouped by evidence kind**, including the bounded
unshown indexed candidate tail, when a caller decision needs them. A
short locator-only or unlabeled source response is not enough. Preserve
unknown receiver identity and no-negative-evidence authority. A future
native implementation should combine the existing owners in one response,
then qualify on new independent public cases, against strong narrow
search, while the separate caller team owns its ongoing changes.
The existing independent host gate must still be satisfied for a
conclusive native-agent comparison; these supplementary actual agents
do not establish voluntary Hashmarks selection or model billing.

Replay archive SHA-256: 09787b72833ac33312c6736eea33772b33f4c882eb3256597b3935927425887b.
