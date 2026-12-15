# SWLANG001 · Offline completion receipt check v1

Design baseline `c171d2176f3585ac5c8decf7de73bdcee8dffd7e`. Freeze this
contract before implementation. The existing host input verifier requires
tool packets in a trajectory. Keep that contract intact. This separate,
opt-in check compares one tool-free exchange with an independently supplied
expectation and a keyed host assertion. There is no transport, signing
command, agent adapter, launch or grading in this increment.

## Independent assignment

Construct `benchmarks.harness.admission.CompletionAttempt` from frozen
operator inputs and the expected launch, never from a receipt. The exact
fields are

- `campaign_id`, `definition_id`, `trial_id`, positive `attempt` and
  nonnegative `replicate_id`. Use the durable campaign trial ID and launch
  claim for that attempt. Never substitute a legacy seed. Both counts are
  integers below 2^63.
- `case_id`, `arm` (`original` or `swapped`), `manifest_sha256` for the
  frozen input inventory, `input_sha256` for the exact UTF-8 user content,
  `prompt_sha256` for the exact UTF-8 system instruction, `request_sha256`
  for the complete outbound bytes.
- `model_id`, `weights_sha256`, `host_build_sha256` for the pinned serving
  host and build, `runtime_sha256` for the runtime configuration and
  `settings_sha256` for canonical generation settings.

The three campaign identifiers and all digests use lowercase 64-hex text.
Case and model IDs are 1–128 ASCII characters beginning with an alphanumeric
and using only alphanumerics, dot, underscore, slash or hyphen. The trusted
operator must separately establish the production assignment, observer,
key custody, runtime and source permissions. Constructing this object
confers no authority.

## Exchange and receipt

Call `benchmarks.harness.host_input_attestation.verify_completion_receipt`
with keyword arguments `expected`, `receipt`, `request`, `response`, `key`.
Use original bytes, with a 16 KiB receipt limit and 2 MiB limit per body.
Accept strict UTF-8 JSON objects, unique keys, finite numbers and valid
Unicode. The following field lists are exhaustive for this narrow profile.

1. Request fields are `model`, `messages`, `temperature`, `max_tokens`.
   Require exactly two nonblank text messages with `role` and `content`,
   system then user. Hash the canonical object of the last two settings,
   a nonnegative number and a positive integer. This records a frozen
   experiment configuration without configuring a model context window.
2. Require the same response `model` and a `choices` array with one choice
   containing integer `index` zero, `finish_reason` equal to `stop` and a
   `message` with assistant `role` and nonblank text `content`. Allow optional
   response metadata `id` (nonblank text), `object` (`chat.completion`),
   `created` (nonnegative integer) and `usage` (object or null). A choice
   may include `logprobs` (object or null). A message may include null
   `refusal` and null or empty-list `tool_calls`. Authenticate the entire
   original response including metadata, without using it as authority.
   Reject streaming, active tool calls, refusals, truncation or unknown fields.
   Never strip fields or rewrite actual bytes to fit this profile.
3. Receipt fields are `schema` (`evalshot.swlang001-completion.v1`),
   `attempt` (the complete assignment above), integer `request_bytes` and
   `response_bytes`, `response_sha256` over the original response bytes,
   integer `http_status` 200, `finish_reason` equal to `stop` and
   `mac_sha256`. Authenticate every field except the MAC itself using
   HMAC-SHA256 with a separate 32–4096 byte host key. Prefix the canonical
   object with ASCII `evalshot.swlang001-completion.v1` and a single NUL.
   Canonical serialization uses the host verifier's `canonical` function
   (sorted compact UTF-8, no final newline). Compare lowercase hex MACs
   in constant time. Never use the legacy tool-packet signature domain.

## Outcomes and limits

Return `MISSING` for an absent receipt, `REJECTED` for invalid evidence
and `MATCHED` with the exact receipt SHA-256 for a matching assertion.
Keep the result private. Emit no prompts, identifiers, answers, model traces
or keys. All outcomes remain `UNQUALIFIED`. Even a match only demonstrates
consistency with the supplied key and assignment. It cannot authenticate
key ownership, loaded weights, actual execution, trial admission or cohort
review. A future host adapter must independently observe effective settings
and loaded weights, link original completions to sealed attempt bundles and
reconcile retries and missing attempts before any campaign interpretation.

Use synthetic tests only. Cover wrong keys, changed or replayed attempts,
settings and model drift, modified bytes, malformed or oversized JSON,
incomplete responses, unsupported tools, private-output redaction and
unchanged legacy verification. No inference or publisher data is involved.
