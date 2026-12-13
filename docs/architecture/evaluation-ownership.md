# Evaluation ownership and coverage (v1)

## Canonical authorities

| Fact or behavior | Canonical owner | Consumer |
| --- | --- | --- |
| Review skill methodology, routing guidance, agents and flows | agentsCookbook | EvalShot explicitly selects an immutable checkout |
| Model limits, tool decisions, reasoning, compaction and code edits | Selected agent runtime/provider | EvalShot observes the actual execution |
| Frozen task, mutation, condition and oracle definition | EvalShot suite authority | Trial admission and scorer |
| Process lifetime, bounded execution and cleanup in EvalShot | `scripts.agent_economics.bounded_process` | All benchmark consumers |
| Repository-intelligence evidence | Selected subject (such as Hashmarks) | Agent and experiment |
| Source relationships, navigation locality and verification relevance | Hashmarks public evidence surfaces | EvalShot transports the selected observation with its provenance and limits |
| Trial admission and execution identity | `benchmarks.harness.admission` | Receipts and reporting |
| Skill source selection | `scripts/cookbook-source.js` | Skill and flow evaluators |
| Skill evidence localization | `scripts/skill-evidence-contract.js` | Skill evaluation |
| Semantic oracle and verdict | Frozen EvalShot task oracle | Reports and qualification |
| Experiment scoring | Existing suite-specific scorer | Cross-experiment analysis |
| Agentic workflow execution outside evaluation | External runtime, optionally OH-Goon | EvalShot evaluates outcomes |

**Data flow:** explicitly selected canonical cookbook revision → frozen EvalShot task → selected agent host → raw execution evidence → independent oracle → qualified result → derived report.

## Hashmarks and EvalShot consolidation

Hashmarks describes a selected repository. EvalShot measures what an agent does
with that repository and its available evidence. Keep these as two projects with
one owner for each executable responsibility. A separate shared framework or a
copied parser is not required for this boundary.

| Responsibility | Owner | Integration rule |
| --- | --- | --- |
| Indexing, source identity, references, impact, navigation and freshness | Hashmarks | Consume its public CLI/MCP evidence; preserve ambiguity, bounds and unavailable observations. |
| Agent/model selection, trials, process limits and raw run capture | EvalShot and the selected runtime, according to their existing contracts | Hashmarks' three benchmark Make aliases only delegate to the configured EvalShot checkout. |
| Frozen tasks, expected answers, independent grading and comparison | EvalShot | Reuse the current harness, command oracle and scorer. The subject cannot supply its own gold answer. |
| Model-free Hashmarks product qualification | Hashmarks | Retain indexing, retrieval, selection and simulated-worker regression fixtures. These do not establish agent performance. |
| Developer findings and model comparison reports | EvalShot | Derive both from the same qualified results, with different grouping and comparison controls. |

### First consolidation and historical compatibility

