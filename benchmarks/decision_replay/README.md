# Controlled decision evidence

Use this offline study to test whether a specific fact or its presentation
changes a justified decision. The public development controls are already
known. Keep them out of blind confirmation and never promote their outcomes
to model measurements.

## Freeze a case

Supply a reviewed case dictionary, a mapping of source paths to exact bytes
and a separately pinned EvalShot digest to `manifest.resolve_case`. The
[sample inputs](controls.py) define the v1 fields. The digest covers the
question, target, action roles, support, designated replacement, ordered
citations, source hashes and revision. The resolver extracts lines from
those bytes. Paths are labels. It does not open files or execute source.
Keep the manifest and answer key on the evaluator side.

Use opaque evidence IDs. An action can denote confirmation, a possible
relationship, closed-scope absence or a request for more evidence. Freeze
the minimum citations for resolution and for the uncertainty response.
A syntactically valid excerpt cannot establish the intended meaning by
itself. Independently review binding, scope and semantic alternatives,
including clues elsewhere in the question or substitute. The literal
leak check cannot detect all paraphrases.

## Reviewed public controls

The [late registration](https://github.com/Hugloss/Hashmarks/issues/855)
uses the [crowded_alias recipe](https://github.com/Hugloss/Hashmarks/blob/12d5868fbcf0214e8be287f94829d4a387627d05/docs/qualification/evidence/indirect-uses-20270101/fixtures.json).
The historical bounded lookup missed the registration after 300 assignments.
The context view added 673 bytes without recovering it. The recorded
observation had 60 omitted rows and 240 unexamined occurrences.
These are historical product observations. Rebuilding the source here
does not rerun the product or establish voluntary tool use.

Two independent source reviews agreed on both decisions. The binding
in use.py line 1 and the registry argument on line 302 justify inspection
as a possible indirect use. Only the receiver's add method is called at
that site. The EvalShot-authored easy control directly calls the alias
on line 2. Neither proves runtime execution. With the use withheld,
the binding alone warrants a request for the missing evidence. The
question specifies demo because earlier assignments already prove references.
The no-rebinding assumption is explicit. Neutral and distractor excerpts
are evaluation material added independently of the original source.

Run from the repository root on two cores.

```sh
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_manifest
```

The checks independently reconstruct the two source hashes and AST call
sites. They reject changed sources and answer keys, undeclared or wrong-target
citations, a leaking substitute and unsupported absence. A separate inventory
example exercises closed-scope absence without any programming-language rules.

## Prepare a tool-free replay

Use [write_replay](packets.py) with a new controller directory, the ordered
resolved cases, an explicit model declaration, a pinned inert repository,
distinct even-count repeat IDs and a timeout. It writes one ordinary EvalShot
completion task per case and variant. Store the returned digest independently.
Use `verify_replay(load_suite(root), cases, expected_digest=pin)` to
reconstruct the ordered definition-to-packet assignments. Each packet's
`summary()` gives its visible IDs, prompt byte length and digest. Keep
the mapping on the controller. Only the instruction and prompt are input
messages. The model never receives the suite directory or answer key.

| Controller cell | Evidence | Presentation |
| --- | --- | --- |
| A | Neutral replacement | Flat |
| B | Neutral replacement | Grouped by target |
| C | Decisive fact | Flat |
| D | Decisive fact | Grouped by target |

The grouped version only reorders rows. Target labels are already present
in both presentations. Hold the changed row at the beginning or end within
a case and alternate that placement between cases. Each adjacent pair of
repeats reverses the order of the four variants. This balances presentation
order, without creating independent cases from repeats. The same cells
participate in several contrasts. Keep the product-pair report separate.

Run the offline example from the repository root.

```sh
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_packets
```

The example builds two separate directories with an inert declaration and
compares their schedules. The two public cases give eight prompts and 16
planned assignments. The late case has 1,009 UTF-8 prompt bytes in every
cell. The easy case has 997 bytes withheld and 995 bytes with the use
present. Both presentations have identical byte lengths within a coverage
level. These counts exclude the system instruction and request framing.
No model tokens, effective context or real delivery are measured. Invalid
membership, repeat IDs, order, model, source, prompt and answer substitutions
are tested against the frozen comparison. Use fresh admitted suites and
authenticated evidence for any actual model study.

## Inspect decision quality

Use [decision_report](scoring.py) on an admitted results directory with
the same suite, cases and original plan digest. The reader verifies
assignment, campaign selection, launch lineage and bundle integrity.
For each graded answer it checks that the original strict JSON oracle
reproduces the sealed grade. A changed grade, swapped assignment, repeated
trial or changed campaign authority stops comparison. Missing bundles and
unlaunched slots retain separate statuses. The report describes recorded
outcomes and does not attest to launch order, model identity, voluntary
adoption, token use or a causal effect.

The following commands exercise the native completion path using disposable
local Git repositories, a scripted exchange and test-only receipts. They
need no credentials, provider connection or installed product.

```sh
taskset -c 0,1 python -B -m benchmarks.tests.test_decision_scoring
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_manifest benchmarks.tests.test_decision_packets benchmarks.tests.test_decision_scoring benchmarks.tests.test_model_completion
```

The [scripted answers](../tests/test_decision_scoring.py) are independent
of the generated answer key. The first command rebuilds the sanitized
counts below. Two fresh builds produced identical aggregate JSON, SHA-256
`88eafca6bff489609263c848d8464c09592ae7f35a66b82f8c85b0f3f53e64b1`.
Disposable campaign and receipt identities are intentionally excluded
from that aggregate. Keep real traces and operator files private.

| Scripted check | Scheduled | Bundles | Oracle graded | Gradeable decisions | Supported resolutions | Warranted uncertainty |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Before launch | 16 | 0 | 0 | 0 | 0 | 0 |
| One missing bundle and one unlaunched | 16 | 14 | 13 | 12 | 3 | 2 |
| Final control readback | 16 | 16 | 15 | 14 | 4 | 3 |

The final control has seven oracle passes, eight failures and one incomplete
timeout. One duplicate-key answer correctly failed strict grading and has
no interpretable decision. Nine answers named the right target and source
action. Five lacked the required support. Of the seven passes, four
resolved the source question and three appropriately requested additional
evidence. The resolved fractions are 4/16 scheduled and 4/14 gradeable.
Before launch the per-gradeable fraction is undefined.

Overlapping error flags retain one false confirmation, one unsupported
absence, one wrong target, two withheld citations, one unknown citation,
three extra citations, five missing supports, two wrong decisions and the
five unsupported correct answers. Correctly identifying a line cannot
establish the wrong mechanism. A separate shadowed-name check exercises
this boundary. Additional controls reject reused or swapped IDs even for
missing and interrupted attempts. A closed inventory can justify absence.

These constructed answers test the diagnostic categories. No participant
performance or product advantage can be inferred from these counts.

## Rebuild before-and-after costs

Use [replay_costs](costs.py) with the same arguments as decision_report.
The verified campaign, original plan digest and sealed measurements bind
the answer and usage to a specific assignment. Compare A to B and C to D
within case and repeat. These are presentation contrasts at fixed coverage.
Each slot participates once. The result retains individual trials, statuses,
packet hashes, delivered prompt bytes, answer bytes and exchange time.
A missing or interrupted trial still occupies its slot.

The completion adapter now projects the optional authenticated chat response
usage into the existing sealed measurements. Input includes any cached
tokens. Total is input plus output once. Neither the cached subset nor a
separate estimate gets added to it. The tool-free design has zero catalog
tokens and follow-ups for completed exchanges. Missing provider counts,
partial records and invalid claims remain distinguishable. A bad count
cannot erase a decision or support token savings. These are reported
counts. The receipt alone cannot establish that inference occurred.

Use native_costs(recipe, directory, expected_digest=pin) to consume
[verified native readback](../native_observation_economics.py) from a
separately frozen recipe. Setup, process elapsed time, catalog, request,
text and structured estimates stay separate. Structured and text channels
can overlap. Do not join these attempts to a model campaign by case name.
The original [paired review](../harness/caller_pairs.py) owns voluntary
tool use. Its follow-up definition is requests beyond the first.

For each metric, delta is after minus before. A savings percentage requires
both outcomes to pass for **every** planned pair, full measurement of
that metric and a positive baseline total. Negative values are regressions.
A complete byte comparison says nothing about missing provider usage.

### Public relay control

Export [the plan and ledger](https://github.com/Hugloss/Hashmarks/tree/12d5868fbcf0214e8be287f94829d4a387627d05/docs/qualification/evidence/chatgpt-caller-observations-20270101)
at that commit into a directory named relay. Both original file hashes
are checked. These commands use no network or model.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.relay_control relay
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_costs benchmarks.tests.test_decision_relay
```

Two readbacks gave identical printed JSON with SHA-256
`5f1da05d5fade345729906d182acb093368c98db20d55606febe45bd5d5ad1f8`.
Each row has two pairs. Effort is requested. Before uses the stated
comparator and after uses the candidate menu.

| Task | Effort | Comparator | Follow-ups before → after | Relay bytes before → after |
| --- | --- | --- | --- | --- |
| review751 | low | bare | 0 → 1 | 4,559 → 4,462 |
| review751 | low | baseline | 2 → 1 | 14,914 → 11,526 |
| review751 | high | bare | 3 → 2 | 16,337 → 16,810 |
| review751 | high | baseline | 2 → 2 | 15,332 → 15,590 |
| mixed | low | bare | 1 → 1 | 1,747 → 1,747 |
| mixed | low | baseline | 0 → 0 | 1,280 → 1,280 |
| mixed | high | bare | 3 → 2 | 1,549 → 1,476 |
| mixed | high | baseline | 4 → 2 | 1,648 → 1,502 |

All 32 passed. None of the 24 sessions offering the optional tool used it.
The 58 requests included 26 follow-ups and two repeated operation kinds.
Exact query repetition is unknown. The twelve unused warm syncs cost
19,335.751 ms. Keep that separate from the 677.557 ms of request service
including 229.682 ms on first requests. Wall intervals overlap. Four
pairs had a nonstandard handoff and one pair reversed opening order.
The bare review751 comparison regressed by 376 relay bytes across
efforts. No product, model-token or causal advantage follows.

The separate scripted control supplies one complete stratum with a 20%
input-token regression. It also checks missing partners, altered revisions,
reused trials, failed answers, an impossible reported total and a missing
usage field. The counts in that control are fictional.

## Twelve-case pilot

The [pilot freeze and comparison](PILOT.md) include source pins,
independent judgments, both strategies, all misses and instructions for
rebuilding the 96 planned assignments without contacting a model.

## Decision contrasts

The [analysis plan and controls](ANALYSIS.md) separate supported resolution
from warranted uncertainty, handle missing assignments and explain how
to freeze and read back a model-specific study.

## Exploratory agent evidence

The [96-reader Luna-low study](LUNA.md) compares strict decisions with
the evidence IDs readers selected. Its transcript analysis stays separate
from the admitted completion campaign.

## Test for shortcuts

Before interpreting citation matches, [replay the source-free controls and
paired edits](SOURCE_PAIRS.md). The public controls also check whether a
reader changes a decision after an irrelevant edit.

## Inspect decision errors and cost claims

- [Decision fields](INTERPRETATION.md) show which actions failed even
  with the expected IDs and which failures concern only formatting.
- [Budget sensitivity](SENSITIVITY.md) checks both retrieval limits and
  compares the preview against a stronger baseline.
- [Generic paired review](../adapters/README.md) reports qualified savings
  separately from raw changes in consumption.

## Check presentation before inference

Use the [cue audit](CUES.md), [offline qualification](QUALIFICATION.md)
and [lossless layouts](LAYOUTS.md) before the [paired comparison](LAYOUT_PILOT.md).
The comparison varies row order and measures changes against identical
repeats. Its public examples remain separate from hidden confirmation.
