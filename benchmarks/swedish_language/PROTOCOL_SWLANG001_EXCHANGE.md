# SWLANG001 · Admitted public development exchanges v1

Base `2c319a2bcb91e8dd756c530c6a1e9c6c5a3ed1cf`. Preregister this
profile before implementing the adapter or simulating responses.
[SWLANG001DEV001](PROTOCOL_SWLANG001_DEV.md) already owns the public
content. [Completion receipt v1](../linguistic_meaning/PROTOCOL_SWLANG001_HOST.md)
checks one exchange but cannot decide which attempt the runner launched.
This profile binds those two contracts through native campaign admission.

## What is admitted

Use the `swlang001-completion` adapter only for a reconstructed public
choice suite, the empty subject and a caller-selected local Git source.
Keep the existing pinned checkout, health check, workspace, campaign,
contamination, retry and bundle owners. No model sees the workspace or
the oracle. Require explicit replicates and the entire frozen selection.
Reject a changed prompt, oracle command, task, subject, capability or
suite root before materialization. A dry admission can validate the
adapter and oracle without reaching a provider.

For execution, pass an explicit `CompletionHost` to `run_trial`. The
operator selects its campaign and condition, verification key and trusted
exchange function in process. Keep credentials, endpoints, captures and
host keys outside the suite, the workspace and public logs. The default CLI
and a task definition alone cannot activate this path. Reject an absent
or mismatched host before claiming an attempt. Reject authority drift.

## One exchange

After the durable launch claim, derive `CompletionAttempt` from the saved
campaign, definition, durable trial ID, numbered launch, replicate,
opaque case ID, order, model, weights, host and runtime pins. Use the
frozen full public input JSONL digest even for a declared subset. The
definition and campaign bind the selection.

Serialize the outbound request with the [host canonical encoding](../harness/host_input_attestation.py).
Its two messages are the exact development instruction and the task's
canonical approved public input. Bind both messages, temperature,
max_tokens and full request bytes. Pass only the attempt, serialized
request and timeout in seconds to the trusted host. The host keeps
assignment metadata out of the model input. It owns inference, independent
observation of effective settings, a hard deadline, bounded capture,
signing and private retention by (trial ID, attempt). It returns
`Capture(request, response, receipt)` with the original bytes. A trusted
integration must enforce the deadline externally. This synchronous
adapter cannot interrupt an uncooperative host.

Check exact request equality and verify the host receipt before extracting
the assistant text from the same raw response. Seal that text as the agent
answer and the receipt SHA-256 in the terminal event. Retain the exchange
digests in the trace. Grade only the verified answer through the independent
command oracle. Failures and missing or rejected captures stay incomplete.
Preserve host timeouts separately. Never echo exceptions, response bodies
or keys in failure diagnostics. No internal retry or unsigned fallback.

## Evidence limit

This is an opt-in API for an external model host. No provider, cost,
endpoint, host implementation or credential is selected by this protocol.
Use synthetic host fixtures for the complete lifecycle tests. Include
receipt substitution, nonmatching scope, timeouts, redaction, replay,
changed controls and an independently rechecked paired report. Successful
tests establish harness behavior only. This profile always uses public
provisional labels and remains unqualified for a hidden benchmark.
