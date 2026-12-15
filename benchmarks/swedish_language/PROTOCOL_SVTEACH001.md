# SVTEACH001 · Offline teaching feedback fidelity

Freeze against EvalShot `23535522f0c1c7df10668327dd3db8f460fdc8bb`.
The [language studies](STUDY.md) measure model responses to independent
questions. A different question arises in teaching software. Does a
learner get the example, contrast and practice prompt associated with the
current word and situation after answering? Test this automatically,
without supplying any language material to the evaluator.

## Independent projections

Use two separate paths. The source owner enumerates the complete catalog
and constructs expectations directly from the authored sources. The
subject is the actual feedback lookup. Never derive an expectation by
calling the lookup. Freeze the expected counts independently. Both sides
must cover every question, including ones outside the supported scope.

For each run, the source owner assigns fresh opaque positive integer
tokens for equality comparisons. Reuse the same token for equal text,
including across roles. Use distinct domains for item, word, comparison
group and text identities. Use zero only for an absent field. Keep the
mapping in memory locally and discard it after the check. Never include
questions, text, persistent identifiers, grading keys, learner answers,
file paths or reusable fingerprints. Even equality patterns are sensitive.
Keep the entire exchange private and out of logs or artifacts.

Pass a single strict UTF-8 JSON object on standard input, at most 4 MiB,
with exactly these fields. Integers must be exact and below 2⁵³.

- `schema` is `evalshot.sv-teaching.v1`.
- `words` contains rows of `[word, example, counterexample, practice]`.
  Require three distinct texts per word.
- `expected` contains rows of
  `[item, type, word, explanation, group, difference]`.
  Types 1 through 5 mean definition, recall, context, picture and
  comparison. Only type 5 has a group and a situation-specific difference.
  For type 0 all fields after the type must be zero.
- `observed` contains rows of
  `[item, explanation, example, contrast, practice]`.
  For type 0 omit the explanation and require all four fields to be zero.
- `counts` is the independently expected number of rows for each type,
  in order from 0 to 5.

Use at most 10,000 rows per inventory. Require exact one-to-one item
coverage and no unknown words. Each word needs one definition, one
recall and at least one context. Pictures are optional. A comparison
group must exercise two distinct target words. A learner must get the
word's example and practice prompt plus its counterexample or, for a
comparison, the difference for that exact scene. The opening explanation
must match the source, and the four teaching texts must be distinct.

## Automation

Run the pinned standalone Python file with isolated standard-library
imports. No network, discovery, model, authentication, file output,
source lookup or interpretation of the text occurs. Exit 0 means the
declared relations match. Return only aggregate coverage counts. Exit 1
means a mismatch and exit 2 means malformed input. Both failures emit a
fixed status without partial output or input echo. Include explicit
negative controls for swapped examples, mixed contexts, stale or
missing subjects, duplicate rows and feedback outside scope.

This checks the supplied bindings and coverage. It cannot verify the
source owner's extraction, the linguistic correctness of the authored
examples, a learner's mastery or model understanding. It cannot authorize
publication. The consumer must separately test pre-answer isolation,
actual display and the integrity of its deployed content.
