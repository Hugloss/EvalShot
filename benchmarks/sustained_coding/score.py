"""Replay a frozen exercise using separately retained execution and verifier evidence."""

from __future__ import annotations

import math
from collections import Counter
from datetime import datetime
from typing import Any

from benchmarks.harness.identity import digest, score_projection_id

from .execution import fingerprint, inspect_execution, require_digest, timestamp
from .oracle import check_ids, grade
from .protocol import ORACLE, POLICY, PROTOCOL, SCORER, assignments


class Rejection(Exception):
    def __init__(self, status: str, reason: str):
        self.status, self.reason = status, reason


def require(condition: bool, reason: str, status: str = "CONTAMINATED") -> None:
    if not condition:
        raise Rejection(status, reason)


def offset(value: int) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("invalid elapsed time")
    return value


def elapsed_ms(at: str, start: datetime) -> float:
    return (timestamp(at) - start).total_seconds() * 1000


def _single_attempt(step: dict) -> dict:
    require(len(step["attempts"]) == 1, "expected one physical attempt", "UNVERIFIED")
    attempt = step["attempts"][0]
    require(offset(attempt["attempt"]) == 1, "unverified retries", "UNVERIFIED")
    return attempt


def _accepted_attempt(step: dict) -> dict:
    """A successful Step label alone cannot establish a successful process exit."""
    attempt = _single_attempt(step)
    require(
        step["status"] == "PASSED"
        and step["settlement"]["outcome"] == "SUCCESS"
        and step["settlement"]["reason"] == "ACCEPTED_EXIT"
        and attempt["provider_failure"] is None
        and offset(attempt["observed_returncode"]) == 0,
        "unconfirmed successful exit",
        "INCOMPLETE",
    )
    return attempt


def _interruption(row: dict, execution: dict, observer: dict, start: datetime) -> dict | None:
    """Return the one permitted failed agent Step, if this was a provider switch."""
    runs, history = execution["runs"], execution["campaign"]
    require(history is not None and len(runs) > 1, "missing campaign evidence", "UNVERIFIED")
    require(
        history["stop_reason"] == "converged" and runs[-1]["phase"] == "verification",
        "unsettled campaign",
        "INCOMPLETE",
    )
    switches = [d for d in history["decisions"] if d["provider_switch"]]
    recoveries = history["recoveries"]
    injection = observer["injection"]
    index = [r["run_sha256"] for r in runs[:-1]].index(injection["run_sha256"])
    prior, successor = runs[index : index + 2]
    for run in (prior, successor):
        require(
            any(s["kind"] == "agent" for s in run["steps"]),
            "interruption requires agent work on both sides",
            "UNVERIFIED",
        )
    require(
        elapsed_ms(prior["finished_at"], start)
        <= offset(injection["at_ms"])
        <= elapsed_ms(successor["accepted_at"], start),
        "injection outside transition",
    )
    if row["cohort"] == "recovery":
        require(len(recoveries) == 1 and not switches, "wrong recovery cohort", "UNVERIFIED")
        transition = recoveries[0]
        require(
            0
            < offset(transition["phase_revision"])
            < offset(transition["revision"])
            <= execution["journal_revision"]
            and transition["revision"] == injection["revision"],
            "unbound controller transfer",
        )
        return None
    else:
        require(len(switches) == 1 and not recoveries, "wrong switch cohort", "UNVERIFIED")
        (choice,) = switches
        switch = choice["provider_switch"]
        require(
            choice["run_sha256"] == prior["run_sha256"]
            and switch["successor_run_sha256"] == successor["run_sha256"]
            and prior["phase"] == successor["phase"]
            and require_digest(switch["from_sha256"]) != require_digest(switch["to_sha256"])
            and switch["kind"] in {"transient_refusal", "pre_send_unavailable"},
            "unbound provider change",
        )
        refused = prior["steps"][0]
        attempt = _single_attempt(refused)
        # Oh-Goon's eligible provider refusal is a failed first agent Step with exit 2.
        require(
            prior["outcome"] == "ATTENTION_REQUIRED"
            and refused["kind"] == "agent"
            and refused["status"] == "FAILED"
            and refused["settlement"]["outcome"] == "FAILED"
            and refused["settlement"]["reason"] == "FAILED_EXIT"
            and offset(attempt["observed_returncode"]) == 2
            and attempt["provider_failure"] == switch["kind"]
            and successor["outcome"] == "SUCCESS",
            "missing eligible refusal",
        )
        return refused


