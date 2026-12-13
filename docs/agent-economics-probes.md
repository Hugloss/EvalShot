# Agent Economics probes

## Provider-backed focus commands

Hashmarks observes source and relationships. EvalShot groups the returned
evidence for a specific question. Choose the executable and state directory
explicitly. Run these commands from EvalShot or replace `scripts.agent_economics`
with `agent_economics` when using the standalone package.

```bash
python -m scripts.agent_economics test-focus \
  --repository-root /repo --hashmarks-executable /path/to/hashmarks --state-dir /state \
  --changed-path src/pkg/foo.py --gate 'package=pytest -q' --format json

python -m scripts.agent_economics refactor-focus \
  --repository-root /repo --hashmarks-executable /path/to/hashmarks --state-dir /state \
  --source-root src/pkg --limit 12 --file-line-threshold 800 \
  --function-line-threshold 80 --top-n 3 --format json

python -m scripts.agent_economics hotspot-focus \
  --repository-root /repo --hashmarks-executable /path/to/hashmarks --state-dir /state \
  --source-root src/pkg --limit 12 --history-policy auto --top 5 --format json
```

All three run one bounded Hashmarks process. Use `--timeout-seconds` and
`--max-output-bytes` for that process. Relative state and artifact paths start
at the selected repository root. Full JSON goes to stdout with `--format json`
or to a file with `--artifact PATH` (`--artifact-path` is also accepted).
There is no automatic file output. A selected executable runs with host
permissions. Process bounds alone do not provide isolation.

| Question | Native observation | EvalShot projection | Unavailable conclusions |
| --- | --- | --- | --- |
| Which verification paths relate to a change set? | `change-impact` returns indexed, missing or excluded changed paths plus bounded verification routes and depth | `test-focus` stages paths and lists caller-supplied gates | Per-file test ownership, coverage, sufficiency and unreported relationships |
| Which sampled files exceed my threshold? | `navigation-profile` returns file lengths, callable spans, coverage flags and verifier previews | `refactor-focus` filters by file length and ranks by sampled callables over threshold, then file length and path | Complete file inventory, pytest/loader ownership, test size and decomposition value |
| Which sampled files warrant inspection? | The same navigation packet supplies file and callable lengths | `hotspot-focus` ranks with optional bounded Git history | File import fan-in/out, branch counts, exact test ownership and repository-wide ranking |

### Refactor focus and navigation scope

`--source-root` scopes both navigation probes to a file or directory.
`--limit` sets the Hashmarks sample of longest indexed callables. Without it,
the provider chooses the sample size. Each probe groups selected callables by
file. Files without a selected callable are outside the measured set. Native
selection counts, omitted callables, coverage, unresolved calls and omitted
verifier paths remain in `evidence.packet`. A preview never establishes a
direct test owner. An empty preview cannot prove that no tests exist.

`refactor-focus` defers unknown file lengths. For files longer than
`--file-line-threshold` it counts sampled callables longer than
`--function-line-threshold` and reports up to `--top-n` files. This is
investigation priority only. A structural decision needs separate locality
and behavior evidence.

### Report compatibility and migration

The three Python audit names remain available. Pass `hashmarks_executable`
and `state_dir` explicitly. The audit functions return dictionaries. The CLI
owns output and exit handling. The former Python discovery, AST, import,
pytest, inheritance, ownership hint, lexical matching and test-tree options
have no automatic translation. Unsupported options fail with migration guidance.
For example, the name of a local function called `import_module` was sufficient
to produce false direct ownership in the old scanner. This implementation
never resolves that name locally.

