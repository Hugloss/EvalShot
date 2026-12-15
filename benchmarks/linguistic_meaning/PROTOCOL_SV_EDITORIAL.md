# Private Swedish editorial review v1

Freeze this procedure against EvalShot `e11ea0aa75720da2a1094cf269cd66f404a3df7a`
before preparing private drafts for [#101](https://github.com/Hugloss/EvalShot/issues/101).
The [public DEV forms](PROTOCOL_SV_DEV_REVIEW.md) are bound to particular
cases. Use a separate packet and return schema for private editorial work.
This procedure creates neither adjudicated labels nor reviewer attestations.

## Scope and preparation

Use a private, approved workstation. Keep drafts, reviewer assignments,
forms, returns, control files and queues outside Git. Verify permission for
editorial access and sensitive content before distributing anything. Record
reviewers' Swedish proficiency, independent authority, prior exposure and
conflicts privately. Select two distinct reviewers who did not author any
case and have no access to model outputs, provisional answers or each
other's returns. Assign each a private persistent pseudonymous digest.

Supply the [cohort](PROTOCOL_LING002_COHORT.md) bytes, independently pinned
manifest and policy digests, and the complete in-memory TEST materials
described in the [private profile](../swedish_language/HIDDEN_TEST.md).
Use only first-party drafts with empty review lists. Retain all audit
blockers. Editorial review must be possible before review records exist.
A blocked draft cannot authorize TEST, disclosure, publication or inference.
Model-authored rehearsals stay exposed. Register previously seen exercises
as controls before freezing a new campaign.

Validate all [case bytes](../swedish_language/PROTOCOL_SVTEST001_ORACLE.md)
and pins. Check each original text and word against the
[public inventory](PROTOCOL_SV_EXPOSURE.md). Record counts even if other
blockers exist. Use batches of at most 64 items per reviewer, up to 500
characters per boundary analysis field including separators and line breaks.
Reject any batch where sibling contexts cannot have four unrelated items
between them. Keep one question per word or choice and one per context.
Judge meaning and grammatical fit separately for substitutions.

Use a new owner-only directory and a random 32-byte nonce. Give each
reviewer the offline Swedish HTML with their own opaque IDs and ordering.
Reverse the choice options between reviewers. Include no labels, rubric,
other reviewer's identifiers, case IDs, grouping keys, model outputs,
source references or custody data. Ask for a free reading before revealing
alternatives, and require a reason and a decision for each question. Allow
explicit insufficient evidence separately from personal uncertainty or a
defective question. Keep the public DEV forms byte-compatible. Record the
exact manifest, policy, form, template and reviewer assignment bindings
under a separately pinned private control digest.

## Locked comparison

Keep the original files. Reconstruct the forms from the original evidence
and nonce. Require the exact control, assignment order and both complete
returns, pinned by SHA-256 after receipt. Reject stale or malformed input,
drafts, unknown fields, swapped slots and repeated or missing answers.
Use the public return field layout and private v1 schema. Preserve reasons,
free readings and alternatives in the original bounded files. Link each
case to the exact case digest and the two corresponding answer digests
including reasons. Undo order changes before comparison.

Count agreement per axis. Compare full sets of boundary analyses and both
synonym axes independently. Queue disagreements, flags, uncertainty,
invalid items, both or neither alternatives, or differences from the
provisional key. A joint judgment that evidence is insufficient may agree
with an explicit null key. Disagreement can never establish that key.
Keep all counts and the question-level queue private. Independently
check every reason and alternative, then record decisions separately
under the cohort protocol. A changed case requires a new review. Never
mutate an old manifest, automatically convert agreement into a review,
declare a cohort eligible or release small groups from this comparison.