def _session(row: dict, execution: dict, observer: dict, end: int) -> tuple[float, float]:
    """The uninterrupted cohort needs one recorded native execution and host coverage."""
    runs, campaign = execution["runs"], execution["campaign"]
    start = timestamp(runs[0]["accepted_at"])
    preflight = observer["preflight"]
    require(
        preflight["mode"] == row["agent"]["mode"]
        and preflight["prompt_sha256"] == row["prompt_sha256"]
        and preflight["scope_sha256"] == row["scope_sha256"],
        "changed admission",
    )
    require(
        offset(preflight["limit_ms"]) == POLICY["trial_limit_ms"],
        "unconfirmed trial budget",
        "UNVERIFIED",
    )
    require(observer["admitted_at"] == runs[0]["accepted_at"], "wrong clock origin")
    require(
        preflight["execution_sha256"] == runs[0]["execution_sha256"]
        and preflight["initial_source_sha256"] == require_digest(runs[0]["source_sha256"]),
        "wrong initial execution or source",
    )
    if campaign is not None:
        if campaign["controls"]:
            raise Rejection("INTERVENED", "recorded operator control")
        require(not campaign.get("supervision_stop_revision"), "supervision stopped", "INCOMPLETE")
    # Fleet workspace state and the observer's file manifest have distinct
    # digests. Join the former through every attempt, including failed ones.
    initial_state = state = require_digest(observer["baseline"]["state_sha256"])
    previous = 0.0
    physical = []
    for run in runs:
        require(
            require_digest(run["repository_sha256"]) == runs[0]["repository_sha256"],
            "repository changed",
        )
        require(
            run["finished_at"] is not None
            and run["status"] == "COMPLETED"
            and not run["cancel_requested_at"],
            "interrupted run",
            "INCOMPLETE",
        )
        accepted = elapsed_ms(run["accepted_at"], start)
        finished = elapsed_ms(run["finished_at"], start)
        require(
            previous <= accepted <= elapsed_ms(run["started_at"], start) <= finished <= end,
            "inconsistent run times",
        )
        previous = finished
        require(
            offset(run["omitted_steps"]) == 0 and bool(run["steps"]),
            "partial step history",
            "UNVERIFIED",
        )
        for step in run["steps"]:
            require(
                offset(step["omitted_attempts"]) == 0
                and step["settlement"]["cleanup"] == "VERIFIED",
                "unverified attempt history or cleanup",
                "UNVERIFIED",
            )
            if step["kind"] == "agent":
                require(bool(step["attempts"]), "missing physical agent attempt", "UNVERIFIED")
            for attempt in step["attempts"]:
                physical.append(require_digest(attempt["physical_sha256"]))
                require(
                    attempt["cancelled"] is False
                    and attempt["forced_termination"] is False
                    and attempt["process_quiescent"] is True,
                    "unsettled process",
                    "INCOMPLETE",
                )
                require(
                    require_digest(attempt["before_sha256"]) == state, "workspace discontinuity"
                )
                state = require_digest(attempt["after_sha256"])
    require(
        len(physical) == len(set(physical)) and physical == observer["sessions"],
        "inconsistent physical history",
        "UNVERIFIED",
    )
    require(
        elapsed_ms(runs[-1]["finished_at"], start) <= offset(observer["final"]["captured_ms"]),
        "final capture before execution finished",
    )
    require(runs[-1]["outcome"] == "SUCCESS", "unsuccessful execution", "FAILED")
    require(state == require_digest(observer["final"]["state_sha256"]), "unbound final workspace")
    require(state != initial_state, "no observed edit", "FAILED")

    if row["cohort"] in ("recovery", "failover"):
        refusal = _interruption(row, execution, observer, start)
        for step in runs[-1]["steps"]:
            require(step["kind"] == "command", "missing final verifier", "INCOMPLETE")
            attempt = _accepted_attempt(step)
            require(
                attempt["before_sha256"] == attempt["after_sha256"], "verifier changed workspace"
            )
        for r in runs[:-1]:
            for s in r["steps"]:
                if s["kind"] == "agent":
                    require(
                        s["native_agent"] == ("pi" if row["cohort"] == "recovery" else None)
                        and s["model_sha256"] == fingerprint(POLICY["model"]),
                        "campaign mode changed",
                    )
                    if s is not refusal:
                        require(r["outcome"] == "SUCCESS", "unsuccessful agent run", "FAILED")
                        _accepted_attempt(s)
        return 0.0, previous

    require(
        campaign is None and len(runs) == 1 and runs[0]["phase"] is None,
        "campaign cannot establish one session",
        "UNVERIFIED",
    )
    run = runs[0]
    agents = [s for s in run["steps"] if s["kind"] == "agent"]
    require(
        len(run["steps"]) == len(agents) == 1 and len(observer["sessions"]) == 1,
        "single agent session not established",
        "UNVERIFIED",
    )
    step = agents[0]
    witness = observer.get("native_session")
    require(
        isinstance(witness, dict)
        and witness.get("continuous") is True
        and witness.get("headless") is True
        and witness.get("physical_sha256") == observer["sessions"][0]
        and require_digest(witness["session_sha256"]) != observer["sessions"][0],
        "host did not confirm one continuous native session",
        "UNVERIFIED",
    )
    require(
        step["native_agent"] == "pi" and step["headless"] is True,
        "unverified headless mode",
        "UNVERIFIED",
    )
    require(
        step["task_sha256"] == row["prompt_sha256"]
        and step["profile_sha256"] == fingerprint(POLICY["profile"])
        and step["provider_sha256"] == fingerprint(POLICY["provider"])
        and step["model_sha256"] == fingerprint(POLICY["model"]),
        "agent input drift",
    )
    attempt = _accepted_attempt(step)
    begin, finish = elapsed_ms(step["started_at"], start), elapsed_ms(step["finished_at"], start)
    require(
        elapsed_ms(run["started_at"], start) <= begin < finish <= previous,
        "invalid step chronology",
    )
    require(
        0 < offset(attempt["duration_ms"]) <= finish - begin + 1
        and attempt["duration_ms"]
        >= observer["samples"][-1]["settled_ms"] - observer["samples"][0]["captured_ms"],
        "insufficient physical session",
        "UNVERIFIED",
    )
    limits = [
        step[k]
        for k in ("step_timeout_seconds", "profile_timeout_seconds", "effective_timeout_seconds")
    ]
    require(
        all(type(v) in (float, int) and math.isfinite(v) and v > 0 for v in limits),
        "missing launch limits",
        "UNVERIFIED",
    )
    require(limits[-1] == min(limits[:-1]), "contradictory time limit")
    require(
        limits[-1] * 1000 >= POLICY["trial_limit_ms"], "shorter effective step limit", "UNVERIFIED"
    )
    require(finish - begin <= limits[-1] * 1000, "execution exceeded time limit")
    return begin, finish


