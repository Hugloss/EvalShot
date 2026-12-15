# LING001 Amendment 01 — Pre-scoring case-ID privacy/position correction

**Committed before any scorer, model input export, model inference, or outcome measurement.**

The initial authored first-party 24-case fixture had sequential IDs
encoding category letters (c/f/s). Although category is not a gold
answer, those IDs would leak task strata into model prompts despite
the planned exclusion of phenomenon fields.

Only case IDs were changed to non-semantic opaque identifiers in a
separate original-source version. **Every original Swedish sentence,
focus occurrence, two meaning options, gold A/B/abstain label, review
status, contrast group and rationale is unchanged.** No new cases were
added or removed and no model was evaluated against the earlier IDs.

The frozen grading implementation must pin the corrected case file's
exact source Git blob and report its raw SHA-256. The model-facing input
export must be deterministically interleaved by case ID digest, not grouped
by the corpus's phenomenon layout, while retaining paired original/swapped
prompts for every case.

All source remains public author-provisional/nonblind. Opaque IDs are
only a modest accidental-leakage guard, **not an independent hidden
test-set guarantee** or protection from training on the public corpus.
