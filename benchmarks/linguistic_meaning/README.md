# LING001 — Swedish linguistic meaning-choice evaluation (EvalShot)

This is the **independent EvalShot scoring boundary** for experimental
tokenizer-engine semantic predictions. It measures **what a subject selected
as a meaning**, not tokenizer speed, BPE token count, reversible byte decoding,
or a claim that one model can learn all Swedish morphology and metaphor.

The system being evaluated is **outside** EvalShot. Model/inference weights,
meaning algorithms, compound splitters and local vLLM servers belong to
`Hugloss/tokenizer-engine` or the explicit model runtime. EvalShot owns
versioned evaluation questions, independent gold, scoring, contrast groups,
source identity and qualification. Do not import tokenizer-engine prediction
algorithms into the independent grader.

## What is frozen

- [Protocol](PROTOCOL_LING001.md) frozen **before cases and implementation**.
- [Original 24 authored Swedish cases](cases_LING001.jsonl), frozen after
  [pre-scoring opaque-ID correction](AMENDMENT_LING001_01.md).
- 8 cases each: `compound_meaning`, `figurative_language`,
  `synonym_sense`; every group contrasts different context readings
  of the same word. Each phenomenon has **3 A / 3 B / 2 abstentions**.
- Original sentence and focal word occurrence are preserved exactly
  under NFC/UTF-8 source validation, including a two-occurrence
  `brandväggen` case.
- A public, first-party editorial corpus, **not an unseen natural
  Swedish benchmark, professionally adjudicated gold or independent
  proof of morphological or paraphrase generalization**. All gold is
  `author_provisional`; abstentions are not arbitrarily dropped.

## CLI (no model, network or subprocess launched)

From the EvalShot repository root:

~~~sh
python3 -m benchmarks.linguistic_meaning validate
python3 -m benchmarks.linguistic_meaning baselines
python3 -m benchmarks.linguistic_meaning inputs > /tmp/ling001-public-inputs.jsonl
~~~

`inputs` exports exactly **48** model-facing rows, two option orders per
case, with only `id,arm,text,focus,occurrence,options`. The output
contains no gold choice, editorial rationale, phenomenon, group or
review status. The ID order is source-bound and deterministically
interleaved to reduce accidental task-stratum hints; the public
source still makes the benchmark **nonblind**.

A separately operated subject/model outputs exactly 48 JSONL rows.
Example:

~~~json
{"id":"ling001-axp4","arm":"original","choice_id":"a"}
~~~

The supported choice is `a`, `b`, or JSON `null` to abstain. Every
case must appear **once for each arm**; incomplete, duplicate, malformed,
unknown or extra predictions cause rejection rather than a score on a
selected subset. The model may not submit its own gold or rationale.

To score **already generated** predictions and create one durable
create-only report:

~~~sh
python3 -m benchmarks.linguistic_meaning score \
  --predictions /tmp/ling001-predictions.jsonl \
  --subject-repo Hugloss/tokenizer-engine \
  --subject-commit <exact-40-hex-git-commit> \
  --output /tmp/ling001-score.json
~~~

`--output` must not exist; receipts are never silently overwritten.
The score contains source Git-blob SHA1, source SHA256, model input
manifest digest, predictions digest and **caller-declared** subject
commit. The scorer cannot independently prove this commit was actually
running or which LLM resolved the answers. Consequently its
campaign qualification is `UNQUALIFIED` until an external host/source
authority provides stronger verified evidence.

## Primary metrics

- **Paired both-correct / 24**: the same underlying meaning must be
  chosen correctly in BOTH original and swapped option order.
- **Option-invariant semantic choice / 24**: whether both presentations
  select the same *underlying* meaning. Consistency alone does not
  imply correctness: always-abstain is 24/24 consistent but 0/18
  answerable two-arm coverage.
- Correct original and swapped answers separately; paired both-selected
  answerable coverage (18 clear cases), selected-only exact accuracy
  **with its denominator**, wrong confident choices on six ambiguous
  items, and false abstentions on clear items.
- **Per-phenomenon** eight-case breakdown and nine complete contrast
  groups: no group counts as completely correct if any member is wrong
  or refuses when its gold is clear.

The model-free baselines are important negative controls:

| Authored control | Original correct | Swapped correct | Paired both correct | Meaning-invariant |
| --- | ---: | ---: | ---: | ---: |
| Always A | 9/24 | 9/24 | **0/24** | 0/24 |
| Always B | 9/24 | 9/24 | **0/24** | 0/24 |
| Always abstain | 6/24 | 6/24 | **6/24** | 24/24 |

