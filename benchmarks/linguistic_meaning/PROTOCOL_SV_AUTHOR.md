# Private Swedish author intake v1

Freeze before implementation against EvalShot `748cf68644638c4b58e775e5b4df654f68f5d9e1`.
The [editorial forms](PROTOCOL_SV_EDITORIAL.md) require exact original and
reversed presentations, coordinate pairs and opaque review references.
For [#101](https://github.com/Hugloss/EvalShot/issues/101), let human authors
supply only original questions, grouping information and provisional keys.
No existing suite, review or oracle changes. Never use public or model-authored
drafts as blind material.

## One private file per author submission

Use the standalone Swedish HTML worksheet offline in approved private
storage. Its UTF-8 JSON download is for the custodian only. Retain the
original file unchanged and pin its exact SHA-256 independently. Never
import a file from an unverified origin into an editor's trusted session.
The independent Python validator is authoritative.

Require a strict JSON object of at most 4 MiB with exactly `schema`
(`evalshot.sv-author.v1`) and `cases` (1–64). Reject duplicate object
keys, malformed Unicode, unknown fields, normalized duplicates and
unrepresentable answers. Each case has exactly these fields.

- `reference`, `source_family`, `document` and `contrast` are 1–64
  ASCII letters, digits, periods, underscores or hyphens, beginning
  with a letter or digit. Treat codes case-insensitively. Use one
  custodian-controlled namespace across submissions. Keep related
  variants linked. Allow only one version of a reference in the active
  collection. `revision` is an integer from 1 to 1,000,000.
- `track` is one of the eight [cohort tracks](PROTOCOL_LING002_COHORT.md).
  `lemmas`, `roots` and `expressions` are arrays of up to 32 distinct
  strings of 1–128 characters each. Require lemmas throughout, roots for
  compounds and expressions for figurative language. Use the
  [public normalization](PROTOCOL_SV_EXPOSURE.md) for matching.
- `exposure` is `unknown` or `viewed`. `reason` is a private explanation of
  1–1,000 characters. Use printable NFC text without outer whitespace.
  Never put names, permissions, model responses or credentials in a form.
- `rubric` and `original` use the exact rubric and original input objects
  in [SVTEST001](../swedish_language/PROTOCOL_SVTEST001_ORACLE.md).
  Choices have only `text` and `options`. `provisional` has the corresponding
  gold shape, except a boundary uses `{"analyses": [...]}` with 1–16
  distinct complete segmentations. Put a vertical bar between morphemes,
  retaining every letter. Respect the editorial 500 UTF-16 unit limit
  including separators and newlines across all alternatives. Require an
  explicit decision for every answer, including null for insufficient
  evidence. Never turn a blank decision into null.

## Custodian conversion

Pin the study policy before collection. Verify every exact submission
digest and bind its distinct author identity separately from the form.
Materialize the first-party source with the original submission digest.
Preserve missing rights as null. Only the custodian can supply a prior
independent permission reference and verified exposure status outside
the author file. Never upgrade a viewed case. Preserve the underlying
evidence under independent custody. Digest syntax proves no human decision.

Derive the two coordinate units from each complete segmentation, then
reverse only the options or paired contexts as applicable. Serialize
through the [native canonical encoder](../harness/identity.py) with
its final newline. Require the existing oracle and editorial validators
to accept the resulting exact bytes. Keep reasons, identities and the
provisional key out of reviewer inputs. Never create review decisions.

Bind case identity to the reference and revision. Use distinct domains
for grouping codes. Keep all focal forms and declared lemmas for exposure
matching. Use the passage as the nonlexical word key, the word itself
for a boundary and the first normalized lemma in lexical sort order for
context pairs. Retain any supplied pinned TRAIN and DEV references in
the same policy. Reject changed or partial inputs without echoing private
values. Audit the entire inventory before issuing smaller reviewer packets.

The resulting private draft stays unqualified. Missing references, rights,
isolation, author independence and final review decisions must be resolved
separately. No command starts a model or authorizes distribution.
