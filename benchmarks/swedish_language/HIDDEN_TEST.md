# SVTEST001 · Operating the private Swedish TEST profile

This is the engineering path for [#102](https://github.com/Hugloss/EvalShot/issues/102).
It takes a reviewed private inventory from the custodian, uses the native
runner and rechecks the original host evidence before producing counts.
It has no live default, model discovery or embedded TEST corpus. The public
[DEV pilot](TRIALS.md) and its credentials cannot grant TEST access.

## Rehearse without a model

From the repository root, run the three offline modules.

```sh
uv --offline run --no-project python -B -m unittest \
  benchmarks.tests.test_hidden_swedish_oracle \
  benchmarks.tests.test_hidden_swedish_exchange \
  benchmarks.tests.test_hidden_swedish_report
```

The [fictional fixture](../tests/hidden_swedish_fixture.py) has nine cases
over eight tracks. One boundary word and eight paired cases give 17
presentations per slot. The [integration test](../tests/test_hidden_swedish_exchange.py)
uses two slots, real campaign claims and sealed native bundles. It exercises
an incorrect decision, a timeout and receipt substitutions. These tests
use synthetic authorizations and keys exclusively. Never use fixture keys
or a test signer for a real campaign.

## Prepare reviewed evidence

1. Establish [source permissions](https://github.com/Hugloss/EvalShot/issues/100)
   and [reviewed gold and isolation](https://github.com/Hugloss/EvalShot/issues/101)
   outside public Git. Freeze and audit the complete
   [private cohort](../linguistic_meaning/PROTOCOL_LING002_COHORT.md).
   Preserve the exact bytes and independently pinned digests. Never use a
   previously viewed DEV item as a fresh hidden observation.
2. Resolve only the audited TEST cases through the authorized private
   channel. Supply the in-memory mapping
   `materials[case_id] = {"inputs": {arm: payload_bytes}, "gold": gold_bytes, "rubric": rubric_bytes}`.
   Follow the [oracle formats](PROTOCOL_SVTEST001_ORACLE.md) exactly.
   The manifest pins each canonical byte sequence including its final newline.
   Do not include an ID or arm in the payload. The host request wraps only
   one payload and the fixed instruction. Keep the approved original files
   and review reasons separate.
3. Use a clean, pinned EvalShot checkout, a separate local inert Git
   fixture and explicit model slots as in the [native builder](PROTOCOL_SWLANG001_TRIALS.md).
   Record the exact commit, tree, configuration and observed environment.
   The independent custodian approves the [full scope](PROTOCOL_SVTEST001.md)
   including each provider destination, its receipt key digest and the
   decision for each TEST source. Transport the approval key separately
   from the signed record and keep it inaccessible to subjects and hosts.
   A MAC verifies the key holder's assertion. It cannot verify the
   custodian's independence, underlying rights or linguistic accuracy of a label.
4. Use a restricted operator process and private storage outside Git. Keep
   work, caches, captures and results under owner-only directories. Set
   retention, deletion and redaction rules before collection. The suite
   retains immutable private bytes in memory and rejects pickling. Its
   serializable definitions contain sensitive digests, including answer-key
   digests that may be guessable for small answer spaces. Treat even these
   references as private. Python process isolation and host key custody
   remain operator responsibilities.

The following Python calls assume the custodian has already supplied
the named values. They validate and admit the complete inventory locally.
Use the existing single-writer run store. No call here starts inference.

```python
from benchmarks.swedish_language import hidden, hidden_report
from benchmarks.harness.campaign_authority import admit_campaign

suite = hidden.build_suite(
    repository=fixture_pin, models=model_configs, targets=provider_scopes,
    cohort_raw=manifest_bytes, expected_sha256=manifest_sha256,
    policy_sha256=policy_sha256, materials=materials,
    approval=signed_approval_bytes, approval_key=custodian_key,
    replicate_ids=replicates, timeout_seconds=timeout,
)
rows = suite.trial_definitions()
paths = dict(harness_root=checkout, local_source=fixture_checkout,
             results_root=results, work_root=work, cache_root=cache)
campaign = admit_campaign(suite=suite, rows=rows, **paths)
```

## Dispatch only under separate execution authorization

Review the admitted campaign ID independently. The operator must explicitly
approve the runtime, costs and destination. Use the existing
[`completion_host`](../harness/trusted_http_provider.py) factory with the
approved suite, campaign and slot. The destination digest covers the exact
HTTPS endpoint. An operator-provided in-process `CompletionHost` must carry
the approved `provider_sha256` and matching verification key. In-process
callbacks are privileged. The operator must establish which host is actually
running them.

Use the normal [run_trial](../harness/runner.py) API with the specific
definition's task, condition and trial index, the saved campaign, the
explicit completion host and the same paths. Verify actual model identity,
loaded weights, runtime and effective settings at the observing host.
Enforce authorization, one-time reservation, revocation, spend, retention
and a hard deadline independently. Do not retry an incomplete answer to
choose a better result. Preserve interrupted predecessors. The shared
HTTPS transport rechecks approval after reservation and immediately
before opening the connection. An in-process callback must enforce its own
deadline and must never forward observer metadata to the model.

## Reconcile a closed snapshot

Keep all original exchanges privately. Select current claims only, rejecting
duplicates before indexing captures by `(trial_id, attempt)`. Keep prior
attempts separately. If the approval has expired, rebuild the same suite
with `for_report=True` and the original signed evidence. A read-only
reconstruction cannot launch new trials.

```python
counts = hidden_report.compare(
    suite=suite, results_root=results, expected_campaign_id=approved_campaign_id,
    captures=current_captures, keys=verification_keys_by_slot,
)
```

The [private comparison](PROTOCOL_SVTEST001_REPORT.md) regrades the exact
authenticated answer, checks its sealed result and preserves incomplete
denominators. The ordinary detailed report is disabled for this profile.
Raw evidence can contain answers, host identifiers and private paths.
Only release independently reviewed aggregates after checking small-cell
disclosure. This engineering profile always reports `UNQUALIFIED` and
`publication_authorized=false`. Real model comparison and tokenizer
attribution remain separate work under [#103](https://github.com/Hugloss/EvalShot/issues/103)
and [#104](https://github.com/Hugloss/EvalShot/issues/104).