def _timeline(row: dict, observer: dict, begin: float, finish: float, end: int) -> dict:
    task = row["task"]
    checks = check_ids(task)

    def observe(sample: dict) -> frozenset[str]:
        outputs = sample["outputs"]
        if isinstance(outputs, dict):
            require(set(checks) <= outputs.keys(), "missing observations", "MISSING_EVIDENCE")
        return grade(task, outputs)

    def capture_window(sample: dict) -> tuple[int, int]:
        captured = offset(sample["captured_ms"])
        settled = offset(sample["settled_ms"])
        require(captured <= settled, "inverted capture window")
        require(settled - captured <= POLICY["maximum_check_ms"], "late verifier", "UNVERIFIED")
        return captured, settled

    baseline = observer["baseline"]
    require(baseline["source_sha256"] == row["baseline_sha256"], "wrong starting source")
    initial = observe(baseline)
    require(initial == {checks[0]}, "baseline guard or negative controls changed")
    samples, final = observer["samples"], observer["final"]
    require(
        0 < len(samples) <= POLICY["maximum_captures"],
        "missing or excessive captures",
        "MISSING_EVIDENCE",
    )
    seen = {baseline["source_sha256"]: digest(baseline["outputs"])}
    previous, first, regressions = initial, {}, 0
    discarded: set[str] = set()
    last = -1
    for sample in samples:
        captured, settled = capture_window(sample)
        require(
            last < captured and begin <= captured and settled <= finish,
            "gain outside observed coding window",
        )
        last = settled
        candidate = require_digest(sample["source_sha256"])
        observed = observe(sample)
        signature = digest(sample["outputs"])
        require(seen.setdefault(candidate, signature) == signature, "conflicting candidate results")
        lost = previous - observed
        regressions += len(lost)
        discarded.update(lost)
        for check in lost:
            first.pop(check, None)
        for check in sorted(observed - initial - discarded):
            first.setdefault(check, (settled, candidate))
        previous = observed

    final_capture, _ = capture_window(final)
    require(finish <= final_capture, "premature final verification")
    require(
        final["source_sha256"] == samples[-1]["source_sha256"]
        and final["source_sha256"] != baseline["source_sha256"],
        "final source drift",
    )
    verified = observe(final)
    require(
        digest(final["outputs"]) == seen[final["source_sha256"]], "inconsistent final check outputs"
    )
    require(verified == set(checks), "independent final checks failed", "FAILED")
    retained = [
        {"check": k, "settled_ms": ms, "source_sha256": source}
        for k, (ms, source) in first.items()
        if k in verified
    ]
    times = sorted({g["settled_ms"] for g in retained})
    if not times:
        raise Rejection("VERIFIED_NOT_SUSTAINED", "no retained first passes")
    if row["injection"]:
        injection = observer["injection"]
        boundary = next(s["captured_ms"] for s in samples if s["captured_ms"] > times[0])
        require(
            injection["kind"] == row["injection"]
            and times[0] <= offset(injection["at_ms"]) < boundary,
            "injection outside first gain boundary",
        )
    else:
        require(observer["injection"] is None, "unexpected interruption", "UNVERIFIED")
    gaps = [b - a for a, b in zip([0, *times], [*times, end])]
    return {
        "gains": retained,
        "regressions": regressions,
        "first_ms": times[0],
        "last_ms": times[-1],
        "span_ms": times[-1] - times[0],
        "largest_gap_ms": max(gaps),
        "completion_ms": end,
        "final_source_sha256": final["source_sha256"],
    }


