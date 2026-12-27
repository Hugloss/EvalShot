# AC06 — Separate Hashmarks benefit from Ruff, model and host effects: V0 design

Status: **Design only. No execution.** AC06 is blocked on a stable
matched pilot (AC03) and qualified AC04/AC05 cases. This document
freezes the comparison *design* so the execution phase needs no
mid-campaign inventions. Base: branch `ac06/comparison-design` at
`53231ee`.

## 1. The Ruff problem: Ruff is not a subject

Subjects in this harness (`hashmarks`, `enola`, `none`) are
repository-intelligence tools exposed through MCP adapters with
source identity (`HASHMARKS_BENCH_SOURCE`, executable SHA-256).
Ruff has no such adapter. Its only harness role today is the
Agent Economics P12 debt probe, which consumes Ruff JSON through
the bounded subprocess primitive and binds analyzer/config/source
identities.

Therefore the four arms are defined asymmetrically, and the
asymmetry is recorded rather than hidden:

| Arm | Definition | Identity recorded |
| --- | --- | --- |
| A — native | Subject `none`, no Ruff on the trial PATH | Agent/host config SHA-256 |
| B — native+Ruff | Subject `none`, pinned Ruff executable available as a native CLI | Ruff version + executable SHA-256 + config presence in the target repo |
| C — native+Hashmarks | Existing `hashmarks` subject adapter, same Ruff restrictions as A | `HASHMARKS_BENCH_SOURCE` commit + clean tree + executable SHA-256 |
| D — native+Ruff+Hashmarks | Both B and C | Both identities |

Ruff use is voluntary. A shell-call count cannot identify Ruff.
Require independent evidence of executable identity and invocation.
Removing a directory from PATH alone cannot prove unavailability
through absolute paths or other launchers. Keep the affected
contrast blocked until the host can demonstrate these conditions.
A↔C and B↔D isolate Hashmarks exposure; A↔B and C↔D isolate
Ruff availability. Conditioning on actual invocation is
descriptive only; causal contrasts use the assigned denominator.

## 2. Ruff applicability by family (mark non-applicable explicitly)

| Family | Ruff applicability | Rationale |
| --- | --- | --- |
| MOD (Python edits) | applicable | Lint/format feedback can change edit outcomes |
| VERIFY (Python) | applicable | Test/verification selection is lint-adjacent only when Python |
| UNDER/FLOW/ARCH (Python read-only) | diagnostic only | Availability may affect navigation; no edit to lint |
| TypeScript / non-Python targets | **non-applicable** | Ruff is Python-only; B/D arms are not run, recorded as blocked cells, not zeros |

Local check: `ruff 0.16.8` at `~/.local/bin/ruff`. The execution
phase must pin the exact executable (path + SHA-256 + version) and
record whether the target repository ships its own `ruff.toml` /
`pyproject` Ruff config; a config or version change makes the
baseline incomparable, following the P12 debt-baseline rule.

## 3. Models

- At least two eligible model revisions, same suite, settings and
  budgets; reported **per model**, never as a pooled winner.
- Model identity comes from runtime observation (native config /
  executed-model evidence), not from the config claim.
- Eligibility is decided at execution time by `./benchmark check`
  for the frozen agent conditions. The [updated audit](agent-confusion-ac03-admission-audit.md)
  records a draft configuration only.

## 4. Host eligibility (no fake adapters)

| Host | Adapter in repo | Local binary | Status |
| --- | --- | --- | --- |
| OpenCode | `opencode-native` | `opencode v2.6.7` | **blocked** pending fresh admission for the frozen suite |
| Codex | `codex` / `codex_native` | `codex` present | unproven — no Codex conditions in the draft pilot; needs a condition freeze + `check` |
| Pi | none | `pi` present | **blocked** — no EvalShot adapter; do not invent one |
| Claude Code | none | not present | **blocked** |
| Code Mode | none | — | **blocked** |

Host-system comparisons (same suite/model/settings across eligible
hosts) are a different claim from pure model comparison and are
reported separately. Unsupported hosts stay blocked cells with
reasons, never estimated.

## 5. Presentation study (separate, versioned)

Initial packet vs. explicit full/structured delivery, only where
the subject supports both disclosure modes (Hashmarks
`task_evidence` already distinguishes `initial` from `full` in
trace diagnostics). Observe separately: catalog, native output,
actually submitted model request **only if independently
captured**, and result interpretation. Unknown request inclusion
stays `UNKNOWN`. Do not change `first_look`/`post_change`
matching to fit a host.

## 6. Economics and controls

- Per assigned trial and per verified success (`_semantic_success`
  gate); exposure overhead (catalog/availability) separated from
  actual return cost; token/byte/latency unknowns stay explicit.
- Mismatch controls reuse existing owners: `preflight`,
  `campaign-audit`, availability-study qualification, and
  condition/subject identity checks. A Ruff version, Hashmarks
  source, model or host mismatch makes the comparison
  incomparable, not silently pooled.
- Missing usage, missing tool presence, and unobservable
  invocation are recorded as `UNKNOWN`, never as zero use.

## 7. Freeze checklist before execution

1. AC03 pilot disposition (stable matched pilot).
2. AC04/AC05 qualified cases (at least one family batch each).
3. Ruff pin recorded (executable SHA-256, version, config rule)
   and Ruff-applicability table signed off per family.
4. Host eligibility re-audited with `./benchmark check` for every
   frozen condition; agent/model choices frozen in the experiment.
5. Operator budget approval for the factorial (4 arms × cases ×
   replicates × models).

## 8. Verification performed (design phase)

```sh
grep -rni ruff benchmarks/ docs/ pyproject.toml   # only P12 debt probe
ls benchmarks/adapters/                            # codex, opencode-native, oh-goon, subjects
ruff --version; which pi claude codex opencode      # ruff 0.16.8; pi + codex present; claude absent
```

No model calls, no suite, oracle or task changes in this phase.
