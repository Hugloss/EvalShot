# Does an answer depend on the source?

In this development set a rule with no access to the code can recover
every expected citation list and distinguish every partial packet from a
complete one. A citation match alone therefore cannot show comprehension.

Run from the root with two local CPUs. These controls reuse the strict
packet oracle without a subject installation, model call or campaign receipt.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.shortcuts > shortcuts.json
taskset -c 0,1 python -B -m benchmarks.decision_replay.pilot_pairs > pairs.json
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_source_pairs
```

## Retrospective controls

The [projection](shortcuts.py) passes a trusted rule the target, available
actions and selected row fields. IDs become positions until the rule returns
its decision and chosen positions. No question text, source text, case ID
or key enters the rule. This is a data projection, not process isolation.

Select matching target tags in client.py and add prior.py when the menu
includes replacement. Request more evidence if the count is below twice
the number of files. Otherwise predict replacement when offered and direct
elsewhere. The second rule also predicts registration on ordinary packets
when a selected row is beyond line 100. Both rules were chosen after
inspecting the pilot. Freeze a new rule and field selection before testing
on new cases. Do not rank the readers against these tuned rules.

| Rule | Strict passes | Distinct prompts | Exact citations | Sufficiency matches |
| --- | ---: | ---: | ---: | ---: |
| Paths and tags | 68/96 | 34/48 | 96/96 | 96/96 |
| Plus line numbers | 76/96 | 38/48 | 96/96 | 96/96 |

Both rules missed all 12 absences and eight references. The first missed
all eight registrations. All 48 withheld packets passed under both rules.
The denominators come from 12 source cases, four cells and two repeats.
The reports include individual failures. Original [reader results](LUNA.md)
and the [frozen pilot](PILOT.md) remain unchanged.

## Answer-changing and stable edits

Each [pair](pilot_pairs.py) binds an original case to a separately pinned
one-line variation. The visible metadata and support IDs are identical.
The underlying source differs even when withholding the changed row leaves
two identical prompts. Collect those as uncertainty controls only. Never
interpret them as two independent changes.

Six complete pairs require a different answer. The first four turn late
registrations into direct calls or preserve the caller across versions.
The line-aware rule passed all four originals and missed all four alternatives.
H1 adds an early registration and T1 changes a reference into a direct call.
Six further pairs retain the answer through parameter renames, same-name
distractors and unrelated changes, including two true absence cases.

| Complete pairs, either layout | Both right | Right to wrong | Wrong to right | Both wrong, unchanged |
| --- | ---: | ---: | ---: | ---: |
| Paths and tags | 2 | 3 | 3 | 4 |
| Plus line numbers | 2 | 5 | 1 | 4 |

Neither rule solved both versions of any answer-changing pair. On the six
stable pairs both were consistently right twice and consistently wrong
four times. The independent [scripted test](../tests/test_decision_source_pairs.py)
solves 12/12 pairs in each cell. It exercises only the public examples.
An always-changing reader fails the stable controls. A constant reader
fails the changing controls. Missing or unintelligible decisions stay
unknown and individual observed failures remain in the output.

The pair contract requires unchanged IDs and reviewed scope. When evidence
moves or its support changes, use a separate design. Review the answers,
minimal support and any ambiguities independently before admitting new
pairs. These public diagnostics are ineligible for blind confirmation.