def _assess(row: dict, execution: dict, observer: dict) -> dict:
    cut = inspect_execution(execution)
    require(
        observer["protocol_sha256"] == PROTOCOL
        and observer["oracle_sha256"] == ORACLE
        and digest(observer["subject"]) == digest(row["subject"]),
        "frozen inputs changed",
    )
    require(
        cut["trial_id"] == row["trial_id"] == observer["trial_id"]
        and observer["execution_sha256"] == digest(execution),
        "wrong execution receipt",
    )
    require(observer["integrity"] == "clean", "source or verifier compromised")
    end = offset(observer["final"]["settled_ms"])
    require(end <= POLICY["trial_limit_ms"], "trial deadline", "INCOMPLETE")
    require(
        observer.get("covered_from_ms") is not None
        and observer.get("covered_until_ms") is not None
        and offset(observer["covered_from_ms"]) == 0
        and offset(observer["covered_until_ms"]) == end
        and observer.get("interventions") is not None,
        "intervention history unknown",
        "UNVERIFIED",
    )
    interventions = observer["interventions"]
    if not isinstance(interventions, list):
        raise TypeError("invalid intervention evidence")
    for event in interventions:
        require(
            offset(event["at_ms"]) <= end
            and event["kind"]
            in {
                "instruction",
                "approval",
                "manual_edit",
                "credential_repair",
                "restart",
                "retry",
            }
            and bool(require_digest(event["reason_sha256"])),
            "invalid intervention",
        )
    if interventions:
        return {
            "status": "INTERVENED",
            "interventions": [
                {key: event[key] for key in ("kind", "at_ms", "reason_sha256")}
                for event in interventions
            ],
        }
    require(observer["artificial_wait"] is False, "artificial waiting", "UNVERIFIED")
    begin, finish = _session(row, execution, observer, end)
    metrics = _timeline(row, observer, begin, finish, end)
    if row["cohort"] == "recovery":
        status = "RECOVERED"
    elif row["cohort"] == "failover":
        status = "SWITCHED"
    elif end < POLICY["minimum_span_ms"]:
        status = "EARLY_COMPLETION"
    elif (
        row["cohort"] == "uninterrupted"
        and len(metrics["gains"]) >= POLICY["minimum_distinct_gains"]
        and metrics["span_ms"] >= POLICY["minimum_span_ms"]
        and metrics["first_ms"] <= POLICY["first_gain_limit_ms"]
        and metrics["largest_gap_ms"] <= POLICY["maximum_gap_ms"]
    ):
        status = "SUSTAINED"
    else:
        status = "VERIFIED_NOT_SUSTAINED"
    return {"status": status, "interventions": [], **metrics}


