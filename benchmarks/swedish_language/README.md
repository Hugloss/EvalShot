# SWLANGDEV001 — Broader Swedish understanding across LLMs

**Owner:** EvalShot. **Purpose:** independent, model-neutral *development*
evaluation of how LLMs understand Swedish language, not just how a
tokenizer segments words.

The original [LING001](../linguistic_meaning/README.md) tests
compound meaning, idioms/metaphors and contextual word senses.
**SWLANGDEV001 is a separate new corpus**, with 40 first-party
authored public cases and five more linguistic dimensions:

| Category | Cases | What is tested |
| --- | ---: | --- |
| `negation_quantifiers` | 8 | `inte alla`, `ingen`, permission and timing scope |
| `grammar_morphology` | 8 | Tense, who did what, reflexive/other-person possession |
| `reference_discourse` | 8 | `den`/`det`, entity agreement and missing antecedent evidence |
| `pragmatics_register` | 8 | Indirect requests, ability inquiries, literal praise and irony |
| `reading_comprehension` | 8 | Date, recipient and arrival-time interpretation of short texts |

Each dimension has **3 gold A, 3 gold B and 2 justified `null`
abstentions**, across three contrasting context groups. All gold is
**first-party `author_provisional`**, not a language expert's
independent judgement. This is PUBLIC/NONBLIND development data,
**not an unseen, scientific Swedish proficiency benchmark**.
Some pragmatic and reference examples may legitimately support
more than one reading; human adjudication is required before
promoting them to a strict leaderboard.

The original [preimplementation protocol](PROTOCOL_SWLANGDEV001.md)
was committed **before authored cases**. The first 40-row
[public JSONL source](cases_SWLANGDEV001.jsonl) is frozen
**by exact Git blob identity in the scorer**. Do not edit
its text, gold, ID, rationale or review state in place: create
a new version after any future reviewer-driven correction.
No original SweFN, CoDeRooMor, SweWiC, private learning-bank
or copyrighted publisher sentence has been copied here.

## One source, two answer-order presentations

~~~bash
python3 -m benchmarks.swedish_language validate
python3 -m benchmarks.swedish_language baselines
python3 -m benchmarks.swedish_language inputs > /tmp/swdev001-inputs.jsonl
~~~

There are **40 unique cases, 80 model-facing question rows**.
A model sees only the source sentence, one-word focus and occurrence,
its opaque ID, arm and two semantic options. The scorer removes all
gold/rationale/phenomenon/group metadata and checks the original
source manifest. For every case, the answer options appear twice,
original and reversed; the model must preserve its underlying meaning
across both presentations.

An externally operated model produces **all 80** compact JSONL
decisions `{"id":"swdev1-mv72","arm":"original","choice_id":"a"}`.
The choice can be `a`, `b`, or JSON `null`. Every ID and arm
is mandatory. A missing, extra, malformed, duplicated or gold-bearing
prediction rejects the entire source, not a selectively scored subset.

Score one already-run model:

~~~bash
python3 -m benchmarks.swedish_language score \
  --predictions /tmp/model-predictions.jsonl \
  --model-id model-a \
  --model-revision <exact-40-or-64-hex-model-revision> \
  --output /tmp/swdev001-scored.json
~~~

`--output` creates an exclusive, restrictive-permission file;
it cannot overwrite an existing report. This offline scorer
**does not start any LLM**, download weights, or send network requests.
The supplied revision is caller-declared and **not** independently
verified from the host.

The primary statistic is **paired both-correct / 40** — the
correct underlying meaning must be chosen in both answer orders.
Separately report original and swapped correct, semantic invariance,
**30 answerable two-arm selection coverage**, correct
abstention/unsafe guesses on **10 ambiguous cases**, all
five 8-case phenomenon rates, and **15 contrast-group** totals.
Selected-only accuracy is always accompanied by its full
source denominator and coverage. Always-abstain is 40/40
order-consistent but answers none of 30 clear cases.

## Compare different models

Generate an EvalShot source-bound multi-model manifest:

~~~bash
python3 -m benchmarks.swedish_language.compare template > /tmp/models.json
~~~

Enter 2–12 model revisions, complete relative prediction files and
declared prompt/decoding SHA256 values. Compare on the **same 40
source rows and 80 presentations**:

