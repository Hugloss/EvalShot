# SVTEST001 · Private Swedish TEST execution v1

Freeze this separate engineering profile against
`03a94a9ec7b19c82cff3447a4b03a0c6e9161888` before implementation. The
[cohort audit](../linguistic_meaning/PROTOCOL_LING002_COHORT.md) checks
references and cannot authorize disclosure. The [public DEV suite](TRIALS.md)
only accepts its own public choices. Neither suite changes here.

## Trust and review

Use the programmatic API only. A trusted custodian supplies the exact
manifest bytes, independently pinned manifest and policy SHA-256 values,
source and provider approvals, an independent approval verification key
and the approved private TEST materials in memory. Keep the keys, reviewer
records, captures, original bytes and native bundles in authorized private
storage outside Git, workspaces, public CI, issues and shared logs.

Before any exchange, require a clear v1 cohort audit, complete scope for
every TEST source and model slot, an authenticated unexpired approval and
the exact reviewed material. Verify against the following v1 specification.

1. Use the existing harness `identity.digest` over the scope object with
   schema `evalshot.svtest001-scope.v1`, `cohort_sha256`, `policy_sha256`,
   `input_index_sha256` from the audit, `repository`, `models`, `targets`,
   `replicate_ids` as a list and `timeout_seconds`. Pin an inert local
   Git fixture, 2–12 distinct model and weight pairs and matched decoding
   as in the [native profile](PROTOCOL_SWLANG001_TRIALS.md).
2. The exact model slots must appear in `targets`. Each requires
   `provider_sha256` (the exact endpoint UTF-8 byte digest for HTTPS, or
   an independently assigned host identity digest), `key_sha256` of the
   host verification key, and `permissions` mapping every TEST source
   digest to its reviewed disclosure decision digest for that destination.
   The independent custodian verifies the private authority behind each
   reference, including evaluation rights, reviewer independence, original
   file identity where applicable, prohibited exposure and split integrity.
3. Use a strict JSON approval of at most 16 KiB, encoded by the
   [host canonical serializer](../harness/host_input_attestation.py)
   without a newline. Require `schema` equal to
   `evalshot.svtest001-approval.v1`, `scope_sha256`, positive integer
   Unix seconds `expires_at`, exact booleans `rights_verified`,
   `reviews_verified`, `test_isolated`, `provider_disclosure_verified`
   all true, and `mac_sha256`. Authenticate the object without the MAC
   field via HMAC-SHA256 with the schema plus a NUL byte before canonical
   bytes. Use an independently held 32–4096 byte key distinct from host
   keys. No production signing command or implicit approval is provided.
4. Resolve exactly the TEST inventory. Each opaque case ID maps to
   `inputs` keyed by presentation, `gold` and `rubric` (all values are
   exact bytes). Verify every SHA-256 against its case, validate the
   [typed payloads and arm transformations](PROTOCOL_SVTEST001_ORACLE.md),
   and reject missing, extra or altered material. Only reviewed text
   belongs in content fields. A structural check cannot detect all
   semantic leaks, authenticate key custody or verify human independence.

## Trial boundary

Build native task definitions from opaque references. Bind the signed
scope, source, case, input, gold, rubric and instruction digests to the
definition and campaign. Keep private bytes and approval keys outside
serialized suite definitions, agent configuration and the trial workspace.
Use the shared completion adapter, pinned local fixture, zero tools,
read-only workspace and a fixed in-memory independent oracle. No task
commands, network discovery, prompt overrides or subject-controlled keys.

Require the full admitted selection, unchanged authority, explicit host
with matching provider and key, and current approval at execution. The
model request has just the fixed Swedish system instruction and the exact
approved UTF-8 bytes for one arm. The observer separately receives a
versioned assignment. Sign as in [completion v1](../linguistic_meaning/PROTOCOL_SWLANG001_HOST.md)
using schema and MAC domain `evalshot.svtest001-completion.v1` (append NUL
for the domain). Bind the opaque case, explicit arm, authorized inventory,
model, weights, host, settings, exact request, original completion, trial,
attempt and replicate. Reject public or generic receipts. The external
host owns actual identity checks, independent receipt capture, deadline,
authorization, revocation, retention and spend. Never start a model on
import, validation, admission or report generation.

Use only the [aggregate comparison](PROTOCOL_SVTEST001_REPORT.md) on an
immutable private snapshot. Expiration prevents new dispatch but permits
read-only verification of prior evidence. Raw bundles can contain answers,
paths and sensitive metadata and are never publication artifacts. Assess
small-cell disclosure independently before sharing any aggregates.
All outputs stay `UNQUALIFIED`. Offline fixtures establish harness behavior
only. This contract does not authorize inference or replace the separate
rights, adjudication and empirical campaigns.
