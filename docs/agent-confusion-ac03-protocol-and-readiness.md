# AC03 — Matched native-vs-Hashmarks pilot: V0 protocol and readiness

See the [revision 5 disposition](agent-confusion-ac03-wave1.md) for the
completed local comparison and the separate hosted interruption.

This is the historical V0 proposal. See the [corrected admission
audit](agent-confusion-ac03-admission-audit.md) and [unqualified
investigation](agent-confusion-ac03-wave1-unapproved-run.md).
[Revision 5](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/README.md)
freezes the cases and wave-1 order after AC01 calibration and independent
reviews. The authorized budget is free-only for 12 assignments, with no paid
fallback. A live launch still needs fresh runtime checks and isolation
of workspaces, model access and evaluator answers. The V0 host observations
below remain historical.

Base: branch `ac02/pilot-inventory-selection` at `0ca08ad`
(AC01 `695cbf6`, AC02 `0ca08ad`). Draft suite:
`benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/`.

## 1. Wave 1 (12 executions)

- Six frozen tasks × two conditions (`none`, `hashmarks`) on
  `opencode-native`, one replicate each (`replicate_id: 1`).
- Interleave order is frozen before the run: tasks in experiment
  order; for even-indexed tasks run `none` first, for odd-indexed
  tasks run `hashmarks` first. No adaptive reordering, no retries of
  scored results.
- Equal tool access except Hashmarks; Hashmarks use is voluntary.
  No benchmark-specific routing, no forced Hashmarks calls, no
  answer leakage. Native tools always available.
- Pin and record: effective source (EvalShot + Hashmarks commits),
  model/provider/agent, host config SHA-256, budgets, and the
  `.env` file used (from the suite's `.env.example`).
- Two-core budget: at most two concurrent trials regardless of
  machine capacity (this machine reports 22 cores — the limit is a
  campaign rule, not a machine default).

## 2. Wave 2 (only after a wave-1 disposition)

- Three paired observations per case, one model. Expand
  `replicate_ids` to `[1, 2, 3]` via an experiment version bump in a
  new commit — never by editing the frozen wave-1 experiment.
- A second model only within the operator-approved budget.
- Wave-1 disposition records: all 12 receipts sealed, availability
  study built for the selected conditions, confusion report built,
  and a sampled adjudication set recorded. Host/config failure is a
  stop, not a retry of scored results. Negative and null findings
  are acceptable dispositions.

## 3. Readiness audit (2026-12-26, this machine)

| Check | Result |
| --- | --- |
| `./benchmark validate-suite --suite …/agent-confusion-pilot-v1` | OK — 6 tasks, 12 trials, 2 agents, 2 subjects |
| `./benchmark plan --suite …/agent-confusion-pilot-v1` | OK — 12 definitions (6 tasks × 2 conditions) |
| `./benchmark check --agent opencode-native --env-file /tmp/opencode/ac03.env` | **NOT READY** — both pairs: `native OpenCode config could not be resolved` |
| Hashmarks source | The operator reported a clean checkout at `c1826244`. Confirm the full pin before admission. |
| `opencode` / `codex` executables | Present (`opencode v2.6.7`) |
| Existing run artifacts (`.runs`, `.benchmark-runs`) | None — no real traces available for AC01 calibration here |
| `preflight` / `campaign-audit` | Not run: draft suite is unapproved and host config is unresolved |

The later audit traced the config failure to CLI incompatibility.
The operator owns native configuration and authentication.
`codex-native` cannot be checked against the pilot suite as drafted
(no codex conditions), so the agent choice must be frozen before
readiness is re-audited.

## 4. Measurement (reuse existing owners)

- **Denominator:** `evalshot.native-availability-study.v2` assigned
  denominator, including valid non-invokers. Separate exposure,
  start, return, interpretation and outcome. The invoked-only
  subset is descriptive, never causal.
- **Correctness:** the single gate `report._semantic_success`;
  ungradeable outcomes stay unknown. Host failures
  (`terminal_failure_cause`, `trace_state`) stay separate from
  semantic failures.
- **Confusion:** [rubric revision 3](agent-confusion-rubric-v3.md) signals plus blinded
  adjudication; unconfirmed signals are not confusion rates.
  First correct observable conclusion only when ordered evidence
  establishes it.
- **Costs:** tool calls, repeated reads, tokens/bytes/time per
  verified outcome; unknown costs stay explicit, never zero.
- **Root-cause attribution:** discovery, presentation,
  missing/incorrect evidence, agent interpretation, no marginal
  utility, economic cost. Record per-task paired transitions,
  headroom, uncertainty, and easy-task regressions.

## 5. Original V0 gates before inference (historical)

1. AC01: blinded dual-review calibration recorded (needs real
   traces and two independent reviewers — neither exists here yet).
2. AC02 requires two independent approvals per case and a freeze
   bound to the reviewed evidence in a new commit. Follow the
   [pilot review procedure](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/REVIEW.md).
3. Operator: explicit model-spend approval + approved budget for
   wave 1 (and wave 2 scope).
4. Host: native config resolving an explicit build model;
   `./benchmark check` READY and `./benchmark preflight` passing
   for every wave-1 condition.
5. Hashmarks subject pin confirmed (commit + clean tree).

## 6. Verification performed (V0)

```sh
./benchmark validate-suite --suite benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1
# tasks=6, trials=12
./benchmark plan --suite benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1
# 12 definitions
./benchmark check --suite benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1 \
  --agent opencode-native --env-file /tmp/opencode/ac03.env
# opencode-native + bare: FAILED: native OpenCode config could not be resolved
# opencode-native + hashmarks: FAILED: native OpenCode config could not be resolved
# benchmark runtime: NOT READY
```

No model calls, no suite or oracle changes in this phase.
