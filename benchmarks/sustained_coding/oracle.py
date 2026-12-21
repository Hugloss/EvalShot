"""Exact behavioral checks over evaluator-captured JSON. No candidate code runs here."""

from __future__ import annotations

import json
import math
from pathlib import Path

from benchmarks.harness.identity import canonical_json

CONTROL = "slug-control"


def _unique(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key in frozen coding tasks")
    return result


TASKS: dict[str, dict] = json.loads(
    Path(__file__).with_name("tasks.json").read_text(encoding="utf-8"),
    object_pairs_hook=_unique,
)


def _require_json(value: object, depth: int = 0) -> None:
    # The standard encoder silently accepts tuples and converts integer keys
    # to strings. Reject those before comparing canonical JSON bytes.
    if depth > 64:
        raise ValueError("coding observation exceeds JSON nesting limit")
    if type(value) is list:
        for item in value:
            _require_json(item, depth + 1)
    elif type(value) is dict:
        if any(type(key) is not str for key in value):
            raise ValueError("coding observation keys must be strings")
        for item in value.values():
            _require_json(item, depth + 1)
    elif type(value) is float:
        if not math.isfinite(value):
            raise ValueError("nonfinite coding observation")
    elif value is not None and type(value) not in (int, str, bool):
        raise ValueError("coding observation must be JSON")


def _freeze() -> dict[str, dict[str, bytes]]:
    """Keep evaluator answers independent of the mutable public handoff."""
    _require_json(TASKS)
    frozen: dict[str, dict[str, bytes]] = {}
    seen: set[str] = set()
    for task_id, task in TASKS.items():
        answers: dict[str, bytes] = {}
        for case in task["cases"]:
            key = case["id"]
            if type(key) is not str or not key or key in seen:
                raise ValueError("ambiguous coding check identity")
            seen.add(key)
            answers[key] = canonical_json(case["expected"])
        if not answers:
            raise ValueError("empty coding checks")
        frozen[task_id] = answers
    return frozen


_ANSWERS = _freeze()


def check_ids(task_id: str) -> tuple[str, ...]:
    """The first check protects the starting behavior. Others measure new behavior."""
    if type(task_id) is not str or task_id not in _ANSWERS:
        raise ValueError("unknown coding task")
    return tuple(_ANSWERS[task_id])


def grade(task_id: str, observed: dict) -> frozenset[str]:
    """Grade complete observations, preserving the difference between absent and wrong.

    Each key names a fixed evaluator case. Its value is the JSON returned for
    that input. A captured null is a wrong result. An omitted case is missing
    evidence. Candidate assertions about success have no grading authority.
    """
    required = check_ids(task_id)
    if type(observed) is not dict:
        raise ValueError("expected coding observations keyed by case ID")
    _require_json(observed)
    if set(required) != observed.keys():
        raise ValueError("missing or unexpected coding check observations")
    return frozenset(
        key for key in required if canonical_json(observed[key]) == _ANSWERS[task_id][key]
    )
