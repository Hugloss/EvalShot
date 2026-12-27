# Agent-confusion pilot v1 — DRAFT, NOT FROZEN

> **Do not run AC03 from this suite yet.** This is a draft assembly for
> reviewer inspection. Admission is pending: two independent reviewer
> approvals, AC01 blinded calibration, and AC03 operator approval for
> model spend. See `provenance.json` (`status: draft-unapproved`,
> `frozen: false`) and `REVIEW.md`.

## Draft revision 4

Revision 4 requires [independent case reviews](REVIEW.md) before campaign
admission. All six [review records](qualification/oracle-reviews.json)
start pending. The prompts, source pins, mutations, fixture, oracles and
scoring are unchanged from [revision 3](https://github.com/Hugloss/EvalShot/tree/4c23b9da57d64f8c72f0b616138c9994508f94a7/benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1).
Use `oracle-review --suite PATH` for current status. The new
`--prepare DIR` option stages private reviewer workspaces without inference.

## Earlier drafts

[Revision 2](https://github.com/Hugloss/EvalShot/tree/a31d6f25406f62b634503b33868c62dee69a2092/benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1)
depended on a source that is no longer publicly reproducible.
Revision 3 replaces only that case with `multidomain-v2/code_owners-02`.
The public Hashmarks snapshot contains multiple declarations of the
same symbol, so the ownership question cannot be resolved from one
name hit. The bare arm sees the same source. Tool use is optional and
the frozen expected-json oracle remains independent. The substitution
requires fresh case review and new assignments for both arms.

The [original draft](https://github.com/Hugloss/EvalShot/tree/4175a96ee3af8bdc96d021d063463b6acbd07c30/benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1)
and its investigation keep their original interpretation. Each revision
requires fresh definitions, admission and results. The source suites
are unchanged. See [pilot selection](../../../../docs/agent-confusion-ac02-pilot-selection.md).

| Task | Source | Ambiguity pattern |
| --- | --- | --- |
| `freshness-00` | behavioral-v4 / headroom-v2 | cached hit after unsignaled rewrite (fresh vs. stale) |
| `declarations-00` | behavioral-v4 / headroom-v2 | two runtime declarations; retain both provider identities |
| `verification-00` | behavioral-v4 / headroom-v2 | wrong verification target |
| `change_impact-00` | behavioral-v4 / headroom-v2 | bounded edit at owning core; downstream surfaces in dependency order |
| `negative_bounds-00` | behavioral-v4 | negative/easy control: uniqueness not established under a narrow limit |
| `code_owners-02` | multidomain-v2 | ambiguous ownership; non-authoritative hint |

Each task selects commit-only history to exclude later Git objects.
The host must separately isolate the evaluator, network and workspace.
The source and revised task digests are recorded in `provenance.json`.
Both edits now state the permitted transformation explicitly.
The revision 2 edit oracle compares the complete parsed Python module
with the expected syntax tree without executing candidate code. This
accepts formatting, comment and quote differences and rejects a
comment-only change, dead code or another definition. This narrow
structural check applies only to these two prescribed edits.

The command oracle retains headroom-v2 answer handling. Four expected
answers come from headroom-v2 and one from behavioral-v4. The sixth
case uses the existing expected-json oracle. The pilot score projects
the canonical report. Its revision 2 output includes a diagnostic
[confusion report](../../../../docs/agent-confusion-rubric-v3.md) for the
same selected definitions. This addition leaves task grades and scoring
identity unchanged. Neither score nor tooling grants approval.

The plan alternates the starting arm by task. It requires the existing
Hashmarks tool catalog probe at admission. Tool use remains voluntary.
Keep every assigned trial in the availability study, including
non-invokers. A server probe cannot establish host delivery.

Draft conditions: one replicate each for `none` and `hashmarks` on
`opencode-native` (12 trials). AC03 wave 2 expands `replicate_ids`
through an experiment version bump, not a silent edit.

Known coverage gaps (from the selection doc): indexed-vs-discovered
state and wrapper-vs-canonical-owner are not covered by these six;
reserves are named there.
