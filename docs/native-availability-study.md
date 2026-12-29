# Native Hashmarks availability measurement

The explicit study report is separate from historical subject-use qualification.
The latter requires at least one invocation and usable result in each subject
condition; it remains unchanged. An availability study must be able to measure
zero adoption after proving the admitted server catalog, native configuration,
complete supported MCP telemetry, and independent task outcome.

Run this read-only command against an existing frozen suite and native campaign:

```sh
uv run --no-project python -m benchmarks.harness.availability_study \
  --suite /path/to/frozen-suite \
  --results-root /path/to/run/results \
  --baseline-condition codex-bare \
  --available-condition codex-hashmarks
```

Version 3 preserves unknown outcomes when a command oracle returns an
ungradeable or contradictory nested rubric. This matches the confusion
report and leaves earlier reports and sealed task verdicts unchanged.
The study reads the trace bytes verified with each receipt and checks the
selected receipt digests against the canonical report. A changed selection
or replaced receipt between reads prevents publication.

The schema is `evalshot.native-availability-study.v3`. The command reuses bundle,
campaign, scoring and runtime-comparability checks. It requires matching tasks,
replicate identities, native agent and declared context in the two selected
conditions. Every selected arm must contain each task/replicate key **exactly
once**. Duplicate assignment keys are rejected before reporting or scoring,
even when both arms collapse to equal sets; a later dictionary projection must
not silently overwrite a frozen trial slot. Frozen trial `definition_id` values
must also be unique, including across arms: the receipt selection uses those
identities and must never collapse two distinct task/replicate assignments. Codex must use `native_host=true`; forced OpenCode tool diagnostics
cannot enter this optional-availability comparison. No suite or campaign is
created, edited, resumed or executed by the command.

The primary comparison retains **every frozen assignment**, including
non-invokers, missing trials and unknown outcomes. Unknown task outcomes remain
unknown, never failures or successes. Incomplete arms have a null success rate
and explicit best/worst outcome bounds over the assigned denominator. Paired
mean differences require complete study measurements. Authority epoch taint
suppresses paired differences. This report is descriptive and performs no
significance test, model ranking or causal attribution.

Version 2 uses the canonical report's semantic outcome rule and requires an
explicit oracle verdict. A repository-location oracle may record both
`semantic_gradeable=false` and `semantic_success=false` on a malformed answer.
That assignment has unknown correctness. It contributes to the assigned
denominator and the bounds, with no known paired difference. A gradeable
wrong answer still counts as a failure. The instructed arm in the native
evidence pilot uses the same rule.

