# Import review: unmerged agentsCookbook benchmark branches

Reviewed 2026-12-26. Seventeen local agentsCookbook branches (tips
2026-09-25 → 2026-10-07) were unmerged when their remote counterparts were
deleted and `agentsCookbook` removed the benchmark tree in #256
(`d4fbff1`, 2026-10-18: move benchmark ownership to EvalShot).

## Verdict: do not cherry-pick these branches into EvalShot

- EvalShot history is separate from agentsCookbook (root `6170ae0`); the
  #256 import copied files, so branch merges have no merge-base. Only
  per-commit transplants are possible.
- Every branch was test-transplanted onto EvalShot `main` (`1264af4`);
  all conflicted on the first commit. EvalShot `main` already contains
  evolved versions of the same files (e.g.
  `benchmarks/suites/repository-intelligence/heldout-v1/qualification/oracle-reviews.json`,
  `benchmarks/tests/test_trace_and_tool_probe.py`).
- The branches are stale October snapshots of a harness that moved on in
  both repositories. Porting them would regress current suites/oracles.

## Branches reviewed (all preserved in a verified git bundle)

`benchmark/anti-flake-foundation`, `benchmark/broader-benchmarks`,
`benchmark/hashmarks-behavioral-capabilities`,
`benchmark/live-semantic-attribution`, `benchmark/live-task-matrix`,
`benchmark/oracle-review-runner`, `benchmark/probe-mcp-startup-stderr`,
`benchmark/qualify-heldout-v1-oracle`,
`benchmark/repair-heldout-v1-localization-oracle`,
`benchmark/require-explicit-agent`, `feat/benchmark-agent-matrix-v2`,
`feat/benchmark-campaign-ergonomics`, `fix/benchmark-durable-resume`,
`fix/escalate-unstable-heldout-oracles`, `fix/mcp_startup`,
`fix/native-opencode-mcp-authority`, `fix/trace_tool`.

Bundle (17 refs, complete history, `git bundle verify` OK) and a
per-branch manifest were produced locally during the review. The local
agentsCookbook branches were left intact pending a durable copy of the
bundle.

## If any idea is revived

Re-implement it as a new, small change against current EvalShot
`benchmarks/` / `scripts/agent_economics/` owners, with a frozen-suite
revision bump where applicable — do not transplant the October commits.
