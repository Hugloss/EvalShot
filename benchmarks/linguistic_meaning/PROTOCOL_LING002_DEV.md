# LING002DEV001 · Swedish linguistic development controls

Design baseline `c171d2176f3585ac5c8decf7de73bdcee8dffd7e`. Freeze this
protocol first, then the authored UTF-8 JSONL and its SHA-256, then the
scorer. Changes to items, labels or metrics require a new version.
The [LING001](PROTOCOL_LING001.md) single-word choice format cannot
represent boundary sets, discontinuous expressions or grammatical fit.
Reuse its strict parser and keep its oracle and cases unchanged.

These are public first-party controls with provisional author labels.
No publisher data, private TEST inputs, independent reviews or model
executions are included. Every report stays `UNQUALIFIED`. Never pool
the four outcomes or infer Swedish proficiency or a tokenizer effect.

## Frozen tasks and answers

| Track | Task | Input and decision |
| --- | --- | --- |
| compounds | boundary | One word. Predict all internal gaps as an ordered list of pairs `[codepoint,utf8]` counting characters and bytes before each gap. |
| compounds | compound_meaning | Decide whether the Swedish claim in `probe` captures the focused compound in context. |
| figurative | figurative | Decide whether the focused expression has an idiomatic reading in context, even under negation. |
| synonyms | synonym | For the proposed replacement in `probe`, answer `{"equivalent":true,"grammatical":false}` with the appropriate booleans. Judge contextual sense independently of inflection. |

Use four boundary words, including compound linkers, alternative analyses
and derivation. For each semantic task use three pairs of Swedish contexts
with positive, negative and underspecified readings. Focus fragments occur
in textual order and can be discontinuous. Give both contexts together in
`original` and reversed `swapped` order, each in a fresh session. The
boundary task has only `original`. The two semantic presentations reuse
the same six observations per task.

Export exactly `id,arm,task,items`. Each item carries `text`, plus `focus`
for semantic tasks and `probe` only where specified. Withhold answers,
alternatives and rationales. Return all 22 JSONL records with exactly
`id,arm,answers`. Supply one answer per presented item in that order.
Compound and idiom decisions use JSON booleans. Every task allows JSON
`null` to abstain on an item. A boundary answer of `[]` asserts no gaps.
For example, the answer list for a word with one gap could be `[[[2,3]]]`.
Do not pass through arbitrary prose or judge model explanations.

## Independent grading rules

1. Require both coordinates to indicate the same original gap. Reject
   edge, repeated, reversed and inconsistent gaps. Select the complete
   reference with highest boundary F1, breaking ties in source order.
   Never combine gaps from different references. Abstention misses all
   gaps of the first reference. Report exact-word counts and micro
   precision, recall and F1 by compound and derivational stratum.
2. Undo the context permutation before scoring. Report single-order and
   jointly correct counts, consistency, answerable coverage and unsafe
   guesses in either order. A gold abstention requires two abstentions.
   Count a contrast pair as exact only if both contexts pass both orders.
3. Count true positives only for affirmative decisions in both orders
   on positive cases. Count false positives for either affirmative
   decision on a negative case. Recall includes all positive cases,
   including abstentions. Report false-figurative and missed idiom rates,
   false equivalence and separate grammatical accuracy. A grammatical
   answer cannot repair a false equivalence. Undefined ratios are null.

## Offline use

```sh
uv --offline run --no-project python -m benchmarks.linguistic_meaning.development validate
uv --offline run --no-project python -m benchmarks.linguistic_meaning.development inputs
uv --offline run --no-project python -m benchmarks.linguistic_meaning.development score < predictions.jsonl
```

Only the pinned corpus is accepted. Require bounded strict JSONL with
unique keys and exactly one prediction per ID and arm. Reject malformed,
missing, duplicate or extra records with exit 2 and no partial score or
input echo. Bind the report to source, input and prediction digests.
This tool grades offline decisions of unknown provenance. Retain reports
privately outside Git. Synthetic controls verify arithmetic only.
