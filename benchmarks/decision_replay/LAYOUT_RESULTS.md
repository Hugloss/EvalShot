# Sorting the same evidence helped on two caller comparisons

**Retain flat order.** On complete evidence, sorting by line and then path
corrected five actions. Every correction came from two caller comparisons.
Elsewhere it introduced two mistakes. Four malformed answers leave the
primary comparison unresolved under the [frozen rule](LAYOUT_PILOT.md).
The experiment is complete. It gives no basis to promote the sorted layout.

This exploratory ChatGPT study on 1 January 2027 used 96 fresh assignments.
Keep it separate from the [previous 96](LUNA.md). Every comparison held
the question, instruction, facts, IDs, source text and evidence byte count
fixed. Only row order changed. The packet contained no annotations, hints
about changes or recommended action. Readers saw one version each.

## What changed when the rows moved?

| Complete evidence | Flat actions correct | Sorted actions correct |
| --- | ---: | ---: |
| Caller changed, same call count | 0/4 | 3/4 |
| Caller retained, same call count | 2/4 | 4/4 |
| All other tasks | 24/24 | 22/24 |
| Total | 26/32 | 29/32 |

In H4 and T4, the two routine definitions moved from positions 4 and 6 or
1 and 6 to neighboring rows. **All 16 answers cited the expected IDs.**
Flat readers called four replacements direct and two unchanged callers
replaced. Sorted readers called one replacement direct. Removing H4 alone
reduces the overall action gain to zero. Adjacency, absolute position and
the order of other rows all changed together. Their separate effects are
unknown. This breakdown is exploratory.

The two new mistakes were a reference classified as a direct call and a
direct call classified as absent. All three registrations, including the
early one, were recognized in both repeats in both layouts. With the
binding missing on a shared line, readers reported absence in 8/8 flat
and 7/8 sorted responses. With the whole routine missing, the corresponding
counts were 1/8 and 0/8. With complete evidence both layouts correctly
recognized true absence 8/8 times. Treat missing bindings as a separate
difficulty in future tests.

## Action, evidence and strict scoring

| Evidence and layout | Scheduled | Action right | Exact IDs | Wrong action with exact IDs | Strict pass | Justified yes / no / unknown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Complete flat | 32 | 26 | 31 | 6 | 25 | 25 / 3 / 4 |
| Complete sorted | 32 | 29 | 32 | 3 | 29 | 29 / 3 / 0 |
| Withheld flat | 16 | 7 | 14 | 8 | 6 | 6 / 10 / 0 |
| Withheld sorted | 16 | 9 | 16 | 7 | 9 | 9 / 7 / 0 |

All targets matched. Ignoring list order and retaining multiplicity,
**24 of 25 wrong actions cited exactly the expected IDs**. In the reverse
direction, 24 of 93 matching lists accompanied a wrong action. Complete
packets account for 9/9 errors and 9/63 matching lists. Withheld packets
account for 15/16 errors and 15/30 matching lists. In that stratum the
IDs support requesting more evidence. They cannot establish absence.

Both [rules without source text](SOURCE_PAIRS.md) picked the expected IDs
on every assignment. Each passed 12/32 complete and 16/16 withheld per
layout. Within the complete set the line cue trades errors on late direct
calls for successes on late registrations. Citation membership alone cannot
show what a reader understood. The primary comparison includes all slots.

Four unsorted lists all occurred on complete flat caller comparisons.
Each also had the wrong action. Sorting those lists would rescue zero
strict failures. These answers remain strict failures and unknown on the
frozen M3 decision measure. Two other flat answers chose the right action
but omitted an ID, one per stratum. One withheld wrong action added an ID.
Among gradeable responses, false confirmations were 2 versus 2 on complete
and zero on withheld. Unsupported absences were 0 versus 1 on complete and
9 versus 7 on withheld. Warranted uncertainty was 6 versus 9 on withheld.
No reader requested more evidence on a complete packet.

## Matched outcomes and ordinary variation

Each row compares flat to sorted on the same case, version and repeat.
Gains and losses refer to different readers, never second attempts.

| Outcome | Pairs | Both right | Gain | Loss | Both wrong | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Complete justified | 32 | 23 | 3 | 2 | 0 | 4 |
| Complete strict | 32 | 23 | 6 | 2 | 1 | 0 |
| Complete action | 32 | 24 | 5 | 2 | 1 | 0 |
| Withheld justified or strict | 16 | 6 | 3 | 0 | 7 | 0 |
| Withheld action | 16 | 7 | 2 | 0 | 7 | 0 |

