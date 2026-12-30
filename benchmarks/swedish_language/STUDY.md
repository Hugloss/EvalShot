# Planning and reading a Swedish study

Use [SVSTUDY001](PROTOCOL_SVSTUDY001.md) for collection planning,
a model matrix or a two-arm tokenizer comparison. All commands below
are offline. Approval, model execution, training and publication are
separate. Keep every input, result and receipt in private custody.

## Choose a design before collection

```sh
uv --offline run --no-project python -B -m benchmarks.swedish_language.study_design matrix
uv --offline run --no-project python -B -m benchmarks.swedish_language.study_design tokenizer
uv --offline run --no-project python -B -m benchmarks.swedish_language.study_design tokenizer --root-policy known-root-unseen-word
```

With two slots and one replicate the proposed minimum workloads are as follows.

| Study | Cases | Items per reader | Decisions per reader | Requests | Comparisons |
| --- | ---: | ---: | ---: | ---: | ---: |
| Model matrix, eight tracks | 2,035 | 2,590 | 2,960 | 7,030 | 12 |
| Tokenizer, three lexical tracks, unseen roots | 1,110 | 1,665 | 2,035 | 3,330 | 7 |
| Tokenizer, compounds, known roots and unseen words | 740 | 925 | 925 | 1,850 | 4 |

For the matrix, set `--slots` to 2 through 12. Set `--replicates` for
a different repetition plan. Repetitions multiply requests only.
Additional unseen-root tracks in a tokenizer policy expand its family
of comparisons. Use `study_design.design("tokenizer", tracks=("reading",))`
for example. Keep the two root policies in different cohorts.

