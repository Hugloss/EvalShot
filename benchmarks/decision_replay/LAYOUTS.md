# Neutral evidence layouts

[The presentation experiment](https://github.com/Hugloss/EvalShot/issues/197)
asks how a reader responds when only the presentation changes. The existing
[packet generator](packets.py) decides which evidence is visible. The new
[renderer](layouts.py) sees only that packet's public question and rows.
It cannot look up an answer, decisive ID or desired citation list.

## Choose a comparison before collecting answers

| Layout | Rule for every visible row | Useful contrast |
| --- | --- | --- |
| flat | Original order | Control |
| source | Stable sort by path, then line | Source order versus flat |
| order | Stable sort by line, then path | Line order versus flat |
| aligned | Same order as order, align JSON fields with whitespace | Alignment versus order |

Line numbers shared across paths do not imply a semantic relationship.
Rows from other sources and unrelated targets participate equally. The
renderer never adds a missing row, marks a difference or infers a binding.
The header remains byte-identical. Aligned fields use character counts,
so full-width characters can still render at different visual positions.

Use `variants(packet.prompt)` on an original flat A or C packet. Keep
partial and complete coverage in separate strata. Freeze the chosen names,
direction and any study-specific prompt byte limit alongside the original
source and packet digests. Mirror all row positions with `reverse=True`
across counterbalanced cases, keeping identical repetitions in the same
direction. Never send the layout name or the audit report to the reader.

Check an actual prompt with `verify_layout` against the pinned original.
The report includes byte counts, visible order, digests, the supplied
prompt byte limit and any known clipping state. A clipped delivery,
extra hint, lost row, changed menu or unsupported variant fails the
check. An unknown clipping state remains unknown. For tool-free completion
requests, `verify_block` also compares exact request bytes with one frozen
model configuration, output allowance and instruction. The host still
owns delivery, actual token usage, tool access and independent capture.

## Offline controls

From the repository root, run

```sh
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_layouts benchmarks.tests.test_decision_packets benchmarks.tests.test_decision_pilot
```

The [regression](../tests/test_decision_layouts.py) checks 12 source
pairs, two coverage levels, both directions and four layouts on both
sides of each pair. The 384 renderings preserve the visible rows.
The two retrospective metadata rules give the same predictions across
the layouts. Existing shortcuts therefore remain a risk.

For the original side alone the flat, source and order presentations
each total 78,786 UTF-8 prompt bytes over 48 packets. Alignment totals
86,864, adding 58–299 bytes per packet. Interpret alignment together
with its added whitespace. Byte counts cannot establish token costs.
The stock inventory control rejects a four-way comparison because sorting
by path and by line gives identical views. A separate three-way check
retains flat, order and aligned. No participant was evaluated here.
