# Frozen draft batch execution — 29 December 2026

First matched execution of `agent-confusion-draft-v1` (UNDER004 ×2,
FLOW006 ×1), frozen after two independent blinded approvals per
case (see `docs/agent-confusion-draft-review-2026-12-29.md`).
Development batch only — no family qualification follows.

## Admission

```sh
./benchmark oracle-review-check --suite ... --require-complete
# 3/3 approved, complete, frozen, admission_approved
./benchmark check --agent opencode-native     # READY
./benchmark prepare --new                     # 6/6 admitted, run 000001
./benchmark campaign-audit --run-id 000001    # ready_for_campaign: true
./benchmark preflight --run-id 000001         # 6/6 READY, muse-glimmer-1-5 on all
```

Campaign `729db363d88c2942117aa11b39dbaf4777785cef36ff222a702912b6472c339e`,
run `000001`, under `.benchmark-runs/agent-confusion-draft-2026-12-29/`
(local, ignored). Model observed as
`blv-direct-calls/muse-glimmer-1-5` on every assignment.

## Outcome

| Arm | Semantic successes / assigned |
| --- | ---: |
| native (bare) | 3/3 |
| native + Hashmarks available | 3/3 |

Paired transitions: 3 preserved, 0 gains, 0 regressions. Hashmarks
was **never invoked** (0/3 assisted trials; historical subject-use
qualification FAIL; host catalog inclusion `UNKNOWN`). Campaign
qualification: `NOT_QUALIFIED`.

Combined with the frozen pilot development check (6/6 both arms),
voluntary Hashmarks discovery is now **0/9** assisted trials on
this model, including on a 9-entry static-dependency answer that
bare native tools handled. The binding constraint is discovery /
presentation, not case difficulty at this model strength. No
discordant pairs exist, so no sample-size, interval, or effect
claim can be computed from either batch.

## Consequences

- #114: the three cases are frozen and executed; family
  qualification still needs a discriminating design (cases this
  model cannot solve bare, or a model that discovers the tool),
  plus confusion adjudication, which was not performed here.
- #115: untouched by this batch (read-only cases only).
- #116/#117: unchanged — no qualified family batch with headroom
  or invocation exists to build a factorial or held-out
  confirmation on.
