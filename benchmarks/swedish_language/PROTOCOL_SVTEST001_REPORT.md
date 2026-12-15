# SVTEST001 · Aggregate comparison of private trials v1

Design baseline `03a94a9ec7b19c82cff3447a4b03a0c6e9161888`. Freeze this
contract before implementing the report or preparing synthetic results.
The [public DEV report](PROTOCOL_SWLANG001_VERIFIED_PAIRS.md) is bound
to public choices. This private profile also needs single-order boundaries,
two-context answers and separate judgments for synonym meaning and grammar.

## Reconstruct the frozen assignments

Call `hidden_report.compare` with the validated private `suite`, immutable
native campaign snapshot `results_root`, independently pinned
`expected_campaign_id`, original host `captures` indexed by durable trial ID
and launch attempt, and private verification `keys` indexed by slot. Reject
duplicate entries before constructing maps. The report makes no model calls.

1. Revalidate the private suite for reporting and check the keys. Use the
   complete native trial definitions as the denominator. Apply the existing
   [attempt audit](PROTOCOL_SWLANG001_ACCOUNTING.md) checks for campaign
   and suite identity, complete selection, authority drift, launch lineage,
   comparable sealed v3 bundles and matching current attempts. Reject
   duplicate or foreign evidence and stale capture keys.
2. Retain every unlaunched, interrupted, incomplete, invalid or contaminated
   assignment. Count archived interruptions and sealed agent timeouts
   separately. Recovery attempts never increase the assignment denominator.
3. Before scoring PASS or FAIL, derive the expected request and binding
   from the frozen assignment and its launch claim. Authenticate the
   captured bytes through the shared completion verifier. Missing and
   rejected captures give no gradeable credit. Require exact agreement
   with the sealed answer, terminal receipt digest, trace digest and
   entire independently recomputed [oracle grade](PROTOCOL_SVTEST001_ORACLE.md).
   Reject contradictions with a fixed error and no partial report.
   Keep malformed answers distinct from explicit abstentions.

## Denominators

Use ordinal slots, starting at zero in sorted condition-ID order. For each
track and outcome show planned, gradeable and missing counts by slot and
by unordered pair of slots. Keep each replicate separate in those counts,
and report distinct cases and replicate support. Preserve the oracle's
integer counts separately by presentation. Use the following units.

- A boundary contributes one word, with exact correctness on the original
  arm. Keep compound, derivation and stem strata separate. Sum matched,
  predicted and reference gaps within each stratum.
- A choice contributes one question. Require both option orders correct.
- Compound meaning, figurative interpretation and synonym judgments each
  contribute two contexts. Align answers to the original order before
  matching. Credit a context only if correct in both presentations. Count
  synonym equivalence and grammatical fit separately.

For each paired comparison retain both correct, first only, second only
and neither correct on matching units with all required presentations
gradeable. Show discordant counts and second-minus-first net gains. Never
convert missing evidence into a wrong answer or an abstention.

Emit allowlisted aggregates only. Omit text, keys, answer choices, internal
identifiers, hashes, diagnostics and labels. Even counts can disclose
small groups, so disclosure requires separate review. This engineering
profile remains `UNQUALIFIED`. It establishes no production host identity,
training independence, statistical significance, pooled score or winner.
