# LING001 — EvalShot-owned Swedish meaning-choice grading

**Frozen before case creation, scoring code, or model predictions.**
Starting EvalShot main: `055425cce6efc66d64e237da1eb7b1587bc425b3`.
Subject candidate: `Hugloss/tokenizer-engine`, selected by **explicit**
subject commit; no import, checkout or learned model from that repo is
the independent score authority.

## Ownership decision

EvalShot independently owns test tasks, frozen scoring, reference choices,
provenance and qualification. tokenizer-engine owns all lexical models,
segmenters, sense routers and local vLLM inference. data-index and
data-acquisition own external source metadata, rights and original bytes.
Do not transplant source cases, gold, models, notebooks or WSD014/015/017
score copies into this new EvalShot suite.

This first increment is a **standalone stdlib, offline external-prediction
scorer**, not a new untrusted process runner, an EvalShot native-agent
campaign, or a duplicate HTTP/vLLM client. Explicitly record that the
generic EvalShot campaign runner has NOT executed a subject.

## First-party authored public diagnostic cohort

Before implementation freeze exactly **24 new Swedish cases** (8 each)
for:
1. `compound_meaning`: lexicalized compound uses and literal/technical
   contrasts; **not** morpheme-boundary accuracy.
2. `figurative_language`: literal vs figurative idioms/metaphors.
3. `synonym_sense`: appropriate contextual *sense descriptions*, not
   inflection-preserving synonym substitutions.

Each group has contrasting uses of the same original focus surface.
Each phenomenon has exactly 3 gold A, 3 gold B and 2 **abstain** cases.
The authored cases must use new first-party original wording; do not
copy tokenizer-engine SEM001, BENCH050, private learning-bank cases,
SweWiC, CoDeRooMor, SweFN or any protected publisher example.
All editorial gold remains `author_provisional` (nonblind, not
independently adjudicated). Do not advertise a statistical benchmark
of natural Swedish comprehension based on this small public set.

## Frozen input and prediction contracts

- Each original case records exact UTF-8 `text`, whole-word `focus`
  and zero-based original-occurrence ordinal, two ordered meaning options
  a/b, independent correct choice a/b/null, rationale, contrast group,
  phenomenon, language `sv`, and author-provisional review status.
- The model-facing `inputs` export emits only
  `id,arm,text,focus,occurrence,options` (no gold, rationale,
  phenomenon, group or review state), with both `original` and
  `swapped` meaning order and identical source text/offsets.
- Every submitted prediction row is exactly
  `{"id":"ling001-001","arm":"original","choice_id":"a"}` or
  `choice_id:"b"` or `choice_id:null`. Require every one of
  **48** original/swapped cases exactly once, no extra/duplicate IDs,
  no ignored invalid outputs, no accepting caller-supplied oracle/gold.
- CLI `validate`, `inputs`, `baselines`, `score` is source-pinned
  to THIS versioned EvalShot-owned public corpus. Pin its exact original
  Git blob and report its raw SHA256; edited corpus requires a NEW version,
  not a silently changed metric.
- Scoring requires caller-declared `--subject-repo`, **40-char exact**
  `--subject-commit` and predictions path, but these assertions do
  NOT independently authenticate the provider/model. Report
  `subject_identity_attestation=caller_declared_unverified`.

## Measurement

Full denominator 24 paired cases; report original, swapped, jointly correct,
option-invariant underlying meaning, complete clear-case two-arm coverage,
selected-only correctness WITH its coverage, unsafe choices on 6 ambiguous
examples, false abstention on clear examples, per-phenomenon (8 each)
and complete contrast-group accuracy. Never reward always-abstain as a
model-quality win. Report these 3 model-free fixture contracts:
- Always choice A: **0/24 jointly correct**, 0/24 invariant, but
  9/24 correct in each isolated order.
- Abstain all: **6/24 jointly correct**, 24/24 invariant,
  **0/18 answerable coverage**.
- A gold-copy synthetic oracle: **24/24**; test-only scorer arithmetic,
  NOT an observed model.

No learned model inference or new WSD accuracy result in the original
source qualification. Report corpus and scorer checks separately from
actual model-backed score. A model output file alone does not establish
stable model hash, host tool policy, no prompt contamination or source
distribution independence. Qualification remains public authored
**nonblind** and `real_model_inference_verified=false`.

## Source/privacy/rights gates and stop criteria

Bounded strict JSONL and UTF-8 parsing, reject duplicate JSON object keys,
NaN/Infinity, malformed source focus spans, nonconstant source inventory,
invalid choice IDs, missing/extra predictions and wrong subject commit.
No private arbitrary corpus path, network, subprocess, model download,
GPU inference or permanent hosted benchmark job. Do not copy any
original corpus or training data from other repositories. Offline
unit tests must include wrong selection, abstention/control, original
versus swapped consistency, no-gold model-input, replayability and
corrupted-source rejection.

CoDeRooMor morphology/boundary F1 and independent SweFN semantic gold
are **separate future EvalShot suites**, blocked on approved source
rights and new evaluator-reviewed test labels. WiC binary pair accuracy
is not interchangeable with these meaning-choice outcomes.
