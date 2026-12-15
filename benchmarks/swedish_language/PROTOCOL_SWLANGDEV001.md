# SWLANGDEV001 — Model-neutral, broader Swedish language understanding

**Preregistered on 2026-12-15 before data cases, oracle code,
model outcomes or score comparisons.** Starting EvalShot main
`79a4d716542e37e088462eafaa5cc1fa1bb2ac88`. EvalShot independent task/score authority; any
LLM is an externally selected model under test. Existing LING001 and
LINGCMP001 source cases, original oracles, model scoring and receipts
must not change.

## Scope, scientific status, primary goal

Create an entirely **new, public, first-party-authored development
diagnostic** for Swedish language understanding beyond word meaning:
1. `negation_quantifiers`: negation scope, quantifier meaning,
   permission, obligation and timing contrasts.
2. `grammar_morphology`: tense, agent/patient relations,
   possessive `sin` versus `hennes` and inflection/word-order meaning.
3. `reference_discourse`: pronoun antecedents, situational
   reference ambiguity, nearby discourse and plural reference.
4. `pragmatics_register`: requests versus literal ability,
   sarcasm versus praise, conversational intention and register.
5. `reading_comprehension`: short paragraph facts, time,
   negation, inference versus unknown and competing referents.

Exactly **8 first-party cases per family, 40 total**. Each family
has 3 gold A, 3 gold B, 2 gold `null` (when the sentence lacks
enough evidence to choose safely). Exactly 3 contrasting groups per
family (15 total), each with an A and a B case. All cases are newly
authored, with an explicit one-word focus and original **codepoint
whole-word occurrence index** including repeated-surface controls.
Do not recycle LING001 exact sentences, tokenizer-engine SEM001 or
BENCH050, publisher SweWiC/SweFN/CoDeRooMor, commercial data or
private learning-knowledge-base questions.

All public gold labels and rationales remain **`author_provisional`**,
nonblind, not language-expert adjudicated, not general population
or held-out Swedish competence. Ambiguous cases should have two
plausible alternatives with insufficient evidence, not a secretly
wrong premise or an automatically inferred third answer. Document
any editorial uncertainty as a limitation rather than scoring it as
a reliable model error. An original public source test is NOT a
prospective blind evaluation.

## Frozen model-input and scoring contract

- Source JSONL: exact schema
  `id,group,phenomenon,language,text,focus,occurrence,options,
  gold_choice,rationale,review_state`, two ordered a/b meaning
  options, a/b/null authored gold, language `sv`, opaque IDs.
- Original and swapped option order **both** required, 80 model-facing
  rows total. Model receives only
  `id,arm,text,focus,occurrence,options` (no gold,
  rationale, phenomenon, group or label source). Input ID order
  is deterministic hash interleaved, not grouped by category.
- Freeze source file Git blob SHA1 in the scorer **after creating the
  original cases but before the scorer is written**. A case/corpus
  edit requires a new frozen suite version, not silent changed metrics.
- Reuse the already merged LING001 independent arithmetic where
  genuinely applicable: `_part` paired both-correct, option
  invariance, ambiguous unsafe guesses and full-denominator coverage;
  LINGCMP001 exact same-case counts and paired McNemar arithmetic
  remain independent of model type. Do NOT copy original LING001
  gold/source and do NOT weaken its immutable source pin.
- Every 40-case corpus model must supply exactly **80** original/swapped
  `id,arm,choice_id` rows, no missing/extra/duplicate predictions.
  All-or-nothing evaluation, include full 40-case/5x8/15-group
  metrics. Wrong or abstained answerable cases remain in denominator.
- A model-neutral comparison receives 2..12 explicitly named
  external prediction files. Require exact full source/input SHA
  and model revision, caller-declared same prompt/decoding SHA
  (unverified) for comparable settings. Score all C(n,2)
  pairs on same 40 case IDs; retain gains and regressions,
  all 5 phenomenon rows, exact exploratory paired p and all
  model failure/abstention patterns, no implicit winner.
- As in LINGCMP001, even full externally captured predictions
  remain **`campaign_qualification=UNQUALIFIED`** absent
  verified model host identity, independent gold review and
  true non-exposed test source. A complete answer file is
  diagnostic evidence, not certified model competence.
- Negative controls: always A/B, abstain-all, controlled gold-copy
  **test-only** scorer oracle, identical model pair, shuffled
  manifest order, changed prompt/config SHA, malformed source
  and incomplete prediction. Test safety and oracle arithmetic;
  do **not** call them actual measured model scores.

## Security / source rights / budget

Use only an isolated stdlib offline scorer. Reuse existing
EvalShot authority, source validation, bounded JSON/file
and create-only output receipts. No new model runner,
shell/HTTP client, network, GPU, external publisher data,
root-tokenizer imports, ongoing CI workflows, public
publisher text, or private task data. Do not select or
rerun a language model from GitHub Actions.

A 24-case language-choice result and a 40-case broad
development result have **distinct source IDs and
denominators**. Never aggregate them silently or label
one score as overall Swedish proficiency. LING002/SWLANG001
source-rights and truly hidden language assessment require
their own independent future qualifications.

## Stopping / reporting

One frozen first-party corpus and one consistent scorer per
source version. Retain all errors, abstentions, negative controls
and failed audits. Run tests on minimal local CPU (2 cores)
where practical; default repository CI is existing and bounded
rather than inventing a heavyweight recurring check. Qualify
exact model-free checkout tests first. No prospective
generalization until independent rights/label review and actual
model-host-attested inference.
