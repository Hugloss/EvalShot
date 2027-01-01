# When the evidence IDs match and the action is wrong

In the [exploratory pilot](LUNA.md), 18 of 19 wrong actions came with
the expected citation IDs. The reverse question has a different answer.
Among the 95 responses with matching IDs, 18 chose the wrong action.
Those errors split into two distinct groups.

| Planned evidence | Scheduled | Matching IDs | Wrong actions | Wrong actions with matching IDs |
| --- | ---: | ---: | ---: | ---: |
| Complete | 48 | 48 | 8 | 8 |
| Withheld | 48 | 47 | 11 | 10 |

With full evidence, six replacements were called direct and two direct
calls were called absent. Both flat and grouped presentations had three
of the six replacement errors. All eight visible registrations and all
twelve closed absences were classified correctly. With a fact withheld,
eleven responses asserted absence. Ten of those cited precisely the
partial evidence the reader should have cited when requesting more.

These observations measure a reported choice given an assigned packet.
A matching list can come from tags and filenames alone. It establishes
neither understanding nor independent retrieval. Comparing only readers
with matching IDs could bias a layout comparison because layout itself
could affect what they cite. Use every assignment as the starting
population. The two conditional counts above are descriptive.

## What the report counts

[The projection](interpretation.py) shares the oracle parse and assignment
checks with [verified decisions](scoring.py) and [transcripts](exploratory.py).
It never parses a second answer or changes a grade.

- Each row retains the scheduled coverage, layout and family even when no
  response is available. The required count is for a full source decision.
  The visible count is its intersection with the recorded packet. The
  packet record distinguishes verified bundles, exploratory transcript
  records and unavailable delivery. None proves what a reader attended to.
- Field agreement compares each interpretable field with the packet key.
  The action expected on partial evidence is a request for more. A wrong
  target can coexist with a matching action. An unlisted action stays
  unknown in the matrix and gets a separate flag. Free-form answer text
  is omitted.
- ID agreement ignores order but preserves multiplicity. Order and
  uniqueness have separate columns. A visible ID for the requested
  target can still be extra or insufficient. M3 citation validity checks
  the support required by the submitted decision. Its source correctness,
  resolution, warranted uncertainty and justified outcome stay unknown
  for ungradeable decisions.
- Each summary includes status counts, per-field interpretable and
  unknown counts, a three-by-three action agreement versus ID agreement
  table, and the expected versus observed action matrix. Unknowns stay in
  the tables. Flags can overlap. Use the cross-tab to inspect missing
  fields before dividing by either marginal. Strata split coverage,
  presentation and case family. Repeats of one edit are dependent.

The [Luna transcript](LUNA.md) yields 75 strict passes, 77 action matches
and 95 ID matches. Five unsorted lists remain strict failures. Two failed
only on ordering. M3 still has 91 gradeable decisions and all five
full-sample decision contrasts remain incomplete. The cells below are
retrospective counts out of 24 assignments each.

| Cell | Strict passes | Action matches | Exact IDs ignoring order |
| --- | ---: | ---: | ---: |
| Withheld flat | 18 | 19 | 23 |
| Withheld grouped | 18 | 18 | 24 |
| Complete flat | 20 | 20 | 24 |
| Complete grouped | 19 | 20 | 24 |

## Reproduce without inference

For a new study, freeze the field outcomes, family assignment, grouping
and missing-data rules before collection. Retain the output of
`design_digest(ordered_definition_ids, families)` independently and check
it against `design_sha256` on readback. Supply one family per case ID.
Call `verified_report(suite, cases, expected_digest=plan, families=families,
results_root=results)` on the original admitted campaign. Use
`transcript_report(slots, cases, repeats, records, families=families)`
only for a separately pinned exploratory schedule and transcript.

From EvalShot, run the public scripted and inventory controls. For the
second command only, EVIDENCE points to the separately retained private
pilot archive. Keep the output private.

```sh
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_interpretation
taskset -c 0,1 python -B -m benchmarks.decision_replay.interpretation \
  "$EVIDENCE/verified/records.json" \
  --sha256 50a022defcf6004a20923001aa574a2dc9ef8bb67d7c39455ff054df15178c29 \
  | sha256sum
```

The field report SHA-256 is
`3b2a4e46f016356c97afa5c8cea525d0ccce797ad702677692be2939fab96b02`.
The original transcript report remains byte-identical to the pinned
[Luna report](LUNA.md). This readback makes no new model, usage or
presentation-effect claim.