def score(trial_id: str, execution: dict | None, observer: dict | None) -> dict[str, Any]:
    """Return one derived interpretation. Never change the retained receipts."""
    row = next((r for r in assignments() if r["trial_id"] == trial_id), None)
    if row is None:
        raise ValueError("unplanned trial")
    result = {
        "evidence_level": POLICY["evidence_level"],
        "protocol_sha256": PROTOCOL,
        "trial_id": trial_id,
        "cohort": row["cohort"],
        "task": row["task"],
        "arm": row["arm"],
        "replicate": row["replicate"],
    }
    if execution is None or observer is None:
        return {**result, "status": "MISSING_EVIDENCE"}
    try:
        detail = _assess(row, execution, observer)
    except Rejection as exc:
        detail = {"status": exc.status, "reason": exc.reason}
    except (KeyError, IndexError, StopIteration):
        detail = {"status": "MISSING_EVIDENCE"}
    except (AttributeError, TypeError, ValueError, OverflowError):
        detail = {"status": "INVALID"}
    interpretation = score_projection_id(
        execution_evidence=digest([execution, observer]),
        oracle_identity={"oracle_sha256": ORACLE, "scorer_sha256": SCORER},
        contract="evalshot.sustained-coding-score/v2",
    )
    return {
        **result,
        "score_id": interpretation,
        "execution_sha256": digest(execution),
        "observer_sha256": digest(observer),
        **detail,
    }


def report(records: list[dict]) -> dict:
    """Recompute every supplied trial and keep every planned slot, including missing pairs."""
    plan = {row["trial_id"]: row for row in assignments()}
    if not isinstance(records, list) or len(records) > len(plan):
        raise ValueError("invalid replay population")
    inputs = {}
    seen_runs = set()
    for record in records:
        key = require_digest(record["trial_id"])
        if key not in plan or key in inputs:
            raise ValueError("unexpected or repeated trial")
        execution = record.get("execution")
        if execution is not None:
            runs = inspect_execution(execution)["run_sha256s"]
            if seen_runs.intersection(runs):
                raise ValueError("reused execution")
            seen_runs.update(runs)
        inputs[key] = record
    results = [
        score(key, inputs.get(key, {}).get("execution"), inputs.get(key, {}).get("observer"))
        for key in plan
    ]
    cohorts = []
    for arm in POLICY["arms"]:
        for cohort in ("control", *POLICY["cohorts"]):
            rows = [r for r in results if r["cohort"] == cohort and r["arm"] == arm]
            counts = Counter(r["status"] for r in rows)
            supplied = [r for r in rows if r["trial_id"] in inputs]
            gaps = [r["largest_gap_ms"] for r in rows if "largest_gap_ms" in r]
            cohorts.append(
                {
                    "arm": arm,
                    "cohort": cohort,
                    "planned": len(rows),
                    "supplied": len(supplied),
                    "distinct_tasks_supplied": len({r["task"] for r in supplied}),
                    "statuses": dict(counts),
                    "largest_gap_ms": max(gaps, default=None),
                    "sustained_per_supplied": (
                        counts["SUSTAINED"] / len(supplied)
                        if supplied and cohort == "uninterrupted"
                        else None
                    ),
                }
            )
    return {
        "protocol_sha256": PROTOCOL,
        "evidence_level": POLICY["evidence_level"],
        "cohorts": cohorts,
        "trials": results,
    }
