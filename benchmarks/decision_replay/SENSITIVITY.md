# Which retrieval gains survive a stronger baseline?

Both methods recovered all required source lines in **10/12 cases** under
the original limits. Giving either method more matches alone or more bytes
alone left the same two misses. Raising both reached **12/12 for both**.

## New model-free replay

The [frozen plan](sensitivity-plan.json) crosses the two caps over all
[development cases](PILOT.md). The SHA-256 recorded before retrieval was
`f425ccfe92aa0c508cac213f2b7bfa5160c5e350f0f9f4655edbbcc8ea868995`.
Each of the four settings used two requests per case and strategy.
Search counts matching lines. The observer counts occurrences. Each
includes one line of context on each side. The first request uses the
public symbol, the second the most frequent import alias in the visible
results or the module leaf. Both strategies use the same rendered budget.

| Match cap | Bytes per response | Complete after first, both | Complete after second, both | Rendered bytes, search / observer | Native response bytes, search / observer |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 1,024 | 8 | 10 | 12,635 / 12,329 | 17,920 / 133,865 |
| 8 | 32,768 | 8 | 10 | 12,835 / 12,529 | 17,920 / 133,865 |
| 500 | 1,024 | 8 | 10 | 14,059 / 14,059 | 121,783 / 768,853 |
| 500 | 32,768 | 8 | 12 | 39,102 / 39,102 | 121,783 / 768,853 |

H3 and T3 expose their required registrations only in the final setting.
At 500 matches their follow-ups delivered 1,005 and 1,001 rendered
bytes under the small cap, then 16,831 and 10,018 with the larger cap.
Native payloads already grew when the match limit increased. A larger
native result cannot help a reader if the rendered excerpt still omits
the needed line.

All observed first and follow-up details, missing IDs, distractors, source
sizes and clipping counts appear in the replay. The 306-byte reduction
comes from one truncated T4 response. The report withholds an aggregate
excerpt saving if any case loses required evidence, differs in cumulative
visible distractors or clips or truncates a response. Even the largest
setting truncates H3 after the needed line. All 96 observer responses
report stale freshness and reject negative evidence. Exact visible excerpts
can establish coverage here. They cannot certify absence.

## Historical checks

The replay separately recomputes per-repeat changes from the pinned
[published native table](https://github.com/Hugloss/EvalShot/blob/89695c67b0dbe11afeba07de7dad494f7f92d514/docs/native-observation-economics-20270101.md).
It checks the three [recipe digests](../suites/native-observation-economics/README.md)
and planned call counts. These are aggregate readbacks. No private native
MCP captures were regraded and no model inference was performed.

- The small preview changed two calls to one and reduced estimated text
  tokens from 1,587 to 989 (37.68%). The roomier baseline took one call
  too. Its text estimate fell from 1,234 to 989 (19.85%).
- The rejected mixed-literal v1 order remains FAIL/FAIL. The corrected
  order remains PASS/FAIL. The candidate lost the required
  `operation_contract.py` locator and grew from 1,122 to 1,142 estimated
  tokens. Neither revision qualifies for savings.

The independently pinned [relay ledger](README.md#public-relay-control)
reproduced 32 passes, 24 offers, zero invocations, 58 requests, 26
follow-ups and a 376-byte regression for review751 against bare search.
The 12 unused warm syncs totaled 19,335,751 microseconds. The 677,557
microseconds of request service include the first requests. Keep
overlapping intervals separate. Failed access, unavailability and provider
usage remain unknown here. The generic paired-review report distinguishes
failed and unavailable attempts when actual verified events exist.

## Reproduce

Use the trusted source checkouts and Python version from [M5](PILOT.md#rebuild),
the two published relay files in a directory named relay and the immutable
report linked above. Private capture directories stay outside Git.

```sh
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_pilot_sensitivity benchmarks.tests.test_decision_pilot benchmarks.tests.test_decision_relay benchmarks.tests.test_native_observation_economics
PYTHONPATH="$ROOT/Hashmarks" taskset -c 0,1 python -B -S -m benchmarks.decision_replay.pilot_sensitivity "$ROOT" relay docs/native-observation-economics-20270101.md > "$OUT"
sha256sum "$OUT"
```

Two replays gave SHA-256
`f8054f563ab4c50266fe52b6e611b130e1942cbdc40c40265f1d6f701de716f5`.
An additional capture retained all 192 strategy responses at the
adapter boundary and matched every projected row. The original M5
readback still matched its [published digest](PILOT.md#frozen-comparison-results).