~~~bash
python3 -m benchmarks.swedish_language.compare compare \
  --manifest /tmp/models.json \
  --output /tmp/swdev001-multimodel.json
~~~

The comparator reuses the already validated
[LINGCMP001 source/path and McNemar arithmetic](../linguistic_meaning/MODEL_COMPARISON.md)
rather than creating a second independent mathematical oracle.
It reports every C(n,2) paired comparison and **all regressions**;
model names sort by stable ID, never by score. The full
15-group/5-dimension correctness is reported, not one
undifferentiated “knows Swedish” number.

The caller provides all model names, weights/revision hashes,
prompt and decoding hashes. They are assertions, not actual host
observations. The report always states
`campaign_qualification=UNQUALIFIED`,
`model_inference_verified=false`,
`model_identity_attested=false` and `winner=null`.
A valid source, all passing tests or model-free artificial
oracle 40/40 score **never proves real Swedish comprehension**.

## What must improve before a real Swedish LLM leaderboard

The [SWLANG001 development protocol](PROTOCOL_SWLANG001_DEV.md) maps
all eight tracks to versioned graders. Its new SWLANG001DEV001 controls
add 30 public cases in contrast groups for syntax, reference, logic,
pragmatics and reading. Run
`python -m benchmarks.swedish_language.development validate` to verify
their source and obtain the exact 60-presentation input digest.
These controls have their own denominators and provisional labels.

The [LING002 and SWLANG001 plan](../linguistic_meaning/SWEDISH_LANGUAGE_EVALUATION.md)
sets out the source dependencies, proposed pull requests and acceptance tests
for the hidden cohort and real model comparison.

For the newer 30-case development set, the [native trial guide](TRIALS.md)
shows how to test the full admission, receipt, grading and comparison path
offline. An independently operated host is required for real completions.

The separate [SVTEST001 operator guide](HIDDEN_TEST.md) covers private
cases across all eight tracks. It requires independently approved inputs,
review evidence and provider scope. Its synthetic tests exercise the
execution and grading contracts without conferring qualification.

Use the [Swedish study guide](STUDY.md) to plan collection before
drafting, check reviewer agreement and family support, and compare
reverified model or tokenizer outcomes. The planner runs offline.

For an automated test of teaching software, the separate
[SVTEACH001 contract](PROTOCOL_SVTEACH001.md) checks whether an example,
contrast and practice prompt belong to the word and scene just answered.
Only opaque numeric relations enter the checker. Run it locally with
`python3 -I -S -B benchmarks/swedish_language/teaching.py < "$PRIVATE_INPUT"`.
The [fictional controls](../tests/test_swedish_teaching.py) run without any
external data using `python3 -B -m unittest benchmarks.tests.test_swedish_teaching`.

- Independently review and adjudicate each ambiguous grammar,
  reference, pragmatic and idiom judgment. Record reviewer
  disagreement as such; `null` does not mean the language is
  objectively unknowable in all contexts.
- Admit separately licensed/rights-reviewed original Swedish data
  from [data-index](https://github.com/Hugloss/data-index) and
  [data-acquisition](https://github.com/Hugloss/data-acquisition).
- Separate model-facing development source from source/lemma,
  expression and document-disjoint hidden, authorized test cases.
- Measure same frozen prompts/decoding and actual observed
  model weights/runtime/host execution, not just a JSON prediction file.
- Run multiple seeds/replicates on a reviewed test cohort,
  with full error/abstention analysis and correction for
  multiple model comparisons if making formal claims.

A **whole-LLM comparison** is different from a
**tokenizer-causal comparison**, which requires the downstream
model/training setup to be controlled while tokenizer changes.
LING001 remains byte-for-byte unchanged; SWLANGDEV001 has its
own source identity, 40-case denominator and review status.

## Both Swedish suites in one model-neutral comparison matrix

[SWLANGMATRIX001](MATRIX.md) regrades the complete raw model
predictions from both this 40-case broad Swedish development
source and original 24-case LING001 (64 total public
development cases). It reports the same 2–12 models across
**eight separate linguistic dimensions**, each with its own
eight-case denominator and errors. It **does not** generate
a pooled 64-case accuracy, a winner, or a statistical
proficiency claim from public author-provisional gold.

Use `python3 -m benchmarks.swedish_language.matrix`
with two separately generated source-pinned operator manifests;
no real model is run by this aggregation.
