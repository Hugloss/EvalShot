# Proposed edit and verification localization — protocol revision 3

This diagnostic suite preserves the 18 source scenarios from Hashmarks' retired
native Codex economics runner as **new localization tasks in EvalShot**. It uses
the existing native Codex adapter, subject adapters, task admission, bounded
execution, command oracle, receipts, and reporting. It adds no model runner,
usage parser, repository index, or subprocess implementation.

The outcome is a proposed edit-file location and a related test-file location.
It does not measure an actual first edit, executed tests, behavioral correctness,
test adequacy, or a calibrated probability that an agent is confused.

The directory and experiment ID retain their original family name. Task,
oracle, experiment and scoring versions are **3**. The report uses
`evalshot-edit-verifier-localization-report.v3`. Reproduce earlier experiments
with their pinned harness and suite at [revision 2](https://github.com/Hugloss/EvalShot/tree/8153f4e3390913c34d039af6b235b1fdcba06cdc/benchmarks/suites/repository-intelligence/edit-verifier-localization-v1)
or [revision 1](https://github.com/Hugloss/EvalShot/tree/bd2c367a64dc5067b948f835f4bd89e0980c6c37/benchmarks/suites/repository-intelligence/edit-verifier-localization-v1).
The new definitions keep the same prompts, fixtures and expected answers.
They leave old receipts and verdicts unchanged. `provenance.json` records the
revision boundary and reasons.

## Frozen population and independent truth

The suite has three small cases, each with six tasks:

| Case | Source files | Related or self-test answers | Closed-case null answers |
| --- | ---: | ---: | ---: |
| Python orders | 7 | 3 | 3 |
| TypeScript dashboard | 7 | 3 | 3 |
| Release contracts | 7 | 2 | 4 |

The original 21 source-file bodies and 18 historical-search-note distractors are
frozen under `fixtures/`. The `.txt` artifact suffix prevents those samples from
being collected as EvalShot tests. Ordinary digest-bound task fixtures materialize
their original filenames under `benchmark_case/<case>/` in each trial.

The base repository is EvalShot commit
`7e5cfe865f2edf4dbaea7bab35607bf39e3b5f76`, which predates this suite. Every task
explicitly selects `repository.history: "commit-only"` in the canonical source
materializer. Checking out an old commit after a full clone would still expose
newer evaluator answers through Git refs and objects. The selected mode instead
limits the trial Git object store to the pinned snapshot commit and its tree.
Existing suites that omit this field keep their original history semantics.

Only case fixtures are added to that snapshot. `cases.json`, this guide,
provenance, and the command oracle remain in the harness checkout. The harness
passes only the task prompt to the agent; it does not place expected answers in
that prompt. Restricting local Git objects is not filesystem isolation: the
selected native host owns access outside the trial directory and network access.
A host that exposes or permits fetching evaluator files cannot establish a
blinded campaign merely from this layout.

Each new prompt names one concrete requested change and asks for its owning file.
The related test-file rule is deliberately explicit: a file under the case's
`tests/` must import, call, or read the owner directly or through implementation
files in that same case. If the owner is the selected test file itself, return
that file. Shared names, documentation, package membership, and test-runner
configuration do not establish this relationship.

Ten tasks therefore expect `verification_target: null`. This is a statement about
the complete frozen case, not an absence claim from a bounded search. The oracle
checks every case-file digest and rejects missing, modified, or additional case
files before admitting a result. Every file and symlink is included, including
paths under `__pycache__` and `.pytest_cache`. These tasks only ask the agent to
read source and propose locations. They do not execute the fixture code, and
their contamination policy allows **no generated files** anywhere in the trial
workspace. New source, symlinks, bytecode, and cache files invalidate the closed
case instead of extending its contents invisibly.

The oracle must also be able to enumerate the entire case. An unreadable
subtree invalidates case health and grading. Independently, the harness must
be able to enumerate the workspace. A failed final snapshot leaves the trial
incomplete even when the oracle already produced a grade.

`cases.json` records per-task source assertions, explicit reference chains, and
negative-evidence explanations. A separate parent agent inspected all 21 source
bodies and all 18 prompt/gold rows during this change. That source review is
recorded in `provenance.json`; it is not human approval, identity attestation, a
completed agent campaign, or a claim that the tests establish behavior.

The TypeScript `testMetricsPanel` helper merely returns the component result. It
has no assertion or test-framework registration. The three positive TypeScript
labels establish a source reference or test-file self-location only. The Python
checksum fixture similarly tests only one matching-checksum example.

## Conditions and limits

The frozen population is 18 tasks × bare/Hashmarks conditions × three replicate
IDs: **108 planned executions**. Arm order is deterministically counterbalanced.
Replicate IDs are pairing identifiers, not model RNG seeds. No execution is
started by validating or planning the suite.

Both conditions use the same existing native Codex adapter and the operator's
host-selected model configuration. The bare condition uses the existing `none`
subject. The assisted condition uses the existing isolated Hashmarks MCP adapter
and observes natural invocation; no task tells the agent to invoke Hashmarks.
The native adapter's `controlled_subject` setting separates ambient Hashmarks
plugin exposure from the selected treatment.

This suite currently uses the adapter's default MCP exposure. It does **not**
select or compare a navigation profile. That comparison requires a separately
declared subject configuration and a new experiment identity when supported by
the shared adapter.

The historical `native`, forced bridge, selective, and scout interventions are
not copied. The native host owns approval and sandbox policy; this suite does not
reproduce the old runner's `--sandbox read-only` setting. Read-only task intent
and the existing contamination checks are not a filesystem sandbox.

## Outcomes and reporting

The independent command oracle records separate booleans for proposed edit-file
and related test-file localization. A complete single JSON fence is semantically
gradeable but separately records format noncompliance. Duplicate keys, extra
fields, unsafe paths, multiple objects, and malformed JSON are ungradeable;
their location-correctness fields remain null rather than becoming observed
wrong locations.

Tasks explicitly select the shared command adapter's `structured-semantic-v1`
result format. The command emits `evalshot-structured-semantic-oracle.v1` with
semantic gradeability, success, status, normalized answers, answer shape, and
format compliance. The existing adapter validates those authored observations
and places them directly in canonical `oracle_grade`; it does not interpret the
agent's answer again. Gradeable outcomes require boolean success and a normalized
object. Ungradeable outcomes require null success and normalization. Process exit
status, declared success and semantic status must agree. Any field copied from
the envelope to the rubric must match, including the verdict and expected
answer. The adapter rejects malformed or contradictory results.

Canonical reports keep explicit unknown success as null. They exclude ungradeable
answers from semantic-success denominators and wrong-location counts while
retaining them in gradeability and format observations. Distinct normalized wrong
answers remain distinct in stability distributions. A correct JSON fence can
therefore be semantically correct and format-noncompliant without becoming an
incorrect-location observation. Existing `lexigram-v1` task definitions retain
their previous rubric-only projection and PASS/FAIL fallback.

The ordinary harness retains `PASS`, `FAIL`, `INCOMPLETE`, `INVALID`, and
`CONTAMINATED` outcomes, runtime identity, adoption, traces, and available cost
measurements. The suite's small `score.py` delegates to that canonical report and
adds a display of the already-produced oracle rubrics. It does not regrade
answers or add a ranking engine. Missing and infrastructure outcomes carry no
localization rubric. Task-contract `FAIL` remains separate from an observed
semantically incorrect location.

Revision 3 introduced its paired outcome rules in canonical report version 22.
Version 23 preserves them and checks saved attempt history. Version 21
reconstructed per-arm results from joint transitions and divided gain counts
by all selected tasks. Preserve its original interpretation for old reports.

Read `task_assistance_evidence` at two levels. Each arm's `successes` and
`failures` count its own gradeable outcomes, even if the other arm could not be
graded. `comparable_pairs` counts execution pairs. Only `gradeable_pairs` with
two qualified answers contribute gains, regressions or other transitions.
The decision summary counts baseline errors independently. When no baseline
answer was gradeable, headroom remains unobserved. For each type of subject
use, `gradeable_tasks` counts tasks with at least one such transition.
`gain_task_fraction` uses that denominator and stays null when it is zero.

The live matrix displays the terminal trial status when a later workspace
check or cleanup disqualifies a grade. The adoption summary retains invocation
telemetry while excluding those grades from semantic and format counts.

No historical Hashmarks receipts are rescored or merged into this new experiment.
The legacy scorer used a hardcoded test path for every task in each repository,
counted unfinished answers among wrong edits, and summed missing token observations
as zero. Those meanings are not retained. These diagnostics have no release gate,
overall model ranking, or demonstrated assistance-benefit claim.

## Findings carried into revision 3

| Model-free observation on revision 2 | Revision 3 result |
| --- | --- |
| An unreadable test directory escaped both inventories and let a null verifier pass. | Both inventories report enumeration failures. |
| Three wrong baseline answers paired with malformed assisted answers yielded zero baseline errors. | Three baseline errors remain visible, with zero gradeable pairs. Six malformed answers leave headroom unobserved. |
| A provisional correct grade appeared as a pass after contamination. | The matrix preserves the terminal status and the adoption summary excludes the grade. |
| A contradictory rubric could publish another verdict or expected answer. | The command adapter checks every shared field before accepting the result. |

## Findings carried into revision 2

Model-free reproductions exposed two interpretation errors during the migration:

| Reproduction in revision 1 | Revision 2 contract |
| --- | --- |
| The oracle marked malformed JSON ungradeable, but a real sealed receipt reached the canonical report as one semantic failure with `stable-incorrect` state and a `null` answer key. | Explicit semantic observations cross the shared command adapter boundary. Sealed-receipt regressions cover unknown answers, distinct wrong answers, and fenced correct answers. |
| Adding `tests/__pycache__/test_validation.py` passed case health and contamination checks, although it added a direct test of an owner with a frozen null verifier. | Case inventory excludes no cache paths, and read-only tasks allow no generated files. Added source, symlink, bytecode, and pytest-cache controls fail admission. |

These are harness and oracle contract checks using deterministic synthetic agent
traces. They establish the reporting and inventory behavior, not an observed
model failure rate or a benefit from Hashmarks assistance.

## Model-free checks

From the EvalShot root:

```sh
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/edit-verifier-localization-v1
./benchmark plan --suite benchmarks/suites/repository-intelligence/edit-verifier-localization-v1
python -m unittest benchmarks.tests.test_command_semantic_oracle benchmarks.tests.test_edit_verifier_localization benchmarks.tests.test_edit_verifier_localization_report -v
```

For a future explicitly selected campaign, copy the existing root `.env.example`
to a private configuration. Select the clean Hashmarks source and native host as
usual, then set the existing configuration fields:

```dotenv
BENCHMARK_AGENT=codex-native
BENCHMARK_SUITE_PATH=benchmarks/suites/repository-intelligence/edit-verifier-localization-v1
BENCHMARK_CAMPAIGN_ROOT=.benchmark-runs/edit-verifier-localization-v1
BENCHMARK_SCORE_SCRIPT_PATH=benchmarks/suites/repository-intelligence/edit-verifier-localization-v1/score.py
BENCHMARK_SCORE_OUTPUT_PATH=localization-score.json
```

The existing `check`, `prepare`, `run`, `report`, and `score` commands remain the
only workflow. `check` is model-free. `run --new` performs real inference and
requires deliberate runtime and cost selection. A selected six-execution smoke
can include both subjects and one task; it is not the full 108-execution result.

## Source provenance and license

Frozen fixture data comes from Hashmarks commit
`7c4778049d34c082aa0bfcdb203511910e181eeb`, specifically
`scripts/agent_evaluation/metrics_fresh_multi_repo.py` and the historical-note
construction in `metrics_blind_worker_ab.py`. The generators remain in Hashmarks
for its model-free product diagnostics; EvalShot does not import them at runtime
or maintain a second generator. The snapshot is intentional frozen evaluation
data. `provenance.json` retains source digests and each original task query.

The copied fixture data retains Hashmarks' Apache-2.0 license in
`LICENSE-Hashmarks.txt`. New task wording and oracle/report code belong to
EvalShot under its repository license. Fixture source bodies are unchanged;
the new prompts, per-task verification truth, host policy, scope, and experiment
identity differ from the historical runner.
