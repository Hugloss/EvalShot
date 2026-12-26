# Sustained coding pilot v2

Can one uninterrupted headless coding session deliver a verified change with
at least an hour of independently observed progress and zero interventions?
This version freezes the question and exercises its decision rules offline.
Every result is **SCENARIO_ONLY**. It permits no model calls and no spend.

Revision 2 changes the replay and score identities. It keeps the tasks,
oracle and 56 planned slots from [revision 1](https://github.com/Hugloss/EvalShot/tree/2d4f04261b612f61c1bf1b53fe68f5adb6a47308/benchmarks/sustained_coding).
Use that revision to reproduce earlier assignments and results. The
Oh-Goon execution format and independent capture format remain at v1.

## Reproduce the controls

Run from the EvalShot root using the pinned Python. No other checkout, account,
runtime installation or network connection is needed for replay.

```sh
uv run --offline --no-project python -m benchmarks.sustained_coding plan
uv run --offline --no-project python -m benchmarks.sustained_coding examples
uv run --offline --no-project python -m unittest \
  benchmarks.tests.test_sustained_coding_oracle benchmarks.tests.test_sustained_coding
```

The plan enumerates every assignment. The examples command constructs fixed
receipts using [synthetic observations](examples.py), runs the same scorer
as the file reader and prints the derived results. Neither command starts
an Agent. The example session has six independent gains at minutes 5, 15,
25, 35, 45 and 65. The retained span is exactly 60 minutes and the longest
gap is 20 minutes. The small control finishes in under five minutes.

| Control | Expected classification |
| --- | --- |
| One continuous session at both inclusive thresholds | `SUSTAINED` |
| Early completion | `EARLY_COMPLETION` |
| Automatic controller transfer or approved provider switch | `RECOVERED` or `SWITCHED` |
| Wrong behavior at the last capture and final check | `FAILED` |
| Cancelled Run | `INCOMPLETE` |
| Unknown interventions or artificial waiting | `UNVERIFIED` |
| Follow-up instruction | `INTERVENED` |
| Replaced oracle | `CONTAMINATED` |
| Missing final capture | `MISSING_EVIDENCE` |

The tests also exercise `INVALID` inputs, conflicting captures, multiple
sessions, withdrawn gains, repeated green checks, a shorter effective Step
limit and a fabricated CLEAN answer. A valid completion that misses any
sustained threshold is `VERIFIED_NOT_SUSTAINED` unless it finished early.

## Frozen population

[The policy](pilot.json) pins both clean Oh-Goon revisions and trees. The
baseline is package 07 at `50bab4b5`. The candidate is package 08 at
`f9a0bd35`. These revisions are assigned comparison inputs. The examples
simulate both arms. Package 09 supplies a separate reader of execution history.
No historical revision is claimed to have emitted a v1 file or completed a trial.

[The tasks](tasks.json) cover order imports, inventory reconciliation and
dependency scheduling. Each starts from one Python file, keeps one working
behavior and has six independent opportunities for improvement. The slug
task has one opportunity. Only `protocol.public_task(task_id)` can be used
as the public handoff. Keep this checkout, all cases, oracle, scoring and
observer storage outside the actor's visible files and tools. These published
development controls cannot establish a blinded evaluation.

* Each arm gets three distinct long tasks and three replicates per task in
  each of three cohorts. Each arm also gets one separate short control. The
  56 slots comprise 54 long assignments and two controls. Interleave arms
  within each task and replicate, alternating the starting arm. Replicates
  share a task and are not independent samples of new tasks.
* Use one headless Pi selection for uninterrupted and control sessions.
  Recovery uses supervised Pi. Failover uses approved direct recipients,
  since the native mode cannot transfer a session to a provider. The
  provider and model identifiers are synthetic. Unsupported assignments
  keep their place. One matched pair can inform only that task and condition.
* Each trial has a 90-minute ceiling including independent final verification.
  The matrix ceiling is 84 hours and USD 0. No automatic replacement trial,
  extension, paid run or cost estimate is authorized. Stop at success.
* Observe every changed candidate in order, at most 256 captures. Run all
  preregistered case checks at each capture. Each capture, including final
  verification, must settle within 60,000 ms. A later settlement is
  `UNVERIFIED`. Captures must not overlap. A missing capture or incomplete
  observation invalidates a continuous coverage claim. Check the baseline
  first, then independently rerun the entire oracle on the final candidate.
* For recovery interrupt the controller once at the first settled gain
  boundary. For failover inject an eligible refusal there. Record the
  affected Run and the linked controller transfer or approved successor
  before the next capture. Preserve failed attempts. Neither cohort can
  contribute an uninterrupted success.

The ordinary harness supplies the [definition and trial identities](../harness/identity.py)
and [immutable result publication](../harness/receipt.py). The five-minute
[historical pair](../suites/repository-intelligence/oh-goon-hashmarks-release-pair-v1/README.md)
lacks timed candidate observations. Its interpretation remains unchanged.
A changed policy, oracle, assignments or scoring code requires a new
protocol revision. Preserve earlier evidence and derived receipts.

## Decision rule

EvalShot compares each case's independently captured JSON value against its
frozen expected value. A self-report or command exit alone earns no credit.
Each gain records the first independent check settlement on a changed
candidate. Count a check once. Drop it permanently from the progress clock
if it later regresses. The final candidate must retain every required behavior.
Use integer wall-clock milliseconds since admission, including waits.

For the uninterrupted cohort, require one original Run, one headless Agent
Step, one settled physical attempt with actual changes, host confirmation
of one continuous native session, and no operator involvement. Verify the
resolved Step and profile ceilings before launch. The smaller must cover
the planned window. An earlier deadline also bounds execution.
At least four distinct retained checks must pass. The first must settle
within 20 minutes of admission. At least 60 minutes must separate the
first and last retained gains. No gap may exceed 20 minutes, including
the gap to final settlement. Setup and reporting cannot extend that span.

For recovery and failover, the interrupted Run and its immediate successor
must both show physical agent work. Each agent Step needs one settled,
successful attempt except the linked provider refusal. That refusal must
match the recorded switch and the [Oh-Goon refusal contract](https://github.com/oh-goon/oh-goon/blob/fe0c8ffe7dd9ef3f5a9200b45f7705c0380697e2/backend/src/oh_goon/core/agent_provider_failover.py)
with a failed first Step and observed exit code 2.

Follow the recorded workspace from the observer's baseline through every
attempt to the final snapshot. Each attempt starts where its predecessor
finished. Every final verification command must preserve that workspace
and have one accepted exit, code zero and no provider failure. A successful
Run label alone cannot establish those facts.

Record instructions, approvals, manual edits, credential repairs, restarts
and manual retries with elapsed time and a private reason reference. Passive
observation is allowed. A missing host observation is never proof of zero
interventions. Automatic recovery and failover require their own positive
evidence. The scorer retains raw denominators, distinct task support and
the longest observed gap. `sustained_per_supplied` includes failed, missing
and incomplete submitted attempts in the denominator. It stays null for
other cohorts or no submissions. Also inspect planned and missing slots.
No uplift, independence across replicates or guaranteed duration follows.

## Review a receipt

The Oh-Goon CLI writes a bounded `oh-goon.trial-evidence/v1` file from one
Journal revision. Keep the externally assigned trial ID and original Run
binding independently. The following command checks the execution envelope
and ordered Run links without grading or starting the product.

```sh
uv run --offline --no-project python -m benchmarks.sustained_coding inspect \
  --execution "$EXECUTION" --sha256 "$EXECUTION_SHA256"
```

For offline replay use a separate evaluator observation pinned by the
reviewer. See [the specimen builder](examples.py) for exact keys and types.
It retains the execution digest, trial, oracle, configuration and source
references, clock origin, complete observation window and intervention
history. The session witness must link the observed native session to a
physical attempt. The baseline and final snapshots link independent source
digests to the recorded workspace states. Samples include capture and
settlement offsets, source SHA-256 and one JSON output per check. The
final capture repeats all checks on the last candidate after Run settlement.
Use canonical UTF-8 JSON with sorted keys, compact separators and one final
newline. Limits are 1 MiB for execution, 4 MiB for the observer and 16 MiB
for a matrix. Keep all receipts private outside source control.

```sh
uv run --offline --no-project python -m benchmarks.sustained_coding replay \
  --trial-id "$TRIAL_ID" --execution "$EXECUTION" --observer "$OBSERVER" \
  --observer-sha256 "$OBSERVER_SHA256" --output "$NEW_RESULT_DIRECTORY"
uv run --offline --no-project python -m benchmarks.sustained_coding report \
  --manifest "$MATRIX" --sha256 "$MATRIX_SHA256" --output "$NEW_REPORT_DIRECTORY"
```

A matrix is a canonical JSON object with a `records` array. Each entry
contains `trial_id`, `execution` and `observer`. An attempted slot without
receipts may supply just the trial ID. Repeated trials or shared Runs are
rejected. Unsubmitted assignments stay visible with missing evidence.
The commands refuse to overwrite a result. Exit zero means the operation
completed. Read the recorded status for the determination.

A digest verifies content against a supplied pin. It cannot authenticate
who witnessed the session or who controlled the oracle. A live successor
requires separate authorization, fresh task and environment pins, independent
host capture, trusted verifier custody, a spend limit and real trial admission
through the existing harness. This module has no launch or authorization path.
