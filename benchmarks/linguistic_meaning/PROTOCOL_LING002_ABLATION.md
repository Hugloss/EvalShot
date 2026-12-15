# LING002 · Paired tokenizer development diagnostic v1

Freeze this protocol before implementation and synthetic controls. Design
baseline `2c319a2bcb91e8dd756c530c6a1e9c6c5a3ed1cf`. For [#83](https://github.com/Hugloss/EvalShot/issues/83)
compare two already captured [LING002DEV001](PROTOCOL_LING002_DEV.md)
submissions. The existing grader handles one submission. This projection
retains its grading decisions and measures gains and losses on the same
observations. The public cases and previous results stay unchanged.

## Private operator input

```sh
uv --offline run --no-project python -m benchmarks.linguistic_meaning.ablation template
uv --offline run --no-project python -m benchmarks.linguistic_meaning.ablation \
  compare --sha256 "$EXPECTED_SHA256" < "$PRIVATE_EXPORT"
```

Keep the export and report outside Git. Pin the exact UTF-8 export bytes
independently. The template supplies the schema, subject repository,
source and input identities. Replace its empty fields privately. Use exactly
two arms named `baseline` and `candidate`. Each arm declares

- an exact 40-hex subject commit, boolean dirty state, SHA-256 digests of the
  tokenizer artifact, resulting weights and exact exported input JSONL.
  Require distinct tokenizers and identical frozen input bytes.
- the control digests in the template. Pin architecture, initial state,
  vocabulary and embedding handling, training data and actual text exposure,
  optimization, training budget, seed policy, runtime, prompt and decoding.
  Use null for unknown controls. Matched declarations require all controls
  known and equal, clean checkouts and identical subject commits. Resulting
  weights may differ after training. Report every mismatch and unknown.
- the complete original decisions as a JSON string `predictions_jsonl`
  including the final newline and its own `predictions_sha256`. Hash the
  decoded UTF-8 string exactly before parsing. Do not normalize whitespace
  or accept previously calculated scores.
- optional `tokenization` evidence. Use null when unavailable. Otherwise
  supply `texts_sha256` and `counts`, one positive integer below 2³¹ per
  source item. Tokenize each item's `text` independently without framing,
  prompts, probes or special tokens. Use frozen case-file order and original
  item order once, excluding swapped repetitions. Hash the array of texts
  using [identity.digest](../harness/identity.py). The template exposes the
  expected digest and count slots. The counters are caller-declared.

All hex is lowercase. Read at most 512 KiB plus one overflow byte. Apply
the original strict JSONL and completeness limits to each submission.
Reject missing, extra or duplicate keys, wrong digests, malformed counters,
partial predictions or reordered arm bindings with exit 2 and no partial
result or private input echo. Swapping the arms changes the export pin.

## Report

Retain each original score and its identity. For each boundary stratum use
exact word segmentation. For compound meaning and figurative language use
joint correctness across both orders per context. Count synonym equivalence
and grammatical fit independently. Include every abstention. Report the
denominator, both correct, baseline-only correct (loss), candidate-only
correct (gain), neither correct and net gain per outcome. No pooling,
winner or significance claim is supported by these small related controls.

Report source text count, Unicode code points, UTF-8 bytes and whitespace
word count separately from token totals, tokens per whitespace word and
the candidate-minus-baseline token difference. Missing measurements remain
null. These counts describe the selected text workload only.

Even a complete match remains `SEMANTIC_PIPELINE_QUALITY_ONLY`,
`PUBLIC_NONBLIND` and `UNQUALIFIED`. The projection cannot verify the
host, training, intervention, timing of the freeze or causal effects. No
training, inference, publisher data, subprocess or network access occurs.
