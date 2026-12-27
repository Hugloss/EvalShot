# Independent case review · revision 5

Two reviewers approved all six case digests. The public file records
opaque reviewer IDs, decisions, checks and return digests. The custodian
retains the original requests, snapshots, private returns and session
receipts separately. Do not copy return text or keys into this guide.

## Review performed

The custodian staged separate commit-only workspaces for both reviewers
and verified their source and workspace digests. Read-only native
inspection ran with networking disabled and only the relevant checkout
mounted alongside system tools. The first-pass packets contained all
task-local observations or the ownership fixture and native declaration
search output. OpenCode 2.6.7 transported the packets to Muse Ember 1.1
Free and DeepSeek V4.1 Flash Free in separate sessions. No repository,
other review, answer key or trial results were mounted for inference.
The two models received opposite case orders. Four session exports
confirmed the model IDs, zero tool calls and matching final responses.

The custodian locked both first passes before either private comparison.
Five first-pass answers agreed. One reviewer revised its interpretation
of the freshness question after distinguishing a missing change signal
from positive validation. The original disagreement and both decisions
remain recorded. Each reviewer saw only its own first response, the
independent acceptance criteria and the offline control evidence.
All twelve final decisions approved ambiguity, feasibility, answer
isolation and oracle correctness. No campaign outcome was supplied.

## Future revisions

Create a new experiment revision and fresh review pins for any changed
contract. Retain the prior decisions with their original digests.
The following preparation commands apply to a pending revision only.

## Prepare a private handoff

From the repository root, choose an existing private parent outside the
checkout and a new destination. Preparation can fetch pinned Git sources
on a cache miss. An optional `--cache DIR` selects a separate trusted mirror
cache. No reviewer, model, subject tool or grading command runs here.

```sh
suite=benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1
./benchmark oracle-review --suite "$suite"
./benchmark oracle-review --suite "$suite" --prepare "$private_parent/review-1"
./benchmark oracle-review-check --suite "$suite"
```

Give each independent reviewer a separate fresh copy of the pending
`case-NN` directories only. Each contains a `request.json` and a commit-only
`workspace/` with the same verified patch or fixture used at trial admission.
The custodian must isolate the reviewer from network access, caches, other
workspaces, prior results and the evaluator. A directory cannot enforce
host isolation. The automated owner reviewer (`--execute`) cannot provide
these approvals.

## Review and retain decisions

1. Have each reviewer derive an answer and supporting evidence independently,
   using native tools without the Hashmarks service. Preserve a dated private
   return per case with the reviewer ID, task, case and workspace digests,
   uncertainties, proposed alternatives and checks for answer leakage.
2. Lock the first pass before comparing it privately with the oracle. Each
   reviewer must assess the acceptance criteria and controls independently
   of trial outcomes. Check missing or extra claims, plausible wrong causes,
   unsupported success and ordering. For edits check file scope, equivalent
   formatting and partial repairs. For ownership distinguish a valid ambiguous
   answer from an underspecified question or an omitted field.
3. Retain the original return and final decision privately. Verify the reviewer's
   independence, the workspace snapshot and the binding to the original request.
   Record only the following fields per return in the task's `reviews` array
   in [qualification/oracle-reviews.json](qualification/oracle-reviews.json).

| Field | Required value |
| --- | --- |
| `reviewer` | Stable opaque ID starting with an ASCII letter or digit. Letters, digits, dots, underscores and hyphens are allowed. IDs are compared case-insensitively. |
| `task_digest`, `case_digest` | Exact pins from the request |
| `blinded` | Boolean `true` for an independently blinded first pass |
| `checks` | Boolean fields `ambiguity`, `feasibility`, `answer_isolation` and `oracle`. True means the check passed. |
| `decision` | `approve` only with all four checks passed, otherwise `revise` or `reject` |
| `return_sha256` | Lowercase SHA-256 of the retained private per-case return including the final decision |

The task digest covers the canonical task, including repository, fixture
and mutation pins. The case digest also binds the experiment and, for
command tasks, the bytes of `cases.json` and `oracle.py`. The JSON oracle's
expected object is already part of its task. Never copy a private response
or expected answer into the public record. The harness checks identities,
digests and decisions. It cannot authenticate a person or prove blinding.

## Check reviews and freeze separately

`./benchmark oracle-review-check --suite "$suite" --require-complete`
requires two independent approvals on every case. A request to revise or
reject blocks the case regardless of the number of approvals. Preserve the
decision, document the replacement or correction and review the new revision.

Keep the draft unapproved until the independent reviews, AC01 calibration,
oracle controls and isolation checks are complete. Record a freeze in a new
commit with `status` set to `frozen`, `frozen` set to true and
`oracle_review_sha256` matching the check's `review_sha256`. Campaign admission
also requires `admission` set to `approved` and an empty `gates_pending`
in [provenance.json](provenance.json). Clear gates only with supporting
evidence, including separate operator authorization for model spend.
Review completion alone grants no permission to run AC03.