**These are planning assumptions.** The [precision calculation](PROTOCOL_SVSTUDY001.md#prospective-collection)
sets 185 independent families per outcome. It assumes independent
bounded observations and targets pointwise precision. It does not establish
a minimum detectable effect. The 12-case component cap and 95% gradeability
warning are design choices. Predeclare a new protocol before changing
them. The numbers above exclude replacements for unsuitable drafts,
additional family members and interrupted work. A smoke run cannot
supply this evidence.

1. Before drafting, independently retain the selected design and the
   digest of its `policy` using [identity.digest](../harness/identity.py).
   Reserve separate families where the outcome of one campaign could
   influence another. Arrange authorized authors and two independent
   Swedish readers per case. Document exposure and conflicts privately.
2. Use the [author worksheet](../linguistic_meaning/AUTHORING.md) to
   collect 185 separate cases for each boundary stratum (compound,
   derivation and stem), 185 paired meaning cases, 185 figurative pairs,
   185 synonym pairs and 185 choices per other included track where
   applicable. A synonym context has two decisions. Keep both judgments
   and the two orders attached to the same case. Count connected families
   separately in every outcome. The track-level policy alone cannot
   enforce these finer targets.
3. Run the independent [prior exposure check](../linguistic_meaning/EDITORIAL.md#check-earlier-exposures).
   For the [two-reader workflow](../linguistic_meaning/EDITORIAL.md)
   [partition the work](../linguistic_meaning/AUTHORING.md#prepare-independent-reviewer-copies)
   into batches of at most 64 questions. Keep original
   case IDs, assignments and family keys across batches. Never split the
   final cohort audit by reviewer batch. Only a designated custodian
   can verify and record decisions. Preserve all earlier versions.

## Assess the complete inventory

The Python examples assume explicitly supplied operator inputs. Use exact
bytes including newlines, and retain independent pins. The report can be
run on a blocked draft before a suite exists.

```python
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.linguistic_meaning.prior_exposure import Batch
from benchmarks.swedish_language import study_design, study_report

candidate = Batch(manifest_bytes, manifest_sha256, policy_sha256, materials)
reviews = ()  # No locked returns available yet
collection = study_design.assess(candidate, mode="matrix", reviews=reviews)
```

Use the [cohort manifest](../linguistic_meaning/PROTOCOL_LING002_COHORT.md)
and [material format](HIDDEN_TEST.md). For each locked batch include a
`study_design.ReviewBatch` with its original empty-review `Batch`, private
directory, control digest, ordered pair of return paths, pair of return
digests and pair of reviewer digests. Pass the tuple as `reviews` throughout.
Partial coverage is explicit. Changed tasks require fresh reviews.

Check `excluded_cases` once per case. Counts by reason can overlap.
`decision_conflicts` compares recorded decision categories. The
`editorial` section counts actual disagreements from authenticated
file bindings, with null counts if the files are absent. It cannot
establish who wrote the answers. Review every editorial flag and check
remaining family deficits. The strongest result is `STRUCTURE_ONLY`.
The historical exposure check, rights decisions, independence checks
and real campaign approval remain separate.

## Freeze one comparison and replay it

### Checkout verification amendment 1

The matrix and tokenizer readers check the declared EvalShot commit
against the saved native campaign before grading any presentation.
Every planned task must cover exactly the frozen slots. Each slot must
record a clean checkout at the planned commit, with one common Git tree
across the entire campaign. Missing, dirty or contradictory observations
reject the comparison, even if a tokenizer declaration matches the plan.
The public pilot checks the same observations against its explicit
commit and tree. Historical study readback does not require the analysis checkout
to match a past run.

The v1 file formats, oracles and scores are unchanged. Keep older
reports intact. If an earlier campaign lacks checkout evidence, record
that limitation separately. Never fill it from the current checkout.

### Private plan

After independent authorization and [native campaign admission](HIDDEN_TEST.md),
record the clean harness commit and campaign ID before examining responses.
The matrix example omits optional annotations. Use the approved complete
source manifest, registered design and the original suite.

```python
frozen = study_report.plan(
    suite=suite, cohort_raw=manifest_bytes, mode="matrix",
    campaign_id=approved_campaign_id, evalshot_commit=harness_commit,
    evalshot_dirty=False, reviews=reviews,
)
plan_bytes = canonical_json(frozen)
plan_pin = digest(frozen)
```

Review and lock the plan and pin separately before results. Verify the
slot order, repetitions, stopping and retry policy, expected request
count and cost authorization. The suite identity binds approved tasks,
instructions, model settings and trial policy. Never select a plan after
comparing outputs. The software cannot attest the time of registration.

For a **tokenizer study**, preregister the training intervention separately
before training. Set `mode="tokenizer"` and supply `tokenizer_sha256` for
the completed [private declaration](PROTOCOL_SVSTUDY001_TOKENIZER.md).
Generate it with `study_tokenizer.template(suite)`. Slot zero is the
baseline, slot one the candidate, ordered by sorted condition ID. Token
counts describe original texts once. Unknown or mismatched controls stay
visible. A declared match alone cannot support causal attribution.

For either study, optionally pin [reviewed annotations](STUDY_ANNOTATIONS.md)
with `annotations_sha256`. Leave unavailable groups unknown. At replay,
pass exactly the frozen optional bytes as `tokenizer_raw` and
`annotations_raw`. Supply original host captures keyed by trial ID and
attempt, plus independent verification keys, on a closed private snapshot.

```python
report, receipt = study_report.compare(
    suite=suite, cohort_raw=manifest_bytes, plan_raw=plan_bytes,
    expected_plan_sha256=independently_retained_plan_pin,
    results_root=results_root, captures=current_captures, keys=keys_by_slot,
    reviews=reviews,
)
assert digest(report) == receipt["report_sha256"]
```

Preserve both files immutably with the original evidence. The separate
private receipt binds the plan, claims, interruption history, sealed results
and captures. Compare the receipt with the independently retained original
when repeating an analysis. Never publish receipts or small groups directly.

## Read the result

- `accounting` includes missing, incomplete, ungradeable and interrupted
  attempts. `collection` preserves cohort support and review limits.
- Under `by_track`, choose an outcome. `by_model` gives per-order accuracy,
  consistency, [selective precision, coverage and error counts](PROTOCOL_SVSTUDY001_OUTCOMES.md).
  The boundary fields use both validated coordinate systems. Undefined
  ratios remain null.
- `pairs` counts aligned decisions. Each `family` section weights independent
  groups equally. Read `second_minus_first` and its pointwise interval as
  a difference of family-average accuracies. `planned_effect_bounds`
  describes uncertainty due to missing observations. The separate exact test
  counts families perfect in just one slot. Read `holm_p_value` against
  the [full planned comparison family](PROTOCOL_SVSTUDY001_STATS.md).
  Missing evidence, insufficient support and oversized components suppress
  inferential fields. A constant effect has no bootstrap interval.
- `annotations` and `tokenizer` stay null without those supplements. No
  pooled ranking, publication permission or model-quality claim is issued.

Run the model-free regression suite from the repository root.

```sh
uv --offline run --no-project python -B -m unittest discover -s benchmarks/tests -p 'test_swedish_study*.py'
uv --offline run --no-project python -B -m unittest benchmarks.tests.test_hidden_swedish_exchange
```
