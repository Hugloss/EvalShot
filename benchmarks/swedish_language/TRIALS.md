# Running and checking Swedish public development trials

This path covers the 30 public SWLANG001DEV001 choice cases in five tracks.
It preserves both orders, verifies the original response against an
independently supplied key and regrades the exact assistant text. A complete
report still has provisional labels, two contrast groups per track and
`UNQUALIFIED` status. Use it to check the evaluation pipeline. Hidden TEST
material and tokenizer comparisons have separate protocols.

## Run the offline controls

From the EvalShot root, run the following tests with the repository's pinned
Python. They use fictional exchanges, a local Git fixture, the bounded
command oracle and the normal campaign and result machinery. The HTTPS
tests replace the network opener. No endpoint, credentials or model are
needed.

```sh
uv --offline run --no-project python -B -m unittest \
  benchmarks.tests.test_swedish_trial_suite \
  benchmarks.tests.test_swedish_exchange \
  benchmarks.tests.test_swedish_https \
  benchmarks.tests.test_swedish_verified_pairs
```

## Prepare a campaign

For a two-model pilot use [the offline preparation command](PROTOCOL_SWLANG001_PILOT.md).
The `smoke` profile covers one syntax contrast group in 12 presentations.
The `full` profile covers five tracks in 120 presentations. They are
independent campaigns. The command accepts no credentials, opens no model
connection and never claims an attempt.

The private store contains `runs/<run_id>/pilot.json`, `preflight.json` and
the native campaign. Record the approved form digest **and** the campaign ID
separately. The same trial definitions can have different price ceilings
and observer requirements. Under the existing `exclusive_store` lock the
operator can reopen a specific preparation for verification.

```python
from benchmarks.harness.run_store import exclusive_store, select_saved_run
from benchmarks.swedish_language.pilot import private_store, reopen

store = private_store(store, fixture_checkout)
with exclusive_store(store):
    suite, campaign = reopen(
        profile="smoke", fixture=fixture_checkout, store=store, run_id=run_id,
        expected_sha256=reviewed_form_sha256, expected_campaign_id=approved_campaign_id,
    )
    saved = select_saved_run(store, run_id)
    rows = suite.trial_definitions()
    paths = dict(harness_root=checkout, local_source=fixture_checkout,
                 results_root=saved.root / "results", cache_root=saved.root / "cache",
                 work_root=saved.root / "work")
```

Use the same lock through any separately authorized execution. The host
operator must verify the observer configuration against the form and
enforce its budget. A new numbered run can have the same campaign ID.
Reservations must stay unique across stores and repeated preparations.
Changing the checkout, form or scope requires a new
preparation. Keep earlier records private.

### Custom selections through the Python API

1. Select the clean EvalShot checkout and an inert local fixture repository.
   Record the fixture URL, full Git commit and tree. The fixture exists for
   the native workspace checks and never enters a model request.
2. Select 2–12 model slots and pin their [configurations](PROTOCOL_SWLANG001_TRIALS.md).
   Pin the same decoding settings and replicate IDs across slots. Select a
   subset of public cases before admission if rehearsing a smaller campaign.
   One replicate of the complete set needs 60 presentations per model,
   or 120 for two models before any recovery attempts.
3. Keep the results, cache, work directories, key material and original
   exchange store private. Establish retention, request and spend limits
   with the host operator. Use a single campaign writer. Record CPU and GPU
   allocations separately. The comparison does not estimate speed or cost.

The following Python excerpt assumes operator-supplied paths and model
configurations. It performs local preflight and writes campaign authority.

```python
from benchmarks.swedish_language.trials import build_suite
from benchmarks.harness.campaign_authority import admit_campaign

suite = build_suite(repository=fixture_pin, models=model_configs, replicate_ids=(0,))
rows = suite.trial_definitions()
paths = dict(harness_root=checkout, local_source=fixture_checkout,
             results_root=results, cache_root=cache, work_root=work)
campaign = admit_campaign(suite=suite, rows=rows, **paths)
```

Record and review the resulting campaign ID independently. Admission alone
cannot establish the availability of the declared model.

## Explicitly authorized execution

Only continue with approved costs and an independently operated serving
host. The [exchange API](PROTOCOL_SWLANG001_EXCHANGE.md) accepts an explicit
`CompletionHost` per condition. A host serving the supported non-streaming
chat format over HTTPS, including a compatible vLLM deployment, may use
the [optional transport](PROTOCOL_SWLANG001_HTTPS.md). The host supplies
two operations outside the subject and outside the public repository.

- `reserve(attempt, request, endpoint_sha256, timeout_seconds)` checks the
  actual approved runtime and loaded weights, destination and remaining
  budget. It must reserve a launch once, enforce a hard deadline and
  return exactly `True` to proceed. A socket timeout alone cannot enforce
  an overall wall-time limit.
- `observe(attempt, request, status, response)` retains the exact private
  exchange and returns the original [authenticated receipt](../linguistic_meaning/PROTOCOL_SWLANG001_HOST.md).
  Bind observed runtime facts independently. Never derive them solely from
  the expected assignment. A provider returning ordinary JSON alone cannot
  meet this requirement. Unsupported envelopes must stay incomplete.

The following excerpt performs **one potentially billable trial** with
operator-supplied secrets and callbacks. The endpoint must match the
approved origin and use the exact `/v1/chat/completions` path.

```python
from benchmarks.harness.runner import run_trial
from benchmarks.harness.trusted_http_provider import swedish_completion_host

slot = row["condition_id"]  # one approved definition from rows
host = swedish_completion_host(
    suite=suite, results_root=results, expected_campaign_id=approved_campaign_id,
    condition_id=slot, endpoint=endpoint, approved_origin=approved_origin,
    api_key=credential, verification_key=keys[slot], reserve=reserve, observe=observe,
)
result = run_trial(suite=suite, campaign=campaign, task_id=row["task_id"],
                   condition_id=slot, trial_index=row["trial"], completion_host=host, **paths)
```

Use the existing campaign recovery policy for interruptions. Preserve
prior attempts and avoid selecting outcomes after observing answers.

## Compare a closed snapshot

Supply a private immutable result snapshot and the original `Capture`
objects indexed by (durable trial ID, launch attempt). Check uniqueness
before constructing the map. Include only current attempts and retain
older evidence separately. Supply the verification keys independently.

```python
from benchmarks.swedish_language.verified_pairs import compare

report = compare(suite=suite, results_root=results,
                 expected_campaign_id=approved_campaign_id,
                 captures=captures, keys=keys)
```

The [comparison](PROTOCOL_SWLANG001_VERIFIED_PAIRS.md) shows structural
coverage and receipt-linked outcomes separately. Missing evidence reduces
support. Contradictions between authenticated answers, traces and sealed
grades reject the comparison. Never publish raw receipts or traces.
