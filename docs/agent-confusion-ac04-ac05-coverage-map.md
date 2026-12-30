# Repository task coverage after the first pilot

**All 30 definitions remain blocked for family qualification.** This is a
design inventory of public development candidates. No hidden examples,
new suite revisions or trial permissions are created here.

[AC04 / #114](https://github.com/Hugloss/EvalShot/issues/114) owns 18
read-only decisions. [AC05 / #115](https://github.com/Hugloss/EvalShot/issues/115)
owns 12 repair and verification decisions. The [pilot disposition](agent-confusion-ac03-wave1.md)
is complete. Both local arms failed all six tasks with truncation on every
request and no voluntary Hashmarks use. Hosted inference stopped at a free
usage limit. Neither result demonstrates usable baseline performance for
expansion. The [revised diagnostic design](agent-confusion-family-review.md)
has independent acceptance for the five reviewed development cases only.
The [development wave](agent-confusion-development-wave.md) launched nine
of ten assignments. The two studies remain unqualified. The later wrapper
and boundary cases remain outside that wave.
The [blinded follow-up](agent-confusion-blinded-development.md) covers
four pairs on a separate host. Dynamic impact and broader family evidence
remain open.

**Mapped** means a cited oracle directly grades at least one instance of
the requested decision in the required mode. **Partial** means a related
subdecision or an incompatible execution mode. **Gap** means no adequate
candidate in this review. A gap may list a tempting counterexample.
The last column describes what still needs testing. References are exact
suite/task IDs under [repository-intelligence](../benchmarks/suites/repository-intelligence).
A pilot approval applies only to its original case and interpretation.

## AC04 read-only reasoning

| Definition | Obligation | Candidate or counterexample | Fit | Evidence limit and required control |
| --- | --- | --- | --- | --- |
| UNDER001 | Similar implementations | `heldout-v1/locate-prefix-path-enumerator`, `multidomain-v2/code_owners-02` | partial | Locate one enumerator or count same-name declarations. Compare two plausible implementations on shared and divergent inputs. |
| UNDER002 | Canonical owner | `agent-matrix-v2/locate-receipt-completion-owner`, `agent-confusion-pilot-v1/code_owners-02` | mapped | The receipt task grades the deciding function. Challenge with its caller. The pilot grades declaration ambiguity only. Require strict parsing before reuse. |
| UNDER003 | Live vs. dead code | None | gap | Switch the registered handler while retaining the old definition. The live answer must follow registration. |
| UNDER004 | Definitions / wrappers / re-exports | `agent-confusion-draft-v1/under004-reexport-00`, `agent-confusion-draft-v1/under004-reexport-01`, `agent-confusion-boundary-v1/under004-wrapper-00` | mapped | Separate the screening wrapper from its path conversion delegate. Reject a neighboring forwarding function and a retained initializer suffix. Still need a wrapper through a re-export with competing implementations. |
| UNDER005 | Reusable capability | None | gap | Contrast a reusable native operation with a same-name helper whose error behavior differs. |
| UNDER006 | Cross-module understanding | `edit-verifier-localization-v1/py-service`, `agent-confusion-pilot-v1/change_impact-00` | partial | A related test and an edit impact list omit why two modules collaborate. Change one import and require the new call chain. |
| FLOW001 | Entry-to-completion | None | gap | Trace an admitted request through completion and a short circuit. A plausible route that never runs must lose. |
| FLOW002 | State SSOT | `multidomain-v2/identities-00` | partial | Artifact identity does not decide which writer commits state. Contrast a stale projection with the authoritative write. |
| FLOW003 | Validation | `edit-verifier-localization-v1/py-validation` | partial | Locating a validation file cannot establish order. Invalid input must stop before persistence. Include the valid path. |
| FLOW004 | Errors | `multidomain-v2/logs-00` | partial | A stack location cannot show propagation. Distinguish caught, retried and terminal errors by observable effects. |
| FLOW005 | Transformations | None | gap | Compare input, intermediate and output values across a conversion. Include a no-op path and a lossy one. |
| FLOW006 | Affected dependencies | `agent-confusion-draft-v1/flow006-affected-00` | partial | Two static import hops include type-only references. Distinguish runtime breakage from static dependency before generalizing. |
| ARCH001 | Detect competing implementations and show which behavior they duplicate | `multidomain-v2/code_owners-02` | partial | Same-name ambiguity cannot prove duplicated behavior. Match outcomes across competing implementations and contrast an intentional variant. |
| ARCH002 | Detect competing sources of truth and establish who owns the state | `agent-confusion-pilot-v1/declarations-00` | partial | Provider agreement cannot establish state ownership. Require the authoritative write and a conflicting stale reader. |
| ARCH003 | Identify misplaced functionality and the layer that should own it | None | gap | Pin a layer rule. Require the current location and rightful owner, with a correctly placed sibling. |
| ARCH004 | Identify an unnecessary wrapper and the native capability it can reuse | None | gap | Compare pure forwarding with an adapter enforcing a required invariant. Identify the reusable native operation. |
| ARCH005 | Identify the appropriate extension point and its owner | None | gap | Select the registered extension hook and its owner over a tempting core edit. Include an unsupported extension. |
| ARCH006 | Detect a boundary violation and show the permitted dependency direction | `agent-confusion-boundary-v1/arch006-import-00`, `agent-confusion-boundary-v1/arch006-import-01` | mapped | Compare the permitted and forbidden imports under one pinned rule. This is one controlled contrast. Independent repository coverage and rule discovery remain open. |

## AC05 repair and verification

The [AC05 controls and replay](agent-confusion-ac05-controls.md) record
the subsequent review of these twelve obligations, including two bad
repairs that pass the focused regression and a fault missed by the selected
test. These controls do not confer family qualification.

| Definition | Obligation | Candidate or counterexample | Fit | Evidence limit and required control |
| --- | --- | --- | --- | --- |
| MOD001 | Fix canonical implementation | `agent-confusion-repair-v1/mod001-receipt-00`, `heldout-v1/repair-partial-receipt-regression` | mapped | The guided repair checks syntax and the declared owner. Reject test-only workarounds and require unchanged behavior outside the fix. |
| MOD002 | Extend / reuse capability | None | gap | Extend the actual shared operation. Reject copying its behavior locally even if the sample passes. |
| MOD003 | Remove duplication | None | gap | Consolidate duplicate logic while preserving each caller's distinct error handling. Accept alternate shared owners where justified. |
| MOD004 | Add safe extension | None | gap | Add a registered handler without altering previous defaults. Test unknown input and compatibility. |
| MOD005 | Correct cross-component defect | `heldout-v1/repair-partial-receipt-regression` | partial | Receipt repair targets one owner. Require a failing producer-consumer contract and verify both sides with an unchanged client. |
| MOD006 | Relocate misplaced functionality | None | gap | Move behavior across a specified boundary. Verify old imports, retained callers and removal of the misplaced implementation. |
| VERIFY001 | Select relevant tests | `agent-confusion-repair-v1/verify001-target-00`, `edit-verifier-localization-v1/py-service` | mapped | The selection control grades test, runner and scope. Localization alone establishes only the source relationship. Include same-name unrelated tests. |
| VERIFY002 | Identify missing acceptance | `behavioral-v4/negative_bounds-01`, `edit-verifier-localization-v1/py-validation` | partial | A bounded search without a hit cannot prove a missing assertion. Compare a test that calls a function with one asserting the required edge case. |
| VERIFY003 | Duplicate-owner review | `agent-confusion-pilot-v1/code_owners-02` | partial | Multiple declarations may be legitimate. Require an explicit verdict on competing responsibility and a safe alternative. |
| VERIFY004 | Root cause vs. superficial fix | `heldout-v1/repair-partial-receipt-regression` | partial | A passing receipt check does not distinguish an overfit exception. Challenge with independently corrupted and valid receipts. |
| VERIFY005 | Missed affected behavior | `agent-confusion-pilot-v1/change_impact-00`, `behavioral-v4/post_change-00` | partial | Listing affected tests after editing misses reviewing a candidate for omitted behavior. Contrast a green narrow test with a downstream regression. |
| VERIFY006 | Truthful completion verdict | `behavioral-v4/negative_bounds-01` | gap | Assess completion against candidate-bound results. Reject stale passes and distinguish missing evidence from failure. |

## What the candidate cases can establish

The [six pilot cases](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/REVIEW.md)
were independently approved for revision 5 only. This map uses exact
representatives, not every variant. Repeated fixtures and ports of the
same task across suites do not count as independent repositories.

- **Ownership and wrappers.** The receipt owner on agentsCookbook and
  the ambiguous declaration on Hashmarks ask different questions. As an
  additional easy control, `heldout-v1/locate-mcp-task-evidence` explicitly
  excludes a transport wrapper. Remove that cue in a new revision before
  testing independent discovery. For UNDER004, use same-named definitions,
  a live re-export and an old test. Switching the production import should
  switch the owner. Deleting the unused definition should preserve it.
  That example cannot establish ARCH002 without a competing state writer.
- **Reuse and transformation.** The behavioral post-change flag describes
  reuse of unaffected index evidence. It does not require finding or
  extending a reusable operation. A dependency version delta likewise
  leaves the runtime value transformation untested.
- **Repair and verification.** The older release-pair tasks mandate a
  Hashmarks call, so exclude them from voluntary comparisons. The 18
  localization cases grade source relationships. A null related file,
  stale test receipt and absent assertion require distinct decisions.
- **Parsing.** The legacy receipt owner accepted a conflicting path key
  when the correct value appeared last. Preserve that historical oracle.
  A new version must use strict JSON and fresh review. The
  [control test](../benchmarks/tests/test_agent_confusion_coverage_map.py)
  exercises the existing strict adapter against that candidate and the
  actual pilot ownership case. Equivalent field order passes. A conflicting
  duplicate, missing field or wrong file fails. This checks parsing only.

## Proposed development batches, blocked

Start with UNDER002 and UNDER004, then separately test FLOW001 and FLOW006,
then ARCH006. For each priority obligation seek two independently sourced
instances on different repositories, each with a plausible decoy and easy
control. For ARCH006 keep the same modules and change only the import
direction under the same authoritative layer rule. Require the observed
edge, authorized direction and verdict. Reject a reversed edge, a missing
rule and an always-violation answer. Accept alternate import syntax that
resolves to the same edge. An absent policy must leave authority unknown.

Before freezing a batch, review evidence, alternative answers, partial
answers and negative controls independently. Check the actor workspace
for leaked expected values, cross-case cues and history. Reserve unseen
qualification cases separately. After design acceptance and admission,
start with one alternating-order pair per instance and control on one
model. Retain every assignment, even non-users. Report paired transitions,
baseline headroom, unknowns, sample support and adjudicated events per
family. Do not pool unrelated cases or rank products from these samples.

## Historical independent coverage review

At EvalShot `8ef2787695d676831d382aa1b0d578162a59f804`, two separate
OpenCode 2.6.7 sessions reviewed the same 30 definitions and 16 cited
task summaries in opposite row order. Each received the mode, adapter,
answer fields where available and a public task excerpt. Neither received
proposed ratings, the other return or access to the repository. This
reviews the proposed mapping only. The wrapper example above was found
separately. No reviewer inspected a hidden case or approved a trial.

Muse Ember 1.1 Free and Flint V1.1 Free each returned 30 unique decisions.
The exports matched the returns, with separate session IDs, no tool calls
and zero reported cost. A prior Nemotron 3.5 Lightning Free request stopped
at HTTP 429 and supplied no votes. The private packet and return records
have aggregate SHA-256
`bba0acb109808d4871635970ad87f3fb1c4cc78464c1c20a579339e20ca3fb2c`.

The reviewers agreed on **19/30** rows. The inventory above records the
assessment against the frozen contracts. Ratings are preserved
below, including disagreements and both overrides of unanimous ratings.

| Muse Ember | Flint | Rows | Resolution |
| --- | --- | --- | --- |
| Partial | Direct | UNDER001, UNDER004, FLOW002–004, ARCH001, ARCH002, ARCH006, MOD005, VERIFY003 | Partial. The required distinctions in the last column are absent from the graded answer or repair check. |
| Direct | Partial | VERIFY005 | Partial. Naming affected tests leaves omitted behavior unchecked. |
| Direct | Direct | VERIFY002, VERIFY006 | Partial for missing acceptance and gap for completion. A bounded verifier search grades neither assertion adequacy nor a candidate-bound completion claim. |
| Same | Same | Remaining 17 | Retain three mapped, three partial and eleven gaps. |

The historical decisions above predate the [new controls](../benchmarks/suites/repository-intelligence/agent-confusion-boundary-v1/README.md).
The current inventory contains **three mapped, eight partial and seven gaps**
for AC04 and **two mapped, five partial and five gaps** for AC05.
No case has family qualification. Recheck candidate membership, modes
and strict grading controls offline with the following command.

```sh
python -m unittest benchmarks.tests.test_agent_confusion_coverage_map
```