The last scanner implementations, P1–P5 qualifications and old options are
pinned at [EvalShot 8153f4e3](https://github.com/Hugloss/EvalShot/tree/8153f4e3390913c34d039af6b235b1fdcba06cdc/scripts/agent_economics).
Keep earlier receipts under their original definitions. The three
`agent-economics-probe` v1.1 tools retain their versioned report envelope.
`test-focus` and `hotspot-focus` report tool version 1.1.0 for the corrected
route and workspace history handling. Earlier [1.0.0 reports](https://github.com/Hugloss/EvalShot/tree/eed6c48919a530f0390fca21e4ed5269bdbbe346/scripts/agent_economics)
retain their recorded values. Existing v1.0 readers in this package retain
their original validation rules. The updated validator and `explain` also
accept v1.1, which permits an explicit null `repository.identity` paired with
`identity_kind=unavailable`. The current change-impact packet supplies a
generation without a repository digest or independent freshness. The
navigation packet supplies its own identity and freshness. A stdout digest
identifies captured bytes only. Configuration identity covers report settings,
while execution identity and bounded process metrics live in `economics.process`.

`evidence.status` is `OBSERVED` for a captured, request-matched packet.
Missing providers, nonzero exits, timeouts, output limits and stale observations
produce `INCOMPLETE`. Malformed or mismatched replies produce `INVALID`.
Both unsuccessful statuses return exit 2 with no local replacement candidates.
An unknown freshness value stays unknown. No outcome qualifies a benchmark
or certifies a repair.

### Focus qualification

```bash
python -m scripts.agent_economics.probe_contract_qualification
python -m scripts.agent_economics.test_focus_qualification
python -m scripts.agent_economics.refactor_focus_qualification
python -m scripts.agent_economics.hotspot_focus_qualification
```

The default checks use controlled provider replies and exercise the real
bounded process runner. To verify import shadowing and multiple changed
paths under a one-test-per-stage limit with a selected Hashmarks
installation in a temporary Git repository, run
`python -m scripts.agent_economics.test_focus_qualification --hashmarks-executable /path/to/hashmarks`.
These checks require no model.

See the [phase history](agent-economics-probe-phases.md) and
[paired dogfood protocol](agent-economics-dogfood.md).

## Context focus (P6)

`context-focus` captures context selected by Hashmarks for an authored task. It no longer discovers repository files, scans content, extracts symbols, or computes a second ranking in EvalShot. The command invokes the selected executable's public `hashmarks --workspace . --state-dir ... context ...` surface through the existing bounded process owner. No missing-provider or failed-provider path falls back to local analysis.

```bash
python -m scripts.agent_economics context-focus \
  --repository-root /repo --task "Trace checkout total calculation" \
  --hashmarks-executable /path/to/hashmarks --state-dir /state/hashmarks \
  --level outline --budget 1200 --limit 12
```

The executable, state directory, and disclosure level are required. The optional token budget and result limit are forwarded only when supplied; Hashmarks owns defaults and selection semantics. The level is one of `orient`, `outline`, `evidence`, or `source`. It is mandatory because native context packets may contain selected source or outlines, whereas the old probe's report did not disclose source previews. Human output contains metadata, paths, and provider qualifications. Full JSON requires `--format json`; writing a full artifact requires `--artifact` or its `--artifact-path` alias. Relative state/artifact paths resolve against the target repository. Neither an artifact path nor a disclosure level is silently selected.

The versioned `evalshot-hashmarks-context-observation.v1` result contains the unchanged native `hashmarks.context-pack.v2` packet, authored request and resolved executable, exact argv, process bounds/outcome, captured-output hashes, and before/after Git-tracked byte identities where available. Packet validation checks JSON shape and task/disclosure binding; it does not regrade provider confidence, freshness, selection, or completeness. Provider `stale`, `identity_generation`, `abstained`, `warnings`, `cache`, and item content retain their native values. Unknown freshness and an empty result never become proof of absence. Tracked-byte observation covers tracked inputs only; unavailable identities are explicit, and the result does not attest the provider implementation or certify source completeness.

An `OBSERVED` status means the expected provider packet was captured successfully. A timeout, nonzero exit, or output limit makes the observation `INCOMPLETE`; a malformed/mismatched packet or observed tracked mutation makes it `INVALID`. These statuses are execution/transport observations, not benchmark qualification. `doctor` reports `NEEDS_PROVIDER_CONFIG` because it cannot select an executable, state, or disclosure for the caller. Missing executables and invalid authored options fail before provider execution.

The former `context_focus_audit`, `ContextBudget`, `ScanBudget`, lexical scanner, and external score-hint loader are removed. Python callers use `observe_hashmarks_context`. Old discovery/suffix/file/line/byte/scan flags and `--repository-intelligence-path` exit with migration guidance; translating them automatically would change their meaning. Historical `agent-economics-context-focus` and `context-focus` artifacts retain their existing reader contracts. The new observation envelope is not a P4 probe and is not supplied to `repair_packet`/`explain` as one. Reproduce the retired implementation at [EvalShot commit bd2c367](https://github.com/Hugloss/EvalShot/tree/bd2c367a64dc5067b948f835f4bd89e0980c6c37/scripts/agent_economics).


## Test focus (P7)

Use repeatable `--changed-path` or `--changed-paths-file` with one literal UTF-8
path per line. Only empty lines are skipped. Leading `#`, spaces and tabs are
filename characters. For a path containing a line break use `--changed-path`
directly. A single native `hashmarks.task-change-impact.v1` packet covers all
paths. Only the provider selects related verification. The stage called
`direct` includes changed indexed verification files and paths reported one
reverse-impact hop away. A `reverse-impact` row carries its observed route in
`depth`. A `task-owner-path` row can carry a separate `reverse_depth` alongside
the owner depth and relation. Only the reverse observation can establish a
one-hop stage for an unchanged verifier. The probe preserves both depths
when provided. Older owner-only observations stay in `affected`, along with
other verification routes. These stages order suggestions for the change set.
They cannot establish a global shortest route or test sufficiency.
Caller-defined `--gate NAME=COMMAND` entries are displayed last and never run.

`--task`, `--impact-max-depth` and `--impact-limit` control the authored
request. The latter two override native depth and per-surface limits only
when supplied. `--max-tests-per-stage` limits the report after observation.
Additional paths are retained under `deferred_evidence`. Missing or excluded
changed paths stay visible. A shadowed function name or a naming convention
cannot add a test locally.

When `next` translates a quality-debt request to this command, pass
`--python-command` for every launcher token and select a JSON `--profile`
containing `{"hashmarks":{"executable":"/path/to/hashmarks","state_dir":"/state"}}`.
A doctor-generated profile with only proposed roots leaves provider selection
unresolved. `next` prints the command without running it.

## Change impact (P8, retired)

EvalShot no longer implements the P8 Python reverse-import analyzer or exposes
`change_impact_audit`. Current repository impact evidence belongs to Hashmarks:

```bash
hashmarks --workspace /repo --state-dir /state \
  change-impact 'task description' --changed src/pkg/foo.py \
  --max-depth 3 --impact-limit 100
```

Repeat `--changed` for additional paths. This command produces Hashmarks'
native contract, not the old Agent Economics probe schema. EvalShot's old
`change-impact` CLI only displays migration guidance: help exits 0 and execution
attempts exit 2, without source reads, process launches, or artifact writes.
Historical artifact readers retain their original contracts. The removed
implementation and qualification remain reproducible at
[EvalShot commit 7e5cfe8](https://github.com/Hugloss/EvalShot/tree/7e5cfe865f2edf4dbaea7bab35607bf39e3b5f76/scripts/agent_economics).
The separate `test-focus` workflow consumes the provider directly.


## Coupling focus (P8)

`coupling-focus` answers **what files repeatedly changed with these target paths in bounded Git history?** It is historical correlation only. The artifact keeps shared commit count, target/candidate commit counts, coverage ratios, and Jaccard separate and always marks dependency authority false. First-parent history is the default; merge behavior, history length/output bytes, mega-commit ceiling, suffix filtering, exclusions, support threshold, sample count, top-N, and Git timeout are explicit parameters.


## Hotspot focus (P9)

`hotspot-focus` orders the sampled files lexicographically by
`churn_commits,largest_sampled_span,source_lines` by default, using path for
ties. Supply a comma-separated `--rank-by` to choose among those dimensions
and `churn_lines`, `distinct_authors` or `top_author_share`.
`--top` limits the report after ranking. Unknown values sort last.

History uses a separate bounded first-parent Git log with no rename tracking.
The commit window is scoped to the selected workspace, even when it is a
subdirectory of the Git worktree. NUL-delimited paths are relative to that
workspace. Unicode names and filenames containing tabs or quotes retain
their spelling under either Git quoting setting. The history digest is
retained separately from provider identity.
`--history-policy auto` preserves missing history as unknown, `required`
fails if unavailable, and `disabled` skips Git. Bound the observation with
`--history-max-commits`, `--history-max-bytes` and `--git-timeout-seconds`.

## Refactor locality preservation

Use two explicitly selected Git checkouts of the same target to compare
observed repository states. The first path is the baseline. The second is
the candidate.

```sh
python -m scripts.agent_economics refactor-locality observe-hashmarks \
  'src/pkg/core.py::authority' --before-root /checkouts/before \
  --repository-root /checkouts/after --hashmarks-executable /path/to/hashmarks \
  --artifact /reports/locality.json
```

This runs two bounded observations and sends their exact packets to
`structural-locality-delta` in a temporary directory. The returned bundle
retains both receipts, the native delta, its process outcome and the EvalShot
comparison. Inspect the comparison status before interpreting it. Missing
or mismatched evidence, unresolved calls, incomplete reference bounds or an
incomparable provider delta yield `INSUFFICIENT_LOCALITY_EVIDENCE`. Two builds
with the same version string can have different implementation identities.

Omit `--before-root` for one observation. For a live pair, optional `--values`
supplies structural value evidence bound to the candidate repository and
`--evidence` supplies decomposition evidence. Size alone cannot justify a split.
The provider's exact callers are observed lower bounds. Its v1 verifier list
covers the target, so caller roles remain unknown for reuse decisions.
`shared_reuse` gets no credit without evidence of two non-verifier callers.
Limited observed reuse cannot establish global single use.

The new observation, snapshot, comparison and decision contracts use v2.
`from-hashmarks` and `compare` on saved data remain diagnostic. The
[previous contracts](https://github.com/Hugloss/EvalShot/tree/8153f4e3390913c34d039af6b235b1fdcba06cdc/scripts/agent_economics)
retain their historical meaning. A locality decision authorizes no edit,
merge or execution and provides no behavior-preservation proof.

## Capability bridge boundary

P10 adds a constrained local capability helper for environments such as ChatGPT that have repository bytes but lack convenient command execution/evidence tooling. It requires Python 3.11+. The bridge accepts versioned TOML manifests containing argv arrays, never implicit shell strings. Selecting a manifest/command is explicit execution authorization. Command environment overrides are explicit manifest inputs; the runner owns a noninteractive `TERM=dumb` default unless explicitly overridden. Runtime-environment identity participates in command identity without publishing raw values. Execution receipts keep child-process outcome, harness/postflight outcome, and external-controller observability separate: a child `return_code=0` does not become authoritative evidence when postflight workspace checks fail, and timeout/missing-executable/output-limit/harness failures remain incomplete evidence rather than product failures.

The bridge is not a sandbox: child commands inherit host filesystem/environment/network authority unless the host isolates them. It reports process-tree, mutation-guard, sandbox, and network capabilities truthfully. It never edits source, installs dependencies, promotes focused verification into repository authority, or replaces CI/CD.

Local staged statuses are `FOCUSED_PASS`, `AFFECTED_PASS`, `LOCAL_QUALIFIED`, `LOCAL_INCOMPLETE`, and `LOCAL_FAILED`. Every local receipt keeps CI status separate.


## P12 — Quality Debt Evidence

P12 adds a small analyzer-derived debt probe. Ruff is the first adapter. It consumes the analyzer's JSON rather than reproducing analyzer rules, runs through the shared bounded subprocess primitive, binds source/configuration/analyzer identities, and reports raw observed limits/excess separately from baseline interpretation.

Debt reduction is not architectural closure. The behavior-preservation debt-delta contract requires matching post-edit refactor-locality evidence before it can return `VERIFIED`: an in-place cleanup must preserve/improve locality without introducing structure, while an edit that introduces helpers/layers must carry a `DECOMPOSITION_JUSTIFIED` decision from independent Hashmarks-backed evidence. Missing or unreviewed locality returns `LOCALITY_REVIEW_REQUIRED` even when Ruff debt falls and behavior tests pass.

Baseline states are `NO_BASELINE`, `INCOMPARABLE_BASELINE`, `NEW`, `INCREASED`, `UNCHANGED`, `REDUCED`, and `RESOLVED`. A global reduction never hides a per-file increase. Measurement remains separate from repository policy.

P12 also extends local qualification with explicit execution economics, repair packets with quality-debt evidence, and P11 records with optional bridge/manifest/local-qualification/final-source/CI receipt identities plus freeze-before-oracle protocol evidence.


## Qualification before contribution

The permanent repository workflow compiles the package and runs the complete deterministic/adversarial qualification chain plus a bounded stress layer. The stress layer repeats stable semantic identities, exercises independent stdout/stderr hard ceilings, non-UTF8 diagnostics, the 128-iteration loop-state boundary, and repeated timeout/process-tree termination. The job has a 20-minute outer safety window; that does not widen individual subprocess limits.

This qualification proves implementation contracts. It does **not** prove that an agent saves time or context in real repair work. That claim requires the paired real-agent dogfood protocol, frozen outcomes, and independent CI comparison described in `agent-economics-dogfood.md`.
