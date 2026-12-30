# AGENTS.md — EvalShot

> Repository-wide instructions for coding/research agents. EvalShot is a **public evaluation authority**, not a model host or canonical prompt library. Read [README.md](README.md), [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [evaluation ownership](docs/architecture/evaluation-ownership.md) before changing evaluation behavior.

## Mission and strict ownership

EvalShot owns **frozen benchmark/evaluation task suites, runtime adapters, trial admission, independent oracles, scoring, evidence qualification, reports and bounded executable test harnesses**. Keep experiment claims narrow, reproducible and falsifiable. It may evaluate any explicitly selected source system, but must not become the code being evaluated or assume authority over the agent runtime's tool permissions or model context limits.

| Related repository or system | Authoritative responsibility | What EvalShot does instead |
| --- | --- | --- |
| [agentsCookbook](https://github.com/Hugloss/agentsCookbook) | Canonical skills, agent prompts, reviewer methodology, flows, adapters/install guidance | Pin a specific checkout as **input**, measure performance against independent tasks/oracles |
| [Hashmarks](https://github.com/Hugloss/Hashmarks) | Local repository identity, graph, provenance, freshness and verification evidence | Observe a selected subject revision and score externally specified tasks |
| [OH-Goon](https://github.com/oh-goon/oh-goon) | Declared Run/Step admission, native agent supervision, cancellation/recovery, execution Journal | Observe externally supplied runs; keep the independent scorer here |
| Model/provider/host (OpenCode, Pi, Codex or another) | Actual token window, compaction, active tools, authentication, process/sandbox policy | Record **observed** runtime conditions; never prescribe or fake them |
| **EvalShot** | Suite/subject/admission identity, independent oracle, verdict, score and qualification | Never copy a second canonical prompt catalog or execute arbitrary commands without explicit admission |

This file applies throughout this repo. Project-specific suite documents may add constraints but must not weaken independent grading or process safety.

## Canonical directories and contracts

- `benchmarks/` and `benchmarks/suites/`: frozen task data, subject/agent comparison protocols, paired trials, controlled mutations, admission and model/context experiments. Do not silently rewrite old suites or change an oracle without incrementing the suite/protocol revision.
- `benchmarks/harness/`: trial admission, per-attempt identity, evidence lifetimes and qualification; each run has independent state rather than a mutable global benchmark.
- `evals/`: skill/flow evaluator corpora, positive/control/confusion cases, semantic oracles and scoring. Live cookbook definitions belong to **agentsCookbook**, not a pasted copy here.
- `scripts/cookbook-source.js`: selects an explicitly pinned cookbook source; `--cookbook-root` is an input, not implicitly discovered sibling state.
- `scripts/skill-evidence-contract.js`: evidence localization and qualification, not a competing grader.
- `scripts/agent_economics/`: common bounded subprocess execution and Agent Economics diagnostics. Do not add a second process/timeout/sandbox bridge under another suite.
- `scripts/`, `benchmark`, `Makefile`: CLI/adapter/reporting and safe opt-in preflight. Never start external agent inference because a model-free `validate-suite` or documentation command ran.
- `docs/model-context-observation.md`: **observe**, do not change model runtime context window, output limits, truncation or compaction.
- `SECURITY.md`: repository-owned command execution, output/timeout, mutation and host capability limits; read before changing subprocess handling.
- `.benchmark-runs/`, `.runs/` and other generated report directories: local ignored artifacts, **not** new committed mutable data catalogs.

## Verification by scope

For offline changes, exercise the affected fixtures or checks, including a failure the change must detect. Reuse existing coverage. No live campaign, private input or additional run receipt is needed for a local code review.

For an actual evaluation, apply the following rules.

1. Identify the frozen suite, requested claim, exact sources, runtime, task, oracle, trial policy and environment. Record any dirty state. Pin all selections.
2. Use the existing admission boundary to decide whether an experiment can run. Unsupported tools, unavailable models, untrusted command manifests, missing source rights or unknown input do not become a successful attempt.
3. Keep subject execution and the independent oracle separate. Never allow a subject-controlled response, citation, script or prompt to modify its own pass criteria after the fact.
4. Run bounded jobs only after explicit runtime selection. Retain attempt ID, stdout/stderr limits, timeouts, termination observations, process outcomes and any mutation evidence.
5. Distinguish `PASS`, `FAIL`, `INVALID`, `INCOMPLETE`, `CONTAMINATED`, `UNKNOWN` and `LOCATED_NOT_ADJUDICATED`. A syntactically valid source reference is not an independently verified semantic answer.
6. Produce an immutable result and source-bound receipt. Derived reports must not silently revise earlier verdicts, change cohort membership, or claim new inference on stale outputs.
7. Only make measured improvement/causality/cost claims from the correctly frozen, comparable, completed empirical campaign. A model-free contract test proves **harness integrity**, not agent skill or model superiority.

## Hard security boundary: executable manifests

A benchmark-selected repository command is **real code execution**, not a harmless source quotation. Treat untrusted manifests as executing untrusted repository code.

- Prefer explicit argv arrays, bounded cwd, wall time and output, and the existing shared `scripts.agent_economics.bounded_process` owner. Avoid shell interpolation or new independent child-process managers.
- Report which containment capabilities are actually available: a bounded cwd is **not** filesystem isolation; terminated process trees may have platform limitations; a hash check is not automatic rollback; network access may remain possible.
- Never leak credentials, private repository paths, prompts, hidden source data, access tokens or full model traces into public PRs, fixtures or GitHub Actions artifacts. If evaluating a private subject, use opaque references and an explicitly authorized storage channel. Do not copy subject-specific secrets into this public repo.
- Keep generated benchmark output outside Git, with explicit retention and redaction. Stop/report when trace provenance or subprocess completion cannot be verified.
- Security findings involving the bounded execution bridge belong in this repository. Prompt install/adapter privilege issues belong in [agentsCookbook SECURITY.md](https://github.com/Hugloss/agentsCookbook/blob/main/SECURITY.md).

## Agent, skill and result boundaries

- A cookbook skill is **input under test**, not the independent owner of its own grade. Positive, safe-control and confusion cases belong in EvalShot's frozen corpus when a skill has close neighbors.
- `SCENARIO_ONLY`/synthetic/mocked execution, retrieved but not adjudicated evidence, native runtime smoke, and full real-agent campaign results are different evidence levels. Do not merge them into one success count.
- Runtime model context size, selected provider and compaction are host facts; missing telemetry remains `unknown`, not 0, full window or a guessed token budget.
- Reports must retain metric denominators, independent unit of observation, sample support and tested subject revision. Do not declare a winner from one fragile comparison or an unqualified test group.
- Avoid adding a second skill catalog, duplicate process bridge, mutable suite shadow copy or generic agent-execution framework. Reuse the existing specialized authority.

## Installation and local-first validation

The harness is **standard-library-based** with Python set by `.python-version`. `pyproject.toml` is a virtual dependency-group configuration for tests, **not** a published PyTorch/ML package. Node.js 22+ runs the JavaScript evaluators. Keep default model-free validation offline, small and deterministic.

Documented commands (select those relevant to your change):

```sh
./benchmark --help
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/pilot-v1
./benchmark plan --suite benchmarks/suites/repository-intelligence/pilot-v1
uv run --no-project python -m unittest discover -s benchmarks/tests -v
uv run --locked --group test python -m pytest tests -q
node scripts/test-skill-evidence-contract.js
node scripts/test-opencode-runtime.js
```

The last commands require the configured runtime/test prerequisites; they are **not** evidence of successful external agent/model calls. The default CI workflows may allocate hosted minutes: for documentation-only changes, avoid triggering separate optional campaigns and never report skipped checks as passes. Model-backed benchmarks must be deliberately selected and cost/credential-authorized.

## PR completion criteria

Describe precisely which task/suite/protocol changed, why the existing owner could not provide it, and whether any immutable evaluation meaning changed. Include independent oracle/positive-control/false-positive regression when relevant. List real local commands and evidence, not invented passes. Preserve original source, hash, results and incomplete attempts. Add new runs for new interpretations. Keep public content free of private-subject breadcrumbs.


## Documentation-only CI budget rule

For a **strictly prose-only** change to `AGENTS.md` or another Markdown guide, verify the actual references and neighboring owner contracts locally. A commit marked `[skip ci]` may be used to avoid a hosted PR run **only** when no executable code, test, policy/schema data, packaging, source manifest or workflow behavior is changed and no required remote check is being represented as passing. Never use `[skip ci]` for runtime, security, data-eligibility or benchmark-behavior changes. A skipped run is **not** a test pass.
