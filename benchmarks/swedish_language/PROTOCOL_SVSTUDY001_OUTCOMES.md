# SVSTUDY001 · Descriptive Swedish outcomes v1

Freeze against EvalShot `94535e501567d9738c5930f161fe224941b10604`
before implementation. The [private trial report](PROTOCOL_SVTEST001_REPORT.md)
keeps counts but omits decision alignment after grading. Extend the analysis
of [reverified SVTEST001 grades](PROTOCOL_SVTEST001_ORACLE.md) in memory
for [#103](https://github.com/Hugloss/EvalShot/issues/103) and
[#104](https://github.com/Hugloss/EvalShot/issues/104). No trial, key,
grading rule or stored verdict changes.

## Per model, track and outcome

Use the full planned case × replicate inventory. A word boundary or choice
contributes one decision. Each meaning, figurative or substitution pair
contributes two context decisions. Report equivalence and grammar separately.
Use a single original presentation for boundaries. All other outcomes require
both orders for joint metrics. Preserve each order's own denominator as well.

Only authenticated, gradeable presentations count as observed. Missing
observations never count as errors or abstentions. Report planned, gradeable,
missing, gradeable fraction and accuracy among gradeable decisions. Also report
cases, replicates and the number of cases complete across all replicates.
Use null for every undefined ratio, including empty strata.

- Joint correctness requires correctness on every required order for that
  decision. Compare answers for consistency in original order, undoing the
  choice permutation. Paired contexts are already realigned by the oracle.
  Two explicit abstentions agree. Consistency is undefined for boundaries.
- For semantic outcomes use the same selective counts per order and jointly.
  Answerable coverage is the fraction of observed answerable decisions answered
  on every required order. Also show coverage against all planned answerable
  decisions. Precision is joint correctness among covered decisions. Distinguish
  covered errors, answerable abstentions, expected abstentions and unsafe
  guesses on ambiguous decisions. An unsafe guess on either order counts once.
- For binary decisions count positives and negatives separately. A true
  positive requires positive answers on all required orders. A false positive
  requires any positive on a negative item. Count misses of positive items,
  including abstentions. Distinguish explicit negative answers on positives
  from abstentions. Preserve the corresponding negative and abstention counts.
  Never interpret a null as false.
- For boundaries separate compound, derivation and stem. Sum validated
  matched, predicted and reference gaps before computing micro precision,
  recall and F1. Codepoint and UTF-8 results coincide because each accepted
  gap must have both coordinates at the same internal position. Use the
  oracle's whole-reference selection and tie rule. Count exact words with
  multiple acceptable analyses and exact matches to a nonfirst alternative.
  Preserve unsplit stems separately from abstentions. SVTEST001 lacks
  annotated linker and head-relation fields. Leave these diagnostics unavailable.

## Contrast and paired support

Group by the frozen contrast reference within an outcome. Count all planned
groups, complete groups and complete groups with every decision correct.
Report a macro joint accuracy giving each complete group equal weight and
each case within the group equal weight. Within a case average all its
replicates and contexts. A missing order withholds the entire case from
paired analysis and the entire affected group from the contrast macro.
Do not collapse different tracks or axes into a single score.

Only the in-process statistics consumer may receive per-case correctness
vectors. Order each complete case's vector by replicate then original
context index. Never export vectors, text, hashes, case or contrast IDs,
individual predictions or labels. Aggregate counts remain private pending
independent disclosure review.
