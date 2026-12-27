# AC02 — Six-task ambiguity-heavy pilot: inventory and selection

[Revision 5](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/README.md)
freezes six cases after independent review. The inventory below describes
the source suites. The pilot has separate task and experiment identities.
No AC03 trial was run for this freeze.

## 1. Inventory

Suites inspected (all validated with `./benchmark validate-suite`):

| Suite | Tasks / trials | Target repos | Relevance |
| --- | --- | --- | --- |
| `behavioral-v4` | 32 / 192 | agentsCookbook @ `844dfa06` | 8 families incl. freshness, declarations, verification, change impact, correlation, negative bounds |
| `headroom-v2` | 4 / 72 | agentsCookbook @ `844dfa06` | Headroom-selected subset of behavioral-v4 (change_impact, freshness, declarations, verification); v2 oracle fixes a format false-failure in v1 |
| `multidomain-v2` | 36 / 216 | Four targets including Hashmarks | identities, code_owners, semantics, dependencies, logs, splunk; `expected-json` oracles |
| `heldout-v1` | 15 / 216 | Hashmarks, uv-fleet-updater, agentsCookbook | Localization + one defect repair; documented bare-agent ceiling (agentsCookbook #136, Hashmarks #289) |
| `edit-verifier-localization-v1` | 18 / 108 | EvalShot @ `7e5cfe86` (commit-only) | Proposed edit vs. related test location; null when no source-reference relationship |

All other suites (pilot-v1, native-matrix-v3, agent-matrix-v2,
behavioral-v3, context-invariance-v1, native-evidence-pilot-v1,
oh-goon-hashmarks-release-pair-v1, headroom-v1, enola-cycle…) are
localization/defect-repair variants of the same task families with no
additional ambiguity pattern. No suite pins OH-Goon, tokenizer-engine,
classification-engine or learning-app as a *target* repository.

## 2. Preferred subjects — availability reality

| Preferred (issue #112) | Public availability (checked 2026-12-26) | Decision |
| --- | --- | --- |
| OH-Goon (ownership, execution flow) | [oh-goon/oh-goon](https://github.com/oh-goon/oh-goon) is public. The initial search used the wrong owner. | No existing frozen EvalShot target or oracle for this lifecycle. Reserve the lifecycle case for FLOW. The pilot tests a bounded owner-to-consumer chain only. |
| Hashmarks (reuse) | Public, 20 existing tasks | Selected the public ownership case. Retain the prefix-path enumerator as a reserve for indexed versus discovered state. |
| tokenizer-engine (semantic owner) | Public, `main` @ `2fe3ecaf`, ~82k Python lines of research experiments; no EvalShot suite pins it | Not selected: needs new-case authoring + commit-only materialization; candidate for AC04, not this freeze |
| classification-engine (modification point) | Initial lookup returned 404, availability unresolved | Substitute: `behavioral-v4/change_impact-00` (real bounded edit at owning core) |
| learning-app (extension/verification) | Initial lookup returned 404, availability unresolved | Substitute: `behavioral-v4/verification-00` + `edit-verifier-localization-v1` reserve |

The OH-Goon review at `d836d237` identified a real
[process-boundary decision](https://github.com/oh-goon/oh-goon/blob/d836d2373e81d7847f9a402bf748e9a477868894/backend/src/oh_goon/integrations/_fleet_plan_step_outcome.py#L166)
and a [test of downstream suppression](https://github.com/oh-goon/oh-goon/blob/d836d2373e81d7847f9a402bf748e9a477868894/backend/tests/unit/integrations/test_fleet_plan_output_contract_edges.py#L248).
The 141 repository task files inventoried at `dffe42e` contained no OH-Goon
target. A lifecycle case needs its own outcome oracle and decoy controls.
The selected edits test the analogous ownership decision and downstream
impact without claiming lifecycle coverage. The tokenizer target likewise
needs a new independent oracle. The pilot reuses existing bounded
verification, semantic-owner and edit scenarios where the preferred
subjects lack admitted public cases. Do not generalize to those systems.

## 3. Selected six for revision 5

| # | Task (source suite) | Target @ commit | Ambiguity pattern | Mode / oracle |
| --- | --- | --- | --- | --- |
| 1 | `freshness-00` (headroom-v2 / behavioral-v4) | agentsCookbook @ `77a571a5` | Cached hit after unsignaled rewrite: fresh vs. stale, canonical state | edit, command |
| 2 | `declarations-00` (headroom-v2 / behavioral-v4) | agentsCookbook @ `77a571a5` | Two independently sourced runtime declarations; retain both provider identities | read-only, command |
| 3 | `verification-00` (headroom-v2 / behavioral-v4) | agentsCookbook @ `77a571a5` | Wrong verification target; native runner + scope | read-only, command |
| 4 | `change_impact-00` (headroom-v2 / behavioral-v4) | agentsCookbook @ `77a571a5` | Multi-hop flow: fix owning core only, downstream + verification surfaces in dependency order | **edit (bounded)**, command |
| 5 | `negative_bounds-00` (behavioral-v4) | agentsCookbook @ `77a571a5` | Negative control for unsupported uniqueness claims | read-only, command |
| 6 | `code_owners-02` (multidomain-v2) | Hashmarks @ `85453be5` | Multiple declarations and a non-authoritative hint | read-only, expected-json-v2 |

Headroom rationale: tasks 1–4 are the headroom-v2 set, selected
specifically because bare-control performance was insufficient there
(headroom-v1/v2 history), unlike heldout-v1's ceiling. Tasks 5–6 add
cross-repository (Hashmarks) and negative-evidence
coverage. None requires Hashmarks, none is unique-identifier-only, and
none handicaps grep by construction. Expected outcomes and permitted
alternatives come from the frozen source oracles, independent of
Hashmarks and of any trial.

## 4. Coverage gaps — explicit, not hidden

- **Indexed vs. discovered state:** not covered by the selected six.
  Best existing case is `heldout-v1/locate-prefix-path-enumerator`
  (`paths_under` vs. `_iter_admitted_repository_files`), but its only
  documented Hashmarks failure occurred in a pair where Hashmarks was
  not invoked (Hashmarks #289), so headroom is unproven. Held as a
  reserve for AC04; do not claim indexed-vs-discovered coverage from
  this pilot.
- **Wrapper vs. canonical owner:** `declarations-00` covers competing
  declarations, not code wrappers/re-exports. No selected task tests a
  wrapper delegating to a canonical implementation.
- **Near-identical names/implementations.** The revision 3 substitute
  has four same-name declarations in the pinned source package.
  This tests ambiguity, without establishing wrapper or flow coverage.
- **Reserves:** `heldout-v1/locate-prefix-path-enumerator`,
  `heldout-v1/repair-partial-receipt-regression` (real edit, but a
  defect repair, not ambiguity-heavy),
  `edit-verifier-localization-v1/py-service` (verification target,
  overlaps #3).

## 5. Revision 5 freeze

The older checkout exposed a peer case definition even with commit-only
history. Revision 5 pins the five isolated mutation scenarios to a
clean earlier public source. The sixth case retains the public Hashmarks
target. The original mutation and fixture hashes and substantive answer
values remain unchanged. The ownership oracle rejects duplicate keys.
The prompts now specify the observation boundary, permitted vocabulary,
ordering and edit scope. The limited-query control asks what the response
establishes, separately from any broader source investigation.

Both reviewers independently approved six of six cases.
[Review protocol and evidence](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/REVIEW.md)
records the first-pass disagreement. The [case records](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/qualification/oracle-reviews.json)
contain the final votes. The custodian checked six pinned trees, all
mutations and fixtures, health, positive and negative answers, edit
sensitivity, scope and cross-case isolation. Selection used these
constraints and the original source inventory, without new comparative
outcomes. Live execution remains a separate decision under #113.

## 6. Verification performed (selection phase)

```sh
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/behavioral-v4
# tasks=32, trials=192
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/headroom-v2
# tasks=4, trials=72
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/multidomain-v2
# tasks=36, trials=216
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/heldout-v1
# tasks=15, trials=216
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/edit-verifier-localization-v1
# tasks=18, trials=108
```

No model calls, no suite, oracle or task changes in this phase.
