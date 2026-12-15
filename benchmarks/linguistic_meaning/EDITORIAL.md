# Reviewing private Swedish drafts

The [editorial protocol](PROTOCOL_SV_EDITORIAL.md) covers a single batch
of original, first-party drafts. Keep the public
[DEV review](PROTOCOL_SV_DEV_REVIEW.md) separate. For hidden studies, use
new material from authorized authors and exclude any exposed rehearsal.
Keep every draft, control, answer and report private.

## Before preparing a batch

1. Set the study's support, coverage and component limits before splitting.
   Record provenance and exposure honestly. Include public controls and
   the complete private exposure inventory using the same family keys.
   The [public exposure screen](PROTOCOL_SV_EXPOSURE.md) supplies 107
   public cases and checks 116 individual texts or words. It cannot
   detect all paraphrases, identify authors or supply private TRAIN and
   WSD006/WSD014 records.
2. Build the [cohort](PROTOCOL_LING002_COHORT.md) with an empty list in
   `reviews` for each candidate TEST ID. Preserve missing permissions and
   exposure blockers. Record independent SHA-256 pins for the manifest
   bytes and canonical policy. Prepare the exact in-memory
   [SVTEST001 materials](../swedish_language/HIDDEN_TEST.md) for all
   candidate cases. Only the original presentations are shown to reviewers.
3. Check that the workstation and storage are approved for editorial
   use. Use an owned, mode 0700 parent directory outside Git with no
   symlink components. Keep paths, access controls and identities private.
   Use distinct, stable pseudonymous SHA-256 identifiers for the two
   reviewers, with the same identity scheme as the author field. Check
   authority, independence and prior exposure separately.

## Issue the two forms

Use the Python API from the repository root in an offline operator process.
The named inputs come from the custodian. Choose a new directory each time.

```python
from benchmarks.linguistic_meaning import editorial

evidence = dict(
    cohort_raw=manifest_bytes, expected_sha256=manifest_sha256,
    policy_sha256=policy_sha256, materials=materials,
    reviewers=(first_reviewer_sha256, second_reviewer_sha256),
)
batch = editorial.prepare(directory, **evidence)
```

Record `batch["control_sha256"]` separately. Inspect `batch["audit"]` and
`batch["public_screen"]` before proceeding. Missing review records are
expected. Quarantine exposed material and investigate matching units.
A successful preparation grants no permission to share the files.

After verifying editorial access, provide just `granskare-1.html` to
the first reviewer and `granskare-2.html` to the second. Retain the
control, original forms and evidence. Use local browsers without external
writing assistance or cloud sync. Each reviewer can save a draft and load
it into the same form. Instruct reviewers to use **Underlaget räcker inte**
for justified insufficiency, **Osäker** for personal uncertainty and
**Ogiltig uppgift** for a defective item. Require a brief reason for every
answer. A form cannot enforce blindness or authenticate its operator.

## Compare locked returns

Preserve both complete JSON files under approved private storage. Pin
their exact original bytes independently before comparison. Use the same
directory and unchanged evidence, with paths and pins in reviewer order.

```python
comparison = editorial.reconcile(
    directory, control_sha256=control_pin,
    returns=(first_path, second_path),
    return_sha256=(first_return_pin, second_return_pin),
    **evidence,
)
```

The private queue identifies cases, axes and one-based question numbers
for both readers. Each binding includes the full task digest and the two
answer digests in slot order. An answer digest covers the canonical list
of that reader's full answer objects for the case in original context
order. Keep this evidence with the original returns and assignment. Check
all reasons, including agreements. Revise and review again or retire
unresolved cases. An independent custodian must verify and record any
resulting decisions against the exact task versions. Re-run the cohort
audit on a new immutable manifest. The comparison never writes reviews
or permits inference.

## Offline regression checks

```sh
uv --offline run --no-project python -B -m unittest \
  benchmarks.tests.test_swedish_public_exposure \
  benchmarks.tests.test_swedish_editorial \
  benchmarks.tests.test_swedish_dev_review
```
