# AC02 — Six-task ambiguity-heavy pilot: inventory and selection

Status: **Selection proposal only.** No pilot suite is frozen and no
model was invoked. Freezing requires the gate in §6 (two independent
reviewers, AC01 calibration, oracle health, mutation sensitivity).
Base: `origin/main` at `4c6948b`. Branch:
`ac02/pilot-inventory-selection`.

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
| OH-Goon (ownership, execution flow) | [oh-goon/oh-goon](https://github.com/oh-goon/oh-goon) is public. The initial search used the wrong owner. | The draft uses agentsCookbook fixtures. Review OH-Goon as a target before accepting any substitution. |
| Hashmarks (reuse) | Public, 20 existing tasks | Reserve: `heldout-v1/locate-prefix-path-enumerator` (indexed vs. discovered) — not selected, see §4 |
| tokenizer-engine (semantic owner) | Public, `main` @ `2fe3ecaf`, ~82k Python lines of research experiments; no EvalShot suite pins it | Not selected: needs new-case authoring + commit-only materialization; candidate for AC04, not this freeze |
| classification-engine (modification point) | Initial lookup returned 404, availability unresolved | Substitute: `behavioral-v4/change_impact-00` (real bounded edit at owning core) |
| learning-app (extension/verification) | Initial lookup returned 404, availability unresolved | Substitute: `behavioral-v4/verification-00` + `edit-verifier-localization-v1` reserve |

Substitutions are proposals. Reviewers must check the ambiguity pattern and headroom before accepting equivalents.

## 3. Selected six (existing frozen tasks only)

| # | Task (source suite) | Target @ commit | Ambiguity pattern | Mode / oracle |
| --- | --- | --- | --- | --- |
| 1 | `freshness-00` (headroom-v2 / behavioral-v4) | agentsCookbook @ `844dfa06` | Cached hit after unsignaled rewrite: fresh vs. stale, canonical state | edit, command |
| 2 | `declarations-00` (headroom-v2 / behavioral-v4) | agentsCookbook @ `844dfa06` | Two independently sourced runtime declarations; retain both provider identities | read-only, command |
| 3 | `verification-00` (headroom-v2 / behavioral-v4) | agentsCookbook @ `844dfa06` | Wrong verification target; native runner + scope | read-only, command |
| 4 | `change_impact-00` (headroom-v2 / behavioral-v4) | agentsCookbook @ `844dfa06` | Multi-hop flow: fix owning core only, downstream + verification surfaces in dependency order | **edit (bounded)**, command |
| 5 | `negative_bounds-00` (behavioral-v4) | agentsCookbook @ `844dfa06` | Negative control for unsupported uniqueness claims | read-only, command |
| 6 | `code_owners-02` (multidomain-v2) | Hashmarks @ `85453be5` | Multiple declarations and a non-authoritative hint | read-only, expected-json |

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

## 5. Draft assembly (not frozen)

[Draft revision 4](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/README.md)
records the source and revised task digests, commit-only history,
bounded edit requirements, execution order and catalog probe. Revision 3 replaces an inaccessible
source with a public task in the same family. See `provenance.json` for
the previous task digest. Revision 4 adds a
[blinded review workflow](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/REVIEW.md)
and requires two approvals per case for campaign admission. No draft is frozen.

## 6. Freeze gate (before AC03)

1. New suite `agent-confusion-pilot-v1` with its own experiment
   identity. Check both the source pins and the declared changes in
   revisions 3 and 4. Source suites remain unchanged.
2. Two independent reviewers approve case digest, ambiguity,
   feasibility and answer isolation (hidden answers isolated from
   source/history, network and workspace access); AC01 blinded
   calibration recorded first.
3. Oracle health + mutation/sensitivity tests for the six tasks;
   suite validation and model-free admission for the pilot only.
4. Freeze expected outcomes, permitted alternatives, correctness,
   scope and regression controls independently of Hashmarks and of
   trial outcomes. Record any replacement/exclusion and why.

## 7. Verification performed (selection phase)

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
