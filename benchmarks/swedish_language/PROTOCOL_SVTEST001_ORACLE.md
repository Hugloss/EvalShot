# SVTEST001 · In-memory Swedish TEST oracle v1

Design baseline `03a94a9ec7b19c82cff3447a4b03a0c6e9161888`. Freeze this
contract before implementing the oracle or writing synthetic controls.
The [cohort audit](../linguistic_meaning/PROTOCOL_LING002_COHORT.md)
checks references. The public development graders are bound to their own
sources. This independent oracle validates resolved private payloads without
reading files, invoking a provider or changing any DEV verdict.

## Private case bytes

`hidden_oracle.validate_case(track, inputs, gold, rubric)` returns a kind.
`inputs` maps each required presentation to a JSON object encoded by
[identity.canonical_json](../harness/identity.py), including its final newline.
Use that same encoding for gold and rubric. The custodian verifies SHA-256
of each exact byte sequence against the independent case inventory before
use. Reject repeated keys, extra fields, invalid Unicode, noncanonical
encodings, mismatched presentations and unsupported tracks. Bound each
presentation at 128 KiB, gold at 64 KiB and rubric at 1 KiB. Text fields
must be nonempty printable NFC strings without outer whitespace.

The private rubric contains exactly `kind`, plus `stratum` for boundaries.
No labels, source IDs, review details or grouping fields are permitted in
model inputs. Independently review text for content leakage too. Only the
requested payload and fixed Swedish `instruction(kind)` go to the model.

- **choice** covers syntax, reference, logic, pragmatics and reading.
  Supply `text` (up to 24,000 characters) and `options` (two distinct
  strings, up to 2,000 characters each). Optionally add both `focus`
  (one word) and `occurrence` (zero-based, case-insensitive whole-word
  index). The swapped arm reverses only the options. Gold contains
  `choice_id` equal to `"a"`, `"b"` or JSON null for the original order.
  The raw model answer is exactly `a`, `b` or `null` after trimming.
- **boundary** covers compounds, original only. Input contains just
  `word` (up to 512 letters). Gold contains `references`, a list of
  1–16 distinct complete lists of internal gaps. Each gap is a pair of
  integers counting codepoints and UTF-8 bytes before that position.
  Gaps must increase strictly and coordinates must agree. Require nonempty
  lists for `compound` and `derivation`. A `stem` requires exactly
  `[[]]`. Answers contain only `gaps` (one gap list), or the entire
  answer is JSON null for abstention. An explicit empty list asserts an
  unsplit word. Abstaining never earns exact credit, including on stems.
- **compound_meaning**, **synonym** and **figurative** belong to tracks
  compounds, synonyms and figurative respectively. Input contains exactly
  `items`, two distinct contexts in original order. Reverse the entire
  list for swapped. Each item contains `text` (up to 8,000 characters)
  and `focus` (1–16 exact, ordered, nonoverlapping whole-word spans of
  up to 256 characters, allowing discontinuous expressions). Include
  `probe` (up to 2,000 characters) only for the compound claim or proposed
  synonym. Gold and response each contain only `answers`, two decisions
  in original or presented order respectively. Each decision is a boolean
  or null. For synonyms each decision is instead an object containing
  separate `equivalent` and `grammatical` booleans or nulls.

## Decisions and support

`grade(track, inputs, gold, rubric, arm, answer)` accepts one assistant
string up to 64 KiB. Object replies use strict JSON and allow ordinary
formatting whitespace. Only explicit null counts as abstention. Reject
invalid case data or an unassigned arm with a fixed error. A malformed
model response yields `UNSCORABLE`, unknown correctness, no normalized
answer and no metrics. Keep every attempt in campaign accounting.

Return a private structured semantic grade. Keep `normalized_actual` in
presented order for `choice_id`, in original order for paired `answers`,
or as `gaps` for a boundary. Credit the presentation only if every
required decision matches the corresponding gold. Score explicit null
as correct only when expected for that decision. Keep source text, the
answer key and explanations out of returned records.

Report `metrics` separately by kind. For synonyms use two independent
keys `equivalent` and `grammatical`. Count decisions, correct responses,
abstentions, answerable and covered decisions, ambiguous cases and unsafe
guesses. For boolean axes count positives, negatives, true positives,
false positives and misses including abstentions on positives. For
boundaries report stratum, word and exact counts, abstentions, matched,
predicted and reference gap counts. Choose the entire alternative with
the highest gap F1, breaking ties in source order. Use the first reference
for abstentions. Keep undefined ratios null. Never pool unrelated metrics
or count the two orders as independent cases. A grade alone cannot verify
permission, review, isolation or inference.
