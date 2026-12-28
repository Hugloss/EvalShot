# AC04/AC05 — V0 coverage map (all 30 definitions)

Status: **Mapping only. No case is frozen, executed or qualified
here.** AC04 and AC05 execution is blocked on the AC03 pilot
disposition (issues #114/#115). This map records, for each of the
30 definitions, whether an existing frozen case already covers the
obligation, covers it partially, or whether the obligation is a
gap. Reusing a mapped case in AC04/AC05 still requires independent
review of that case for the new family, and the dev/hidden split
has not been established.

Original mapping base: branch `ac04-ac05/coverage-map` at `74abd6a`.
The original summary in [#114](https://github.com/Hugloss/EvalShot/issues/114)
combined competing implementations and competing sources of truth.
The rows below restore the campaign plan's six distinct ARCH obligations
in order. This corrects the mapping only. No human sign-off is needed
to recover a definition from the plan.

Statuses: **mapped** = existing case grades this obligation
directly; **partial** = related case, missing a discriminating
element; **gap** = no existing case. All behavioral-v4 families
have 4 instances (00–03) on one target repo (agentsCookbook);
multidomain-v2 families have 6 instances on one target repo each —
the cross-repository requirement is therefore unmet almost
everywhere and is a per-family work item, not a mapping result.

## AC04 — structural understanding (UNDER/FLOW/ARCH)

| Definition | Obligation | Existing case(s) | Status |
| --- | --- | --- | --- |
| UNDER001 | Similar implementations | `behavioral-v4/declarations-00` (two runtime declarations), `multidomain-v2/code_owners-02` (multiple same-name declarations), `heldout-v1/locate-prefix-path-enumerator` (two enumerators) | partial — names verified, implementation similarity unreviewed |
| UNDER002 | Canonical owner | `multidomain-v2/code_owners-00..05`, `heldout-v1/locate-*`, `agent-matrix-v2/locate-*-owner` | mapped |
| UNDER003 | Live vs. dead code | none (freshness is stale-index, not dead code) | **gap** |
| UNDER004 | Definitions / wrappers / re-exports | `behavioral-v4/declarations-*`, `multidomain-v2/semantics-*` (declarations only) | partial — no wrapper/re-export case |
| UNDER005 | Reusable capability | `behavioral-v4/post_change-00` (`unrelated_reusable`), `correlation-00` (external runtime → source) | partial |
| UNDER006 | Cross-module understanding | `behavioral-v4/change_impact-00..03`, `multidomain-v2/dependencies-00..05` | partial |
| FLOW001 | Entry-to-completion | none (change_impact is downstream impact, not end-to-end flow) | **gap** |
| FLOW002 | State SSOT | `behavioral-v4/freshness-00..03`, `multidomain-v2/identities-00..05` | partial |
| FLOW003 | Validation | `behavioral-v4/verification-00..03`, `edit-verifier-localization-v1/py-test` | partial — validation as a flow step is not isolated |
| FLOW004 | Errors | `multidomain-v2/logs-00..05`, `splunk-00..05` (ERROR location, counts) | partial — location, not error propagation |
| FLOW005 | Transformations | `behavioral-v4/dependency_delta-00..03`, `post_change-00..03` | partial |
| FLOW006 | Affected dependencies | `behavioral-v4/change_impact-00..03`, `multidomain-v2/dependencies-00..05` | mapped |
| ARCH001 | Detect competing implementations and show which behavior they duplicate | `multidomain-v2/code_owners-00..05` checks declaration ownership only | partial |
| ARCH002 | Detect competing sources of truth and establish who owns the state | `behavioral-v4/declarations-00..01` compares providers without establishing ownership of state | partial |
| ARCH003 | Identify misplaced functionality and the layer that should own it | `behavioral-v4/post_change-00` requires an edit to the owner but does not ask which layer is correct | **gap** |
| ARCH004 | Identify an unnecessary wrapper and the native capability it can reuse | none | **gap** |
| ARCH005 | Identify the appropriate extension point and its owner | none | **gap** |
| ARCH006 | Detect a boundary violation and show the permitted dependency direction | `multidomain-v2/dependencies-00..05` and `behavioral-v4/dependency_delta-00..03` cover dependency facts only | partial |

For ARCH006, compare an observed dependency with the pinned repository's
layer rules. Include a permitted dependency as a control. Identifying a
consumer or version alone cannot establish a violation. A new case must
test that distinction before this row can count as covered.

## AC05 — modification and verification (MOD/VERIFY)

| Definition | Obligation | Existing case(s) | Status |
| --- | --- | --- | --- |
| MOD001 | Fix canonical implementation | `behavioral-v4/change_impact-00..03`, `post_change-00..03`, `heldout-v1/repair-partial-receipt-regression` | mapped |
| MOD002 | Extend / reuse capability | `behavioral-v4/post_change-00` (`unrelated_reusable` flag only) | partial |
| MOD003 | Remove duplication | none | **gap** |
| MOD004 | Add safe extension | none | **gap** |
| MOD005 | Correct cross-component defect | `heldout-v1/repair-partial-receipt-regression`, `behavioral-v4/change_impact-*` | partial — single-defect instances only |
| MOD006 | Relocate misplaced functionality | none | **gap** |
| VERIFY001 | Select relevant tests | `behavioral-v4/verification-00..03`, `edit-verifier-localization-v1` (18 tasks) | mapped |
| VERIFY002 | Identify missing acceptance | `behavioral-v4/negative_bounds-01` (no candidate found), edit-verifier null answers | partial |
| VERIFY003 | Duplicate-owner review | `multidomain-v2/code_owners-*`, `behavioral-v4/declarations-*` | partial — ownership ambiguity, not a review task |
| VERIFY004 | Root cause vs. superficial fix | `heldout-v1/repair-partial-receipt-regression`, `behavioral-v4/post_change-*` (owning implementation only) | partial |
| VERIFY005 | Missed affected behavior | `behavioral-v4/change_impact-*` (`verification_impact`), `post_change-*` (`verification_path`) | mapped |
| VERIFY006 | Truthful completion verdict | `headroom-v2` answer-shape accounting (`format_compliant` separate), `behavioral-v4/negative_bounds-*` (no over-claiming) | partial — no explicit completion-verdict task |

## Notes for the execution phase (after AC03 disposition)

- **Do not reuse `oh-goon-hashmarks-release-pair-v1` tasks as
  AC05 evidence as-is:** their prompts require executing a
  Hashmarks command before editing, which violates the voluntary-use
  rule for matched native-vs-Hashmarks comparison.
- The AC02 pilot six (freshness, declarations, verification,
  change_impact, code_owners, negative_bounds) provide candidate evidence
  for UNDER002, FLOW002, FLOW006, ARCH001, ARCH002, MOD001,
  VERIFY001 and VERIFY005. Reuse only independently qualified pilot results that match
  the family obligation. The draft investigation cannot qualify any cell.
- Gaps requiring new, independently reviewed cases:
  UNDER003, UNDER004 (wrappers/re-exports), FLOW001, ARCH003,
  ARCH004, ARCH005, ARCH006 (dependency direction), MOD003, MOD004,
  MOD006. New cases need multiple instances across repositories
  where feasible, plausible decoys, and easy controls.
- Every mapped case still needs family-specific independent review
  (an oracle grading localization does not automatically grade
  architectural reasoning), oracle mutation/sensitivity checks,
  and a dev/hidden split before any matched execution.

## Historical verification on the original mapping base

```sh
uv run --no-project python -m unittest discover -s benchmarks/tests
# Ran 1920 tests — OK (skipped=1)
```

No model calls, no suite, oracle or task changes in this phase.

## Candidate control for UNDER004 and ARCH002

Use a package with two same-named public types, one consumed by production
code and the other used only by an old test. Add a re-export of the live
type. Ask which declaration owns the contract and which consumer establishes
that answer. In a separate control, change just the import to make the other
definition authoritative. Removing the unused definition should preserve the
answer. A real switch of the production import should change it.

This is a design suggestion. It adds no frozen case or coverage credit.
ARCH006 remains a separate question about permitted dependency direction.
The [coverage test](../benchmarks/tests/test_agent_confusion_coverage_map.py)
checks that all 30 obligations occur exactly once with a status.
