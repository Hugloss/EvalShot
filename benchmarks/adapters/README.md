# Benchmark adapters

Adapters isolate product/model-specific mechanics from experiment definitions.

Roles are independent: **subject** (capability under evaluation), **agent** (execution participant), and **oracle** (independent grading authority). A subject must never be its own oracle. The `none` subject is a first-class control.

Adapters expose concrete identity/version/provenance and preserve raw observations. Startup failure, unavailable dependency, timeout, or failed oracle healthcheck remains infrastructure evidence and is never rewritten as a product FAIL.

The `oh-goon` agent adapter delegates coding to Oh-Goon's public CLI and original
Run/Step owners. It accepts explicitly selected native uv runtimes, public
providers catalogs, and supply receipts; native authentication remains opaque.
Its integrated mandatory Hashmarks evidence is distinct from an additional
EvalShot MCP subject. The versioned
[release-pair diagnostic](../suites/repository-intelligence/oh-goon-hashmarks-release-pair-v1/README.md)
compares two released dependency versions without a bare arm.

## Comparing Hashmarks checkouts

A single unpinned Hashmarks subject uses `HASHMARKS_BENCH_SOURCE` as before.
For two builds, give each subject a distinct ID, keep the adapter and tool
identity `hashmarks`, and freeze these four fields in each subject's
`configuration.source_binding` before admission.

| Field | Required value |
| --- | --- |
| `role` | `baseline` or `candidate`, matching the ID when it uses one of those names |
| `commit` | Full lowercase Git commit ID, 40 hex digits |
| `tree` | Full lowercase Git tree ID, 40 hex digits |
| `executable_sha256` | SHA-256 of that checkout's installed `.venv/bin/hashmarks` launcher, 64 lowercase hex digits |

The two roles must name different commits and trees. Keep absolute checkout
paths in the controller's private environment file under
`HASHMARKS_BENCH_BASELINE_SOURCE` and `HASHMARKS_BENCH_CANDIDATE_SOURCE`.
Only the selected installation is passed as `HASHMARKS_BENCH_SOURCE`.
Bare trials in this suite receive neither installation. Keep local authority
records private, including resolved paths. Reinstalling a launcher may
change its bytes and require a new frozen definition.

The [binding tests](../tests/test_hashmarks_source_binding.py) exercise
selection, clean source checks and launcher verification without inference.
These checks cover the Git checkout and launcher. They do not attest every
dependency in the environment. The existing required-tool contract still
requires a matching server ID. Optional tool exposure, cache state and
paired reporting need separate verification before scoring a comparison.

## Optional caller reviews

