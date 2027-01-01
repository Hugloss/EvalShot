# Check the measurement before running a study

Choose the claims the study will need. From the EvalShot root, run either
the selected checks or the full offline set on two available CPUs.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.qualification \
  --claim decision --claim presentation
taskset -c 0,1 python -B -m benchmarks.decision_replay.qualification > "$OUT"
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_qualification
```

Use a new private output path outside the source tree. The command runs
only named, model-free regressions in process. There is no suite discovery,
participant launch, tool installation or automatic retry.

| Claim | What the controls must detect |
| --- | --- |
| `delivery` | Missing discovery evidence, page loss, failed or unfinished calls, reuse of an earlier answer and offers mistaken for adoption |
| `caller_change` | Reused build pins, premature edits, skipped initial reads and distinct targets collapsed onto one line |
| `decision` | A changed frozen key, unsupported guesses, unjustified certainty and errors in separating action, target, ID membership and order |
| `presentation` | Decision errors plus ineffective grouping, metadata shortcuts, unstable controls, steering, source leakage, repeat variation and incomplete contrasts |
| `efficiency` | A faulty pointer rubric, weak or truncated comparison arms, incorrect cheaper answers and unknown costs |

Each claim lists its required checks. A shared check runs once. Each row
records the source issue or PR, exact unittest selector, a digest of its
test and named inputs, planned and executed counts, outcome and reason.
The denominator counts checks. No trial count or inference is inferred
from it. Keep the checkout commit, suite and oracle revisions with the
report. The control revision covers the selection, verifier and direct
input digests only. It cannot certify the checkout or all dependencies.

An assertion failure rejects the affected claim. Missing inputs,
execution errors, skipped checks and incomplete counts leave it unresolved
unless another check already rejected it. Both lists remain visible.
Exit status 2 indicates at least one rejected or unresolved claim. Use
`python -B -m unittest` with the row's exact selector to inspect a failure
locally. Retain the original evidence. Rerun affected checks after the
correction and use a fresh version for changed suites or oracles.

## How to interpret eligibility

**ELIGIBLE only describes the measurement controls.** A passing check can
correctly detect an unusable example. The [cue audit](CUES.md) exposes a
count that predicts missing facts without reading source. It rules out
using citation accuracy or sufficiency alone as proof of comprehension on
the development pilot. The [analysis controls](ANALYSIS.md) require a
perfect reader to gain 100 percentage points in resolution and zero in
justified decisions. A pooled tie must also reveal the two opposing
source effects. Missing repeats cannot silently become ties.

The [cost replay](SENSITIVITY.md) checks two distinct published rubrics.
The original returned FAIL/FAIL and its correction returned PASS/FAIL.
Both remain ineligible for savings. On two CPUs the five groups passed
35 distinct offline checks, including recognition of these negatives.
In an additional simulated control, changing the corrected verdict to
PASS/PASS rejected efficiency. Withholding the report left efficiency
unresolved. Decision checks remained eligible in both conditions.
The [unit tests](../tests/test_decision_qualification.py) exercise
positive, negative and missing inputs for every claim independently.

Provider tokens, product effects, exploratory observations and verified
participant outcomes are unavailable in this report. Use the independent
[decision and transcript readers](INTERPRETATION.md) for those respective
sources of decision data. Keep their denominators separate. Validate each
new corpus independently before relying on its results.
