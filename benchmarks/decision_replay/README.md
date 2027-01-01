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
