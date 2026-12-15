# SWLANG001 · Optional host HTTPS exchange v1

Base `2c319a2bcb91e8dd756c530c6a1e9c6c5a3ed1cf`. This is a trusted host
implementation of the [exchange contract](PROTOCOL_SWLANG001_EXCHANGE.md).
Keep it separate from suite data and default validation. Test with a
synthetic opener only. No model or credential is selected here.

An operator may supply an approved HTTPS origin, the exact chat completions
endpoint, a host credential and independent observer callbacks to
`trusted_http_provider.swedish_completion_host`. Pin an admitted
public suite, campaign, results root and one model condition. The factory
checks the selection without contacting a provider. The credential never
enters the suite, callback arguments or evidence.

For each exchange, reconstruct the expected public request and assignment,
check the current launch claim and require the attempt to be active.
Reject completed or stale attempts. Before any provider I/O require the
independent observer to reserve that attempt once, check actual model and
runtime pins, enforce the authorized budget and confirm the request and
destination. Failure consumes the reservation. The external host owns
durable reservation state, wall-time enforcement and retry policy.

Reuse the existing single-attempt, bounded HTTPS transport. No alternate
origin, proxy fallback, streaming or automatic retry. On HTTP 200 pass
the exact bounded response to the observer for retention and a receipt.
The [v1 verifier](../linguistic_meaning/PROTOCOL_SWLANG001_HOST.md) must
match that receipt before grading. EvalShot supplies no production signer.
An HTTP success, model name or matching MAC alone cannot verify inference,
identity or rights. Unsupported provider response formats remain incomplete.
