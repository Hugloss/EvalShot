# SWLANG001 · Eight tracks and new SWLANG001DEV001 controls

Preregistered on 15 December 2026 against EvalShot
`c171d2176f3585ac5c8decf7de73bdcee8dffd7e` for
[issue #85](https://github.com/Hugloss/EvalShot/issues/85).
This protocol precedes the new cases, grader and predictions. Existing
SWLANGDEV001 and SWLANGMATRIX001 use fixed case inventories and label
counts. Keep their source pins, oracles and historical results intact.

## Track ownership

| Track | DEV version | Independent outcome |
| --- | --- | --- |
| compounds | LING002DEV001 | Boundary precision, recall and F1 separately from compound meaning |
| synonyms | LING002DEV001 | Contextual equivalence and grammatical fit, including false substitutions |
| figurative | LING002DEV001 | Idiom scope, figurative interpretation and literal decoys |
| syntax | SWLANG001DEV001 | Inflection, agreement and the meaning of word order |
| reference | SWLANG001DEV001 | Pronoun antecedents, including intervening discourse |
| logic | SWLANG001DEV001 | Quantifier scope and conditional consequences |
| pragmatics | SWLANG001DEV001 | Indirect intent and context-specific usage |
| reading | SWLANG001DEV001 | Grounded inference and recognition of a faithful paraphrase |

Reference the first three tracks by version only. The new scorer computes
five track reports. No aggregate spans tracks, versions or tasks. Textual
choice measures interpretation. Fluency, open paraphrase generation and
dialect generalization remain unmeasured.

## Frozen design

Author 30 original public Swedish cases using the LING001 row format with
opaque IDs matching `sw01-[a-z0-9]{6}`. Each new track has two contrast
groups of three. Within a group hold the two ordered interpretations
constant and vary the evidence to support option A, option B or neither
uniquely. Use a single whole-word focus with zero-based occurrence. Reading
passages have at least 250 characters each. All labels and rationales are
`author_provisional`. Pin the exact source SHA-256 before implementing the
grader. Any case, oracle or measurement change requires a new version.

Export both orders per case as separate JSONL rows. Use a fresh context per
presentation. Interleave rows by SHA-256 of `id|arm`. Export only `id`,
`arm`, `text`, `focus`, `occurrence` and `options`. The Swedish instruction is

> Välj det alternativ som stöds av texten. Svara med a eller b. Svara med
> null om texten inte räcker för att avgöra vilket alternativ som stämmer.

External decisions use the exact keys `id`, `arm` and `choice_id`. Accept
only `original` or `swapped` with `"a"`, `"b"` or JSON `null`. Reject
incomplete sets, duplicates, extras, invalid or oversized input, and input
digest drift. Reuse the LING001 strict parser and paired arithmetic.
Score both orders independently and require both correct for paired
credit. Per track report six pairs, four answerable cases with coverage,
two ambiguity controls with unsafe guesses, choice consistency and exact
contrast groups. One wrong or missing interpretation loses group credit.
Abstaining everywhere covers zero answerable cases.

## Offline operation

```sh
uv --offline run --no-project python -m benchmarks.swedish_language.development validate
uv --offline run --no-project python -m benchmarks.swedish_language.development inputs
uv --offline run --no-project python -m benchmarks.swedish_language.development score \
  --input-sha256 "$MODEL_INPUT_MANIFEST_SHA256" --model-id "$MODEL_ID" \
  --model-revision "$MODEL_REVISION" < "$DECISIONS_JSONL"
```

Use the input manifest digest returned by `validate` and a full 40-hex
revision or 64-hex model artifact digest. Read at most 100,000 prediction
bytes plus one overflow byte. Emit the report on standard output or
exit 2 without a score on invalid input. Record the source, instruction,
input and prediction digests. Model identity remains caller-declared.

Use only model-free controls, including fixed positions, full abstention,
a synthetic answer key and a single swapped-order regression. This scorer
performs no inference and reads no publisher or hidden cases. Every
report stays `PUBLIC_NONBLIND` and `UNQUALIFIED`. Real comparisons require
independently reviewed, isolated TEST material and verified host receipts.