The paired change retires Hashmarks' separate `codex_agent_economics`,
`codex_selective_scout_economics`, `codex_economics_matrix` and
`codex_context_bridge` implementations and their launch targets. The current
front door remains EvalShot's existing benchmark harness. Historical native
protocols can be inspected at
[Hashmarks `7c4778049d34c082aa0bfcdb203511910e181eeb`](https://github.com/Hugloss/Hashmarks/tree/7c4778049d34c082aa0bfcdb203511910e181eeb/scripts/agent_evaluation).
Their retained results and schema identifiers are not rewritten.

EvalShot's Agent Economics `change-impact` command now gives migration guidance
and refuses to run its former local Python import graph implementation. Use the
explicitly selected Hashmarks installation for current impact observations:

```sh
/path/to/hashmarks --workspace /path/to/repository --state-dir /path/to/state \
  change-impact 'Describe the intended change' \
  --changed src/pkg/example.py --max-depth 3 --impact-limit 100
```

Repeat `--changed` for additional paths. The returned packet is the native
Hashmarks contract; it is not the former Agent Economics probe schema. Missing
Hashmarks does not activate a local parser fallback. Historical P8 source is
available at
[EvalShot `7e5cfe865f2edf4dbaea7bab35607bf39e3b5f76`](https://github.com/Hugloss/EvalShot/tree/7e5cfe865f2edf4dbaea7bab35607bf39e3b5f76/scripts/agent_economics).
Existing artifact readers retain their original compatibility rules.

The new
[edit/verifier localization suite](../../benchmarks/suites/repository-intelligence/edit-verifier-localization-v1/README.md)
freezes the 18 legacy source scenarios as data with new, explicit localization
questions and independently reviewed expected file relationships. It uses the
existing native adapter and command-oracle protocol. It does not transplant the
old runner, scout, context bridge or model policy. Its new protocol identity is
necessary: proposing an edit file and a related test file does not establish a
correct patch, assertion quality or successful verification. In the closed
fixture, an expected null test relationship has a reviewed complete scope;
an empty search result in an arbitrary repository cannot establish that claim.

This suite also explicitly selects `repository.history: "commit-only"` in the
existing source materializer. An older working-tree pin alone is insufficient:
a full clone can retain later Git objects containing evaluator answers. The
new option fetches only the admitted commit into a fresh Git object store;
existing suites keep their authored history behavior. This closes the local
Git-history route without adding a suite-specific checkout implementation.
Access to the evaluator directory, other filesystem locations or the network
still belongs to the selected host's containment policy. Source materialization
alone does not qualify a blinded empirical campaign.

### Remaining ownership work

This is the first bounded consolidation, not completion of the separation.

| Remaining implementation | Current location | Required next step |
| --- | --- | --- |
| General source parsing, import resolution and test ownership used by several Agent Economics probes | `refactor_focus_analysis`, `refactor_focus_imports`, `refactor_focus_matching`, `refactor_focus_pytest`, `inherited_method_ownership` | Map each supported observation to a public Hashmarks contract before retiring its dependency closure. Replacing only the AST parser would leave a second semantic owner. |
| `refactor-focus`, `context-focus`, `test-focus` and `hotspot-focus` workflows that still interpret repository source | EvalShot Agent Economics | Preserve their useful task/report policies while moving general repository facts to the selected provider. Missing or unsupported facts must remain unavailable; do not silently restore the old parser. |
| Trace normalization, experiment comparison and retrieval-regret readers | Hashmarks development tooling | Inventory consumers, source pins, denominators and historical schemas before consolidating active evaluation reporting into EvalShot. Model-free does not automatically mean Hashmarks-owned. |
| Broader agent-decision and code-improvement reports | EvalShot | Extend existing qualified episode/report owners after the evidence boundary is established. Do not introduce another runner or scorer. |

Independent fixture oracles and transport/integrity validation remain necessary.
They are not competing repository-intelligence implementations. An oracle must
be able to reject an incorrect Hashmarks answer without consulting Hashmarks
for the expected answer.

## Developer and model views of the same evidence

The two audiences need different comparisons, rather than separate benchmark
engines. This is the intended reporting extension; the first consolidation does
not implement a new general developer dashboard or publish model results.

| Question | Controlled inputs | Deliberately varied input | Useful output |
| --- | --- | --- | --- |
| Where should developers improve the code? | Task intent, accepted oracle, selected agent/runtime, tool configuration and trial policy | A repository revision or a single reviewed intervention | Qualified wrong-location/decision counts by code area, supporting episodes, sample counts and before/after outcomes. |
| Which model performs better on this work? | Repository snapshot, tasks/oracles, evidence exposure and trial policy | Explicitly selected model/runtime condition | Paired task outcomes, uncertainty and observed resource use for each condition. If hosts differ, describe a system comparison rather than attributing all differences to the model. |
| Does Hashmarks evidence help? | Repository snapshot, tasks/oracles, selected agent/runtime and trial policy | Tool exposure, using the existing control and subject conditions | Paired qualified outcomes and observed evidence/usage costs, with incomplete attempts retained. |

Navigation profiles and static analyzer findings nominate areas to investigate.
They do not measure an agent's internal confusion. A developer finding should
identify a reproducible task, the source observation available to the agent,
the observable wrong decision and the independent reason it was wrong. Possible
failure categories include choosing a decoy owner, overlooking a configuration
branch, assuming a test is relevant without a source relationship, or treating
an incomplete observation as proof of absence. These categories require tasks
and oracles; they are not inferred from a long function alone.

Keep raw outcomes, qualified/comparable denominators, incomplete attempts and
the tested revision visible. Report localization, executed repair correctness
and verification adequacy as distinct measurements. Keep missing token usage
unknown. Repeated attempts on a small set of toy tasks do not establish a
repository-wide confusion probability or independent evidence from many code
areas.

For a before/after refactor, freeze the semantic task before the intervention.
If the intended source path moves, review and version the path mapping/oracle
instead of changing an old verdict after seeing the answer. Preserve a holdout
set and negative results when assessing whether a change generalizes. Start
with the observed failure categories and supporting examples; a universal
complexity score can wait for evidence that it predicts useful outcomes.

## Invariants

1. One owner resolves a fact; consumers transport, verify or report without making a competing decision.
2. A skill is **an experiment input**, never the authority that grades its own outcome. No skill descriptions or reviewer procedures are copied into EvalShot.
3. The selected cookbook checkout is explicit (`--cookbook-root`); no implicit sibling discovery or floating runtime source. Reports record its actual Git HEAD and dirty state; a dirty source is not reproducibly qualified.
4. EvalShot never modifies the selected model's context window, compaction or provider limits.
5. Existing frozen suites, receipts, scoring semantics and migration provenance are immutable. New interpretations require new versioned experiments and oracles.
6. `SCENARIO_ONLY`, `LOCATED_NOT_ADJUDICATED` and semantic-oracle qualification are different evidence claims. A matching citation is not independently adjudicated proof.
7. `UNKNOWN`, `INCOMPLETE`, `INVALID` and `CONTAMINATED` are never silently converted into success, failure, zero, or absence.
8. A derived coverage report may inventory cases but is **not** a second skill catalog, scorer, admission path, or qualification gate.
9. Every reproducible implementation defect fixed gets a focused regression.

## Coverage inventory

`node scripts/skill-coverage.js --cookbook-root PATH --output reports/skill-coverage.json`

This is a model-free **derived snapshot**. It loads canonical specialist names from the selected cookbook catalog with the same parser as the existing evaluator, and checks the existing EvalShot corpus. It makes no model calls and does not assign behavioral quality grades. Its counters distinguish scenario cases from repository fixtures, positive/control/confusion cases and their intersections. Unrepresented dimensions are recorded as `not_measured`, not zero capability.

The generated output belongs in ignored local reports/artifacts, not a second committed catalog. Evaluation effectiveness and repair outcomes require independently qualified, model-backed experiments. Source revision is observed from the checkout, not from a duplicated pin in the report generator.

## Change-control check

Before introducing a new module, demonstrate why the existing skill runner, source resolver, evidence qualifier, admission authority, bounded process runner, suite scorer, or reporting owner cannot provide the needed function. Prefer extending that owner. Keep source-selection, evidence-qualification and actual execution responsibilities separate.
