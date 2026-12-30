# Blinded development check for issue 149

**Six of eight alternate submissions passed the frozen answer checks.**
The four bare submissions passed. Two of four submissions with optional
Hashmarks access passed. None of the four used Hashmarks. The two
differences therefore provide no evidence about the effect of returned
Hashmarks information. There was no successful native OpenCode run.

The [separate discovery investigation](agent-confusion-tool-discovery.md)
rechecked both lookups and repeated the assignments in fresh sessions.
Keep the original observations below unchanged.

## Results in assignment order

The [verification selection](../benchmarks/suites/repository-intelligence/agent-confusion-repair-v1/README.md)
was limited to one pair. The [wrapper and boundary suite](../benchmarks/suites/repository-intelligence/agent-confusion-boundary-v1/README.md)
contributed the other three. Each had one replicate. Counts below cover
completed requests to the observation interface, including a search with
no matches. They exclude task retrieval and answer submission.

| Task | First arm | Bare grade | Available grade | Bare calls | Available calls |
| --- | --- | --- | --- | ---: | ---: |
| `verify001-target-00` | Available | PASS | FAIL | 3 | 4 |
| `under004-wrapper-00` | Bare | PASS | PASS | 5 | 5 |
| `arch006-import-00` | Available | PASS | FAIL | 5 | 4 |
| `arch006-import-01` | Bare | PASS | PASS | 3 | 4 |

- **Test selection.** The failing response gave the correct runner and
  scope. Its path reached the intended test only from the nested project
  directory. It did not resolve from the repository root as requested.
  Preserve the strict failure. The path alone does not demonstrate that
  the participant selected the decoy. The new offline regression checks
  all three paths. No participant was asked to execute tests.
- **Wrapper.** Both answers identified the screening function, direct
  delegate and resulting module name.
- **Import direction.** On the permitted edge, the failing response
  identified the importer, imported file, applicable rule and forbidden
  importer correctly, then marked the edge as a violation. Both answers
  rejected the reversed edge. These two tasks form one controlled
  contrast under the same policy. The existing opposite-verdict control
  covers this failure.

There were two pass-to-pass and two pass-to-fail pairs. The sample
contains no bare failures and cannot measure recovery from a baseline
error. The observations support neither an adoption estimate for other
tasks nor a product comparison. No confusion event has been independently
adjudicated. No family qualification, causal claim or confirmation
decision follows.

## Runtime and evidence boundaries

At 09:45 UTC on 2026-12-30 all prior provider retry delays had elapsed.
The operator checked the free catalog and repeated the
[read-chain diagnostic](native-read-chain.md) once per eligible selector.
All nine fresh OpenCode sessions returned verified free-limit HTTP 429
errors before any read. The CLI events matched their exports. No scored
OpenCode attempts were launched, and no paid provider was used.

The operator separately authorized a ChatGPT-hosted diagnostic. A fresh
session completed the synthetic chain with three dependent reads and the
correct ordered answer. Eight further fresh sessions received one public
task each, without inherited conversation, answer keys, previous returns
or grades. Participants could see the tools offered to them. The operator
knew the assignment order. This was not double-blind.

The operator pinned the [harness revision](https://github.com/Hugloss/EvalShot/commit/993b6d67ef164f4f9e3303c79b8f7a874270d02c)
and verified both independent reviewer input digests before each case.
Each assignment used a separate commit-only checkout. The four optional
conditions provided task evidence and search through the pinned
Hashmarks CLI at `50180c1a84bf5a6dc480e18fbab1811710364b25`.
No invocation was forced. The ordinary observation tools were directory
listing, literal search and file reads. Each observation command ran
on two CPU cores with a read-only workspace in a network-isolated child.
These probes cover those commands only. They cannot attest all host
behavior, prior training exposure or the participant's entire context.

Each answer was locked once and matched the participant's final text.
After all eight were locked, the operator checked unchanged inputs,
applied the original strict JSON oracles, sealed the diagnostic records,
then reproduced every grade on fresh materializations. No answers were
corrected. The private evidence includes the selected runtime, input
bindings, per-call process outcomes, terminal submissions and replay
checks. The local observation interface differs from native OpenCode
and MCP. Native session traces, provider usage, charges and comparable
latency are unavailable. Keep these records outside native availability,
rubric calibration and held-out reports.

| Private record | SHA-256 commitment |
| --- | --- |
| Hosted readiness refusals | `e707fdc2793a69c9dface76cae9c7339ca5cc816ccdf7c2030373220c5e98476` |
| Pre-run alternate protocol | `212e30c8308a2d0c99ba4afef3e6680220d3362e86280112f355c07de7bb3026` |
| Eight ordered diagnostic receipts | `b20a73bed62a008fde0181d9f1e01e2b9f06c3cbfb8a00701405d87e7218b35a` |

## Offline verification

Run the following checks on Python 3.11. These exercise the path and
direction controls and verify the case freezes. They do not reconstruct
private sessions or grant execution authority.

```sh
python -m unittest benchmarks.tests.test_pilot_mutations benchmarks.tests.test_agent_confusion_coverage_map benchmarks.tests.test_read_chain
for name in agent-confusion-repair-v1 agent-confusion-boundary-v1
do
  suite="benchmarks/suites/repository-intelligence/$name"
  ./benchmark validate-suite --suite "$suite"
  ./benchmark oracle-review-check --suite "$suite" --require-complete
done
```

[Issue 149](https://github.com/Hugloss/EvalShot/issues/149) retains the
native evidence requirements and the remaining coverage, comparison and
independent held-out work. Keep the [earlier wave](agent-confusion-development-wave.md)
and all provider interruptions separate.
