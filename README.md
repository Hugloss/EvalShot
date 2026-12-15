# EvalShot

[![Validate EvalShot](https://github.com/Hugloss/EvalShot/actions/workflows/validate.yml/badge.svg)](https://github.com/Hugloss/EvalShot/actions/workflows/validate.yml)

Benchmarks and evaluation tools for coding agents, repository intelligence,
skill discrimination, and agent workflow outcomes.

EvalShot owns the runners, frozen task suites, adapters, oracles, scoring,
reports, and evaluation fixtures. The canonical skills, agents, flows, and
installation adapters live in
[agentsCookbook](https://github.com/Hugloss/agentsCookbook).

EvalShot also owns [observing and evaluating runtime-reported model context usage](docs/model-context-observation.md), [tool-routing measurement](benchmarks/tool_routing.py), and [Agent Economics execution security](SECURITY.md). Model context limits and compaction settings belong to the selected model provider/agent runtime, not EvalShot or the cookbook. The cookbook retains portable prompt guidance and reviewer-selection flows; neither provides duplicate scoring or process-execution implementations.


## Evaluation model

EvalShot separates experiment responsibilities that are easy to conflate:

- **Frozen inputs.** Task suites and fixtures identify the exact work being evaluated.
- **Runtime adapters.** An explicitly selected adapter invokes the agent or workflow while retaining runtime-owned authentication and execution semantics.
- **Independent decisions.** Oracles, graders and reports remain separate from the system under evaluation.
- **Durable evidence.** Run identities, receipts, outputs and qualification state are retained so incomplete or incomparable work cannot silently become a result.
- **Scoped claims.** Model-free validation proves harness and corpus integrity; empirical claims require completed campaigns and the evidence contract selected by that experiment.

This separation lets the same harness evaluate repository intelligence,
coding-agent behavior, prompt and skill discrimination, and workflow outcomes
without making one project the execution, scoring and oracle authority for
everything.

## Recorded qualification examples

Qualification is attached to specific suites, runtimes, inputs and evidence,
not to EvalShot as a universal benchmark claim.

- A six-trial paired Oh-Goon campaign completed five `PASS` results and one valid semantic `FAIL` with zero authority transitions. The result explicitly did not claim a release winner, causal uplift or token-cost comparison ([PR #72](https://github.com/Hugloss/EvalShot/pull/72)).
- The Hashmarks dogfood path combines source-bound review contracts, checkout-free reviewer-kit verification and fail-closed oracle admission. Positive source-reference checks remain syntactic evidence until separate semantic review admits an oracle.
- Cookbook skill evaluation keeps the selected cookbook checkout, evaluated repository and runtime adapter as separate inputs; loading a prompt or passing corpus validation is not reported as measured behavioral quality.

See the [benchmark guide](benchmarks/README.md), [evaluation guide](evals/README.md), and [Agent Economics security boundary](SECURITY.md).


## What a campaign retains

EvalShot keeps the evidence needed to distinguish a completed result from
an interrupted, drifted or incomparable attempt.

| Evidence | What it establishes |
| --- | --- |
| Frozen suite, task and subject identity | Which exact inputs and repository revision were evaluated? |
| Adapter, agent and runtime observations | Which execution path was selected, and which identity remains observed or unknown? |
| Run and attempt receipts | What executed, completed, failed or stopped before a valid result? |
| Oracle and grader decisions | Which independent contract produced the verdict or score? |
| Qualification and comparability state | Can the result support the requested comparison, and why not when it cannot? |
| Reports and retained artifacts | Which bounded evidence can another reviewer inspect without replaying the experiment? |

`PASS`, `FAIL` and `INCOMPLETE` remain materially different outcomes.
Missing authority, input drift or unfinished execution is preserved as a
limitation rather than normalized into a successful trial.

## Related projects and ownership

EvalShot is the evaluation owner in a deliberately separated toolchain.
It can evaluate these projects or unrelated systems without becoming their
product runtime.

| Project | Owns | Does not own |
| --- | --- | --- |
| [Hashmarks](https://github.com/Hugloss/Hashmarks) | Local repository facts, identity, relationships, freshness, impact and verification evidence | Edits, command execution, retries or evaluation verdicts |
| [OH-Goon](https://github.com/oh-goon/oh-goon) | Declared workflow admission, supervised execution, durable Run evidence and recovery | Independent benchmark scoring or reusable review methodology |
| [Agents Cookbook](https://github.com/Hugloss/agentsCookbook) | Canonical portable skills, thin agent roles and optional review flows | The evaluator, model runtime or result authority |
| **EvalShot** | Frozen suites, runtime adapters, oracles, graders, qualification contracts and reports | The implementation being measured or the runtime's native authentication and tool policy |

This boundary is why an evaluation can pin a cookbook checkout, run through
OH-Goon, observe Hashmarks-assisted behavior and still retain one explicit
owner for the experiment and its claims.

The [Hashmarks/EvalShot consolidation plan](docs/architecture/evaluation-ownership.md#hashmarks-and-evalshot-consolidation)
records the active handoffs, retired entry points and historical compatibility. It also describes how developer findings and model comparisons
can use the same qualified results with different comparison controls.

## Get started

The Python harness uses the standard library and the Python version pinned in
`.python-version`. Install Git, [uv](https://docs.astral.sh/uv/), and Make.
The JavaScript evaluators require Node.js 22 or newer.

```sh
git clone https://github.com/Hugloss/EvalShot.git
cd EvalShot
uv python install
./benchmark --help
```

Validate a frozen suite without running an agent:

```sh
./benchmark validate-suite \
  --suite benchmarks/suites/repository-intelligence/pilot-v1
./benchmark plan \
  --suite benchmarks/suites/repository-intelligence/pilot-v1
```

For a real repository-intelligence campaign, create the explicit configuration:

```sh
cp -n .env.example .env
```

Edit `.env` to select the clean Hashmarks checkout under test, the native agent
or agents, and any required provider environment variable names. The native
agents and subjects must be installed for the selected suite. Then run:

```sh
make benchmark-check
make benchmark
```

`benchmark-check` checks runtime wiring without inference. `benchmark` executes
the configured campaign and may use your model provider. Campaign data is kept
under the ignored `.benchmark-runs/` directory. Read the
[benchmark guide](benchmarks/README.md) for resume, reporting, the Harbor matrix,
context-invariance studies, routing diagnostics, and native execution modes.

## Evaluate cookbook skills and flows

These evaluators need an explicitly selected agentsCookbook checkout. Other
EvalShot benchmark suites run independently of the live cookbook.

From the EvalShot root, clone the cookbook alongside it if you do not already
have a checkout:

```sh
git clone https://github.com/Hugloss/agentsCookbook.git ../agentsCookbook
```

Validate the corpus against that source without a model:

```sh
node scripts/run-skill-benchmarks.js \
  --cookbook-root ../agentsCookbook --validate-corpus
node scripts/run-skill-benchmarks.js \
  --cookbook-root ../agentsCookbook --list
node scripts/run-opencode-benchmarks.js --list
```

Run one skill using your configured OpenCode installation:

```sh
node scripts/run-skill-benchmarks.js \
  --cookbook-root ../agentsCookbook \
  --runtime opencode \
  --skill stale-work-race-review \
  --artifacts-dir .runs/skill-evals
```

Run the cookbook's flow benchmarks:

```sh
node scripts/run-opencode-benchmarks.js \
  --cookbook-root ../agentsCookbook \
  --suite all \
  --artifacts-dir .runs/flow-evals
```

`--cookbook-root` selects skill definitions and cookbook-owned helpers.
`--repo` independently selects the repository where model work takes place;
it defaults to the selected cookbook for these cookbook-specific evaluators.
The corpus and its fixtures stay in EvalShot. See the
[evaluation guide](evals/README.md) and
[discrimination contract](evals/sharp-skill-discrimination.md).

## Agent Economics

The complete portable Agent Economics toolkit is included at
`scripts/agent_economics/`. It provides evidence and comparison tools and owns
the bounded process runner used by the benchmark harness. Keeping this toolkit
together preserves one implementation of those shared process semantics.

```sh
uv run --no-project python -m scripts.agent_economics --help
uv run --no-project python -m scripts.agent_economics doctor \
  --repository-root . --json
```

Its [usage guide](scripts/agent_economics/README.md) covers standalone imports,
bootstrap by exact EvalShot commit, local verification, and outcome comparisons.

## Model-free checks

Code changes, new language fixtures and CI can exercise the
[model completion adapter](benchmarks/adapters/README.md#model-completion-trials)
offline. The tests use synthetic responses and disposable keys. Live evaluation
requires an explicitly selected host and authenticated evidence for each answer.

```sh
uv run --no-project python -m unittest discover -s benchmarks/tests -v
uv run --locked --group test python -m pytest tests -q
node scripts/test-cookbook-migration.js
node scripts/test-skill-evidence-contract.js
node scripts/test-opencode-runtime.js
```

The test-only pytest dependency is locked in `uv.lock`; benchmark execution
remains stdlib-only. The JS migration tests can additionally verify the real
corpus against a supplied checkout:

```sh
node scripts/test-cookbook-migration.js --cookbook-root ../agentsCookbook
```

[GitHub Actions](.github/workflows/validate.yml) also validates frozen suite
definitions and runs the Agent Economics qualification modules. Its cookbook
input is pinned to an explicit commit. Passing model-free checks establishes
implementation and corpus integrity; empirical results require actual campaign
execution and the evidence required by the selected experiment.

## Repository layout

| Path | Owns |
| --- | --- |
| `benchmark`, `Makefile`, `.env.example` | Operator entrypoints and configuration example |
| `benchmarks/` | Harness, runtime adapters, suites, schemas, oracles, reports, and regression tests |
| `evals/` | Skill discrimination corpus, fixtures, and evaluation contracts |
| `scripts/` | JavaScript evaluators, their runtime helpers, and Agent Economics |
| `tests/` | Additional host-evidence and Agent Economics regressions |
| `docs/` | Measurement methods, qualification guidance, and recorded analyses |

## Migration and compatibility

The implementation was extracted from agentsCookbook at commit
[`40be826e6883d819ee6cf5c10946c793f0ef0f5f`](https://github.com/Hugloss/agentsCookbook/commit/40be826e6883d819ee6cf5c10946c793f0ef0f5f).
Historical source pins and versioned receipt/schema identifiers are retained.
Current harness and bootstrap ownership is EvalShot. See the
[migration notes](docs/migration.md) for configuration, existing runs, and the
boundary between the two repositories.

## License

[MIT](LICENSE), retaining the original copyright notice.

### Swedish LLM understanding — broader model-neutral development evaluation

[SWLANGDEV001](benchmarks/swedish_language/README.md) adds 40
public first-party Swedish language understanding questions beyond
the original 24-case semantic benchmark, spanning negation,
grammar, pronoun/reference resolution, pragmatic meaning and
short reading comprehension. It independently scores complete
original/swapped predictions from different LLMs, using the
existing EvalShot source and paired error authority. This is
a **model-free, PUBLIC_NONBLIND development diagnostic**:
no model is invoked and no general Swedish proficiency winner is
claimed.