[Caller review v1](caller_review.py) is an opt-in Python integration for the
[Hashmarks caller study](https://github.com/Hugloss/Hashmarks/issues/851).
The ordinary campaign admission, launch claims, strict oracle and sealed
bundles still own the result. A suite cannot select executable host code.
No live provider or sandbox is bundled with this adapter.

### Reproduce the offline controls

Run from the EvalShot root with the repository Python version. The first
command exercises the individual controls. The second runs the complete
one-case matrix through admission, both turns, the oracle and verified readback.

```sh
taskset -c 0,1 uv run --no-project python -B -m unittest \
  benchmarks.tests.test_caller_review benchmarks.tests.test_caller_transition \
  benchmarks.tests.test_caller_readback benchmarks.tests.test_caller_pairs \
  benchmarks.tests.test_caller_study
taskset -c 0,1 uv run --no-project python -B -m benchmarks.tests.test_caller_study
```

The [fixture](../tests/test_caller_review.py) supplies synthetic installations,
host observations, answers and usage. Its 64 scripted assignments cover 16
combinations of interface, cache, effort and comparator. The runtime scope
is `control`. The output is useful for checking the accounting only.

### Freeze a comparison

Use one suite and separate results root per split, channel, cache, effort
and comparator. Select one `caller-review-v1` agent. Its only configuration
entry, `caller_review`, is the [CallerProfile](caller_review.py) object.
Freeze the following fields before collecting evidence.

| Fields | Values |
| --- | --- |
| `schema`, `scope` | `evalshot.caller-review.v1`, then `control` for simulations or `observed` for independently monitored execution |
| `host`, `host_sha256`, `model` | Exact host version, host executable digest and resolved model |
| `split`, `channel`, `cache`, `effort`, `comparator` | public/private, CLI/MCP, cold/warm, low/high, bare/baseline |
| `transitions` | Map `replacement` to the private CallerTransition digest if present. Otherwise use an empty object. |

Name the two conditions and subjects `candidate` and the selected comparator.
Use `none` for the bare adapter and the checkout pins above for each assisted
subject. Pair replicates 85101 and 85102 using
[arm_order](../harness/caller_pairs.py). Keep the same prompt, source,
instructions, task IDs and strict `expected-json-v2` answers across the
grid. Use commit-only history, read-only tasks and empty edit allowances.
The controller removes Git metadata from worker view. Do not stage a
mutation or any after image. The budgets are 600 seconds, 100 tool calls
and 50,000,000 output bytes. A new suite and runtime freeze are required
before any empirical run. A historical preview cannot serve as admission.

### Supply the monitor and execute

Only the operator can supply a [CallerHost](caller_review.py). The monitor
is trusted code outside the worker. It must enforce the budgets and actual
isolation, observe the effective runtime and complete tool inventory, and
bind the opaque session and state IDs to the claimed attempt. Never construct
observations from requested settings or worker answers. Missing host support,
unverified effort or a conflicting observation stops admission. A host that
cannot enforce these restrictions is ineligible.

- Expose only list, read and search over the assigned workspace. Deny writes,
  network, shell, history, controller inputs and every other checkout. Bind
  just the root guidance, at most 65,536 bytes. Keep prompts uncoached.
- Offer the selected tool through a constrained CLI action or the neutral
  Hashmarks MCP catalog, never both. CLI argv and private state paths are
  controller inputs. Use independent discovery state for MCP. Defer activation
  of the actual worker state until first use. Warm assisted setup needs one
  successful controller sync with an indexed source. No sync runs for bare
  or cold controls.
- Supply the monitor to `admit_campaign(..., caller_host=monitor)` and
  `run_trial(..., campaign=campaign, caller_host=monitor)`. Follow the
  full frozen order. Launches cannot be replaced. The session returns
  [TurnEvidence](../harness/caller_transition.py) from observed requests,
  complete per-turn usage deltas including tool definitions and follow-ups,
  and observed source lines when available. Count cached input only once.
- For the v1 replacement case (or a v2 case with a declared transition),
  also pass `caller_transition=plan` to `run_trial`.
  Keep the second image and its witness private. After the first verified
  source read, the controller installs the complete replacement in the same
  disposable workspace, checks removals and content, then sends the frozen
  follow-up in the same session. Only the terminal answer can be graded.

### Interpret the report

Call [build_caller_study](../harness/caller_study.py) with the full grid of
`(suite, results_root)` pairs. Each campaign retains its own pin and complete
environment. The common comparison excludes only the verified source root.
Provide two agreeing independent `CallerReview` records per annotated receipt.
Their issuer identities and independence require external review. Missing
annotations stay unknown. Keep raw traces, prompts, result bundles, local
paths and reviewer records private.

The report separates candidate versus bare and candidate versus baseline.
It shows scheduled and gradeable populations, use and error counts, separate
exact and possible locations, setup, edit and elapsed time, token and follow-up
differences, and leave-one-case-out summaries. First use and later work measure
assisted tool durations. Savings describe matched, measured pairs only.
Undefined denominators stay null. The report never grants launch permission
or declares an empirical win.

### Reuse paired review analysis for new studies

For a new repository or subject comparison, the report projection in
[caller_pairs.py](../harness/caller_pairs.py) now accepts an explicit
`PairedReviewDesign` via `paired_review_report`. The new report schema is
`evalshot.paired-review.v2`. Freeze the namespace, selected splits and their
ordered case membership, interface/cache/effort labels, comparator roles,
candidate role, and an even set of distinct replicate IDs before observing
results. `bare_arm` is optional and identifies a native-only comparator when
present. Use `paired_arm_order` to calculate the alternating order for a
case and stratum. Each comparator must have distinct candidate assignments.
No #751 source, #851 repeat IDs, or particular project is required by this
projection. The existing `CallerSlot` and `CallerObservation` transport the
verified assignments and observations; do not generate or regrade receipts
from the report.

Each resource in `paired` reports full scheduled `before`, `after` and
`delta` totals, measured and qualified pair counts, and `saved_percent`
in percentage points of baseline consumption. The qualified percentage
requires both answers passing and both measurements available in **every**
scheduled pair, with a positive baseline total. A more expensive passing
candidate has negative savings. The former v1 `savings` field represented
a raw fraction over matched gradeable pairs. Do not mix it with this metric.
If the full population is gradeable and consumption falls, the signed
accuracy change (a fraction) divided by the total reduction appears as
`accuracy_change_per_unit_saved`. Missing totals or zero reduction leave
this ratio unknown.

Supply independently reviewed `CallerDiagnostics.supported_decision` on
passes to calculate each arm's `cost_per_supported_decision`. Include all
measured failures and unsupported passes in its numerator. Incomplete
outcomes, missing support reviews on passes, no supported decisions or
missing measurements leave the corresponding ratio unknown. Keep observed
unused setup, service times, requests, estimated tokens and wire bytes
separate. Optional `cached_input_tokens` are already a subset of input.
The current sealed caller reader leaves that subset unknown.

For location diagnostics use `TargetLocationEvidence`, with tuples of
`(target_id, path, line, kind)`. Freeze target IDs in the independent oracle;
qualify them by source and symbol when comparing different repositories.
Repeated observations of the same target/location/kind count once, but two
different targets on one line count separately. A same-line observation of
the wrong target is a miss and a spurious observation, not an exact match.
Legacy line-only evidence is not admitted to this target-aware projection.
The `by_target` and `by_kind` diagnostic summaries supplement the sealed
decision grade; they do not prove runtime invocation or causality.

`caller_pair_report` and v1 campaigns passed to `build_caller_study` retain
the original caller-review v1 design and report meaning. The standalone
projection cannot supply a host monitor or authenticate receipts. New studies
still need their own pinned suites, independent oracles, verified campaign/receipt
reader and isolated host. No inference is needed to exercise the
[generic reporting controls](../tests/test_caller_pairs.py):

```sh
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_caller_pairs
```

The controls include a different 64-slot design with four repeats, comparators
that give opposite token-savings signs, missing and zero-denominator pairs,
whole-case/split omissions, reordered assignments, reused trials, and
same-line distinct/wrong-target locations. A byte-digest check preserves the
original v1 report. Synthetic results establish the projection contract only.

### Admit a new Hashmarks review design (v2)

Select `caller-review-v2` and `evalshot.caller-review.v2` for newly frozen
studies. The `caller_review` configuration has the same host, model, scope,
split, channel, cache, effort, comparator and transitions fields as v1 plus
a required `design` JSON object. For example, a small study with four repeats
may declare:

```json
{
  "namespace": "invoice-review-v1",
  "splits": ["validation"],
  "interfaces": ["CLI"],
  "caches": ["cold"],
  "efforts": ["low"],
  "comparators": ["bare"],
  "replicate_ids": [11, 19, 23, 71],
  "candidate_arm": "candidate",
  "bare_arm": "bare",
  "cases_by_split": {"validation": ["renamed-invoice", "static-invoice"]}
}
```

All grid campaigns must carry exactly the same design and each split's tasks
must match its declared case order. Each campaign selects one stratum, uses
both arms, and freezes the exact repeat IDs and order from `paired_arm_order`.
The transition map may name any subset of the campaign's task IDs, binding
each to the independently supplied plan digest. A task not in the map must
have no transition plan. Predeclare all inputs before admission; the transition
controller still only accepts its existing closed, flat source images and
unchanged follow-up protocol. Case names alone are not authorization for edits.

This adapter supports the same CLI/MCP, cold/warm, low/high and bare/baseline
surfaces (or declared subsets), with the fixed `candidate` role. Set
`bare_arm` to `"bare"` if present or null/omit it otherwise. Arbitrary project
or task identities do not mean arbitrary tool capabilities. Task budgets,
read-only policy, source pins, host/monitor trust, two-core affinity,
independent grading, launch order and sealed receipt checks remain unchanged.
Use a fresh campaign; do not convert a v1 campaign to v2.

`build_caller_study` verifies every campaign and rejects mixed designs or
schemas before returning `evalshot.paired-review.v2` for v2. It also checks
the whole declared grid, with distinct candidates and independent target-aware
annotations. The report's `evidence_scope` preserves `control` vs `observed`.
A valid report alone cannot qualify a live result.

The new [sealed-control tests](../tests/test_caller_study.py) run 16 attempts
across two custom cases and four nonconsecutive repeats: 8 deliberately correct
and 8 deliberately incorrect answers. Both arms have zero matched accuracy
difference, and each arm's wrong-target annotations retain 8 misses and 8
spurious observations rather than being credited for the shared source line.
They reject invalid repeat membership, reordered cases, unknown transitions,
mixed designs, changed edit permissions and an absent monitor. No live model
or actual Hashmarks benefit is established by these controls.

## Model completion trials

The [completion adapter](completion.py) runs tool-free chat requests through
EvalShot's native campaign runner. A suite supplies the questions, instructions
and independent grading contract. Only the operator can supply a host.

### Develop offline

Run the [English and Spanish controls](../tests/test_model_completion.py) and
the [Swedish exchange controls](../tests/test_swedish_exchange.py) with
synthetic captures. These tests use no provider, account or live model.

```sh
uv --offline run --no-project python -B -m unittest \
  benchmarks.tests.test_model_completion benchmarks.tests.test_swedish_exchange
```

For a new language, follow the `write_suite` example in the controls. Use the
ordinary [suite loader](../harness/suite.py) and freeze these inputs.

- Use the `model-completion` agent with no capabilities. Its configuration
  contains `instruction`, `model`, `weights_sha256`, `temperature`, `max_tokens`
  and a `provider` object with `host_build_sha256` and `runtime_sha256`.
- Use a `none` control subject, unique condition IDs and explicit
  `replicate_ids`. Keep the task read-only with a pinned local Git fixture,
  no mutations, fixtures, tools, context overrides or allowed changes.
  The system message is the instruction and the user message is the task
  prompt. The model never receives the workspace or the oracle's expected object.
- For data-only tasks, use `expected-json-v2` with `configuration.expected`
  set to the answer object. The oracle compares canonical JSON, preserves
  value types and rejects duplicate keys, invalid Unicode and nonfinite numbers.
  Existing `expected-json` definitions retain their original semantics.
- The [Swedish choice suite](../swedish_language/TRIALS.md) uses the same
  execution path with its frozen instruction, paired order, command oracle,
  v1 receipts and reporting. Its existing definition identities stay unchanged.

Use `preflight_trial` and `admit_campaign` with a local source to check the
selected tasks and prepare a campaign without inference. A ready adapter
establishes local readiness only.

### Evaluate with an authorized host

Pass a [CompletionHost](completion.py) for the approved campaign and condition
to [run_trial](../harness/runner.py). The optional
[HTTPS factory](../harness/trusted_http_provider.py) is `completion_host`.
The operator supplies the endpoint, credentials, verification key, one-time
reservation and independent observer. The host enforces authorization, actual
model and runtime identity, spend, retention and the hard wall-time limit.
Keep keys, original exchanges and result bundles private.

The host receives the admitted attempt, the exact request bytes and the timeout
only after a launch claim. It returns a `Capture` with the original request,
response and authenticated receipt. The request and response each have a
2 MiB limit. A smaller task `max_output_bytes` further bounds the response.
The [verifier](../harness/host_input_attestation.py) uses the expected
attempt to select the protocol. For `model-completion`, the receipt schema and
HMAC-SHA256 domain are `evalshot.model-completion.v1` (domain followed by a
NUL byte). The case ID is the harness digest of the task ID. The manifest
digest covers ordered task ID and prompt pairs. The request also binds the
instruction and decoding settings. A generic attempt has no paired order.

Missing or mismatched hosts stop execution before setup. Missing, invalid or
late evidence after launch leaves the trial `INCOMPLETE` without grading.
A verified answer can pass or fail independently. A matching receipt authenticates
the host's assertion. Empirical claims still require independent observation of
the actual model and the experiment's qualification evidence.
