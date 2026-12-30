# Checking a free native runtime before a paired study

A catalog listing and a successful preflight do not exercise a second
request after a tool returns. A required subject call also tests a
different question. Use an isolated, unscored OpenCode session to check
sequential native reads before committing a development assignment.
Never add a required tool or a readiness prompt to a scored task.

## Operator check

1. Pin the runtime executable, selector, agent, CPU affinity and network
   policy. Verify that only a free endpoint is available. For a local
   server, bind the exact weights and check that cloud access is off.
   Keep the same host settings for both arms. Use the same explicit
   session title option as the native adapter.
2. In an empty, read-only workspace at `/workspace`, prepare three
   one-line JSON files. Use three distinct simple filenames starting
   with `start.txt` and three fresh independent random values. Use the
   default Python serialization of `dict(value=value, next=following)`,
   with the next filename in each file and null at the end. Store the
   ordered filenames and values outside the workspace.
3. Disclose only the starting path. Request one native read per link
   and the three values in order, separated by spaces. Use a fresh home
   with no prior sessions. Enforce the trial time limit or a shorter
   diagnostic limit. Keep all attempts, including refusals and timeouts.
4. Verify process completion, session identity and an exact match between
   the final CLI text and the exported response. Reject truncated inputs,
   incomplete output, changed configurations or unknown charges. With
   these external checks satisfied, use the offline helper below on the
   matching v2 export. Keep the fixture manifest, raw exports, private
   identities and launch details outside Git.

```python
from benchmarks.tool_probe_score import read_chain_gate

read_chain_gate(
    export,
    selector=pinned_selector,
    files=tuple(filenames),
    values=tuple(values),
    terminal_complete=verified_normal_exit,
)
```

The check raises `ValueError` on a mismatch. It checks three separate
read rounds with distinct call IDs, non-overlapping timestamps and
matching returned lines, then a final stop with the ordered answer.
Each assistant turn must identify the pinned selector and report zero
cost. A single batch of three calls cannot pass.

The session summary and any terminal idle record must agree with the
observed stop. An explicit failure, a session error or a reported charge
cannot be overridden by three successful reads. A missing summary
does not replace the required checks of each turn and the CLI exit.

This diagnostic cannot verify a provider's remaining quota, future
reliability, the authenticity of arbitrary exports or what a participant
saw. It grants no launch authority. Recheck the approved task selection,
isolation, admission and budget before inference. Preserve any subsequent
host failure and stop the affected batch.

## Development readiness investigation

This investigation covered the separately authorized VERIFY001 pair
and the six [wrapper and boundary assignments](../benchmarks/suites/repository-intelligence/agent-confusion-boundary-v1/README.md).
The operator rechecked the frozen definitions and both reviewers'
commitments against [the campaign base](https://github.com/Hugloss/EvalShot/commit/65c289128e55f73b57b8d8327d2626423cfdaaf9).
The previous [verification interruptions](agent-confusion-development-wave.md)
remain separate. All checks below used disposable synthetic files.

The local OpenCode 2.6.7 binary had SHA-256
`e92f7128630d206bd32ae5a8e9adfed106b1c97082ffdc591e742ae6a396d34f`.
The operator used the build agent, two CPU cores, new session homes,
a read-only fixture and no paid credentials. The hosted check allowed
only the provider relay. The temporary local service ran with cloud
access disabled, loopback only and an operator-selected 16K context.
No normal host settings changed.

| Local attempt | Seconds | Completed reads | Decision |
| --- | ---: | ---: | --- |
| Larger installed weights, untitled | 206.9 | Unknown | Stopped during startup to align title handling with the benchmark. No export. |
| Larger installed weights, titled | 334.1 | 0 | Server returned HTTP 500 after five minutes. Stopped the automatic retry. |
| Smaller installed weights | 200.8 | 0 | Normal exit, wrong answer |
| Temporary general variant | 174.0 | 3 | Same starting file read three times in one batch, wrong answer |
| Temporary general variant, clarified instructions | 168.9 | 1 | No follow-through to the next file |
| Temporary coding variant | 190.7 | 0 | Printed a proposed call as text |

The clarified fixture asked the participant to wait after each read.
The chain, pass criteria and frozen benchmark prompts did not change.
The two temporary downloads totaled 1,972,123,981 bytes including
configuration and supporting layers. The operator verified their
digests and removed the temporary weight copies. The original installed
weights were untouched.

Nine hosted selectors had zero listed cost, advertised tool support
and appeared in the installed catalog. Each returned a free-limit
HTTP 429 before completing a read. This included two checks after
previous retry windows. The hosted checks also included selectors
used for independent review, on synthetic data only. No participant
or reviewer authority follows from catalog presence.

The private summary of all 15 session attempts has SHA-256
`66a25d6a49cae52e014d32dd169c69fa5ef8fa944af0d4c1e612219ffa671327`.
A preliminary DNS check failed before inference. The operator moved the
resolver check into the same isolated child used by the fixture. The
first three hosted checks used automatic titles. Later hosted checks
used explicit titles. No latency comparison is intended.

**Zero of eight scored assignments launched.** No new paired result
or confusion rate is available. Require a fresh successful tool check
before admitting either batch. Keep the two campaign stores separate.

Run the offline regression checks without provider access.

```sh
python -m unittest benchmarks.tests.test_read_chain benchmarks.tests.test_trace_and_tool_probe benchmarks.tests.test_availability_study
```

## Diagnosing a free usage refusal

For a failed process with complete, untruncated logs, pass the final
CLI error event as `failure_event` and set `terminal_complete=False`
in the offline check above. Use the same pinned selector, fixture and
export. The diagnostic matches the session identity, failed outcome,
assistant turns and final idle record. A matching `provider.free-limit`
HTTP 429 raises `ReadChainRateLimit`, a subclass of `ValueError`.
The exception carries only a generic reason and `retry_after_ms`.
Missing or invalid delays remain unknown. Other failures, conflicting
records and events from a different session cannot supply a retry hint.

Treat the delay as a lower bound from the observed error event. It does
not prove a reset. Never infer zero cost from a refusal or count a
retry hint as a successful read. The check does not schedule requests
or change admission.

### Follow-up after the previous retry windows

On 2026-12-30 the operator checked the [same public assignments](https://github.com/Hugloss/EvalShot/commit/afb706f2feb628aa5c04046e5d9d428b3084a312)
and rechecked the free catalog. All nine previously reported delays
had elapsed. Each eligible hosted selector received one fresh session
with an explicit title on the same pinned client, isolated fixture and
provider-only relay. Both reviewers' selectors were checked only on
synthetic files. No local weights were downloaded or used in this wave.

All nine attempts returned a verified HTTP 429 before any read.
The new delays ranged from 3,686 to 4,475 seconds. No answer,
remaining quota or charge was established. The private evidence
commitment is
`7f7cb2dd83f988d491db182d0233db0743c9b923ab51c6002df246025d50b83e`.
The two VERIFY001 and six wrapper and boundary assignments remain
unlaunched. These refusals provide no participant grades or paired
comparison. Earlier attempts retain their original records.
