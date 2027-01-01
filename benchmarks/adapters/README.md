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
