# LING002 and SWLANG001 · Private cohort audit v1

Design baseline `c171d2176f3585ac5c8decf7de73bdcee8dffd7e`. Freeze this
contract before building fixtures or inspecting results. The existing
[source check](PROTOCOL_LING002_READINESS.md) covers a single edition and
intended use. This audit checks review records and split integrity across an
entire declared inventory. All inputs stay in the operator's private channel.
No publisher data, actual labels, model calls or campaign approvals are needed
to test the contract.

## Private manifest

Use strict UTF-8 JSON, at most 16 MiB, with exactly `schema`
(`evalshot.ling002-cohort.v1`), `policy`, `sources`, `cases` and `reviews`.
All identifiers and references below are lowercase 64-hex SHA-256 values.
Use private opaque identifiers that are stable across splits. Hash structured
objects with [identity.digest](../harness/identity.py), including its final
newline. Pin the policy separately before splitting. Pin the exact bytes
of the final manifest independently before auditing or exporting.

1. `policy` contains `root_policy` (`unseen-root` or `known-root-unseen-word`),
   `max_component_cases` and `tracks`. Each track maps to positive integer
   `min_test_cases` and `min_test_families`. Use a nonempty selection from
   `compounds`, `synonyms`, `figurative`, `syntax`, `reference`, `logic`,
   `pragmatics`, `reading`. Counts range from 1 to 5,000. Select thresholds
   from the study design. Do not relax them after seeing the split.
2. `sources` maps each referenced source digest to the record it hashes.
   For a first-party source use `kind="first-party"`, `origin_sha256` and
   `permission_sha256` for local evaluation. A missing permission is null
   and blocks use. For a publisher use `kind` equal to the edition and
   `form` equal to its complete LING002 evaluation reference object.
   The manifest binds the canonical serialization of this object. Independently
   verify the original form and any provider permissions before actual use.
3. `cases` lists at most 5,000 records across the full declared inventory,
   including TRAIN, DEV, TEST and previously viewed controls. Each has
   `id`, `split`, `track`, `source` (the evidence digest), `source_family`
   (underlying origin), `document`, `word`, `contrast`, `author`,
   `lemmas`, `roots`, `expressions`, `exposure`, `inputs`, `gold_sha256`
   and `rubric_sha256`. Use a digest of the underlying text or passage for
   `word` on nonlexical tasks. Use an individual group for a singleton.
   Each linguistic list contains up to 64 distinct references. Require
   lemmas on all cases, roots for compounds and expressions for figurative
   cases. `inputs` maps `original` and `swapped` to distinct digests of
   the approved task payloads excluding transport IDs. Boundary-only
   compound records may have just `original`. Gold and rubric references
   are mandatory for TEST and may be null elsewhere.
4. `reviews` maps every TEST ID to a list of zero to 16 records. Each
   contains `reviewer`, `task_digest` (hash of the entire case),
   `decision` (`unique`, `ambiguous` or `invalid`), `reason` and
   `alternatives_sha256`. Keep reasons and alternatives as digests of
   private editor records. Require two distinct non-author Swedish reviewers
   blind to model outputs. Both may affirm a rubric requiring abstention.
   Any unresolved or invalid review blocks that item regardless of votes.
   Revise and review afresh or retire under a new manifest. Retain the old
   record. This check cannot establish human independence or authenticity.

## Isolation and reporting

Join cases transitively on source family, document, word, contrast, input
payload, lemma, expression and root, across all tracks. The evidence digest
links to permission records. The source family defines the provenance split.
Keep each connected component in one split. Require at least one TRAIN or
DEV reference case and TEST support for every declared track. In the
separate compounds-only known-root cohort every TEST root must occur in
TRAIN. Only root edges may cross splits there. Keep within-split root
edges for support counts. Report the largest component, component count
and TEST case and independent component counts per track.

Record `exposure` as `unseen`, `viewed` or `unknown` for known evaluation
exposure. A TEST case must be unseen. Register prior public controls and
viewed WSD006/WSD014 material outside TEST, using the same private matching
keys. Separate campaigns that could inform each other. Training exposure
remains unknown. Missing inventory or incorrect family keys cannot be
detected from opaque references alone.

```sh
uv --offline run --no-project python -m benchmarks.linguistic_meaning.cohort \
  audit --policy-sha256 "$POLICY_SHA256" --sha256 "$MANIFEST_SHA256" < "$PRIVATE_MANIFEST"
```

Exit 2 rejects malformed, stale or mismatched records without echoing input.
Exit 1 reports blockers and counts for missing evidence, disagreement, known
or uncertain exposure, overlap, giant components and insufficient support.
Exit 0 means the supplied references passed structural checks. All reports
stay `UNQUALIFIED`. Never publish the manifest or generated outputs.

Use `inputs` in place of `audit` for the private TEST input index. On a
clear audit only, emit deterministic JSONL with exactly `id`, `arm` and
`input_sha256`. An authorized host must verify the resolved bytes and
enforce the task-specific field allowlist separately before delivery.
No text, labels, review details or group assignments enter this index.
