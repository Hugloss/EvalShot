# Required first Hashmarks lookup · development comparison

This study asks what happens when the agent must consult Hashmarks
before inspecting source. The [voluntary discovery study](agent-confusion-tool-discovery.md)
answers a different question. Keep both out of native availability
statistics and independent confusion counts.

## Procedure

The operator pinned [EvalShot at 5220c46](https://github.com/Hugloss/EvalShot/commit/5220c461c35251d363619b5d7d0d9f775924df27)
and Hashmarks at `50180c1a84bf5a6dc480e18fbab1811710364b25`.
The separate diagnostic pinned its [interface](../benchmarks/blinded_discovery.py)
by content before launch. The operator checked the materialized inputs
against both independent reviews and preserved the original task text,
answer keys, order, and limits of 600 seconds, 100 observations and
50,000,000 output bytes per assignment.

Each participant started a fresh ChatGPT session without prior answers,
review records or the grading key. Participants knew their own operation
rules. The operator knew the order. The read-only commands ran serially
in network-isolated children with two CPUs and a separate checkout per
assignment. The host outside those commands remains unverified.

1. Use the [discovery checks](agent-confusion-tool-discovery.md#revision-3--literal-command-examples)
   on disposable copies. Verify both operations and their absence
   from controls. Keep probes outside participant calls.
2. Leave bare operation discovery unchanged. For assisted assignments,
   call `describe_operations` with `require_hashmarks_first=True`.
   Task retrieval and menu rediscovery return no repository observations.
3. Before dispatch or submission, require `initial_lookup_argv` for the
   first assisted request. Allow either search or task evidence. Use
   `validate_lookup_result` on the participant's actual response. Bind the
   successful first call, output and displayed page to this assignment.
   Block source access and submission on failure. After success, allow
   ordinary source inspection and optional further lookups.
4. Record the first submission once. Verify the observed order, display,
   refusals and unchanged inputs. Replay the frozen strict JSON checks on
   fresh copies. Stop the affected batch on a host failure.

## Original assignments

The test-selection pair completed in the assigned order. Both answers
passed on replay. The assisted agent used indexed search first, then
three source operations. The control used four source operations.
The interface displayed 8,816 assisted bytes and 668 bare bytes.
The full 8,609-byte search response reported truncated results, incomplete
coverage and unknown freshness. Receiving every byte of that response
does not establish exhaustive search. The task checks test selection only.

The wrapper control reported an automatic permission review timeout on
its third attempted operation. Two successful source operations reached
the interface. No third request or submission was recorded. The operator
stopped the batch with one incomplete assignment and five unlaunched.
The incomplete control has no grade or matched assisted observation.

| Private record | SHA-256 commitment |
| --- | --- |
| Original procedure | `1e0e7a6be23f8b5c2ab97e25cd4ade198ee59b6f9bcf1e21279c67785bed3223` |
| Original assignment disposition | `5f791d2d895d4e8c86ff723c9216f6407a9d68d57fb7b03f1fbfbf7b8718f610` |
| Test-selection receipts | `3af20699a79b8b92e3a3be8c8391281f0e674a73a6bbc70a5cebb954078afb76` |
| Test-selection summary | `6af8cfc949ab413e51720bb3747043251260a8f120c25a33890cfb003b790d01` |

## Checks and interpretation

The operator verified that early source reads, paging and submission
were refused in a disposable assisted session. A simulated response
to a different query kept the session blocked. In the control, both
Hashmarks operations were refused. Run the offline regressions with
Python 3.11 from the repository root.

```sh
python -m unittest benchmarks.tests.test_blinded_discovery benchmarks.tests.test_tool_routing_trace
```

An observed first call establishes compliance with the routing rule.
It cannot establish how the agent interpreted the response. Display
bytes count the observation interface's payload and any page labels,
excluding the task, menu and submission. Host token counts and costs
are unknown. Elapsed time includes host approval waits. These data do
not establish a speed, cost or correctness advantage.

[Issue 149](https://github.com/Hugloss/EvalShot/issues/149) retains
the native voluntary-use study, broader comparisons, independent
adjudication and held-out evaluation.
