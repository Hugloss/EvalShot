# Prior Swedish exposure audit v1

Freeze against EvalShot `8f5f3c501a1291ca68dc65c0efdaeb48a0f1a05d`
before comparing drafts for [#101](https://github.com/Hugloss/EvalShot/issues/101).
This is an additional exclusion check for private editorial work.
It changes no existing split, verdict or admission rule.

## Count the original source once

The [two WSD006 studies](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/docs/WSD006_PARALLEL_STUDIES.md)
and [WSD014](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/experiments/swewic_char_context/PROTOCOL_WSD014.md)
share SweWiC 2.0. Use the original
[WSD005 source receipt](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/experiments/swewic_evaluation/receipt_WSD005.json)
with SHA-256 `1078055509aae5fb44692f2239a6de21f903a7034098a9c8d760ded5fe3df343`.
It pins the archive, member digests and sizes. Include all 4,486 train,
500 development and 1,000 previously viewed test pairs. Retain the single
development/test duplicate in both original denominators. Do not select
the 999 or 997 subsets. The 5,986 rows and 11,972 contexts exceed the
5,000-case cohort and 10,000-unit public screening limits. Keep these
exclusions outside the trial population. Never discard a tail, reset the
graph between batches or treat previously viewed TEST as fresh evidence.

The public receipt contains no text for matching. After separate rights and
access review only, the custodian supplies the three original, source-verified
[ReadSplit projections](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/experiments/swewic_evaluation/source_preflight.py)
in memory. Require exact member pins, split names, counts, ordered one-based
case identities and NFKC contexts with exact codepoint spans. Use the owner's
symmetric identity of the two text/start/end tuples. Require the exact known
development 4 and test 455 collision and no other duplicate. Bind the stream
by SHA-256 of concatenated [canonical](../harness/identity.py) arrays
`[split, one_based_position, symmetric_sha256]` in train/dev/test order.
Require its independently reviewed pin for comparison. Matching a projected
digest does not verify custody or prove that the declared bytes were parsed.
Do not inspect labels, predictions, metadata or individual reviewer decisions.

## Candidate and exclusion coverage

Verify exact manifest and policy pins through the existing
[cohort audit](PROTOCOL_LING002_COHORT.md), preserving blockers. Require
the complete TEST materials and validate the original and swapped bytes,
rubric and provisional gold through [SVTEST001](../swedish_language/PROTOCOL_SVTEST001_ORACLE.md).
Count a proposed case once, using every individual original context or word.
Use the same checks for optional archived batches of exposed rehearsal
cases. Require viewed status on every such case. Retain their full family
references without editing the original manifests.

Include the four [EvalShot controls](PROTOCOL_SV_EXPOSURE.md) and the
[six external public control sets](PROTOCOL_SV_PRIOR_CONTROLS.md).
Match complete texts and focal forms with the existing NFC, whitespace
and casefold normalization. Match declared lemma keys to focal spellings
conservatively. A spelling hit requires review and cannot prove shared
sense or lemma. Preserve each original control row even when several share
a passage. Report direct counts by source without adding their numerators.

Join all supplied records in one connected-component pass. Use the existing
cohort family edges among candidates, reference splits and available
exclusions. Add individual texts and focal forms, including the two ends of
every historical pair. A chain to any prior row is a reason to withhold
the full connected group. Apply the cohort's root policy to its own splits.
Archived rehearsal cases are viewed controls. Historical SweWiC TRAIN does
not supply training support for a new tokenizer study.

## Restricted output

Missing SweWiC projections must yield an explicit missing inventory with
unknown overlap, never zero matches. Reject malformed or partial inventories,
pin mismatches and invalid projections with a fixed error and no partial
report. Return private aggregate counts only. Never return texts, hashes,
case IDs, labels, reviewer details or original evidence. Results remain
blocked for independent family, provenance, permission, additional exposure
and review checks even when there are no observed hits. This diagnostic
cannot qualify a campaign or authorize data access, sharing or inference.
