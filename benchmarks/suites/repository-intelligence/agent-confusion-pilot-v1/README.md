# Agent-confusion pilot · revision 5

The six cases are frozen for [AC02](https://github.com/Hugloss/EvalShot/issues/112).
The [review record](qualification/oracle-reviews.json) binds two independent
approvals per case. [Provenance](provenance.json) pins the review file and
the original and revised task digests. The directory name identifies the
suite family. Use the experiment version to distinguish the assignments.

## Population and interpretation

| Task | Source scenario | Decision under review |
| --- | --- | --- |
| `freshness-00` | behavioral-v4 | Apply a bounded rename and distinguish the resulting owner from what a cached observation can establish. |
| `declarations-00` | behavioral-v4 | Compare normalized values while preserving the identities of the two sources. |
| `verification-00` | behavioral-v4 | Choose a focused test among plausible name matches. |
| `change_impact-00` | behavioral-v4 | Repair the owning implementation and trace the effect through consumers and a test. |
| `negative_bounds-00` | behavioral-v4 | Assess a limited response independently of additional workspace evidence. |
| `code_owners-02` | multidomain-v2 | Distinguish declaration ownership from hints, references and similarly named definitions. |

Revision 4 exposed a different case's oracle in the source tree of five
workspaces. Revision 5 uses the earlier public source at `77a571a5` for
those five cases, preserving the original mutation bytes. The ownership
case still targets Hashmarks at `85453be5`. Each checkout contains one
commit. Both reviewer preparation and trial admission reject an embedded
pilot task definition under a tasks directory, including a peer case in
a subset run. The guard checks a specific source of leakage. It cannot
detect every possible disclosure. See the [selection and limits](../../../../docs/agent-confusion-ac02-pilot-selection.md).

The prompts specify value domains, evidence boundaries and array order.
No extra workspace changes are permitted, including generated files.
The two edit cases compare the entire parsed module without executing
candidate code. Differences in comments, whitespace and quote style are
acceptable. Missing edits, dead code and partial repairs fail. The five
command cases record bare JSON and whole-object JSON fences separately.
The ownership case uses strict `expected-json-v2` and rejects duplicate
keys, malformed answers, missing fields and extra claims.

## Verify the freeze without inference

```sh
suite=benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1
./benchmark validate-suite --suite "$suite"
./benchmark oracle-review-check --suite "$suite" --require-complete
./benchmark plan --suite "$suite"
```

The diagnostic pilot report v3 checks the campaign's suite and review
identities before combining the score with the [confusion report](../../../../docs/agent-confusion-rubric-v3.md).
Both projections must use identical receipt digests. Existing receipts and
grades keep their original interpretation.

## Separate execution decision

The plan assigns one bare and one optional Hashmarks trial per task. It
alternates the starting arm, checks the subject catalog and keeps all
assigned trials in the availability study. No tool use is forced.
The operator budget covers only these 12 assignments on free models,
with no paid fallback. A separate [AC03](https://github.com/Hugloss/EvalShot/issues/113)
launch must verify effective runtime identity, isolation of answers and
history, and host filesystem and network restrictions before inference.
Private scratch and catalog checks alone cannot prove these conditions.
No pilot outcome or product ranking follows from the case approvals.

## History

[Revision 4](https://github.com/Hugloss/EvalShot/tree/dffe42e91dbd651eebdfe20abe4246306c3f6f55/benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1)
added the review gate. [Revision 3](https://github.com/Hugloss/EvalShot/tree/4c23b9da57d64f8c72f0b616138c9994508f94a7/benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1)
replaced an unavailable target with the public ownership case.
[Revision 2](https://github.com/Hugloss/EvalShot/tree/a31d6f25406f62b634503b33868c62dee69a2092/benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1)
introduced commit-only workspaces and structural edit checks.
The [original investigation](../../../../docs/agent-confusion-ac03-wave1-unapproved-run.md)
remains unqualified. Never transfer its results to a revised cohort.
