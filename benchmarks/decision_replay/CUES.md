# Which shortcuts survive a changed source?

**A count alone perfectly separates the two coverage conditions.** Counting
client.py rows tagged with the requested target identifies full versus
partial evidence for 24/24 original packets and 48/48 including paired
variations. The majority baseline gets half right. The count reveals
whether to request more evidence without reading the text.

Run from the root with two local CPUs. These controls are model-free.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.cues > cues.json
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_cues
```

[The audit](cues.py) takes one flat partial and one flat complete version
of each case. Each feature predicts the most frequent label among examples
with that value outside the held-out edit. Hold out both versions of each
edit together. An unseen value falls back to the training majority. Ties
break lexicographically. Report in-sample fit, how often the feature was
seen in training, grouped prediction counts and base rates overall and
within each repository. Also report action prediction on complete packets
alone. These are exploratory checks on related examples. Choosing a cue
after seeing these examples does not give an independent test.

| Cue for coverage | Original, grouped prediction | With variations |
| --- | ---: | ---: |
| Majority | 12/24 | 24/48 |
| Catalog filename present | 16/24 | 32/48 |
| Focal client row count | 24/24 | 48/48 |
| Citation IDs | 12/24 | 24/48 |

Exact IDs fit the original 24 labels perfectly in sample. No held-out
edit shares its ID set with training. The fallback explains all 12
correct predictions. A balanced test replaces an unrelated row with an
assignment bearing the same file and tag as the missing routine. Count
accuracy drops from 4/4 to 2/4. The late-line cue still scores 4/4 there.
Retain that negative result. Do not select a new decision rule on these
examples and treat the result as confirmation.

The paired [development edits](SOURCE_PAIRS.md) include early registration,
late direct calls, changed and unchanged callers with a shared menu, missing
bindings, same-line distractors and genuine absence. A separate agent
reviewed 48 shuffled visible packets without keys, pair names or conditions.
All actions and minimum citation IDs agreed. The test checks the independent
judgment digest. No human or monitored-host qualification is implied.

## Disposition before another study

- Reject citation accuracy and sufficiency alone as tests of code
  comprehension on this set. Retain the original and rejected controls.
- Test layout only within identical coverage, with action errors and
  same-layout variation visible. Both shortcut rules give identical
  predictions across all 384 rendered variants. Layout does not remove
  the shortcuts. Do not claim that readers actually use them.
- Exclude these public examples from confirmation. All 12 paired
  alternatives share a development edit and module. For new selections
  call `check_split` with private source group, normalized change,
  excerpt commitments and independent exposure review. The development
  example hashes whitespace-normalized support lines and flags Jaccard
  overlap of at least 0.8. This threshold is a screening heuristic.
  Same edits, shared modules, near duplicates, prior exposure or unknown
  provenance require a disposition before use. Review near matches
  manually or with an independent reviewer. Silence is no proof of novelty.
  Freeze grouping, policies, rule digests and exclusions before collection.
  Keep held-out details private and recheck when the population changes.
