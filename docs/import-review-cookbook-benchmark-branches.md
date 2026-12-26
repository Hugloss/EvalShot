# Import review of historical agentsCookbook benchmark branches

**Keep the archive and skip the cherry-picks.** All 17 branch names in the
2026-12-26 rescue review match pull requests merged into agentsCookbook
before [extraction](https://github.com/Hugloss/agentsCookbook/commit/40be826e6883d819ee6cf5c10946c793f0ef0f5f).
Two PRs used `fix/trace_tool`, bringing the total to 18.

## Why the branches looked unmerged

A squash merge records the resulting files under a new commit. None of the
18 PR heads is an ancestor of the cookbook extraction revision `40be826`.
All 18 squash commits are ancestors, and each has the same Git tree ID as
its PR head. That confirms the files matched exactly at each merge.

| agentsCookbook branch | Merged PR | PR head | Squash commit |
| --- | --- | --- | --- |
| `feat/benchmark-agent-matrix-v2` | [#69](https://github.com/Hugloss/agentsCookbook/pull/69) | `83295880` | `fded1cfe` |
| `fix/native-opencode-mcp-authority` | [#70](https://github.com/Hugloss/agentsCookbook/pull/70) | `2ccd8349` | `da28315c` |
| `feat/benchmark-campaign-ergonomics` | [#73](https://github.com/Hugloss/agentsCookbook/pull/73) | `303f3ff3` | `fc045779` |
| `benchmark/probe-mcp-startup-stderr` | [#99](https://github.com/Hugloss/agentsCookbook/pull/99) | `bd90648e` | `6ad48f14` |
| `benchmark/require-explicit-agent` | [#100](https://github.com/Hugloss/agentsCookbook/pull/100) | `d4e51252` | `0609f56a` |
| `benchmark/broader-benchmarks` | [#101](https://github.com/Hugloss/agentsCookbook/pull/101) | `59bacfb1` | `844dfa06` |
| `benchmark/hashmarks-behavioral-capabilities` | [#102](https://github.com/Hugloss/agentsCookbook/pull/102) | `94f60490` | `f3f659a1` |
| `benchmark/repair-heldout-v1-localization-oracle` | [#106](https://github.com/Hugloss/agentsCookbook/pull/106) | `db9232e4` | `7cc03a97` |
| `benchmark/anti-flake-foundation` | [#107](https://github.com/Hugloss/agentsCookbook/pull/107) | `3719eb91` | `0b42cb33` |
| `benchmark/oracle-review-runner` | [#109](https://github.com/Hugloss/agentsCookbook/pull/109) | `4c6980e1` | `d6193237` |
| `benchmark/qualify-heldout-v1-oracle` | [#113](https://github.com/Hugloss/agentsCookbook/pull/113) | `12dbf6cf` | `5500dc59` |
| `benchmark/live-task-matrix` | [#114](https://github.com/Hugloss/agentsCookbook/pull/114) | `d0d1a550` | `9e0a43f6` |
| `benchmark/live-semantic-attribution` | [#116](https://github.com/Hugloss/agentsCookbook/pull/116) | `37694e57` | `5701e47e` |
| `fix/benchmark-durable-resume` | [#117](https://github.com/Hugloss/agentsCookbook/pull/117) | `50b97e39` | `408f7677` |
| `fix/escalate-unstable-heldout-oracles` | [#153](https://github.com/Hugloss/agentsCookbook/pull/153) | `9783e6c5` | `720f1e70` |
| `fix/mcp_startup` | [#191](https://github.com/Hugloss/agentsCookbook/pull/191) | `7827ce46` | `11d89fbb` |
| `fix/trace_tool` | [#193](https://github.com/Hugloss/agentsCookbook/pull/193) | `426e9128` | `e45031d8` |
| `fix/trace_tool` | [#195](https://github.com/Hugloss/agentsCookbook/pull/195) | `cdd69ecd` | `51e4d9e4` |

## What reached EvalShot

[EvalShot #1](https://github.com/Hugloss/EvalShot/pull/1) imported selected
files from `40be826` into a separate Git history in
[`352b6e9`](https://github.com/Hugloss/EvalShot/commit/352b6e9550459842bf03d243f26075fdb68bb24f).
[agentsCookbook #256](https://github.com/Hugloss/agentsCookbook/pull/256)
then removed those files from the cookbook.

For example, the [heldout oracle reviews](../benchmarks/suites/repository-intelligence/heldout-v1/qualification/oracle-reviews.json)
and [trace and tool probe tests](../benchmarks/tests/test_trace_and_tool_probe.py)
both matched the cookbook source at import. At the
[reviewed EvalShot revision](https://github.com/Hugloss/EvalShot/tree/1264af48c7807fa1ba5ac32fabb8af080ad6f62f),
the oracle review file still matched, while the tests had changed.

## Limits of the archive evidence

The original review reported first-commit conflicts on all 17 trial
cherry-picks onto `1264af4`, plus a locally verified Git bundle and a
per-branch manifest. Neither artifact was available for this comparison.
Conflicts alone cannot establish which changes are missing. Branch names
alone cannot establish whether a local tip includes unpublished work.

Before discarding a local copy, verify a durable backup and compare each
archived tip with its corresponding PR head, using both PRs for
`fix/trace_tool`. Investigate any extra changes against the
[current evaluation owners](architecture/evaluation-ownership.md).
Follow the [migration guidance](migration.md) and give any changed frozen
suite or oracle a new revision.
