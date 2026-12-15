# LINGCMP001 — Compare Swedish understanding across different LLMs

**EvalShot is the independent evaluator; any tokenizer or LLM may be
evaluated as a subject.** The current frozen [LING001 Swedish meaning
cases](README.md) are deliberately model-neutral. This extension
provides a **model-free, offline, independent same-case comparison** of
2–12 model prediction files, with no imported tokenizer and no default
model, provider or local vLLM endpoint.

## What this measures

24 original, first-party-authored and publicly visible Swedish
meaning-choice cases: **8 compound meaning, 8 figurative/literal
language, and 8 contextual sense-description choices**. Every case
must be answered in two reversed A/B presentations. Each model
supplies **all 48** decision rows; a model cannot choose the cases
on which it wants to be judged. `null` means abstention.

Each model receives the exact EvalShot-frozen public model inputs.
The independent scorer compares each pair on the **same 24 original
case IDs**, with:
- both correct, first-only correct, second-only correct and both wrong;
- net gain/loss, original and swapped correctness, order-invariant
  meaning selection, abstention on clear/ambiguous questions;
- phenomenon-specific 8-case paired comparisons, complete contrast
  groups, correct selected predictions **and** answerable coverage;
- exact two-sided McNemar/binomial p for descriptive paired error
  disagreement. This p is exploratory/unadjusted and cannot support
  model-wide statistical superiority on a 24-case public corpus.

**There is no ranked winner.** The comparator reports the full model
matrix in stable model-ID order, including regressions and missing
safety evidence, not just higher headline accuracy.

## Model-neutral offline workflow

First inspect the public source and export **the same 48 question
presentations for every model**:

~~~sh
python3 -m benchmarks.linguistic_meaning validate
python3 -m benchmarks.linguistic_meaning inputs > /tmp/ling001-inputs.jsonl
python3 -m benchmarks.linguistic_meaning.compare template > /tmp/models.json
~~~

Fill in the generated model manifest. Each entry must declare:

| Field | Requirement |
| --- | --- |
| `id` | Unique bounded model ID, e.g. `gemma4` or `qwen-next` |
| `revision` | Exact 40-hex source commit or 64-hex model artifact digest |
| `predictions_file` | Relative path under the manifest directory; no symlinks or traversal |
| `model_input_sha256` | Frozen EvalShot export digest, already filled by template |
| `prompt_sha256` | SHA256 of the fixed instructions/prompt envelope supplied by operator |
| `decoding_sha256` | SHA256 of the fixed decoding/inference settings supplied by operator |

`source_sha256`, `schema` and `suite=LING001` are already
filled and cannot be changed. All SHA and revision declarations are
**operator assertions**, not cryptographic proof of which weights
the model host actually ran.

A model runner **outside EvalShot** must produce one JSONL file per
model, with all exact 48 `id,arm,choice_id` decisions. The existing
tokenizer-engine public-only local-vLLM runner is one possible
**future** producer, but its SEM003 source currently differs and
must not be silently accepted by LING001. An explicit, source-verified
producer handoff is tracked in
[tokenizer-engine #112](https://github.com/Hugloss/tokenizer-engine/issues/112).
OpenAI-compatible APIs and other locally hosted systems may also
produce predictions, provided the same exact EvalShot input/source
contracts are met; EvalShot does **not** make those network requests.

Score all models and create one immutable, restrictive receipt:

~~~sh
python3 -m benchmarks.linguistic_meaning.compare compare \
    --manifest /tmp/models.json \
    --output /tmp/ling001-comparison.json
~~~

The scorer validates **every** model file before producing **any**
report. It rejects missing rows, duplicate predictions, extra gold
fields, invalid UTF-8/JSON, source mismatches, bad model revision,
multiple models pointing to the same file, and unsafe relative paths.
The report stores normalized prediction digests and metrics, not
prompts, original question sentences, model answers or local input
file paths. A second attempt cannot overwrite an existing report;
the create-only output has `0600` permissions on supported hosts.

## Comparability and claims

Models with the same operator-declared prompt and decoding digests
receive `SAME_DECLARED_SETTINGS_UNATTESTED`. Different declarations
receive `DIFFERENT_DECLARED_SETTINGS`; these observations cannot
support controlled matched-settings attribution.

**Even matching declarations are not host-attested.** EvalShot
cannot infer true provider revision, effective chat template,
temperature, hidden system prompt, network/tool policy, retries,
model reasoning budget or exposure to public benchmark gold from
an external prediction file. The report therefore always sets:

- `model_inference_verified=false`
- `model_identity_attested=false`
- `campaign_qualification="UNQUALIFIED"`
- `winner=null`

Source validation, unit tests and model-free simulated policies
**do not measure a real Swedish model's language competence**.
If a user runs actual local models, the submitted decisions can
be descriptively scored, but cannot become independently qualified
claims without verified model/host evidence and new blind gold.

## A broader Swedish LLM benchmark

LING001 is a narrow meaning-choice probe, **not an evaluation of all
Swedish ability**. The next independent-language tracks belong in
EvalShot, not just in tokenizer-engine:
[Swedish language evaluation roadmap](SWEDISH_LANGUAGE_EVALUATION.md).
They must include grammar, negation, reference resolution, paraphrase,
pragmatics and multiple styles, with independent reviewed test cases
and distinct denominators.

For a **tokenizer-only causal test**, keep the downstream model/training
budget fixed and change only tokenizer allocation/algorithm. For an
**LLM language comparison**, models may differ completely, but match
task/prompt/tool conditions and label the result model/system-level
rather than tokenizer-caused.
