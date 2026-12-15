# SWLANGMATRIX001 — Unified Swedish LLM *dimension matrix*, without a pooled score

EvalShot can now compare any 2–12 externally operated LLMs across
**both frozen public Swedish evaluation suites**:

| Suite | Original cases | Paired prompts | Distinct evaluated skills |
| --- | ---: | ---: | --- |
| [LING001](../linguistic_meaning/README.md) | 24 | 48 | Compound meaning, literal/figurative language, contextual senses |
| [SWLANGDEV001](README.md) | 40 | 80 | Negation, grammar, reference/discourse, pragmatics, reading comprehension |

Both are **first-party public nonblind development** datasets with
`author_provisional` gold. **There is NO combined 64-case accuracy
and NO Swedish model winner.** The denominator is 24/40 per suite
and 8 examples per phenomenon. Do not mix scores across domains
without separate statistical and label-review qualifications.

## Setup using only existing independent EvalShot graders

The two underlying comparators each require exact original source
SHA, model input SHA, 2–12 names/40-64 hex revisions, prompt+decoding
hashes, and complete model prediction files.

Use these existing source-pinned operator templates:

~~~bash
python3 -m benchmarks.linguistic_meaning.compare template \
  > /tmp/ling001/models.json

python3 -m benchmarks.swedish_language.compare template \
  > /tmp/swdev/models.json
~~~

Complete both manifests with the **same model IDs and exact
revision values** and separate full prediction files:
48 rows per LING001 model, 80 rows per SWLANGDEV001 model.
A model is permitted to abstain via JSON `null`, but may not
omit or select questions for scoring. A model/provider runner
**outside EvalShot** must produce these files under explicitly
authorized source/privacy boundaries.

Then compare both, *regrading the original raw decisions*
through the already existing independent scorer for each suite:

~~~bash
python3 -m benchmarks.swedish_language.matrix \
  --ling001-manifest /tmp/ling001/models.json \
  --swdev-manifest /tmp/swdev/models.json \
  --output /tmp/swedish-llm-language-matrix.json
~~~

The output is one **create-only, 0600-permission, bounded** report
containing two separate source identities and source-specific
per-model and paired scores. It includes a model × eight-phenomenon
matrix, with correct original/swapped decisions, paired both-correct,
answerable two-arm selection coverage, ambiguity mistakes, all
15+9 complete contrast-group results and same-case
corrected/regressed counts **for each suite separately**.

A model ID/revision difference across manifests or a missing/forged
prediction in either suite rejects the entire matrix. It never
reads model-supplied precomputed scores as the independent oracle.

If prompt or decoding SHA differs across suites, the model's
`cross_suite_conditions` becomes
`DIFFERENT_DECLARED_SETTINGS`; matched declarations receive
`SAME_DECLARED_SETTINGS_UNATTESTED`. Neither is evidence
that the actual host, weights, prompt or provider resolved
those settings. The cross-suite matrix does not assert a
fairly matched or causal experiment based on caller claims.

## Evidence scope and negative controls

The original suite source/oracle, ID format and model-free
baseline policies remain unchanged. Unit tests cover:
- gold-copy artificial scoring vs always A/B and abstain-all;
- exact 24/40 and 48/80 denominators, eight original 8-case categories;
- full all-pairs 12-model (66 model-pair) matrices;
- original test-only oracle versus default LING001 and SWLANGDEV001;
- mismatched model names/weight revisions and changed prompt/decoding;
- incomplete raw predictions, forged gold, tampered source manifests,
  no partial scores or overwritten artifacts;
- explicit null pooled score, null p-value and null winner.

These are **model-free protocol** tests. No real LLM has been
run by EvalShot through this matrix. The report always states
`campaign_qualification=UNQUALIFIED`,
`model_inference_verified=false`,
`model_identity_attested=false` and
`winner=null`.

For a defensible Swedish LLM comparison, the next requirements are
model-host-attested inference, human-adjudicated separate TEST gold,
source rights and exposure/disjointness review. See
[SWLANG001 issue #85](https://github.com/Hugloss/EvalShot/issues/85).
A separate tokenizer-causal ablation requires fixed
downstream model architecture/training setup with only tokenizer
changed; comparing two unrelated LLMs measures
**whole language-system capability**.
