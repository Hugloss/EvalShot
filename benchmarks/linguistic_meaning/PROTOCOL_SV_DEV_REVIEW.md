# Swedish public development review v1

Design baseline `d2b6d435babafb8bc8a823e94dec1fe44f3594c1`. Freeze this
review procedure before distributing forms or examining reviewer responses.
It covers [LING002DEV001](PROTOCOL_LING002_DEV.md) and
[SWLANG001DEV001](../swedish_language/PROTOCOL_SWLANG001_DEV.md).
The separate [private cohort audit](PROTOCOL_LING002_COHORT.md) requires
independently reviewed hidden items. These public exercises remain exposed
even when the form conceals the author's answer.

## Preparation

Use the two source owners to validate their pinned inventories. Separate the
18 lexical contexts so that the other half of a contrast cannot imply a
reading. Add the four boundary words and 30 choice questions once each.
Each reviewer sees 52 items. Evaluate meaning and grammar separately on
the six synonym items, giving 58 decisions per reviewer across eight tracks.
Never count reversed presentations as independent evidence.

Generate two self-contained Swedish HTML files with no external resources.
Use a private random nonce to derive opaque IDs, different item orders and
opposite option orders across reviewers. Neither packet contains source
IDs, group or arm fields, the nonce, model output, rationale or answer key.
Only the custodian retains the control file. Bind both source hashes, the
template hash and exact HTML file hashes. Preserve all originals.

```sh
uv --offline run --no-project python -m benchmarks.linguistic_meaning.dev_review \
  prepare --directory "$NEW_PRIVATE_DIRECTORY"
```

Keep the directory outside Git and public storage. Save the reported
control SHA-256 separately. Assign each file to a different Swedish-speaking
reviewer who did not author the items. Ask about prior exposure. Work
independently without consulting the public answers or another reviewer.
Do not include names or confidential examples in the forms.

## Independent answers

For choice items, record a free reading before seeing alternatives. Distinguish
support for one option, both, neither, uncertainty and defective wording.
For segmentation, mark gaps with `|` while preserving the original word.
Allow alternative complete analyses on separate lines. For replacement,
judge lexical equivalence independently of grammatical fit. Require a brief
reason for every item and allow an explicit editorial flag. Save work as
a private draft and export a complete JSON return when finished.

## Reconciliation

After both returns are locked, supply distinct, independently assigned
pseudonymous reviewer digests. The custodian verifies the reviewers'
identities and independence outside EvalShot. Keep the output private.

```sh
uv --offline run --no-project python -m benchmarks.linguistic_meaning.dev_review \
  compare --directory "$PRIVATE_DIRECTORY" --control-sha256 "$CONTROL_SHA256" \
  --first "$FIRST_JSON" --second "$SECOND_JSON" \
  --first-reviewer "$FIRST_REVIEWER_SHA256" --second-reviewer "$SECOND_REVIEWER_SHA256"
```

Reconstruct both packets and check exact file integrity. Require a complete
return for each slot, exact item inventory and valid typed responses.
Reject duplicates, unknown fields, drafts, swapped slots, changed source
or template, invalid packet identity and repeated reviewer digests. Bound
each JSON return to 1 MiB. On malformed evidence exit 2 with no partial
result or input echo.

Undo the option permutation before comparing. Compare sets of complete
boundary analyses, with codepoint and UTF-8 positions derived from the
original word. Count agreement per decision type. Queue disagreements,
flags, uncertainty, invalid items, multiple or absent supported choices
and differences from the provisional key. Keep each synonym axis separate.
Route provisional abstentions to the editor even on agreement. Identify
affected source items in the private queue without printing reviewer prose.
Exit 1 if editorial work remains, 0 if no issue is flagged.

The report establishes structural consistency only. It cannot authenticate
the reviewers, approve labels, qualify a campaign or alter a frozen score.
Any revised case or scoring rule requires a new version and fresh review.
