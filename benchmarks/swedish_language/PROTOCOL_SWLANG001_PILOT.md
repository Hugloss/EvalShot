# SWLANG001 · Two-model pilot preparation v1

Freeze this design against `d2b6d435babafb8bc8a823e94dec1fe44f3594c1`
before the operator tool or fixtures. The [native trial API](TRIALS.md)
already owns admission and execution. This preflight fixes the selection,
estimates the maximum work and checks a private operator plan without
calling a provider. Nothing in a plan grants permission to run.

## Frozen selections

Use the existing public SWLANG001DEV001 source, instruction, interleaving
and both orders. Use two slots (`first`, `second`), replicate 0 and zero
recovery requests. Never choose cases based on model output.

| Profile | Selection | Requests per slot | Total |
| --- | --- | ---: | ---: |
| `smoke` | All three members of the syntax agreement contrast group | 6 | 12 |
| `full` | All 30 cases across the five public choice tracks | 60 | 120 |

These are separate campaigns. Running both requires 132 requests. A smoke
result cannot populate any part of a full run. Use the smoke profile to
check delivery and parsing only. No ranking or significance is supported.

## Private operator form

Keep the form, generated evidence and any host configuration private.
Use UTF-8 JSON with exactly the keys emitted by `template`. Null means
unknown. Do not enter credentials, endpoints, personal data or prompts.

- Preserve the profile, source, instruction and exact full and selected
  input JSONL digests. Pin the clean EvalShot Git commit and tree. The
  separate inert local Git fixture has a file URI, commit and tree.
- Supply each [model configuration](PROTOCOL_SWLANG001_TRIALS.md) and a
  digest of the independently operated observer configuration for its slot.
  Supply matched temperature and max_tokens. The template proposes zero
  temperature, 16 generated tokens and a 30-second timeout for this pilot.
  These are editable trial settings. Actual usage remains unknown.
- Use an explicit request cap, a three-letter currency code, a total cap
  and a per-request upper charge for each slot, including input, output
  and overhead. Use nonnegative integers in millionths of that currency.
  A declared zero is distinct from a missing amount. Compute the upper
  charge by summing each slot's requests times its ceiling. Never infer
  a rate from a name, character count or token limit. The host must enforce
  the reviewed cap across attempts and decline recovery without a new plan.

## Operator workflow

```sh
uv --offline run --no-project python -m benchmarks.swedish_language.pilot template smoke
uv --offline run --no-project python -m benchmarks.swedish_language.pilot \
  plan smoke --sha256 "$FORM_SHA256" < "$FORM"
uv --offline run --no-project python -m benchmarks.swedish_language.pilot \
  prepare smoke --sha256 "$FORM_SHA256" --fixture "$FIXTURE" --store "$STORE" < "$FORM"
```

Pin the exact form bytes independently. Read at most 16 KiB plus one
overflow byte. Reject malformed or duplicate fields, mismatched pins,
unknown editions or extra data without echoing their contents (exit 2).
Missing declarations or insufficient ceilings produce aggregate blockers
(exit 1). A complete plan checks the exact native definitions and emits
their digest, count and maximum generated tokens (exit 0).

Only `prepare` performs native admission. Require the exact clean EvalShot
and inert fixture checkouts and an existing owner-only private run store
outside both. Use the existing locked, numbered run store and bounded
command oracle. Save the private plan and report alongside the new campaign
authority without claiming a launch. Retain all earlier runs. Never load a
provider or host key. All outputs remain `PUBLIC_NONBLIND`, `UNQUALIFIED`
and unauthorized for inference. Review the exact campaign ID, costs,
observer and approved destination separately before any live exchange.
