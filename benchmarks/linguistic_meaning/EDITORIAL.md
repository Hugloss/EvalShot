# Reviewing private Swedish drafts

The [editorial protocol](PROTOCOL_SV_EDITORIAL.md) covers a single batch
of original, first-party drafts. Keep the public
[DEV review](PROTOCOL_SV_DEV_REVIEW.md) separate. For hidden studies, use
new material from authorized authors and exclude any exposed rehearsal.
Keep every draft, control, answer and report private.

## Before preparing a batch

Use the [offline author worksheet and intake guide](AUTHORING.md) to
convert private human submissions and partition the entire inventory
into reviewer batches. Never share an author's download with a reviewer.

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

## Check earlier exposures

The [prior exposure audit](PROTOCOL_SV_PRIOR.md) keeps earlier studies
outside the candidate population. Use the same frozen draft materials and
manifest pins. The operator supplies six public control files as exact
bytes keyed by the paths in the [control inventory](PROTOCOL_SV_PRIOR_CONTROLS.md)
and the original public WSD005 receipt. These inputs are required. No
checkout, data or credentials are discovered by the checker.

```python
from benchmarks.linguistic_meaning import prior_exposure as prior

candidate = prior.Batch(manifest_bytes, manifest_sha256, policy_sha256, materials)
coverage = prior.screen(
    candidate=candidate, controls=control_files, receipt=receipt_bytes,
    archived=previously_viewed_batches,
)
```

Supply a tuple of up to 16 distinct archived `Batch` objects with up to
5,000 total rehearsal cases. Each must preserve its original pins and
record every former candidate as viewed. Keep each prior study's review
and split evidence intact. The candidate policy governs root comparisons.
Pass an empty tuple when unavailable. The report marks the missing archive.

The receipt alone gives the expected SweWiC population. Overlap remains
unknown until independent authorization and verification of the full
source. In an approved private process the owner can derive a projection
pin with `prior.swewic_pin(receipt_bytes, splits)`. Verify it independently
and retain it separately. Only then add `swewic=splits` and
`swewic_sha256=reviewed_pin` to the call above. The mapping must have
exactly the keys `train`, `dev` and `test`, each holding the corresponding
original `ReadSplit`. Never publish the projections, member data or keys.

Read `by_source` as overlapping views. The manifest's `reference` rows
may include the same public controls as `evalshot`. A text hit compares
individual supplied passages. A form hit compares target spellings and
declared lemma keys. Reference rows with opaque keys alone cannot supply
individual passages. Other family edges also count toward `direct_cases`.
Each count is in distinct candidate cases. Use the top-level
`direct_cases` for their union and `connected_cases` for the full set
to withhold, including indirect links. Missing inventories have null hit
counts. Never infer clearance from zero matches. Verify provenance and
the complete remaining exposure history independently.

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
  benchmarks.tests.test_swedish_authoring \
  benchmarks.tests.test_swedish_review_batches \
  benchmarks.tests.test_swedish_public_exposure \
  benchmarks.tests.test_swedish_prior_controls \
  benchmarks.tests.test_swedish_prior_exposure \
  benchmarks.tests.test_swedish_editorial \
  benchmarks.tests.test_swedish_dev_review
```
