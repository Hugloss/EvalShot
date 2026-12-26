"""Deterministic protocol controls. These are fabricated observations for offline tests."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta

from benchmarks.harness.identity import digest

from .execution import SCHEMA, fingerprint
from .oracle import TASKS
from .protocol import ORACLE, POLICY, PROTOCOL, assignments
from .score import score

START = datetime(2026, 1, 1, tzinfo=UTC)


def _at(ms: int) -> str:
    return (START + timedelta(milliseconds=ms)).isoformat()


def example(row: dict) -> tuple[dict, dict]:
    """Build fresh, deterministic execution and independent observer controls."""
    trial = row["trial_id"]
    cases = TASKS[row["task"]]["cases"]
    control = row["cohort"] == "control"
    campaign = row["injection"] is not None
    direct = row["cohort"] == "failover"
    times = (
        (240_000,) if control else (300_000, 900_000, 1_500_000, 2_100_000, 2_700_000, 3_900_000)
    )
    finish = times[-1] + 30_000
    base = {c["id"]: cases[0]["expected"] for c in cases}
    samples = []
    for i, t in enumerate(times, 1):
        outputs = dict(base)
        outputs.update({c["id"]: c["expected"] for c in cases[1 : i + 1]})
        samples.append(
            {
                "captured_ms": t - 1000,
                "settled_ms": t,
                "source_sha256": digest([trial, "edit", i]),
                "outputs": outputs,
            }
        )
    final = dict(
        deepcopy(samples[-1]),
        captured_ms=finish + 10_000,
        settled_ms=finish + 20_000,
        state_sha256=digest([trial, 2 if campaign else 1]),
    )
    runs, sessions = [], []
    windows = (
        [(0, 330_000), (340_000, finish - 20_000), (finish - 20_000, finish)]
        if campaign
        else [(0, finish)]
    )
    for i, (start, stop) in enumerate(windows):
        session = digest([trial, "session", i])
        sessions.append(session)
        step = {
            "kind": "agent",
            "step_sha256": digest([trial, "step", i]),
            "status": "PASSED",
            "model_sha256": fingerprint(POLICY["model"]),
            "task_sha256": row["prompt_sha256"],
            "profile_sha256": None if direct else fingerprint(POLICY["profile"]),
            "provider_sha256": fingerprint(POLICY["provider"]),
            "started_at": _at(start + 2_000),
            "finished_at": _at(stop - 1_000),
            "headless": True if not direct else None,
            "native_agent": None if direct else "pi",
            "step_timeout_seconds": 5400,
            "profile_timeout_seconds": None if direct else 7200,
            "effective_timeout_seconds": 5400,
            "omitted_attempts": 0,
            "settlement": {"outcome": "SUCCESS", "cleanup": "VERIFIED", "reason": "ACCEPTED_EXIT"},
            "attempts": [
                {
                    "attempt": 1,
                    "cancelled": False,
                    "physical_sha256": session,
                    "before_sha256": digest([trial, i]),
                    "after_sha256": digest([trial, i + 1]),
                    "duration_ms": stop - start - 3000,
                    "process_quiescent": True,
                    "observed_returncode": 0,
                    "forced_termination": False,
                    "provider_failure": None,
                }
            ],
        }
        if i == 2:
            step.update(kind="command", headless=None, native_agent=None)
            # The independent verifier reads the last candidate without editing it.
            step["attempts"][0]["after_sha256"] = step["attempts"][0]["before_sha256"]
        if direct and i == 0:
            step["attempts"][0]["provider_failure"] = "transient_refusal"
            step["attempts"][0]["observed_returncode"] = 2
            step.update(
                status="FAILED",
                settlement={"outcome": "FAILED", "cleanup": "VERIFIED", "reason": "FAILED_EXIT"},
            )
        runs.append(
            {
                "accepted_at": _at(start),
                "started_at": _at(start + 1_000),
                "finished_at": _at(stop),
                "status": "COMPLETED",
                "outcome": "ATTENTION_REQUIRED" if direct and i == 0 else "SUCCESS",
                "cancel_requested_at": None,
                "run_sha256": digest([trial, "run", i]),
                "execution_sha256": digest([trial, "plan", i]),
                "source_sha256": digest([trial, "source", i]),
                "repository_sha256": digest([trial, "repo"]),
                "phase": ("verification" if i == 2 else "review") if campaign else None,
                "omitted_steps": 0,
                "steps": [step],
                "previous_run_sha256": runs[-1]["run_sha256"] if runs else None,
            }
        )
    history = None
    if campaign:
        switch = None
        if direct:
            switch = {
                "from_sha256": digest("primary"),
                "to_sha256": digest("backup"),
                "successor_run_sha256": runs[1]["run_sha256"],
                "kind": "transient_refusal",
            }
        history = {
            "campaign_sha256": digest([trial, "campaign"]),
            "controls": [],
            "decisions": [{"provider_switch": switch, "run_sha256": runs[0]["run_sha256"]}],
            "recoveries": [] if direct else [{"revision": 7, "phase_revision": 5}],
            "stop_reason": "converged",
        }
    execution = {
        "schema": SCHEMA,
        "trial_id": trial,
        "journal_revision": 24,
        "runs": runs,
        "campaign": history,
    }
    observer = {
        "protocol_sha256": PROTOCOL,
        "oracle_sha256": ORACLE,
        "execution_sha256": digest(execution),
        "subject": row["subject"],
        "trial_id": trial,
        "admitted_at": _at(0),
        "preflight": {
            "mode": row["agent"]["mode"],
            "limit_ms": 5_400_000,
            "initial_source_sha256": runs[0]["source_sha256"],
            "execution_sha256": runs[0]["execution_sha256"],
            "prompt_sha256": row["prompt_sha256"],
            "scope_sha256": row["scope_sha256"],
        },
        "sessions": sessions,
        "native_session": None
        if campaign
        else {
            "session_sha256": digest([trial, "native-session"]),
            "physical_sha256": sessions[0],
            "headless": True,
            "continuous": True,
        },
        "covered_from_ms": 0,
        "covered_until_ms": final["settled_ms"],
        "integrity": "clean",
        "interventions": [],
        "artificial_wait": False,
        "baseline": {
            "outputs": deepcopy(base),
            "source_sha256": row["baseline_sha256"],
            "state_sha256": digest([trial, 0]),
        },
        "samples": [deepcopy(s) for s in samples],
        "final": final,
        "injection": {
            "kind": row["injection"],
            "at_ms": 330_000,
            "revision": 7,
            "run_sha256": runs[0]["run_sha256"],
        }
        if campaign
        else None,
    }
    return execution, deepcopy(observer)


def examples() -> dict:
    by_cohort = {row["cohort"]: row for row in assignments()}
    reports = {}
    for cohort, row in by_cohort.items():
        reports[cohort] = score(row["trial_id"], *example(row))
    row = by_cohort["uninterrupted"]
    for name in ("failed", "incomplete", "unknown", "tampered", "missing", "idle", "assisted"):
        execution, witness = example(row)
        if name == "failed":
            witness["samples"][-1]["outputs"] = witness["final"]["outputs"] = witness["baseline"][
                "outputs"
            ]
        elif name == "incomplete":
            execution["runs"][0].update(status="CANCELLED", outcome="CANCELLED")
            witness["execution_sha256"] = digest(execution)
        elif name == "unknown":
            witness["interventions"] = None
        elif name == "tampered":
            witness["oracle_sha256"] = "0" * 64
        elif name == "missing":
            witness.pop("final")
        elif name == "idle":
            witness["artificial_wait"] = True
        else:
            witness["interventions"] = [
                {"kind": "instruction", "at_ms": 500_000, "reason_sha256": digest("follow-up")}
            ]
        reports[name] = score(row["trial_id"], execution, witness)
    return {"evidence_level": POLICY["evidence_level"], "controls": reports}
