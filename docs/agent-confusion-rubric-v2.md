# Agent confusion rubric revision 2

For new reports use [revision 3](agent-confusion-rubric-v3.md).

This model-free diagnostic retains the [twelve categories and
non-error examples](agent-confusion-rubric-v1.md#categories) from
revision 1. The revised episode identity and denominators require
new reports and independent reviews. Never relabel v1 verdicts.

## Observable evidence

Use `./benchmark agent-confusion --results DIR` to build
`evalshot.agent-confusion.v2`. Each trial uses the verified receipt
and export from the same diagnostic observation. Semantic success
requires an explicit gradeable oracle outcome. Missing grades remain
unknown even when a trial reached PASS.

Only a completed PASS or FAIL trial with supported OpenCode telemetry
and final text can supply automatic signals. Incomplete, malformed or
opaque traces stay unknown. Report observable, unknown and
unadjudicated trial counts separately per category.

- A repeated navigation signal requires a repeated tool and input
  signature. Missing navigation inputs leave this category unknown.
  Fresh evidence can justify a repeated read.
- A missed-dependency signal requires candidate evidence with no
  observed native follow-up. Absent candidate segments and unresolved
  follow-up leave the category unknown. The answer may legitimately
  rely on returned evidence alone. This signal cannot compare a
  bare arm with an assisted arm.
- The other ten categories still need independent answer, source,
  text or candidate evidence. The automatic report cannot confirm them.

## Calibration and adjudication

Run `./benchmark agent-confusion-calibration --results DIR` with
two distinct `--reviewer` arguments. The v2 packet contains one
review unit per trial and signal category. Its bounds span the first
and last signal calls and its evidence list identifies every signal
ordinal within them. The opaque episode ID binds the rubric, receipt,
trace, category and ordered signal ordinals.

Give each reviewer only their packet and independently prepared,
redacted evidence. The packet omits treatment fields and outcomes.
Category or context can still suggest treatment. Verify blinding
independently and record ambiguous cases when support is insufficient.
An identifier or a declaration alone cannot certify independence.

Each reviewer copies the packet item's `episode` and complete
`evidence_ordinals` unchanged and supplies
`schema` equal to `evalshot.agent-confusion-adjudication.v2`,
`reviewer_id`, `blinded` equal to true and one `verdict` from
`confusion`, `not_confusion` or `ambiguous`. Pass the records as a JSON
array with `--adjudications FILE` to either command. Use the same sample
size and reviewer IDs when scoring calibration.

An empty sample or a missing review is incomplete. Calibration
records agreement, disagreement and ambiguity separately. Only two
distinct affirmative reviews of the same signal unit confirm a trial.
A single review stays pending. Mixed affirmative and other votes are
disputed. Two nonaffirmative votes reject confirmation. These outcomes
do not qualify a metric threshold or prove agent performance.
