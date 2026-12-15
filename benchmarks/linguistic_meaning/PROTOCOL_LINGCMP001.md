# LINGCMP001 — Compare multiple LLMs on the same Swedish meaning cases

**Frozen before implementation, model predictions, or model comparison.**
EvalShot baseline main: `32351269f888dc0ae9ffc78f6e4a906ecc0eeff2`. LING001 original 24-case public
Swedish meaning-choice source and its oracle/schema are unchanged.
This is a **model-neutral evaluator** (not a tokenizer experiment).

## Question and ownership

Can EvalShot produce case-matched, independently scored descriptive
comparisons between multiple real-model prediction files, including
swapped-option consistency, ambiguity abstention and confusion groups?
No actual models are run here. EvalShot owns gold, comparison and
qualification; selected LLM runtimes own inference, effective model
revision/configuration and provider tool policy. No tokenizer-engine
imports or externally acquired data.

## Frozen input contract

- A single source-pinned manifest of 2..12 models with exactly:
  `schema, suite, source_sha256, models`. Models have exact keys
  `id, revision, predictions_file, model_input_sha256,
  prompt_sha256, decoding_sha256`.
- Model IDs are simple, bounded, unique, without spaces. `revision`
  is a caller-declared full 40-hex source commit or 64-hex model artifact
  hash, not actual verified host identity. Prompt and decoding
  SHA256 values are caller-declared **not** host attestations.
- All models must target the **same frozen LING001 24-case source**
  and deterministic 48 input pairs. Require source SHA256, exact
  `model_input_sha256`, full prediction JSONL (48 rows per model)
  using the existing EvalShot LING001 loader, no extra/duplicate
  rows, no gold or rationale in model outputs. No model-specific
  subset selection.
- Paths must be relative to the manifest directory, with no
  `..`, absolute paths, symlink files/directories, control or
  oversized content. No arbitrary external or private dataset intake,
  no inferred local model server, shell, subprocess or networking.
- A comparison is `SAME_DECLARED_SETTINGS_UNATTESTED` only if
  `prompt_sha256` and `decoding_sha256` match exactly.
  Otherwise `DIFFERENT_DECLARED_SETTINGS`: report observations but
  do NOT present a controlled matched-conditions claim. Every model's
  actual identity/runtime remains `unverified` in either case.

## Frozen scoring

Use **existing original LING001 source-bound** `score` and
`load_predictions` for every model rather than reimplementing
semantic grade rules. Compare exactly the **same 24 question IDs**
with both original/swapped options. A case is correct only when
BOTH orders are correct. Preserve whole denominator, with counts:
both correct, model A only correct, model B only correct, both wrong;
net B-minus-A correct and an **exact two-sided McNemar/binomial** p
for descriptive same-case disagreement (no multiple-testing or
independence claim). Report all 3×8 phenomenon strata, per-model
ambiguous false-guess counts, clear-case two-arm coverage, option
meaning consistency, and negative regressions, not only one
headline percentage.

Include **all C(2..12,2)** model pairs. Model ordering in reports
must be based on ID, not on scores (no implied benchmark winner).
Never silently select winners or exclude a low-scoring model.

Baseline sanity controls with no model inference:
1. Gold-copy *test-only oracle* 24/24 pair correctness; not a model.
2. Always A: 0/24 paired correct despite 9/24 correct in each
   isolated presentation.
3. Abstain all: 6/24 paired correct with zero clear answer coverage.
4. Two symmetric model choices must produce identical paired
   comparison results and no phantom gains. All intended errors,
   abstentions and ordering differences remain visible.

## Evidence and bounds

Emit exact source and manifest SHA, report source/oracle revision,
per-model normalized prediction digests and complete source-linked
score metrics, pairwise matrix, settings comparability and explicit
`model_identity_attested=false`, `model_inference_verified=false`,
`campaign_qualification="UNQUALIFIED"`, `winner=null`.
A report that passes model-free validation is a **diagnostic
calculation**, not an official Swedish model leaderboard.

A complete external prediction file may have been produced by a
model, but the scorer cannot attest the original host/model or that
the model never saw this public source. No assertive relative model
superiority, tokenizer causality, or Swedish proficiency generalization
until independent reviewed new suites, model runtime attestation,
prompt/config evidence, and corrected multiple-comparison uncertainty.

One create-only 0600 output file, no overwrite/partial state. Do not
copy private corpora, source text or real provider data in public
GitHub CI. Run only offline bounded, standard-library validations;
no new recurring workflows or large hosted experiments.

## Next stages (not in LINGCMP001 measured scope)

Future frozen EvalShot Swedish suites should separate:
morphology and compounds; lexical senses/synonym substitutions;
idioms/metaphors; Swedish grammatical dependencies and negation;
reference and inference; colloquial/dialect pragmatic nuance; longer
document comprehension. Each needs independent review, source rights,
disjoint gold and per-task denominators. Do not compress these diverse
capabilities into one universal score from the current 24 items.