Reproduce the [version 1 projection](https://github.com/Hugloss/EvalShot/blob/eed6c48919a530f0390fca21e4ed5269bdbbe346/benchmarks/harness/availability_study.py)
with its pinned source. It could count an ungradeable location as a failure.
Version 2 changes the derived report only. Existing receipts, assignment IDs,
oracle verdicts and historical reports keep their original interpretation.

The report reads Codex JSONL and OpenCode session exports through the existing
adapter parsers. A complete supported trace can establish zero observed MCP
invocations. An absent, malformed, unfinished or unsupported trace, or opaque
OpenCode `execute` metadata, cannot establish zero. A positive direct invocation
survives partial telemetry. The final native answer is joined to the answer in
the independently graded receipt; a mismatch blocks study qualification.
Native `turn.failed` and `error` events also invalidate complete-telemetry
qualification, even if a later `turn.completed` appears in that same trace.
Directly observed positive Hashmarks calls/returns remain operational diagnostics,
but a failure-bearing trace cannot establish **zero** use, clean tool ordering,
or a qualified study result.
These scopes do not establish exhaustive shell or nested-agent activity.

Native completion-order diagnostics record the first **completed, tracked** tool,
its canonical class and the first completed Hashmarks-call ordinal.
An adapter-supplied list of subject ordinals is admitted only if it exactly
equals the positions of subject-classified tools in the observed completion
sequence. Missing, duplicate, out-of-order or foreign ordinals make the
completion-order diagnostic **UNKNOWN**, even if the broader native trace
was otherwise complete. The same existing routing classifier owns the
correspondence; this check does not establish host/model tool decisions. Complete
traces with no tracked calls are distinct from incomplete traces with unknown
order. The assigned availability arm additionally reports counts for
subject-first-completed, other-tool-first-completed, no tracked tool and UNKNOWN,
without discarding invalid or contaminated assignments. This is not a measure
of the agent's first *decision*: parallel tools can complete out of launch order,
and neither completion order nor an MCP return establishes model-request
inclusion or actual model attention. The existing native `mcp:server/tool`
name spelling is classified by the single shared routing owner.

Codex item events must also occur strictly between the one admitted
`turn.started` boundary and its terminal `turn.completed` marker. A tool
event before the turn begins cannot count toward complete native telemetry,
even if the trace eventually includes a final answer and clean terminal marker.
Directly observed positive subject completions still remain operational
diagnostics, never proof of model delivery or a qualified study.

Native item-ID reuse also binds the item type and, for MCP calls, the exact
server/tool pair across **starts, updates and completions**. Updates must not
rewrite an already observed item identity or appear after its completion. A completion with
the same ID but a different tool type, server or operation invalidates
complete-telemetry qualification and therefore cannot be credited as a
confirmed absence or success. Historical completion-only exports remain
readable without retroactively claiming start evidence.

The new Codex start-order diagnostic is stricter: it requires a complete
single-turn native trace, unique item start/completion identities, and matching
tracked tool names in both phases. Duplicate IDs, start-after-completion,
unpaired tool starts, and historical completion-only exports leave the start
order **UNKNOWN**. OpenCode currently supplies no comparable native start-event
sequence and therefore remains UNKNOWN for this metric. The availability study
keeps all assigned trials when reporting observed start-first, other-first, no
tracked tool and unknown counts. A start is a host-observed action, not proof of
the model's internal first tool-selection decision, submitted-model-request
inclusion, attention, or an improvement in task correctness.

An independently observed Codex `item.started` MCP event is also reported
as `subject_start_observed=true` even when the run never completes. A verified
start does **not** prove a successful tool return, request inclusion, agent
attention, or task correctness. Conversely, a completed MCP call does not
prove a matching start event in historical completion-only exports; missing
start evidence is `null`, not false. The assigned-population
`native_subject_start_diagnostic` distinguishes positive observed starts from
`not_established` with no adoption-rate claim. OpenCode exports remain
unqualified for this Codex-specific native start observation.

The admitted MCP **server catalog** is not the catalog submitted to a model.
Likewise, a successful nonempty native tool return is not submitted-request
inclusion, attention or comprehension. The successful-return subset is a
post-assignment diagnostic and never replaces the primary denominator. Current
native exports do not establish submitted-model-request inclusion, so the
model-delivered subset and host catalog inclusion remain **UNKNOWN**. No host
attestation is synthesized from exports or checksums.

Missing catalog proof, missing assignments, incomplete telemetry, unjoined
answers, unknown oracle outcomes and baseline Hashmarks MCP contamination are
reported per trial. A verified Codex `item.started` for Hashmarks in the
**bare control** is explicitly classified as
`baseline-subject-start-contamination`, even when the command was interrupted
and there is no observed completion. This is operational evidence of a start,
not of a tool return, model-request inclusion, or model attention. Complete
subject invocation contamination remains separately reported. A well-measured zero-invocation availability arm can qualify
even when the historical subject-use report correctly remains `FAIL`.

The assigned-trial invocation counts remain visible even when the experiment
is unqualified, but `voluntary_adoption.rate` is then `null` and
`rate_qualification` is `unqualified-operational-counts-only`. Only a
qualified complete study publishes a rate, including a legitimate measured
zero. This prevents an invalid or contaminated campaign from presenting
operational call counts as a qualified adoption estimate.

This prerequisite supplies measurement, not an effectiveness result. Freeze a
fresh study protocol, task/oracle provenance, cost budget and sampling analysis
before a live campaign; do not rewrite historical frozen suites to reuse their
identity for a different experiment. Host-request capture, inference/adoption
effects and power for held-out confirmation remain separate follow-up work.

## Reporting a separately admitted pair

The default v3 reader and the v4 catalog-notice reader expect the full
suite selection for the two arms. For a campaign admitted with a smaller
selection, use the v5 diagnostic with the original approved suite and
that campaign's own store.

```sh
python -m benchmarks.harness.availability_study \
  --suite "$APPROVED_SUITE" --results-root "$RESULTS" \
  --baseline-condition none-opencode-native \
  --available-condition hashmarks-opencode-native \
  --schema evalshot.native-availability-study.v5
```

Version 5 uses the v4 trace rules. It selects every definition from the
saved campaign authority before reading results. It rejects an empty,
duplicate, unknown, mixed-arm or unmatched selection, extra receipts,
review mismatches and authority changes during readback. A missing
receipt remains an assigned unknown and withholds qualification. An
unqualified study returns exit code 2. The planning reader accepts the
same explicit schema. No caller-supplied task filter can remove a failure.
