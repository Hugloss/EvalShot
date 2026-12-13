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

### Consolidated paths and historical compatibility

The paired change retires Hashmarks' separate `codex_agent_economics`,
`codex_selective_scout_economics`, `codex_economics_matrix` and
`codex_context_bridge` implementations and their launch targets. The current
front door remains EvalShot's existing benchmark harness. Historical native
protocols can be inspected at
[Hashmarks `7c4778049d34c082aa0bfcdb203511910e181eeb`](https://github.com/Hugloss/Hashmarks/tree/7c4778049d34c082aa0bfcdb203511910e181eeb/scripts/agent_evaluation).
Their retained results and schema identifiers are not rewritten.

The paired change also retires Hashmarks' synthetic work-trace emitter/scorer,
full-edit runner/batch, and internal-agent execution ledger/grader. Review found
that the work scorer could retain a verified result after a later edit or failed
verification, and that its emitter recorded path selection as an edit. The
internal grader trusted a caller-declared verified flag; the full-edit runner
performed disclosed gold-driven recovery. These are historical evaluation
protocols, not additional current authorities. Their last callable source is
[Hashmarks `de6f132b7f4b577ae4454608d25145bed94b4091`](https://github.com/Hugloss/Hashmarks/tree/de6f132b7f4b577ae4454608d25145bed94b4091/scripts/agent_evaluation).
The corpus generators and ungraded trace readers remain available. Historical
experiment and regret reports retain their original source pins and meaning.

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

Agent Economics `context-focus` now observes the public Hashmarks context
command. Its former local file discovery, tokenization, regex symbol hints and
ranking implementation are removed. Provider hints no longer feed a second
local ranker. The new path uses the existing bounded process owner and requires
an explicitly selected executable, state directory and disclosure level. Only
authored budget/limit options are forwarded; Hashmarks owns its defaults.

The native `hashmarks.context-pack.v2` packet retains its generation, stale
state, abstention and warnings inside the observation envelope. Source-bearing
JSON/artifact output follows the selected disclosure; the human display is
metadata-only. This is diagnostic observation, not a fresh-source certification
or a model-performance result. Legacy scan, suffix, line/byte-budget and
score-hint options have no silent translation. The old probe artifact readers
retain their contracts, and the doctor reports that provider configuration is
needed. See the [P6 migration guide](../agent-economics-probes.md).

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
Commit-only mode rejects the listed inherited Git repository/object-store and
injected command-configuration overrides before creating a cache or trial.
Ordinary system and global Git configuration remains host-owned. Review reproduced a successful
checkout backed entirely by ambient alternate objects, which stopped working
when that environment was removed. The environment check and independent-store
regression prevent that success claim; transport/authentication settings remain
host-owned, and errors disclose override names rather than their values.
Access to the evaluator directory, other filesystem locations or the network
still belongs to the selected host's containment policy. Source materialization
alone does not qualify a blinded empirical campaign.

### Findings that changed the localization protocol

Revision 2 of the localization experiment preserves the 18 source scenarios and
expected relationships, but explicitly changes task/oracle/scoring identities.
Revision 1 remains reproducible at
[EvalShot `bd2c367a64dc5067b948f835f4bd89e0980c6c37`](https://github.com/Hugloss/EvalShot/tree/bd2c367a64dc5067b948f835f4bd89e0980c6c37/benchmarks/suites/repository-intelligence/edit-verifier-localization-v1).

| Reproduced finding | Current owner and correction |
| --- | --- |
| A malformed answer had null correctness in its rubric, but canonical reporting called it a stable incorrect answer. Distinct wrong answers also collapsed to a null answer distribution. | The existing command-oracle adapter now has an opt-in structured semantic contract that validates and projects gradeability, nullable correctness, status, format and normalized answers. The report preserves an explicitly unknown result. Legacy `lexigram-v1` semantics remain unchanged. |
| An added Python test under `__pycache__` bypassed both the case inventory and generated-file contamination accounting. | The new read-only task revision permits no generated files, and its oracle checks the entire case inventory without cache exceptions. Extra source, symlinks and bytecode cannot support an unchanged closed-case negative. |

These are harness and evidence-contract repairs. Their model-free regressions
do not establish an agent failure rate or an improvement in agent performance.

### Revision 3 and the paired report

[Revision 2](https://github.com/Hugloss/EvalShot/tree/8153f4e3390913c34d039af6b235b1fdcba06cdc/benchmarks/suites/repository-intelligence/edit-verifier-localization-v1)
retains its original definitions. Revision 3 keeps the same prompts, fixtures
and expected relationships. Its 108 definitions have new identities. A scan
error invalidates a closed-case oracle observation. The workspace inventory
also propagates enumeration failures so a failed scan cannot certify an
unchanged workspace.

Canonical report version 22 separated execution pairs from gradeable pairs.
Baseline headroom comes from gradeable baseline results, even if an assisted
answer cannot be graded. Gains and regressions require two gradeable results.
Each gain fraction identifies its gradeable task denominator. Display and
summary code consult terminal status before interpreting an earlier grade.
The structured adapter rejects disagreements across all duplicated fields.

### Report version 23

Version 23 applies the same semantic outcome rule in the canonical report,
the [native availability study](../native-availability-study.md) and the
native evidence pilot. A malformed location stays ungradeable even when
the legacy oracle also recorded a false success flag. Only two gradeable
answers with observed normalized values support a normalized change count.

Context comparisons retain all selected variant arms, including arms with
zero qualifying pairs. Each selected agent must meet the frozen minimum on
its own. The live display uses the canonical context pairing key and carries
forward participant changes. [Saved campaign integrity](../../benchmarks/README.md)
is checked before counting an attempt or resuming the run. See the
[version 22 implementation](https://github.com/Hugloss/EvalShot/blob/eed6c48919a530f0390fca21e4ed5269bdbbe346/benchmarks/harness/report.py)
for the previous derived interpretation. Existing assignments and oracle
receipts keep their original identities.

### Retired reports and supported handoffs

The last Hashmarks [experiment and regret implementations](https://github.com/Hugloss/Hashmarks/tree/661fa55077a9870ee0ca97cea30d2dbd074afc02/scripts/agent_evaluation)
include two incompatible reports with the same v1 schema. Preserve the
producer, source revision and original denominator when reading either.
The separate task-wide scorer could award one lane another lane's grade.
The experiment-set gate could accept a changed token count with identical
raw usage evidence. Neither provides current performance eligibility.

- Use the ordinary EvalShot harness for new comparisons. Each new native
  receipt carries an `evalshot-trial-outcome.v1` event after workspace checks
  and cleanup. Bundle verification checks the frozen definition, terminal
  status and score projection against that event. It compares usage with the
  sealed adapter measurements and the grade with the sealed oracle reply.
  The execution identity still binds the raw trace digest. These are internal
  consistency checks. They do not authenticate a provider or establish a
  public savings claim. Earlier receipts retain their original contract.
- For one historical normalized trace, use the [navigation diagnostic](../normalized-navigation.md).
  Its event counts and token estimates are separate from native measurements.
- For a new Hashmarks format study, freeze **one unchanged JSONL row** from
  `agent_evidence_format_study emit` as the task's single digest-bound fixture.
  Use family `evidence-format`, the exported prompt and an independent command
  oracle with `result_format=structured-semantic-v1`. Set
  `oracle.configuration.format_trial_identity` to the row's `trial_identity`.
  EvalShot recomputes that identity from the prompt, response, case, variant,
  axis, source schema and optional MCP projection. Admission checks response
  shape even when both the trial and fixture hashes match. The
  [Hashmarks format protocol](https://github.com/Hugloss/Hashmarks/blob/f1c9d9bd2c4bbd3514c196eb53166b5501f87d64/docs/qualification/AGENT_EVIDENCE_FORMATS.md)
  defines two axes. `production-response` supplies native objects or structured,
  compact and text presentations with the native result. Query responses
  retain their query envelope. `encoding-only` supplies strings containing
  pretty JSON, compact JSON or grouped text. A `native-json` arm belongs only
  to `production-response`. Hashmarks owns the meaning of the evidence and
  the MCP catalog. The oracle must echo the same identity in
  `rubric.trial_identity` for every grade. Use new definitions for different
  inputs. Host delivery still requires independent capture.
  A list of historical case/model/variant grades cannot seed a new campaign.

### Repository evidence and diagnostic policy

The [focus probes](../agent-economics-probes.md) now consume Hashmarks'
`change-impact` and `navigation-profile` directly. The
[former local scanners](https://github.com/Hugloss/EvalShot/tree/8153f4e3390913c34d039af6b235b1fdcba06cdc/scripts/agent_economics)
remain reproducible at their source pin. Missing branch counts, exact caller
roles or direct test ownership remain unknown. EvalShot keeps staged
verification suggestions, sampling-based review priorities and bounded Git
history analysis. A shadowed function named `import_module` cannot establish
a direct test relationship from its spelling.

All Hashmarks query paths place free text after the option terminator. The
shared bounded process runner owns command identity, including declared
environment overrides. For [live locality comparisons](../agent-economics-probes.md#refactor-locality-preservation),
Hashmarks supplies the native delta and its comparability reasons. EvalShot
interprets comparable observations. The independent localization oracle
continues to use its frozen cases and can disagree with the provider.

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
