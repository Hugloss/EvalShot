# SWLANG001 HTTPS amendment 01 · Check the deadline before dispatch

Base `d2b6d435babafb8bc8a823e94dec1fe44f3594c1`. The
[original Swedish HTTPS profile](PROTOCOL_SWLANG001_HTTPS.md) gave the
network call the full timeout even after a slow reservation. A simulated
two-second reservation on a one-second exchange reached the mock transport
before the adapter recorded the timeout.

Start a monotonic deadline at entry to the Swedish exchange. Require a live
launch and time remaining before reservation. Pass the original approved
timeout to the independent reservation callback. On success, check elapsed
time again and revalidate the campaign, current claim and active attempt
before transport. Check the deadline immediately before opening the HTTPS
request and pass only the remaining time as the socket timeout. Expiry
raises a redacted timeout and prevents dispatch. A consumed reservation
stays consumed. No automatic retry or refund is permitted.

The external host still enforces the hard wall-time deadline across
callbacks, network operations and response retention. Preserve the existing
bounded transport, non-Swedish callers, receipt checks, oracle decisions
and historical outcomes. Use simulated clocks and a synthetic opener to
test expiry, remaining time and stale claims without contacting a provider.
