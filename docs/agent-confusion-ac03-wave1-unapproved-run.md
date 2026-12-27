# AC03 wave 1 — unapproved investigation run (run 000005)

Status: **UNAPPROVED INVESTIGATION.** The pilot suite was a draft
(`provenance.json: frozen: false`), AC01 calibration and AC02
reviewer freeze never happened, and spend was operator-approved
for this investigation only. Nothing here is qualified evidence
of Hashmarks benefit or harm.

Runs 000001–000004 are preserved as failed infrastructure
evidence (OpenCode v1→v2 flag/export incompatibilities, fixed
in the runtime port). Run 000005 is the first run in which all
12 trials reached oracle grading.

The following figures were recorded for revision 1. The underlying
receipts were unavailable for this review. Keep those conclusions
separate from the revised draft and rubric.

## Run identity

- Suite: `agent-confusion-pilot-v1` (draft), campaign
  `fa794c19f1916f3408b8bee31a16a97303ee9ed2049d2cb5e02e911f69bbef24`,
  run `000005`, root `.benchmark-runs/agent-confusion-pilot-v1/`
- Agent `opencode-native`. The operator retains the provider and model identifiers.
- Conditions: `none` vs `hashmarks`, one replicate per task
- Admission: `prepare --new` 12/12, `preflight` 12/12 READY
- The operator reported a clean Hashmarks checkout at `c1826244`.

## Outcomes (assigned denominator, 12/12)

| Task | Bare | Hashmarks | Paired delta |
| --- | --- | --- | --- |
| change_impact-00 | PASS | PASS | 0 |
| code_owners-00 | FAIL | FAIL | 0 |
| declarations-00 | FAIL | FAIL | 0 |
| freshness-00 | FAIL | FAIL | 0 |
| negative_bounds-00 | FAIL | FAIL | 0 |
| verification-00 | FAIL | FAIL | 0 |

Success rate 1/6 in both arms. Zero gains, zero regressions.
Hashmarks was invoked in **1 of 6** assisted trials
(`code_owners-00`, still FAIL; return unobserved). The other
five assisted trials had no observed invocation. All six remain
in the assigned comparison.

Report: `agents-cookbook-benchmark-report` v23, campaign
qualification `QUALIFIED` (complete, 12/12, no invalid
outcomes). Pilot score: `agents-cookbook-agent-confusion-pilot.v1`,
expected 12, observed 12.

## Availability study (unqualified — one reason)

`evalshot.native-availability-study.v2`: all 12 traces
`COMPLETE_MCP_TELEMETRY`, voluntary adoption 1 invoked / 5
not invoked / 0 unknown. `study_measurement_qualified` is
**false solely** because the draft pilot experiment declares no
`subject_exposure_contract`, so no admitted-server catalog proof
was recorded (`admitted-server-catalog-unproven`). The table records trial statuses. Semantic gradeability and
matched exposure require separate evidence.

## Confusion report

`evalshot.agent-confusion.v1`: 12 observable traces, one
`redundant_exploration` signal (unadjudicated), zero confirmed
events (no adjudications supplied — none exist). Ten categories require additional evidence joins. No confusion rate
can be claimed from this run.

## Disposition

- No evidence of benefit or harm; the pilot cannot distinguish
  "Hashmarks does not help" from "Hashmarks was not used".
- Five of six bare trials recorded FAIL. Low observed adoption alone
  cannot identify the cause of those outcomes.
- Next steps remain gated: AC01 calibration, AC02 freeze,
  catalog-proof contract, then wave 2 (3 paired observations
  per case) only if a revised design addresses adoption
  (e.g. tasks where the assisted evidence is needed to reach
  the answer, without forcing Hashmarks use).
