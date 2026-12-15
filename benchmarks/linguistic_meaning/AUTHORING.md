# Collecting original Swedish cases

Use this offline workflow for [#101](https://github.com/Hugloss/EvalShot/issues/101).
It takes an author's original submission through the existing material
validator and into the two-reader process. It cannot provide permission,
verify who wrote a case or establish independent review.

## Give the author a blank worksheet

1. Choose and independently pin the [study policy](../swedish_language/STUDY.md)
   before writing. Reserve independent source families for the study.
   Assign case, source family, document and contrast codes consistently
   across authors and files. A case code identifies one case across revisions.
   Give unrelated singletons different group codes. Keep all variants of
   one underlying source linked, including variants written by different people.
2. Provide only a blank copy of [author.html](author.html) to an authorized
   Swedish author. Open the saved file in a local browser on an approved
   device. Disable cloud sync and external writing assistants. Never save a
   filled page or its download in a repository.
3. Use **Spara i fliken** to keep a completed case in the tab and **Ny
   uppgift** to start another. A complete case needs a proposed answer
   and a reason. **Underlaget räcker inte** records explicit insufficiency.
   Preserve multiple boundary analyses in intended tie-break order. Enter
   meaning and grammar separately for each synonym context.
4. Choose **Ladda ner JSON** before closing the tab. One file holds up to
   64 complete cases and 4 MiB. Use **Öppna fil** to resume a trusted
   export. Keep the original unchanged. Increase the revision on a changed
   case and retain the new file separately. The custodian needs the entire
   file, including the private rationale. Never send that file to reviewers.

## Check a return locally

Retain the exact source SHA-256 separately through the approved private
channel. Verify the [submission format](PROTOCOL_SV_AUTHOR.md) on the
custodian workstation before any further use.

```sh
uv --offline run --no-project python -B -m benchmarks.linguistic_meaning.authoring \
  check --sha256 "$ORIGINAL_SHA256" < "$AUTHOR_FILE"
```

Exit 0 prints counts only. Exit 2 rejects a changed or malformed file
without disclosing individual values. The Python check is authoritative.
The frozen oracle checks every complete input and answer. A valid file
can still contain unsuitable, biased, previously seen or leaking text.
Inspect it privately before review.

## Compile once and check the whole collection

The examples assume the custodian already has the named private inputs.
Use a separate `Submission` per file. Supply one stable author digest
using the same identity scheme as the reviewers. Leave missing permission
and prior-exposure evidence absent.

```python
from benchmarks.linguistic_meaning import authoring, review_batches, editorial
from benchmarks.swedish_language import study_design

submission = authoring.Submission(
    raw=original_bytes, expected_sha256=original_sha256,
    author_sha256=assigned_author_sha256,
)
candidate = authoring.compile_batch(
    (submission,), policy_raw=policy_bytes, policy_sha256=policy_digest,
    reference_raw=reference_manifest_bytes, reference_sha256=reference_file_sha256,
)
coverage = study_design.assess(candidate, mode="matrix")
```

The policy digest is [identity.digest](../harness/identity.py) of the
parsed policy. Other file pins cover exact original bytes. Use the same
policy for a [reference manifest](PROTOCOL_LING002_COHORT.md) containing
only TRAIN and DEV records and an empty review map. Omit both reference
arguments for an early draft with no references. Preserve the resulting
blockers. Total author input is bounded at 64 MiB. The full manifest must
fit the existing 5,000-case and 16 MiB limits.

Only after independent verification may the custodian additionally supply
`permission_sha256` for the whole file and `verified_unseen` mapping exact
case codes to the private SHA-256 of each exposure finding. Verify these
records against this particular submission, person and version. The latter
binds the finding digest to the case identity. It cannot reverse a viewed
case. An author file cannot supply either decision. A new source file
changes the binding of every case it contains. Reissue reviews when the
underlying evidence changes.

Retain the full manifest bytes and pin, materials and author submissions
privately. Use the [prior exposure check](EDITORIAL.md#check-earlier-exposures)
on the full collection. Check the original task digests when recording
later adjudications. The compiler always leaves review lists empty.

## Prepare independent reviewer copies

Partitioning is deterministic and keeps both contexts of each case together.
Keep the full candidate for final assessment. Never use an individual
batch's counts as the whole study. Verify authorization, exposure, conflicts
and independence for each reader assignment before issuing anything.

```python
parts = review_batches.partition(candidate)
# The custodian assigns a pair of independent reviewer digests to each
# exact part.expected_sha256, held here in the private assignments map.
for number, part in enumerate(parts, 1):
    directory = private_root / f"batch-{number:03d}"
    prepared = editorial.prepare(
        directory, cohort_raw=part.cohort_raw, expected_sha256=part.expected_sha256,
        policy_sha256=part.policy_sha256, materials=part.materials,
        reviewers=assignments[part.expected_sha256],
    )
    # Retain this part, directory, assignment and prepared["control_sha256"]
    # together in the private register before distributing its two forms.
```

Use a new owner-only parent outside Git. Give each reader only their own
HTML file. Preserve control files separately. The
[partitioner](PROTOCOL_SV_BATCHES.md) targets at most 64 questions per
reader per batch. A paired case contributes two. If related items cannot
be separated by four unrelated questions, investigate the allocation or
add independent material. Never change grouping keys to force a fit.

Use [locked returns](EDITORIAL.md#compare-locked-returns) for each part,
then pass all available `ReviewBatch` records to the
[complete inventory assessment](../swedish_language/STUDY.md#assess-the-complete-inventory).
Disagreements and flags still require human adjudication. No step runs
a model or releases any data.
