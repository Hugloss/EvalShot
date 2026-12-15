# Swedish language evaluation plan for LING002 and SWLANG001

The next step is to [prepare a public development pilot](../swedish_language/PROTOCOL_SWLANG001_PILOT.md).
[LING002 #83](https://github.com/Hugloss/EvalShot/issues/83)
owns the shared source, split and independent review work. [SWLANG001 #85](https://github.com/Hugloss/EvalShot/issues/85)
uses those decisions for a broader comparison of Swedish language models.
The model comparison can proceed without waiting for a tokenizer experiment.

This plan reflects the issues on 15 December 2026. Preregister each new
protocol, scoring rules and stop conditions before creating cases or
collecting predictions. Version any subsequent changes.

## What already works

At [EvalShot db3e2c7](https://github.com/Hugloss/EvalShot/commit/db3e2c764439b36a8e6db4eeed54768c3ad81225),
[LING001](README.md) has 24 public meaning cases and
[SWLANGDEV001](../swedish_language/README.md) has 40 broader public cases.
[LINGCMP001](PROTOCOL_LINGCMP001.md) and the [cross-suite matrix](../swedish_language/MATRIX.md)
compare complete predictions for 2–12 models across eight dimensions.
Both sources have provisional author labels. The matrix relies on declared
model identities and always reports `UNQUALIFIED`. Preserve the two sources,
their separate denominators, scorers, controls and historical receipts.
Keep them as development (DEV) regressions. Build a fresh hidden test (TEST) cohort.

## Implementation status

| Step | Deliverable | Scope |
| --- | --- | --- |
| 1 · #83 | [Offline source readiness check](PROTOCOL_LING002_READINESS.md) for both issues | Available for each edition and intended use |
| 2 · #83 | [Private review and split audit](PROTOCOL_LING002_COHORT.md) | Available for offline checks on reference-only manifests |
| 3 · #83 | [Four linguistic tasks](PROTOCOL_LING002_DEV.md) and [paired tokenizer comparison](PROTOCOL_LING002_ABLATION.md) | Public controls and declared interventions |
| 4 · #85 | [Eight-track specification](../swedish_language/PROTOCOL_SWLANG001_DEV.md) | Five additional public choice tracks |
| 5 · #85 | [Host exchange and trial admission](../swedish_language/TRIALS.md) | Explicitly selected host required for real completions |
| 6 · Both | [Attempt accounting](../swedish_language/PROTOCOL_SWLANG001_ACCOUNTING.md) and [paired report](../swedish_language/PROTOCOL_SWLANG001_VERIFIED_PAIRS.md) | Public choice trials only. Independent TEST inference remains pending |

PRs 1–6 can be tested without publisher files, inference or GPU time.
Arrange independent Swedish reviewers and an authorized private storage channel
in parallel. Those are prerequisites for freezing TEST.

## PR 1 · Record source readiness

Both candidates have discovery records. **Publisher data use remains blocked.**
The [source check](readiness.py) reports missing evidence separately for each
source. Work on first-party controls and the harness can proceed independently.
Require a reviewed, pinned data-index entry and intended-use approval
before data-acquisition retrieves originals. Then verify the immutable external
receipt against the edition and return the evidence reference to data-index.
A publisher license listing alone leaves the source blocked.

| Candidate and potential use | Rights and provenance owner | Original bytes and verification owner |
| --- | --- | --- |
| SweFN 2.0 for contextual senses | [data-index #447](https://github.com/Hugloss/data-index/issues/447) reviews example sentences, SALDO and Berkeley FrameNet dependencies and derived annotation rights | [data-acquisition #563](https://github.com/Hugloss/data-acquisition/issues/563) verifies JSON and TSV archives, member hashes, schemas and record counts |
| CoDeRooMor v.01 for morphology | [data-index #446](https://github.com/Hugloss/data-index/issues/446) reviews learner essays, coursebooks and permitted outputs | [data-acquisition #562](https://github.com/Hugloss/data-acquisition/issues/562) verifies both CSV views, hashes, headers and annotation alignment |

The private reference form binds one edition and use to the index commit,
rights decision and acquisition references. The report lists blockers and
the responsible owner. Check evaluation, provider
disclosure, training and publication separately. Review first-party material
under its own provenance and permissions. Neither publisher dataset supplies
automatic semantic gold.

**Acceptance test.** With today's evidence, both publisher entries list the
missing approvals and receipts. An edition mismatch, a stale digest or missing
permission for the selected provider blocks that use. A synthetic valid receipt
exercises the positive path without admitting a real source or starting a model.

## PR 2 · Freeze the reviewed cohort

The [cohort audit](cohort.py) checks the structure of private evidence.
It can reject inconsistent references and cross-split overlap. Human
review and independent verification of the supplied records remain necessary.

- Extend [oracle review](../harness/oracle_reviews.py) to bind private review
  evidence to the exact case, source, gold and rubric versions. Propose two
  independent Swedish reviewers per item, blind to model outputs. Record
  agreement, alternatives and reasons. A designated editor resolves disputes
  through revision and fresh review or retires the item. An agreed expectation
  to abstain is a valid label. Unresolved disagreement blocks the item.
- Group connected cases across training, DEV and TEST by source family,
  document, lemma, expression, contrast group and shared compound roots.
  Keep each component together. Allow declared root overlap only in a separate
  known-root/unseen-word cohort. Require disjoint roots in the unseen-root cohort.
  Track prior exposure, including WSD006/WSD014 TEST and public controls.
  Keep previously exposed items out of blind TEST and disclose unknown training exposure.
- Before splitting, set minimum independent families per track, coverage targets
  and a maximum component size based on the planned precision. If a giant
  component prevents coverage, report the counts and block that cohort.
  Acquire more independent material or version a narrower claim.
- Freeze a private case inventory, review record, split audit, gold and model
  input digests. Share rubrics across campaigns. Reserve separate TEST families
  if results from one campaign could inform the other. Keep labels, answer keys,
  rationales and grouping metadata outside the subject. Exclude all TEST content
  from tuning and model selection. For paired LING002 contexts, reverse the
  context order and grade each response against the same private rubric
  without revealing candidate answers. For SWLANG001 choice tasks, reverse
  the alternatives at inference and keep the correct mapping private.

**Acceptance test.** Detect transitive overlap, duplicate reviewers, revised
gold with stale reviews, prior exposure and insufficient coverage. Verify that
the model-facing export contains only fields approved for that task.

## PRs 3 and 4 · Specify independent oracles

The [current scorer](score.py) expects a single-word focus and complete
two-choice predictions. Give spans, boundaries and substitutions new versioned
contracts. Reuse paired scoring where the answer format matches. Freeze the
following eight tracks for #85, with four distinct #83 outcomes in the first
three tracks. Report every outcome with its own denominator.

| Track | Evidence and regression controls |
| --- | --- |
| 1. Compounds and morphology | **Boundary** precision, recall and F1 at exact codepoint and UTF-8 gaps. Test multibyte words, linkers and alternative analyses. Split compounds from derivations. **Meaning** gets a separate contextual head and lexicalized sense grade, including a correct split with a wrong meaning. |
| 2. Polysemy and synonyms | Distinguish travel and demolition senses of `bilade`. Measure true and false equivalence, recall, abstention and grammatical substitution separately. Include related, broader, derivational and wrongly inflected alternatives. |
| 3. Figurative and literal language | Review complete and discontinuous idiom spans, negation, reversal and nearby literal decoys. Count false figurative readings and missed idioms. |
| 4. Syntax and inflection | Minimal pairs for gender, definiteness, tense, agreement and word order that change entailment. |
| 5. Coreference and discourse | Annotated antecedents for `den`, `det`, `de` and `sin`, with long-distance and underspecified contexts. |
| 6. Logic and contextual reasoning | Negation, quantifiers, time and conditions with small edits that reverse implications. |
| 7. Pragmatics and register | Indirect requests, colloquial meanings and regional or non-native variation with appropriate reviewers. |
| 8. Reading and faithful paraphrase | Longer rights-cleared passages, grounded inference and unsupported claims. Grade preservation of meaning separately from fluency. |

**Acceptance test.** Add versioned first-party DEV positives, near misses and
abstentions per track. Test original and reversed orders in fresh sessions
with identical content. Always-A, always-B, abstain-all and gold-copy controls
exercise scorer arithmetic only. Keep the existing public suites and their
rejection tests intact.

## PR 5 · Verify actual model execution

The [public task builder](../swedish_language/trials.py) retains an inert
repository for native workspace checks. The [adapter](../adapters/swedish.py)
sends only approved public inputs through [trial admission](../harness/admission.py)
and the [trial runner](../harness/runner.py). The bounded command oracle
and [trusted transport](../harness/trusted_http_provider.py) retain their
existing owners. The selected host runs inference. Unsupported hosts stay
unqualified.

The [completion verifier](../harness/host_input_attestation.py) checks a
versioned host receipt. Tool-packet evidence cannot establish which weights generated
an answer. An independent host must authenticate the campaign, attempt, model,
case, presentation and replicate together with the actual request and response
digests, resolved model revision or weights, runtime build, effective settings
and terminal status. Verify the original completion bytes before grading.

**Acceptance test.** Reject a caller-declared model alone, a replay under a
different arm, a changed prompt, mismatched weights, a modified completion
or an unverified host. Ensure preflight never calls a model.

## PR 6 · Account for every attempt

Freeze the assignments before execution. Add a versioned [report](../harness/report.py)
that reconciles each model × case × presentation × replicate with
[verified bundles](../harness/bundle.py). Leave the public matrix unchanged.
Keep failures, timeouts, missing responses and invalid or contaminated attempts
in the planned totals with their status. Show gradeable pairs separately.
Only an explicit abstention counts as abstention. Preserve all retry history.

For paired tasks, report accuracy in each order and the fraction correct
in both orders. Show answer consistency, precision with coverage, unsafe
guesses, confusion and contrast groups, and per-phenomenon macro metrics.
Show all model pairs, gains, regressions and McNemar discordances. Predeclare
how to combine replicates. Estimate uncertainty by resampling independent
families or documents with orders and replicates kept together. Prespecify
the comparison family and correction, such as Holm, for formal tests.
Report low support as inconclusive. Keep the eight dimensions separate.

[Trial receipts](../harness/runner.py) may contain prompts, answers, grades
and diagnostics. Keep raw bundles, publisher rows and private gold in authorized
storage outside public Git, CI and issues. Publish only reviewed, allowlisted
aggregates and safe references. Set retention and redaction before capture.

**Acceptance test.** For two fictitious models, two cases, two orders and one
replicate, simulate one timeout. Retain all eight assignments, seven gradeable
responses and one fully comparable case out of two. Withhold a complete-cohort
claim. Check that private test strings never appear in public exports or errors.

## Campaigns and completion criteria

After the offline checks, estimate the number of requests and the cost ceiling
from the assignments, generation budgets and allowed retries. Obtain explicit
runtime, data-use and cost approval. Pilot on DEV first. Before opening TEST
to models, freeze the clean EvalShot and subject revisions, oracle, cohort,
input manifest, Swedish instructions, decoding and generation budgets,
tool policy, replicates, retries and stopping rules.
Record observed host conditions. Use two CPU cores for comparable scoring
and report GPU serving separately. Keep unavailable cost, latency and usage
unknown. Use new campaign IDs for changes after the freeze.

- **#85 · Whole-model comparison.** Start with two explicitly selected models
  on identical reviewed cases and contexts. Support self-hosted vLLM and other
  approved providers through the same admission checks. Deliver the eight-track
  report with original completions linked to independent receipts. Describe
  differences in hosts as part of the systems compared.
- **#83 · Meaning and tokenizer experiment.** Pin the exact `tokenizer-engine`
  commit and both tokenizer artifacts. Have the subject owner run matched
  baseline and candidate training with the same model architecture, starting
  conditions, data, training budget, seed policy and inference settings.
  Pin the resulting weights for each arm. Document vocabulary and embedding
  handling and measure actual text exposure. Verify that only the tokenizer
  intervention varies. Report source and word statistics, tokenization costs
  and paired linguistic outcomes separately. If matching cannot be demonstrated,
  report semantic pipeline quality and leave tokenizer causality unresolved.

A source assessment and plan can satisfy the initial milestones. Reserve
`QUALIFIED` for evidence that passes rights, review, isolation, execution and
receipt checks. Retain negative and inconclusive results in both campaigns.
