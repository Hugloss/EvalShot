# SWLANGMATRIX001 — Cross-suite Swedish LLM comparison without score collapsing

**Protocol frozen on 2026-12-15 before comparison code, model predictions
or new scorer output.** Starting EvalShot main `224dca9fa7ae073e73df3e1c03410a38bbae3207`.
Neither original LING001 (24 public meaning-choice cases, source blob
`ab6a4081b3c7b7e7d0e84cb7c3c2119af840fcd0`)
nor SWLANGDEV001 (40 public language-development cases, blob
`6393bba08abf2371989df4362f114eb51d2dd7ff`)
may change in this study.

## Purpose

Given two already source-pinned, model-neutral EvalShot prediction
manifests, compare the **same 2..12 named LLMs** on both complete
Swedish suites, preserving **8 different per-phenomenon denominators**
(3 original semantic + 5 broader grammar/discourse domains).
This is a unified reader of independently regraded original
predictions, not a third new oracle, synthetic source generator,
model runtime or tokenizer-performance claim.

## Exact inputs and identity rules

- Explicit required paths `--ling001-manifest` and
  `--swdev-manifest`. Both are existing and valid frozen EvalShot
  original comparison manifest schemas. No raw publisher datasets
  or private evaluation cohort paths.
- Call **existing** `benchmarks.linguistic_meaning.compare.compare`
  and `benchmarks.swedish_language.compare.compare`
  with each respective manifest directory, so each recalculates
  model choices, same-case gold and paired scores from **the actual
  full 48 and 80 per-model predictions**. Reject invalid or incomplete
  raw predictions in either suite; do NOT ingest summary-only
  score reports supplied by models.
- Require the same exact sorted **2..12 model IDs and full 40/64
  hex revision values** in both suites. Missing IDs or changed
  model revisions hard-fail; do not silently relabel models.
- For each model record whether its caller-declared
  `prompt_sha256` and `decoding_sha256` match between suites.
  If not, preserve all observations but explicitly mark the
  cross-suite declared conditions `DIFFERENT_DECLARED_SETTINGS`.
  Even if equal, the status is only
  `SAME_DECLARED_SETTINGS_UNATTESTED`.
- Enforce frozen original source identities and unchanged exact
  per-suite input hashes via the existing two comparators.
  No original prompt, model response text, gold label, private paths
  or licensed original source bytes are included in output.

## Primary report

- One deterministic report, model-ID sorted, with all original
  LING001 and SWLANGDEV001 per-model metrics grouped as
  `ling001` and `swlangdev001`, no aliasing their separate
  source review levels/identities.
- A readable model × eight-phenomenon matrix with each original
  denominator 8, correct-original/swapped, paired both-correct,
  option invariance, clear-case coverage and unsafe ambiguous
  guesses. Keep 24 and 40 **separate** suite denominators.
- For every C(n,2) identical model pair, expose both full
  source-bound comparison records and their individual
  positive/negative same-case discordances and exploratory
  exact paired statistics. **Do not invent a combined
  64-case accuracy, pooled p-value, universal proficiency
  ranking, winner or causal tokenizer estimate.**
- Record actual input manifest SHA, each immutable source SHA,
  per-model normalized decision digests, declared identity,
  explicit `campaign_qualification="UNQUALIFIED"`,
  `model_inference_verified=false`,
  `model_identity_attested=false`, `winner=null`.
- All model-based scores remain fully unqualified until an
  independent model host observes effective model weights,
  runtime settings and a genuinely adjudicated, source-disjoint
  test cohort. These **public authored development** cases
  cannot establish general Swedish proficiency.

## Security / model-free controls

Reuse existing EvalShot strict JSON/relative file validation and
path/symlink containment. No shell, additional subprocess runner,
provider endpoints, downloads, training, GPU or recurring hosted CI.
Bound combined report bytes and use exclusive create-only 0600
output; on missing/invalid cohort produce no partial score.

Offline test-only model policies (gold-copy arithmetic, always-A/B,
abstain) verify pair reconciliation; **never call them observed
model outputs**. Include negative controls for wrong source,
mismatched model names/weights, missing 80-row/swapped predictions,
prompt/decoding drift, forged gold, tampered source bytes, report
replay and no-promotion guardrails. No inference scores measured
by model-free test success.

## Scientific boundaries

This cross-suite matrix reuses all existing 24+40 published examples
and does not create independent new Swedish gold. It cannot
turn two unqualified public diagnostics into an independent
heldout evaluation. A tokenizer ablation and a whole-LLM comparison
have different causal meanings. Source rights and independent
review remain owned by existing data-index / data-acquisition
and EvalShot LING002/SWLANG001 gates.

If a measured model is absent or unverified, record the run
as descriptive-only or unavailable, not a model score.
