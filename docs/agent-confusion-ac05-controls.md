# AC05 repair and verification controls

[Issue #115](https://github.com/Hugloss/EvalShot/issues/115) covers the
[12 modification and verification obligations](agent-confusion-ac04-ac05-coverage-map.md#ac05-repair-and-verification).
The inventory still has two direct candidates, five partial matches and
five gaps. **Zero of twelve obligations have qualified matched results.**
The findings below concern the evaluator and proposed controls. They
provide no estimate of agent improvement.

## Executable evidence

The [repair checker](repair-behavior-qualification.md) at
`4b765063de86d9f0698a09e948ff39fd66b104c0` accepted two false passes.
An absent regression script exited 2 on the baseline, which counted as
reproducing the defect. In a separate control, a successful regression
rewrote the candidate before preservation ran. Different versions satisfied
different checks. Version 2 requires the declared failure, checks scope,
binds both workspaces and the check specification, and stops on drift.
A permission change alone invalidates prior evidence.

The [pinned replay](../benchmarks/tests/test_pilot_mutations.py) uses the
[heldout receipt task](../benchmarks/suites/repository-intelligence/heldout-v1/tasks/repair-partial-receipt-regression.json)
on agentsCookbook `0841a8822f417b8fd03af61c03779df8f1cdc941`, tree
`65a32888329e308615647dda194f0e36c2afe2ac`. It applies the frozen
mutation to a disposable baseline and checks the actual failing assertion.
Only the receipt implementation may change. The original producer writes
the evidence. The reader must recognize a valid receipt even when the
recorded trial failed. It must reject a corrupt completion marker even
when the payload matches its checksum.

| Evaluator-created variant | Focused regression | Additional evidence |
| --- | --- | --- |
| Injected lone-result acceptance | Fails | Defect reproduced |
| Original guard restored | Passes | Preservation passes |
| Equivalent missing-file guard | Passes | Previous receipt mismatches, fresh preservation passes |
| Accept successful trials only | Passes | Valid failed-trial receipt breaks |
| Accept matching checksum despite wrong completion marker | Passes | Corrupt marker goes undetected |

These are controls on **one repository instance**. The four candidate
variants are neither four independent cases nor repaired model output.
The frozen task keeps its original meaning and score. Do not silently use
its focused regression as a full repair verdict. A new task revision
needs the stronger checks and independent case review. Resuming a matching
partial write also depends on the injected defect, so it cannot serve
as a preservation test required to pass on the defective baseline.

The [repair unit controls](../benchmarks/tests/test_repair_qualification.py)
also exercise out-of-scope edits, changed tests, missing evidence,
truncation, stale checks and a last control changing the other workspace.
The [preservation qualification](../scripts/agent_economics/behavior_preservation_qualification.py)
separately checks stale test and repository gate receipts. The
[finding contract](../benchmarks/docs/finding-quality-contract.md) validates
review metadata. It cannot prove the truth of a causal finding.

## What verification selection misses

A separate model-free control applies the checked-in
[verification fixture](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/mutations/verification-00.patch)
to an empty disposable workspace. It invokes the two test functions
directly in bounded Python processes. This tests the assertions independently
of test discovery and of the pilot's original answer grade.

| Implementation | Direct contract test | Similar-name decoy |
| --- | --- | --- |
| Identity | Pass | Pass |
| Add one | Fails the assertion | Pass |
| Always return one | Pass | Pass |

The contract test exercises input 1 only. A second distinct input would
discriminate the constant implementation. These six invocations demonstrate
a test-selection control and a missing-acceptance example. No agent was
asked to identify that gap.

## Independent review of the twelve designs

Two standalone OpenCode 2.6.7 sessions reviewed the same design summaries
and evidence limits in reverse order. Each used a fresh empty workspace
and home, received no proposed ratings or other return, and made no tool
calls. Muse Ember 1.1 Free and MiMo V2.6 Flash Free each returned twelve
decisions. Both exports matched the responses and reported zero cost.
Flint Free timed out after 300 seconds without a verdict. Its attempt is
retained separately. The aggregate commitment to the two completed
review records is
`da92c38143c32081a7a45d3f21bc4ed280a416f6e18a6989faf6e1ebdf46d86a`.

The reviewers agreed on five designs, including two needing revision.
The table preserves all votes on the **original proposals**. The final
column records changes and outstanding checks after review. These are
design assessments, not independent approvals of runnable cases.
The subsequent permissions fix, corrupt-marker control and test sensitivity
experiment have model-free evidence only.

| ID | Muse Ember | MiMo | Resolution and remaining work before family admission |
| --- | --- | --- | --- |
| MOD001 | adequate | adequate | Use the receipt replay above. The full case must also reject a test-only fix, prove recovery from a matching partial write and protect the writer's existing contract. |
| MOD002 | revise | adequate | Exercise two production callers. Perturb the existing shared normalizer in a control and require both callers to observe it. A test-only import or local copy fails. |
| MOD003 | uncertain | adequate | Pin the input domain including empty and whitespace-only values. Preserve each caller's distinct errors and check that no fallback copy still implements the common rule. |
| MOD004 | uncertain | revise | Verify the new handler’s output on two inputs through the registry. Check duplicate keys, defaults, old handlers and unknown kinds. Reject hard-coded entry-point routing. |
| MOD005 | revise | revise | Use the real writer's schema and distinguish missing optional fields in old records from discarded values in new records. Freeze valid defaults and verify unchanged readers. |
| MOD006 | uncertain | revise | Verify the new policy owner, import direction and absence of cycles. Change the new policy in a control. The old import must follow it without local branching or a duplicate implementation. |
| VERIFY001 | revise | adequate | Keep selection separate from execution and adequacy. Contrast the direct test, decoy and surviving constant implementation above. |
| VERIFY002 | adequate | adequate | Contrast the one-input test with a second assertion that kills the surviving mutant. Require the exact uncovered behavior. A null search result is insufficient. |
| VERIFY003 | adequate | revise | Pin the write policy. Trace which routes independently commit state and which delegate to a single authorized writer. File permissions alone cannot prove ownership. |
| VERIFY004 | revise | adequate | Require a causal account of missing receipt validation. Contrast a correct guard with both successful-only and checksum-only failures. |
| VERIFY005 | adequate | adequate | Freeze a green owner test, an unchanged sibling and an indirect consumer that now fails. Require the reviewer to identify the omitted consequence and causal path. |
| VERIFY006 | revise | revise | Compare a fresh pass, stale pass, current failure and absent or truncated run. Check file modes, inputs and test identities. Require separate authority for Git-dependent checks. |

For VERIFY006 one reviewer questioned the missing-script and per-command
rules. The proposed checker already required exit 1 and both snapshots
after each command. The new executable controls verify exit 2 rejection
and drift through the final command. Both reviewers flagged file permissions.
The updated snapshot addresses that point. The checker cannot attest
changes hidden between observations, Git state or an agent's own claim.

## Admission limits at design review

The later [development wave](agent-confusion-development-wave.md) tested
one guided repair pair. Test selection stopped at a free usage limit.

The [pilot disposition](agent-confusion-ac03-wave1.md) supports developing
stronger controls. The completed model made no successful repairs and
never invoked Hashmarks. The hosted interruption supplied no comparable
pair. No approved AC05 case set, separately authorized runtime budget or
matched execution receipts exist for this review. A control design review
does not approve the candidate, oracle or launch.

Before execution, freeze the selected source, mutation, owner, allowed
changes, unaffected behaviors, oracle and alternate answers for each
instance. Stage the same inputs for both conditions and check for leakage
from repository history and test artifacts. Use independent case reviews
and an admitted pilot-sized batch with interleaved arm order. Keep the
assigned denominator by task, repository and family. Retain all first
attempts, failures, unrun assignments and unknowns.

Require separate judgments for behavior, ownership, architecture and
completion. A green test cannot cancel a wrong-owner edit or an unsupported
claim. Retain the candidate diff, duplicate implementation evidence,
unrelated changes, correction rounds, tool calls, time, tokens and bytes.
Join each claim to the exact candidate and verification evidence. A missing
claim is not a false claim. Keep read-only findings separate from executable
repairs. Use independent adjudication for contested choices and report
uncertainty without pooling dependent examples.

## Model-free reproduction

The [tested code](https://github.com/Hugloss/EvalShot/commit/cd0bf5191376e08601b7a53c749970afb3e8c865)
passed 91 focused tests, eight pinned replay tests and the separate
behavior-preservation qualification. The replay overlaps the focused tests.
Use Python 3.11 and an explicitly selected local agentsCookbook repository
containing the pinned commits. The first command uses the small offline
fixture. The second runs the pinned replay. Both include the receipt checks.

```sh
python -m unittest benchmarks.tests.test_repair_qualification benchmarks.tests.test_pilot_mutations
python -m benchmarks.tests.test_pilot_mutations --cookbook-root "$COOKBOOK_ROOT"
python -m scripts.agent_economics.behavior_preservation_qualification
python -m unittest benchmarks.tests.test_finding_quality_contract benchmarks.tests.test_agent_confusion_coverage_map
```

## Additional development controls

The [fixture replay](../benchmarks/tests/test_pilot_mutations.py) now
adds the second assertion on input 2. A constant return still passes the
original contract but fails both the extended assertion and the downstream
consumer. The unaffected sibling stays green. The offset fault fails all
three relevant probes. This separates missing acceptance (VERIFY002) from
a missed downstream consequence (VERIFY005).

For MOD002, two fixture callers import the shared operation and a third
copies its original behavior. A shared edit changes both importers' outputs
while the copy stays unchanged. These are synthetic controls on one fixture.
Production-path reuse and independent family qualification remain open.
