# SWLANG001 · Public choice trials v1

Design baseline `2c319a2bcb91e8dd756c530c6a1e9c6c5a3ed1cf`. Freeze this
profile before its implementation and controls. The original
[SWLANG001DEV001](PROTOCOL_SWLANG001_DEV.md) grades complete prediction
files. This profile maps that frozen public inventory to individual native
trial definitions and a structured semantic oracle. Authored labels stay
provisional. Every such comparison remains public, nonblind and unqualified.

## Frozen selection

Call `benchmarks.swedish_language.trials.build_suite` with keyword arguments.
The result is a native `SuiteDefinition` rooted at this module's directory.
Construction and `validate_suite(suite)` perform no launch or model work.

- `repository` is the explicit URL, Git commit and tree of an inert fixture
  for existing workspace materialization. Normal optional history semantics
  apply. Use a matching local source for offline execution. The model
  receives no workspace, mutation, command, subject tool or fixture files.
- `models` maps 2–12 opaque slots to configurations comprising `model`,
  `weights_sha256`, `provider` (exactly `host_build_sha256` and
  `runtime_sha256`), `temperature` and `max_tokens`. Require distinct
  model and weight pairs and identical decoding settings. Sort slots by
  name. Declarations do not authenticate the loaded model or host.
- `case_ids` is an explicit nonempty tuple of unique public short IDs
  or defaults to all cases. Preserve the frozen interleaving of both
  presentations. A subset supports only a diagnostic of that subset.
  Use the same nonempty tuple of distinct nonnegative `replicate_ids`
  for every model, defaulting to `(0,)`.
- Set `timeout_seconds` to an integer from 1 to 300, default 30. Every
  task is read-only with no permitted file changes, no tool calls and
  a 2 MiB output budget. Agent adapter `swlang001-completion` and
  control subject `none` are fixed. Context overrides are forbidden.

Each task ID joins the short ID and arm with a hyphen. The exact user
content is the [host canonical encoding](../harness/host_input_attestation.py)
of the approved `development.inputs()` row, without a trailing newline.
Use the frozen Swedish instruction as the system message. The task
family is `swlang001-choice`. Its oracle metadata carries the harness
`identity.digest` of the short ID, the arm and the track as required by
[attempt accounting](PROTOCOL_SWLANG001_ACCOUNTING.md). Reconstruct the
entire suite from the selection and reject differences in root, commands,
source, tasks, conditions or participants before execution.

## Independent oracle

Use the existing bounded command oracle with `structured-semantic-v1`
and exactly `{python} -I -S -B {suite}/choice_oracle.py` followed by
`health` or `grade`, the case digest and arm. Health checks the pinned
case and presentation. Grade reads the existing private observation file
and uses only `payload.final_message`. Never pass the expected choice to
the host or take it from a supplied observation.

`choice_oracle.decision(case_id, arm, answer)` accepts the case digest,
arm and raw assistant text. Trim surrounding whitespace, then recognize
only lowercase `a`, `b` and `null`. Reverse the pinned answer for the
swapped arm. Explicit `null` is a gradeable abstention. Other text is
ungradeable and cannot count as abstention. Keep the two presentations
separate through grading. Exit 0 for correct, 1 for wrong or ungradeable,
and 2 for invalid oracle input or source. Exclude raw answers, paths and
expected choices from diagnostic output. Keep native receipts private.

Test exact source projection, complete matching across slots, both orders,
ambiguous controls, forged grades, profile drift and actual bounded oracle
execution with synthetic observations only. This profile authorizes no
provider use, training or hidden evaluation.
