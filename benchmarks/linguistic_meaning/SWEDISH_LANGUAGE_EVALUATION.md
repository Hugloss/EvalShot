# Swedish language understanding — model-neutral EvalShot evaluation roadmap

**Scope:** Compare Swedish linguistic competence across different LLMs,
not merely tokenizers. EvalShot owns independent task/oracle/score
authority; LLM providers and local runtimes own inference; tokenizer-engine
is one optional research subject. The currently merged
[LING001](README.md) is a small **public authored semantic diagnostic**
and [LINGCMP001](PROTOCOL_LINGCMP001.md) compares 2–12 model outputs on
those exact 24 cases without running models.

A language model can tokenize byte-perfectly and still misunderstand a
sentence. It can also understand Swedish well even if its tokenizer
does not split Swedish compound morphemes linguistically. We must not
conflate the two outcomes.

## Distinct future evaluation tasks

| Separate task family | Swedish examples of phenomena | Required evidence |
| --- | --- | --- |
| Compound form and segmentation | linking s, alternate roots, unseen combinations, lexicalized compounds | reviewed gold boundaries; exact codepoint/UTF-8 offsets and morphologic F1 |
| Compound meaning | lexicalized meanings vs composition, semantic heads, specialized terms | reviewer-adjudicated contextual senses and hard negative explanations |
| Word senses/synonyms | `bila` travel vs demolition, `fil`, `stämma`, `krona` | contextual sense labels, equivalence vs related/broader, false substitutions |
| Idioms and metaphor | figurative expression vs physical use; shifted word order | full expression span and independently annotated literal/figurative interpretation |
| Syntax and morphology | definite/indefinite articles, verb tense, noun gender, adjective agreement | unambiguous syntactic entailment/meaning difference with error taxonomy |
| Negation and logical scope | `inte`, `ingen`, double scope, quantifier and conditionals | controlled minimal pairs, negation reversals, confidence and abstention |
| Coreference and discourse | `den`, `det`, `de`, `sin`, document-level reference | source-annotated antecedent IDs, boundary cases and underspecification |
| Pragmatics and register | colloquial Swedish, polite indirect requests, regional vocabulary | reviewed human intent, context/risk labels and dialect-aware representation |
| Reading comprehension | short/long Swedish documents, implied causal/temporal relationships | rights-cleared original text, independent extractive and inferential gold |
| Paraphrase/translation | grammatically and semantically faithful rewrites | independent human review, entailment preservation, Swedish fluency distinct from style |

Do **not** create one universal Swedish proficiency percentage by
combining incompatible source types, stages or sample sizes. Report a
per-dimension scorecard and macro/micro summaries only where
denominators and labels are genuinely comparable.

## Versioned benchmark design

1. **Rights and origin.** Use the canonical data-index source/edition
   review and data-acquisition original-byte receipts for external gold.
   Public source documents or CC BY advertisements alone are not verified
   model-use permission. Do not copy private learning-bank questions or
   publisher originals into a public benchmark Git tree.
2. **Independence.** Labelers and test-case reviewers must not rely
   exclusively on the same model being evaluated. Track disagreement,
   multiple valid readings, ambiguous contexts, lexicalized meanings,
   and source exposure. Do not turn provisional gold into a fact.
3. **Clean splitting.** Construct train/dev/test by document,
   lemma, shared roots, expression/idiom and source family where the
   question demands unseen linguistic generalization. Detect graph
   giant components rather than silently dropping difficult cases.
   Maintain separate known-roots/unseen-word and unseen-root cohorts.
4. **Positive and hard negative pairs.** Every idiom, homonym,
   compound and synonym task needs literal distractors, near-neighbor
   senses, reversal and abstention controls. Swapping answer positions
   must not change the underlying chosen meaning.
5. **No reward for guessing.** Keep all abstentions and wrong
   equivalence declarations in denominators. Score selected precision
   with coverage, recall and specificity/false-positive cost separately.
   A model that always abstains must not become the leader.
6. **Matched model conditions.** Freeze exact question bytes,
   prompt version, decoding settings, language instructions, tool
   access and output limits; record actual host model revision and
   effective configuration independently where possible. If token
   budgets differ by tokenizer, report actual constraints instead of
   assuming equal semantic capacity.
7. **Paired comparison.** Score every model on identical cases,
   record gains, regressions, McNemar discordance, per-task categories,
   option invariance, ambiguous unsafe guesses and uncertainty.
   Correct for multiple comparisons if a formal superiority claim is
   eventually attempted; do not rank small public test controls.
8. **Tokenization causal attribution.** For a tokenizer change,
   downstream model architecture, weights/training tokens,
   supervised labels and evaluation split need a controlled
   tokenizer-only intervention; if multiple components change,
   label the result as complete-language-system performance.

## Milestones

**LINGCMP001: now.** Build independent model-to-model comparison
from complete, source-frozen LING001 prediction files; model-free tests
only. A report remains **UNQUALIFIED** without actual host attestation,
and the public 24 cases cannot establish overall Swedish competence.

**Next corpus series.** Independent reviewers build new
rights-cleared grammar, coreference, idiom, compound and synonym
cohorts. Preserve a public development collection but keep approved
test gold and source originals out of model-facing channels. Do not
reuse already viewed WSD006/WSD014 publisher TEST as a new blind test.

**Later production campaign.** Use EvalShot's existing observed
execution and oracle contracts (not an invented second process runner)
for declared local vLLM and other model providers. Compare a frozen
selection of at least two models with independently verified host
identity and full matched-case results, then publish only source-safe
aggregates and auditable model-condition statements.

The relevant readiness work is tracked in
[EvalShot LING002 issue #83](https://github.com/Hugloss/EvalShot/issues/83),
[data-index SweFN intake #447](https://github.com/Hugloss/data-index/issues/447)
and [data-acquisition SweFN gate #563](https://github.com/Hugloss/data-acquisition/issues/563).
No new unpublished semantic dataset or original publisher annotation
is being admitted by this roadmap.
