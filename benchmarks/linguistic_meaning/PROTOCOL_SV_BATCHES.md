# Swedish editorial batch partitioning v1

Freeze against EvalShot `748cf68644638c4b58e775e5b4df654f68f5d9e1` for
[#101](https://github.com/Hugloss/EvalShot/issues/101). The
[study design](../swedish_language/STUDY.md) requires 2,590 questions
per pass for the proposed eight-track matrix. Each
[private editorial form](PROTOCOL_SV_EDITORIAL.md) accepts at most 64.
This offline step partitions the work without changing a task, answer
key, scoring rule or final cohort.

## Complete inventory

Call `review_batches.partition(candidate)` with a private
[Batch](prior_exposure.py). Validate the original [cohort](PROTOCOL_LING002_COHORT.md)
and policy pins. Require at least one TEST case, exact material membership,
first-party TEST sources, empty review lists and valid original and reversed
presentations where required. Use the existing editorial projection to
validate and count questions. A word or choice costs one question. A
two-context case costs two, including when a reader makes separate
substitution judgments. Keep both contexts in one batch.

Start with the ceiling of the total question count divided by 64. Place
two-question cases before one-question cases. Within each size, consider
the most frequent contrasts first, breaking ties by contrast and then case
digest ID. Prefer the least loaded batch, then the least represented
matching contrast, then the lowest batch number. Balance the entire
inventory to avoid a short final batch. Validate the four-question
separation rule for every resulting batch. If this allocation fails,
reject the plan without partial output or private details. This bounded
allocation makes no claim to find every feasible partition.

Return a tuple of private batches, in batch number order. Each has a
canonical manifest sorted by case ID, a fresh manifest digest, the
unchanged policy and its digest, all TRAIN and DEV references and the
source records used by the retained cases. Restrict materials and empty
review lists to that batch's TEST cases. Each full TEST case and all its
material bytes occur exactly once across the tuple. Input array and
mapping order have no effect on the assignment. Preserve all original
files and the original full inventory for the final audit. A partial
manifest cannot establish full-cohort support or isolation.

## Placing related questions

Keep the existing seeded shuffle, reversal and spacing algorithm whenever
it succeeds. A greedy insertion can fail even with a legal schedule,
for example when a pair must occupy the first and sixth positions.
Only on that failure restart from the same seeded order. Choose the
largest remaining contrast group absent from the previous four positions,
breaking ties by first group appearance in the seeded order. Take the
next item of that group in seeded order. Reject if no group is eligible.
Use the same fallback in both reader slots. Previously issued successful
forms and controls remain byte-identical.

Use [editorial.prepare](EDITORIAL.md#issue-the-two-forms) separately for each
batch under private custody. Verify independent readers, permissions and
prior exposure before distribution. Keep each batch's original controls
and returns. Link the locked returns to the complete study through
[ReviewBatch](../swedish_language/study_design.py). No assignment creates
review decisions, transmission permission or model access.
