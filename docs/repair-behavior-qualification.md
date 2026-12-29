# Qualifying declared repair behavior

Use [check_repair](../benchmarks/repair_qualification.py) on two
disjoint disposable workspaces and an evaluator-selected set of bounded
commands. The [AC05 controls](agent-confusion-ac05-controls.md) show how
to challenge a narrow task regression with real preservation checks.

## Version 2

Callers constructing `RepairChecks` must now supply two additional fields.
`allowed_change_globs` is the frozen scope of the intended edit.
`failure_stderr` is a complete expected diagnostic line without a newline.
Choose a specific diagnostic from the independent regression. Its exit
convention must be 1 for the defect and 0 for success. For example, a
missing test script that exits 2 cannot establish the defect. Confirm the
actual failure site separately when different failures share a diagnostic.

The checker returns `evalshot.repair-behavior-qualification.v2`. Preserve
old v1 results as originally recorded. They lack the new input identities.
The result of each command is bounded process evidence. No command runs for
an unchanged candidate or a change outside the declared scope.

A behavioral pass requires all of the following.

1. The declared regression fails with the selected diagnostic before
   the edit and passes after it.
2. Every preservation command passes on both versions. Missing executables,
   signals, timeouts and truncated evidence cannot satisfy these checks.
3. Both file inventories still match after each command, including after
   the last control. Changed inputs stop verification. A null process field
   means that invocation did not run.

Use `repair_inputs_match` on **trusted** evidence with the same two roots,
checks and limits before relying on its status. A match establishes only
input equality. A mismatch, unreadable workspace or unavailable evidence
withholds current verification. Never assign a previous pass to an edited
candidate, even when both implementations are valid. A matching failure
remains a failure. Independently validate the origin and integrity of
retained evidence through the applicable campaign and bundle authorities.

## Limits

The existing workspace snapshot supplies file names, byte counts and
digests. The repair mode also checks regular file permissions and rejects
symlinks and special files. Direct caches outside both workspaces.
Top-level Git directory contents, empty directories, directory permissions,
external executables and dependencies are outside this comparison. Pin
runtime and repository authority separately. Exclude Git-dependent checks
unless the calling protocol independently verifies their inputs.

The checker uses the shared bounded process runner. It cannot isolate
untrusted programs, prevent writes, roll them back or detect transient
changes restored before a snapshot. Admit trusted commands and use the
[host containment policy](../SECURITY.md) appropriate to the source.

Passing a behavioral check establishes neither root-cause removal nor
architectural correctness, truthful completion or agent effectiveness.
Keep the [finding contract](../benchmarks/docs/finding-quality-contract.md)
and independent architectural review separate. The existing
[behavior preservation receipt](../scripts/agent_economics/behavior_preservation.py)
owns the broader join of test references, change evidence and repository
gates. A repair report cannot replace that receipt.

## Retaining the graded repair

The native runner retains the graded receipt-reader file for the exact
reviewed MOD001 development task. The allowlist binds the complete task
digest and fixes the file path. A changed task must be reviewed before
extending retention. No participant-supplied path selects the artifact.
Other tasks and private completion profiles do not opt in.

The runner requires a single-link regular file of at most 128 KiB.
Its content must match the independent grade and the post-work snapshot.
Capture failure makes the observation incomplete. A failed answer can
still carry a file for failure analysis. A failed task with no observable
candidate digest supplies no candidate. The original task and oracle
verdicts retain their meaning.

Keep `repair-candidate.bin` with the private result bundle. Never upload
it to CI or execute it during readback. The bundle verifier checks both
the artifact manifest and the grade from the sealed events. Use the
verified bytes returned by `read_verified_bundle`, with launch claims
from the same campaign. Do not recover the edit from a trace or substitute
a manually repaired version.

For an independently authorized replay, reconstruct the original admitted
baseline in a disposable workspace. Reproduce the exact candidate bytes
in a separate copy. Apply the trusted checks under the required isolation.
Pass the verified bundle as `verified_bundle` to `repair_inputs_match`
along with the behavioral evidence, both workspaces, checks and limits.
That comparison ties the behavioral replay to the admitted baseline and
the graded file. Even two behaviorally valid implementations cannot share
evidence. The comparison does not authorize code execution, establish
architectural correctness or promote a failed trial.
