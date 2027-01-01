# Does sorting the same evidence change the decision?

This exploratory comparison tests a single neutral change. The flat packet
uses the original row order. The alternative sorts all rows by line number
and then path, bringing corresponding lines of two versions closer together.
Both orders are mirrored across cases. No differences are marked. The
instructions, menu, IDs, characters, bytes and facts are the same in
each comparison. Token counts are unknown. See the [renderers](LAYOUTS.md)
and [shortcut audit](CUES.md).

## Freeze before dispatch

From the repository root, save the [schedule](layout_pilot.py) outside Git.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.layout_pilot > plan.json
sha256sum plan.json
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_layout_pilot benchmarks.tests.test_layout_analysis
```

The plan SHA-256 is
`3aac4c4ccfd9d26075ca2712cede57199caf71663d79f9b1a6cdf47a8e90ef6a`.
The original four-cell pilot is separate. All source material here is
public development material. No input qualifies as unseen confirmation.

- Complete evidence uses H1, T1, H3, T3, H4, T4, H6 and T6. These eight
  edits provide early and late registrations, direct calls, changed and
  unchanged caller identity, references and true absence. The withheld
  stratum uses H5, T5, H6 and T6 for missing bindings, shared locations
  and missing routines. H6 and T6 recur across strata. Do not pool.
- Include both members of each [source pair](SOURCE_PAIRS.md) and two
  independent repeats per layout, 64 complete and 32 partial assignments.
  Within a matched block the layout that comes first alternates by side,
  repeat and case. A fixed digest shuffle orders the blocks. Keep the
  direction stable between repeats. No post-selection by answer.
- Request one fresh ChatGPT gpt-6-luna low reader per assignment, no
  inherited thread. Only one packet and one first answer per reader.
  Use an opaque job code, the same transport template, a single local
  read and submission, and local CPU affinity 0,1. No retries, feedback,
  optional tools or external provider calls. Record transport exceptions,
  ordering, missing or late responses (over 30 seconds from read) and
  preserve all attempts. The observer has no provider attestation of
  effective model, effort, context, tool isolation or token usage.
- Verify evidence equivalence and offline controls before collection.
  Original row counts predict sufficiency. Compare only within coverage
  and report metadata-only predictions. These data cannot determine which
  information a participant used or imply product benefit.

## Decision rule

The only primary comparison is order minus flat in **justified decisions
on complete evidence**. Within each original edit average both repeats
and both versions, then weight each source pair equally. Examine every
scheduled response. Show case-level differences, descriptive standard
error across the eight units, both source groups, leave-one-out estimates
and worst/best bounds for unknown outcomes. If any paired decision is
unknown, withhold its full point estimate and any promotion. No imputation
from a readable action in a malformed answer.

Nominate order for separate confirmation only if the primary gain is at
least 10 percentage points, removing any one source pair preserves a
positive gain, the partial stratum does not regress and there are no
additional unsupported absence decisions. Treat an equally large loss
as a harm signal. Otherwise retain flat and record no demonstrated
advantage or incomplete evidence. These small counts screen for large
effects only. No population inference or multiple-layout selection.

Report corrections and harms, both right and both wrong, action changes
versus the changes between identical repeats, strict failures, citation
matches, false confirmations, unsupported absence, uncertainty and
both-correct source pairs. Report field agreement separately when order
alone fails. Absence of provider usage prevents cost claims. Preserve
each disposition, including regressions. Neutral layouts that were not
tested empirically remain unmeasured.

## Offline readback

The private ordered transcript has one record per scheduled slot with
`assignment` (digest of the job summary), unique `reader` and `answer`
(original string or null when missing). Save the independent plan and
transcript pins. No raw submissions are stored in the repository.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.layout_pilot "$TRANSCRIPT" \
  --plan "$PLAN_SHA256" --sha256 "$TRANSCRIPT_SHA256" > summary.json
```

The [analysis](layout_analysis.py) verifies the declared pair grid and
grades the answer against the matching original packet. A transcript pin
checks bytes. It cannot certify independent delivery or host isolation.

See the [exploratory results and readback pins](LAYOUT_RESULTS.md) for all
96 first submissions, including errors and unresolved comparisons.