A copied-gold oracle inside unit tests gives 24/24 but **only verifies
scorer arithmetic**, not an observed trained model. No real model-backed
scores exist in the original LING001 qualification.

## What belongs where next

The separate [LING002DEV001 controls](PROTOCOL_LING002_DEV.md) cover
four boundary words and nine paired contexts across compound meaning,
idioms and synonym substitution. The 22 presentations include reversals.
The scorer reports the canonical array digest as `model_input_manifest_sha256`
and the exact exported JSONL digest as `input_bytes_sha256`. These public
examples have provisional labels and cannot qualify a hidden test.

The [paired tokenizer diagnostic](PROTOCOL_LING002_ABLATION.md) compares
two complete submissions on these same items. It reports gains and losses
separately for each outcome and flags unknown or changed training controls.
Optional token counts describe only the source texts. Even matching
declarations leave causal attribution unresolved.

The [LING002 source readiness check](PROTOCOL_LING002_READINESS.md)
reports missing evidence for each publisher source and intended use.
Use the [edition references](SWEDISH_SOURCE_EDITIONS.md) to identify
the requested file pairs. The check runs offline and leaves source
admission and scoring unchanged.

The [Swedish editorial review workflow](PROTOCOL_SV_DEV_REVIEW.md)
prepares two offline reviewer forms from the public LING002DEV001 and
SWLANG001DEV001 controls. Each form presents 52 items individually and
collects 58 decisions. The custodian can reconcile the returns and find
disagreements without changing the existing answer keys.

For private first-party drafts, [screen individual texts](PROTOCOL_SV_EXPOSURE.md)
against the four EvalShot inventories, check
[additional prior exposures](EDITORIAL.md#check-earlier-exposures) and run a separate
[two-reader editorial review](EDITORIAL.md). Keep exposed examples as controls.
Agreement alone cannot establish review independence or TEST isolation.

The [Swedish study planner and report](../swedish_language/STUDY.md)
connect review coverage to the model matrix and matched tokenizer
diagnostics. The two root cohorts have separate support requirements.

For fresh TEST material, [SVTEST001](../swedish_language/HIDDEN_TEST.md)
uses the private cohort audit, separately authenticated disclosure scope
and independent in-memory grading. Only fictional examples are supplied.

| Goal | Owner |
| --- | --- |
| Compound boundary precision/recall/F1 on CoDeRooMor | EvalShot grades approved gold; tokenizer-engine supplies boundaries; data-index/acquisition gate original rights/bytes |
| Compound meaning / lexicalized compounds | EvalShot owns reviewed sense-choice oracle; tokenizer-engine predicts |
| Swedish idiom and metaphor meaning | EvalShot paired literal/figurative tasks; tokenizer-engine supplies reviewed or trained sense evidence |
| Sense-specific synonym *identity* | EvalShot assesses contextual sense distinction |
| Grammatical replacement and entailment | **Separate** source-reviewed phrase-level evaluation; a correct sense choice does not prove a valid substitution |
| Published real Swedish generalization | Blocked until independent human-reviewed, rights-cleared, source/lemma/expression-disjoint test; never promote from this public authored fixture |

The existing tokenizer-engine SEM001/SEM002/SEM003 and WSD006–017
receipts remain **historical implementation/regression diagnostics**;
their publicly visible gold and publisher test labels are not quietly
reclassified as new independent EvalShot heldout evidence.

## Model-neutral multi-LLM comparison (LINGCMP001)

LING001 is **not limited to tokenizer-engine**. Every LLM that can supply
48 original/swapped Swedish decisions can be independently scored with
the same frozen EvalShot oracle. The
[model-comparison guide](MODEL_COMPARISON.md) documents a 2–12 model
offline comparison with complete same-case gains/regressions, exact
paired error evidence, category breakdowns and abstention risks.
The [broader Swedish-language evaluation plan](SWEDISH_LANGUAGE_EVALUATION.md)
covers grammar, negation, reference, idioms, compounds, synonyms and
longer comprehension as distinct future evaluation tasks.

Run `python3 -m benchmarks.linguistic_meaning.compare template`
to generate a source-pinned operator manifest, then submit complete
prediction files and use its `compare` mode. No model is run or
trained by EvalShot. All model identities and runtime settings are
caller-declared, the 24 source cases remain **PUBLIC_NONBLIND**, and
even a matched descriptive comparison has no qualified winner.