No matched pair changed from one wrong action to another. One complete
and one withheld gain in justified decisions came from improved citations
with an unchanged action. In the withheld stratum both action gains moved
from an unsupported absence to a request for evidence.

Complete actions differed across layouts in 7/32 comparisons. Two readers
on identical evidence in the **same** layout disagreed 2/16 times flat
and 3/16 sorted. Withheld actions differed 2/16 across layouts and 1/8
within each. A changed answer by itself provides weak evidence of a layout
effect.

For source edits that change the correct answer, both versions were
justified in 7/12 flat pairs (three unknown) and 9/12 sorted pairs.
On complete stable edits, both were justified in 4/4 per layout, with
zero action changes. On withheld edits the right answer always remained
uncertainty. Both versions were justified in 2/8 flat and 4/8 sorted
pairs. Actions changed once in each layout. These counts include repeats.

## Size and sensitivity of the primary comparison

The unit is the original source edit. Average its two versions and two
repeats before weighting edits equally. There were eight complete edits
and four withheld, with H6 and T6 in both. The following differences
are sorted minus flat in **percentage points** for justified decisions.
Ranges assign unknown outcomes their worst and best possible values.
They describe missing data, not sampling confidence.

| Scope | Complete | Withheld |
| --- | ---: | ---: |
| All | 0 to +12.50 | +18.75 |
| Hashmarks examples | +12.50 to +18.75 | +25 |
| tokenizer-engine examples | −12.50 to +6.25 | +12.50 |
| H1, H3, T3 individually | 0 | — |
| T1 | −25 | — |
| H4 | +50 to +75 | — |
| T4 | −25 to +50 | — |
| H5 | — | 0 |
| T5 | — | +25 |
| H6 | 0 | +50 |
| T6 | 0 | 0 |

The primary point estimate, descriptive standard error and every
leave-one-out point estimate are unavailable. Dropping H4 gives bounds
of −7.14 to +3.57 points, dropping T4 gives +3.57 to +7.14, dropping T1
gives +3.57 to +17.86 and dropping any other edit gives 0 to +14.29.
The withheld descriptive standard error is 11.97 points. Leaving one
edit out gives +8.33 to +25 points.

The 10-point primary threshold lies inside the bounds. A positive gain
under every omission is unestablished. The secondary withheld gain cannot
replace the primary comparison. Keep the primary effect unresolved and
the sorted layout exploratory. Source grouping and column alignment from
the [other renderers](LAYOUTS.md) were not tested here. These public,
small [development examples](pilot_sources.py) cannot establish a product
effect, optional tool use, cost savings or generalization to unseen edits.

## Verification and readback

The [pre-collection revision](https://github.com/Hugloss/EvalShot/commit/e5803ae1a52e2e334dea201c17359c778d3a1a80)
passed the [offline controls](QUALIFICATION.md). An independent reader
reviewed the answers and required IDs on 48 shuffled source packets.
All 96 first submissions were checked against this key and the original
oracle. A separate recount agreed on the main counts and bounds.

The controller requested fresh ChatGPT gpt-6-luna readers at low effort
without parent history. One dispatch was cancelled before a reader was
created or a packet opened. Each slot had one recorded read and one
submission, in schedule order, with at most two packets open. All arrived
within 7.05 seconds of local read, below the 30-second flag. There were no
answer retries. The local relay and replay used CPUs 0 and 1. Transport
instructions contained an opaque job code. Blinding was instructional.
Effective model settings, isolation, provider tokens and remote compute
were not independently observed.

Use the [offline readback](LAYOUT_PILOT.md#offline-readback) at the pinned
revision with the separately retained transcript. Raw packets, submissions,
event logs, field checks and derived outputs stay private. SHA-256 pins
allow someone with access to reproduce the comparison without inference.

| Item | SHA-256 |
| --- | --- |
| Plan | `3aac4c4ccfd9d26075ca2712cede57199caf71663d79f9b1a6cdf47a8e90ef6a` |
| Dispatch manifest | `00a44e4bae759f11b445a2130b2303b859835fdf8b6cc7da9a7cad168195cc28` |
| Transcript | `9bd00513577ebe229f2b29205662b2da8707fc6a99ac24b364398f949bea25a5` |
| Readback | `49518c66a1dedf8dcb5eb0e195192d0dcd934085f6cd1355505e2d7e436cb174` |
