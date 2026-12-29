# Development review for the first two family batches

Two independent reviewers accepted a bounded diagnostic after the
[pilot](agent-confusion-ac03-wave1.md). The [first execution](agent-confusion-development-wave.md) followed a separate one-time approval.
The freeze binds the public tasks and review records. It leaves campaign
admission disabled. No accuracy, adoption, confusion rate or product
comparison can be inferred from reviewer agreement.

| Issue | Reviewed cases | Approved decisions | Assigned | Launched |
| --- | --- | ---: | ---: | ---: |
| [#114](https://github.com/Hugloss/EvalShot/issues/114) | [Two re-exports and one static dependency case](../benchmarks/suites/repository-intelligence/agent-confusion-draft-v1/README.md) | 6 | 6 | 6 |
| [#115](https://github.com/Hugloss/EvalShot/issues/115) | [Guided receipt repair and test selection](../benchmarks/suites/repository-intelligence/agent-confusion-repair-v1/README.md) | 4 | 4 | 3 |

## Review evidence and limits

The operator prepared separate commit-only workspaces and verified Git
commit, tree, workspace and case identities. Read-only inspection used
network-isolated processes. Reviewers received public source excerpts,
fixture evidence and native search results in opposite task order.
No answer key, other review or trial output was included in the first
pass. Both first answers were locked before the comparison step in each
batch. Each reviewer then received its own answer, the grading contract,
control results and proposed diagnostic design.

All first answers agreed with their respective keys. The two independent
free services each accepted the design and approved each case. Eight
fresh standalone sessions had matched exports, normal stops, no tools
and zero reported charge. These are session observations. Provider
retention and prior training exposure are unknown. All cases are public
and ineligible for a hidden reserve. The private evidence includes
reviewer identities, first and second responses and process observations.
Only the opaque review commitments accompany the suites.

Controls included incomplete and conflicting answers, field order,
decoys, extra hops, scope changes, unsupported success, incomplete
repairs and the alternate guard. The [repair controls](agent-confusion-ac05-controls.md)
distinguish a passing focused assertion from preservation of adjacent
behavior. Case approval covers only the specific construct in each task.
The [full inventory](agent-confusion-ac04-ac05-coverage-map.md) retains
all other gaps and limitations.

## Execution stays separate

A future authorization must specify a fresh runtime, budget and execution
scope. Recheck source and executable identities, effective configuration,
tool exposure and isolation for every assignment. Use separate stores,
one alternating-order pair per case, two CPU cores and matched per-task
budgets. Keep native tools available and Hashmarks optional. Stop on host
failure. Preserve earlier outcomes and never retry a scored attempt.

Report assigned outcomes by family, including non-users, unknowns and
contamination. Inspect paired transitions and baseline headroom before
generalizing. A wrong implementation site, an omitted import dependency
or a wrong test target can nominate an observable event for review.
Extra imports or array ordering alone cannot establish an omission.
Only independent adjudication confirms events. Do not equate proposed
edits with observed changes or successful syntax checks with completion.
Keep costs per assignment and per verified outcome separate. A single
pair supplies no stable rate or interval. Do not expand without evidence
of baseline successes and failures, voluntary use and observable returns.

## Offline verification

Run the following checks from the repository root on Python 3.11.
The review check requires complete case approvals. Its output must still
show admission pending. Each scoring entry uses the reviewed pilot
projection with its own suite root and frozen selection.

```sh
for name in agent-confusion-draft-v1 agent-confusion-repair-v1
do
  suite="benchmarks/suites/repository-intelligence/$name"
  ./benchmark validate-suite --suite "$suite"
  ./benchmark plan --suite "$suite"
  ./benchmark oracle-review-check --suite "$suite" --require-complete
  PYTHONPATH=. python "$suite/score.py" --help
done
python -m unittest benchmarks.tests.test_agent_confusion_coverage_map benchmarks.tests.test_confusion_native_answers
python -m benchmarks.tests.test_pilot_mutations --cookbook-root "$COOKBOOK_ROOT"
```
