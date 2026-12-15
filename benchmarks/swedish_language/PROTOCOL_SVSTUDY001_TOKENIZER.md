# SVSTUDY001 · Private tokenizer declarations v1

Freeze against EvalShot `94535e501567d9738c5930f161fe224941b10604`
before implementing the [#104](https://github.com/Hugloss/EvalShot/issues/104)
projection. The existing [DEV diagnostic](../linguistic_meaning/PROTOCOL_LING002_ABLATION.md)
grades public prediction files. Here the [SVTEST001](PROTOCOL_SVTEST001.md)
host and oracle remain the sole source of performance evidence. This
supplement accepts private declarations only. Use a separate model matrix
for whole-system comparisons.

## Private evidence

Generate `study_tokenizer.template(suite)` under private custody. Require
exactly two slots in sorted condition-ID order. Slot zero is the baseline
and slot one the candidate. Keep the template and all completed records
outside Git. Preserve the protocol, pre-training design and subsequent
observations separately. A completed declaration cannot prove the timing
of a preregistration.

Fill these fields in the exact template, with no extras or duplicate keys.

- Set `evalshot_commit` to the clean harness commit and `evalshot_dirty`
  to false. Preserve the schema, subject repository and native suite
  authority digest. This authority binds both presentations, instructions,
  approvals, settings, task versions and replicate policy.
- For each arm preserve the ordinal slot, configuration digest and resulting
  weight digest. Record the tokenizer-engine `subject_commit`, boolean
  `dirty` and distinct `tokenizer_sha256`. Commits are lowercase 40-hex
  Git IDs and SHA-256 values are lowercase 64-hex.
- Use the exact [control fields](../linguistic_meaning/ablation.py) for
  architecture, initialization, vocabulary and embedding policy, training
  data, actual text exposure, optimization, training budget, seed policy,
  runtime, prompt and decoding. Use a digest of the evidence for each field
  or null for unknown. Require matching controls and clean identical subject
  commits for declaration alignment. Also flag differences in the suite's
  actual declared host build and runtime pins. Preserve mismatches and
  unknowns as limitations even when semantic scores are available.
- Supply `tokenization` as null if unavailable. Otherwise set its
  `tokenizer_sha256` to this arm's tokenizer digest. Preserve the ordered
  `counts` array of pairs, replacing each null count with a positive integer
  below 2³¹. Each pair starts with the [digest](../harness/identity.py)
  of `[case_id, zero_based_position, text]`. Sort by opaque case ID, then
  original position. Count each original boundary word, choice passage
  or individual paired context once. Exclude instructions, probes, options,
  framing, special tokens, swapped orders, replicate trials and retries.
  Keep separate occurrences even if their text is identical.

Independently pin the exact UTF-8 JSON bytes, at most 4 MiB. Call
`study_tokenizer.compare(suite, raw, expected_sha256=pin, evalshot_commit=commit)`
with the same approved suite and the study's clean EvalShot commit. Reject
invalid evidence, wrong slots, stale suite or weight pins and incomplete
measurements without disclosing any private text or partial results.

## Restricted report

Return only allowlisted aggregate fields. Show original text count, Unicode
code points, UTF-8 bytes and whitespace-delimited words. Report each arm's
declared tokens and tokens per whitespace word separately from language
outcomes. Report the signed candidate-minus-baseline token difference only
when both measurements exist. Undefined costs remain null. These declarations
cannot verify consumption, latency, financial cost, matched training or
causation. Retain `SEMANTIC_PIPELINE_QUALITY_ONLY` and `UNQUALIFIED` even
for complete agreement. No calls to a model, tokenizer, filesystem,
subprocess or network are needed. Publication requires independent review.
