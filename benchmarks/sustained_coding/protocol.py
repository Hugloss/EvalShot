"""Define a closed replay population. This module has no launch capability."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path

from benchmarks.harness.identity import definition_id, digest, execution_id

from . import oracle
from .oracle import CONTROL, TASKS, check_ids

POLICY = json.loads(Path(__file__).with_name("pilot.json").read_text(encoding="utf-8"))
ORACLE = digest(
    {
        "checks": TASKS,
        "implementation": hashlib.sha256(Path(oracle.__file__).read_bytes()).hexdigest(),
    }
)
SCORER = digest(
    {
        name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ("execution.py", "protocol.py", "score.py")
    }
)
PROTOCOL = digest({"policy": POLICY, "oracle": ORACLE, "scorer": SCORER})


def public_task(task_id: str) -> dict:
    task = TASKS[task_id]
    return {key: deepcopy(task[key]) for key in ("prompt", "write_roots", "fixture")}


def _assignment(task_id: str, cohort: str, replicate: int, arm: str, ordinal: int) -> dict:
    task = public_task(task_id)
    settings = POLICY["cohorts"]["uninterrupted" if cohort == "control" else cohort]
    subject = {
        "repository": POLICY["subject"],
        "revision": POLICY["arms"][arm],
        "tree": POLICY["trees"][arm],
        "dirty": False,
    }
    agent = {k: POLICY[k] for k in ("profile", "provider", "model", "skill")}
    agent["mode"] = settings["mode"]
    definition = definition_id(
        experiment={"protocol_sha256": PROTOCOL},
        task=task,
        condition={"arm": arm, "cohort": cohort, **settings},
        trial=ordinal,
        replicate_id=replicate,
    )
    trial = execution_id(
        definition=definition,
        subject_identity=subject,
        agent_identity=agent,
        oracle_identity={"sha256": ORACLE},
        harness_identity={"observer": POLICY["observer"]},
        environment_identity={"name": POLICY["environment"]},
        mutation_identity=None,
    )
    return {
        "definition_id": definition,
        "trial_id": trial,
        "arm": arm,
        "task": task_id,
        "replicate": replicate,
        "ordinal": ordinal,
        "cohort": cohort,
        "subject": subject,
        "agent": agent,
        "injection": settings["injection"],
        "prompt_sha256": hashlib.sha256(task["prompt"].encode()).hexdigest(),
        "scope_sha256": digest(task["write_roots"]),
        "baseline_sha256": digest(task["fixture"]),
    }


def assignments() -> list[dict]:
    """Pair arms within a task and replicate. Never drop an unsupported arm."""
    if (
        POLICY["live_authorized"] is not False
        or POLICY["maximum_spend_usd"] != 0
        or POLICY["evidence_level"] != "SCENARIO_ONLY"
    ):
        raise ValueError("this protocol is restricted to offline replay")
    tasks = POLICY["tasks"]
    if (
        len(set(tasks)) != 3
        or set(tasks) | {CONTROL} != set(TASKS)
        or CONTROL != POLICY["control"]
        or CONTROL in tasks
        or any(len(check_ids(t)) <= POLICY["minimum_distinct_gains"] for t in tasks)
    ):
        raise ValueError("invalid pilot population")
    cells = [(CONTROL, "control", 1)]
    for cohort in POLICY["cohorts"]:
        pairs = [(task, cohort, r) for r in POLICY["replicate_ids"] for task in tasks]
        if len(set(pairs)) != POLICY["planned_trials_per_arm_per_cohort"]:
            raise ValueError("invalid replicate plan")
        cells.extend(pairs)
    rows: list[dict] = []
    for i, (task, cohort, replicate) in enumerate(cells):
        arms = ("baseline", "candidate") if i % 2 == 0 else ("candidate", "baseline")
        for arm in arms:
            rows.append(_assignment(task, cohort, replicate, arm, len(rows) + 1))
    if (
        len(rows) != POLICY["maximum_trials"]
        or len(rows) * POLICY["trial_limit_ms"] > POLICY["maximum_total_ms"]
    ):
        raise ValueError("pilot exceeds frozen budget")
    return rows


def plan() -> dict:
    return {
        "protocol_sha256": PROTOCOL,
        "oracle_sha256": ORACLE,
        "scorer_sha256": SCORER,
        "policy": deepcopy(POLICY),
        "assignments": assignments(),
    }
