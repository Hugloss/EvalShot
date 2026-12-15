# Swedish public exposure screening v1

Freeze this procedure against EvalShot `e11ea0aa75720da2a1094cf269cd66f404a3df7a`
before screening candidates for [#101](https://github.com/Hugloss/EvalShot/issues/101).
The [cohort audit](PROTOCOL_LING002_COHORT.md) checks opaque references.
It cannot derive them from public text or detect a single reused context
inside a new pair. Use these two complementary checks in private storage.

## Public reference inventory

Use the frozen loaders for [LING001](score.py), [LING002DEV001](development.py),
[SWLANGDEV001](../swedish_language/score.py) and
[SWLANG001DEV001](../swedish_language/development.py), in that order.
Keep all 24 + 13 + 40 + 30 cases as viewed DEV, including the four single
boundaries and nine paired contexts. This gives 116 individual text or
word units and 210 presentations. Keep repeated passages in these counts.

Append `public_exposure.reference_rows()` to the private inventory and
include `public_exposure.sources()` in the source map. Bind each source
to its original byte SHA-256. Leave permission and gold references null.
The draft must stay blocked until the custodian verifies the missing
evidence and rebinds affected records. The public author field represents
unknown authorship, with no assertion of reviewer independence.

Group the published contrasts by suite, phenomenon and group, keeping
each LING002 pair or word together. Bind both orders by hashing the
[SVTEST001 payload](../swedish_language/PROTOCOL_SVTEST001_ORACLE.md)
projection with [identity.digest](../harness/identity.py). Strip transport
IDs, project option meanings and preserve text, focus and occurrence.
No historical trial, verdict or source changes.

Use `match_key(axis, value)` for shared `word`, `lemmas`, `roots` and
`expressions` references. Hash the list containing
`evalshot.sv-exposure.v1`, axis and normalized text. Collapse whitespace
to single spaces, trim, casefold and normalize to NFC. Use the complete
passage for a nonlexical word key. For lexical cases use the focal lemma
or idiom, choosing the lexicographically first normalized form when
targets differ. Keep both contexts' focal forms and lemma candidates.
Root and idiom hints are conservative screening annotations. Have an
editor verify family membership and add missing variants before freezing.

## Exact text check

Call `public_exposure.screen(texts)` with every individual original passage
or boundary word, including both contexts of each pair. Use 1–10,000
items of at most 24,000 characters each. Count each matching candidate
unit once after the same normalization, irrespective of focus or options.
Keep counts private. Treat any match as a reason to withhold the draft.

Even zero matches leave paraphrases, shared origins, morphology, TRAIN
and viewed WSD006/WSD014 inventories unresolved. Complete those checks
independently, include other prior exposures and audit the full inventory
under its preregistered policy. This offline screen stays `UNQUALIFIED`.
It grants no rights, TEST admission, model access or publication approval.
