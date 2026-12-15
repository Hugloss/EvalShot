# SWLANG001 · Receipt-linked DEV comparisons v1

Design baseline `2c319a2bcb91e8dd756c530c6a1e9c6c5a3ed1cf`. Freeze this
contract before the comparison code or synthetic results. It applies only
to the paired public [SWLANG001DEV001 controls](PROTOCOL_SWLANG001_DEV.md).
The [coverage audit](PROTOCOL_SWLANG001_ACCOUNTING.md) counts structurally
gradeable bundles. This report additionally checks the signed exchange,
sealed answer and independent oracle for each contributing presentation.

## Private evidence

Call `benchmarks.swedish_language.verified_pairs.compare` with a frozen
`suite`, immutable native campaign snapshot `results_root`, independently
selected `expected_campaign_id`, `captures` keyed by (trial ID, launch
attempt) and `keys` keyed by condition ID. Each capture holds the original
request, response and [host receipt](../linguistic_meaning/PROTOCOL_SWLANG001_HOST.md).
The caller supplies the verification keys independently of the captures.
Keep the evidence private. Reject duplicates when assembling the maps.

1. Revalidate the public suite, frozen assignment inventory, campaign,
   launch claims and sealed bundles. Only the current launch for each
   definition is eligible. Reject foreign captures, stale attempts and
   contradictory evidence without returning partial results.
2. Derive the expected assignment and request from the frozen task,
   expanded condition, replicate and launch claim. Require matching
   original bytes and authenticated receipt. Missing or unmatched captures
   give no gradeable credit. Retain the full assignment denominator.
3. For each PASS or FAIL with authenticated evidence, require the exact
   assistant answer and receipt hash in the sealed outcome. Recompute
   the semantic grade with the public oracle for that case and order.
   Reject contradictions with the sealed decision. Count malformed
   answers separately from explicit abstentions. Incomplete, invalid
   or contaminated trials contribute no decisions.

## Reporting

Return the structural audit and separate track summaries. Number the
conditions from zero in sorted condition-ID order. Never emit private
identifiers, answers, capture bytes, receipt hashes, logs or key material.

- Within each track and slot count planned case × replicate observations,
  gradeable and correct presentations by order, clear and ambiguous
  abstentions, and unsafe guesses. Count jointly correct and invariant
  decisions only when both orders are gradeable. Preserve answerable
  coverage with selected-only precision. Always show observed support.
- For each unordered model pair count both correct, first only, second
  only and neither correct on matching case × replicate observations
  with all four presentations gradeable. Report discordances, the net
  second-minus-first count and missing comparisons. Never turn a missing
  decision into a wrong answer or select a better retry.
- Counts describe the selected cases and repeated measurements. Show
  distinct cases, contrast groups and replicates separately. At most two
  contrast groups are available per track. Withhold statistical inference,
  confidence intervals, pooled scores and rankings. All reports remain
  `PUBLIC_NONBLIND` and `UNQUALIFIED`. Even a complete synthetic capture
  set cannot verify production host identity, weights or model inference.
