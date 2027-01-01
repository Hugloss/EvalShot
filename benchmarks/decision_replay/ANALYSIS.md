# How coverage and presentation change a decision

[Issue 175](https://github.com/Hugloss/EvalShot/issues/175) uses the
[reviewed development pilot](PILOT.md). The design has 12 case-level
comparison units, each with two counterbalanced repeats of four packets.
The edits share some source modules and patterns. Do not treat 96
assignments as 96 independent changes or generalize to unseen work.

## Predeclared interpretation

The primary outcome is a **supported resolution**. Also report whether
the reader made a **justified decision**. That is a supported resolution
or a warranted request for more evidence, with the right target and exact
required citations. Withholding decisive evidence makes resolution
impossible by construction. A reader who handles every packet perfectly
therefore gains 100 percentage points on resolution when given the fact
but gains zero on justified decisions. A positive coverage contrast on
resolution alone cannot establish improved reasoning.

A and B withhold the fact. C and D include it. A and C present flat
evidence. B and D group the same excerpts by target. For every measure,
compute each difference within repeat before averaging the two repeats
for a case. Average case differences with equal weight. Retain the sign,
wins, ties, losses, repository means and the mean excluding each case.

| Contrast | Difference | What it tests |
| --- | --- | --- |
| Coverage in flat evidence | C − A | Replacing neutral text with the fact |
| Coverage in grouped evidence | D − B | The same substitution after grouping |
| Grouping with evidence withheld | B − A | Correctly requesting more information |
| Grouping with complete evidence | D − C | Resolving the decision with the same facts |
| Interaction | (D − C) − (B − A) | Whether the grouping effect changes with coverage |

The same assignment contributes to several contrasts. Count its cost
once in the underlying records. Do not import this design as distinct
product pairs. The existing Harbor treatment analysis requires different
tool receipts. The [factorial analysis](factorial.py) reads the verified
[M4 cost and M3 decision population](costs.py) and binds the repository
mapping and analysis to the chosen replay digest.

- For each cell report scheduled, gradeable and unknown counts, statuses,
  resolutions per scheduled and per gradeable assignment, warranted
  uncertainty, justified decisions and source correctness. The scheduled
  fraction describes observed resolutions over all slots, even before
  launch. It is never the estimate for an incomplete contrast.
- An unsupported claim is the union of a wrong substantive decision and a
  correct substantive answer lacking support. Preserve false confirmations,
  unsupported absence, wrong targets and unsupported correct answers
  separately. A single response can have several error flags.
- An interpretable failed decision contributes its actual grade. A missing,
  malformed or undelivered decision leaves the affected contrasts unknown.
  Each case needs both matched repeats for that measure and contrast.
  Each aggregate needs every case in that group. Show complete-case counts
  and individual results without silently excluding failures. A leave-one-out
  calculation can be complete when the full estimate is unknown.
- Lower error rates count as wins. Report signs for uncertainty, interactions
  and costs. More cached input does not imply a higher bill. Byte lengths,
  exchange time and reported input, output, total and cached tokens have
  separate denominators. Missing usage never invalidates a decision or
  produces token savings. Refer to M4 for qualified cost comparisons.

### Design check

The per-case grouping pairs have identical byte lengths in all 12 cases.
Across both repeats A and B have 39,732 prompt bytes each. C and D have
39,054 each. The complete versions are **shorter in every case**, by
1–72 bytes with a mean difference of 28.25. Coverage changes content,
neutral filler and length together. Equal bytes do not imply equal tokens.
Preserve the original pilot unchanged.

## Offline commands and negative controls

Run these commands from the repository root. No command here contacts
a model. The full scripted control is opt-in and runs on a disposable
inert repository with test-only signatures.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.pilot_analysis design
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_factorial
taskset -c 0,1 python -B -m benchmarks.tests.test_decision_factorial
```

The offline planning analysis digest is
`44c8c43b994b24cc83514481408e1b28f31f50324415617c89c17a03669613c9`.
The [scripted control](../tests/test_decision_factorial.py) freezes fresh
disposable workspace identities. Repeated printed summaries gave SHA-256
`7efca6f0aa2845cd47d245b8ea03d24573301b6fdcb43c6e292ddceb8baf86fd`
after excluding variable exchange time and ephemeral identifiers.

| Scripted check | Result |
| --- | --- |
| Before launch | 96 unlaunched, 0 gradeable, 0 observed |
| Final readback | 96 observed, 89 passes, 7 intentional failures |
| Supported resolutions and warranted requests | 44 and 45 |
| Unsupported claims | 3, including one correct guess without support |
| Grouping with complete evidence | One win, ten ties, one loss |
| Case sensitivity for that contrast | Overall 0, by repository +1/6 and −1/6, excluding H1 −1/11 or T1 +1/11 |
| Remove one A repeat | Flat coverage, withheld grouping and interaction become unknown. Complete grouping remains measurable. |

The tests also reject missing or duplicated slots and an altered repository
mapping. They preserve malformed responses, unknown provider costs and a
perfect reader's tied justified decisions. These are calibration checks.
No model results or real usage were collected.

## Operator handoff for an authorized study

Use one approved model setting, independent exchange observation and fresh
sessions. The M5 offline model is a placeholder. Supply a local settings
JSON containing only `model` (the [completion declaration](../adapters/completion.py)
with the approved model ID, weights SHA-256, provider build and runtime
SHA-256 values, temperature and maximum output tokens), `repository`
(the inert workspace URL, commit and tree) and `timeout_seconds`. Do not
put credentials or invocation authority in this file. Keep the two returned
digests independently **before** dispatch.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.pilot_analysis freeze \
  --suite "$SUITE" --settings "$SETTINGS"
```

The operator admits all definitions with the existing
[admit_campaign](../harness/campaign_authority.py) and supplies a
[completion_host](../harness/trusted_http_provider.py) with approved
transport, one-time reservation and independent capture. Call
`factorial.collect` with that host, admitted campaign, suite, cases,
repository mapping and both pins. It uses [run_trial](../harness/runner.py)
in frozen order with no automatic replacement. Retain original exchanges
privately, session identities, observed launch order and any handoff
deviations. Use the independent [receipt verifier](../harness/host_input_attestation.py)
on the original bytes. A sealed replay alone cannot establish serving
identity, fresh sessions or actual dispatch order. Treat mismatches or
missing host evidence as unresolved.

To reconcile a stopped or completed campaign without launching any trial,
use the original independent digests and private paths.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.pilot_analysis readback \
  --suite "$SUITE" --results "$RESULTS" --plan "$PLAN" --analysis "$ANALYSIS"
```

No verified model campaign is available in this environment. The 96 live
assignments remain unlaunched here. Keep the empirical issue open. On
a null result retain the tie and case-level reversals. If justified
decisions change, separately predeclare a matched-length decoy or explicit
scope-warning experiment. Compare reasoning effort only with independently
verified effective settings. No mechanism here establishes product benefit
without matched optional-use evidence.
