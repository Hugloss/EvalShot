"""Descriptive readback for caller-review v1, with separate paired controls.

The ordinary assistance report assumes a bare control. Here each comparison
has its own candidate attempts, including the comparison to a previous build.
The caller supplies planned definitions and independently verified observations.
This projection neither authenticates receipts nor admits an experiment.
"""

from __future__ import annotations

import hashlib
import itertools
import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import KW_ONLY, dataclass
from typing import Any

from benchmarks.harness.model import TrialStatus


SCHEMA = "evalshot.caller-pairs.v1"
_AXES = (("CLI", "MCP"), ("cold", "warm"), ("low", "high"), ("bare", "baseline"))
_REPEATS = (85101, 85102)
_ABSENT = ("UNLAUNCHED", "MISSING")
_STATUSES = tuple(s.value for s in TrialStatus) + ("FAILED", "UNAVAILABLE", *_ABSENT)
_USE = ("unknown", "bare", "used", "non_use", "failed", "unavailable")
_COUNTS = ("input_tokens", "output_tokens", "worker_requests", "tool_errors",
           "wire_bytes", "estimated_tokens")
_TIMES = ("setup_ms", "edit_ms", "first_use_ms", "later_work_ms", "elapsed_ms")
_FLAGS = ("false_confirmations", "unsupported_absence", "qualified_uncertainty")
_KINDS = ("direct", "unknown-receiver", "callback", "dynamic", "decoy", "stale")
Location = tuple[str, int, str]


@dataclass(frozen=True)
class CallerSlot:
    split: str
    case: str
    interface: str
    cache: str
    effort: str
    comparator: str
    replicate_id: int
    arm: str
    definition_id: str


@dataclass(frozen=True)
class LocationEvidence:
    """Independent expected and observed (path, line, kind) annotations."""

    expected: tuple[Location, ...]
    observed: tuple[Location, ...]


@dataclass(frozen=True, kw_only=True)
class CallerDiagnostics:
    exact: LocationEvidence | None = None
    possible: LocationEvidence | None = None
    false_confirmations: int | None = None
    unsupported_absence: int | None = None
    qualified_uncertainty: int | None = None
    semantic_parity: bool | None = None


@dataclass(frozen=True)
class CallerObservation:
    """One verified attempt. Omit unverified measurements, including partial usage.

    Token counts span all turns, definitions and follow-ups, with cached input
    counted once. Worker requests include failed calls and help, excluding setup.
    PASS/FAIL require a gradeable decision. The use state is separate from it.
    """

    slot: CallerSlot
    trial_id: str | None
    status: str
    _: KW_ONLY
    use: str = "unknown"
    input_tokens: int | None = None
    output_tokens: int | None = None
    worker_requests: int | None = None
    tool_errors: int | None = None
    setup_ms: int | float | None = None
    edit_ms: int | float | None = None
    first_use_ms: int | float | None = None
    later_work_ms: int | float | None = None
    elapsed_ms: int | float | None = None
    wire_bytes: int | None = None
    estimated_tokens: int | None = None
    diagnostics: CallerDiagnostics | None = None

    @property
    def gradeable(self) -> bool:
        return self.status in ("PASS", "FAIL")

    @property
    def tokens(self) -> int | None:
        if self.input_tokens is None or self.output_tokens is None:
            return None
        return self.input_tokens + self.output_tokens

    @property
    def followups(self) -> int | None:
        return None if self.worker_requests is None else max(0, self.worker_requests - 1)


def arm_order(case: str, interface: str, cache: str, effort: str, comparator: str,
              replicate_id: int) -> tuple[str, str]:
    """The order is fixed across splits. Assignment IDs still bind the split."""
    key = "|".join(("caller-851-v1", case, interface, cache, effort, comparator))
    first = hashlib.sha256(key.encode()).digest()[0] % 2
    if first ^ _REPEATS.index(replicate_id):
        return "candidate", comparator
    return comparator, "candidate"


def _identity(value: str | None) -> bool:
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _schedule(slots: list[CallerSlot]) -> dict[tuple[str, ...], list[CallerSlot]]:
    groups = defaultdict(list)
    cases = defaultdict(set)
    definitions = set()
    for slot in slots:
        axes = slot.interface, slot.cache, slot.effort, slot.comparator
        if (slot.split not in ("public", "private") or not isinstance(slot.case, str)
                or not slot.case.strip() or "|" in slot.case
                or type(slot.replicate_id) is not int
                or any(item not in choices for item, choices in zip(axes, _AXES))):
            raise ValueError("invalid caller assignment")
        if not _identity(slot.definition_id) or slot.definition_id in definitions:
            raise ValueError("invalid or duplicate caller definition")
        definitions.add(slot.definition_id)
        cases[slot.split].add(slot.case)
        groups[slot.split, *axes].append(slot)
    if not groups:
        raise ValueError("empty caller schedule")
    for split, labels in cases.items():
        for axes in itertools.product(*_AXES):
            group = groups[split, *axes]
            if len(group) != 4 * len(labels) or {s.case for s in group[::4]} != labels:
                raise ValueError("incomplete caller schedule")
            for i in range(0, len(group), 4):
                case = group[i].case
                order = [(case, rep, arm) for rep in _REPEATS
                         for arm in arm_order(case, *axes, rep)]
                if [(s.case, s.replicate_id, s.arm) for s in group[i:i+4]] != order:
                    raise ValueError("caller assignment order or arm mismatch")
    return groups


def _validate(row: CallerObservation) -> None:
    if row.status not in _STATUSES or row.use not in _USE:
        raise ValueError("unknown caller outcome or use classification")
    if row.status in _ABSENT:
        # A launched slot can have a known ID despite a missing bundle.
        if (row.trial_id is not None and (row.status == "UNLAUNCHED" or not _identity(row.trial_id))
                or row != CallerObservation(row.slot, row.trial_id, row.status)):
            raise ValueError("absent attempt carries observations")
        return
    if not _identity(row.trial_id):
        raise ValueError("invalid caller trial identity")
    if row.use != "unknown" and (row.slot.arm == "bare") != (row.use == "bare"):
        raise ValueError("inconsistent bare control use classification")
    if row.use == "non_use" and not row.gradeable:
        raise ValueError("unverified voluntary non-use")
    for name in (*_COUNTS, *_TIMES):
        value = getattr(row, name)
        if value is None:
            continue
        if type(value) is int and 0 <= value < 2**63:
            continue
        if name in _TIMES and type(value) is float and math.isfinite(value) and 0 <= value < 2**63:
            continue
        raise ValueError(f"invalid caller measurement {name}")
    if row.worker_requests is not None and (
        (row.worker_requests == 0 and row.use in ("used", "failed"))
        or (row.tool_errors is not None and row.tool_errors > row.worker_requests)
    ):
        raise ValueError("inconsistent caller request counts")
    d = row.diagnostics
    if d is not None:
        if not row.gradeable or not isinstance(d, CallerDiagnostics):
            raise ValueError("ungradeable caller annotations")
        for field in _FLAGS:
            value = getattr(d, field)
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"invalid caller count {field}")
        if d.semantic_parity is not None and type(d.semantic_parity) is not bool:
            raise ValueError("invalid semantic parity")


def _locations(records: list[LocationEvidence]) -> dict[str, Any]:
    counts = {key: Counter() for key in ("true", "missed", "spurious")}
    for record in records:
        if not isinstance(record, LocationEvidence):
            raise ValueError("invalid location evidence")
        for items in (record.expected, record.observed):
            if any(not isinstance(path, str) or not path or type(line) is not int
                   or line <= 0 or kind not in _KINDS for path, line, kind in items):
                raise ValueError("invalid caller location")
            if len({(path, line) for path, line, _ in items}) != len(set(items)):
                raise ValueError("conflicting kinds at one caller location")
        expected, observed = set(record.expected), set(record.observed)
        counts["true"].update(kind for _, _, kind in expected & observed)
        counts["missed"].update(kind for _, _, kind in expected - observed)
        counts["spurious"].update(kind for _, _, kind in observed - expected)
    return {
        "reviewed": len(records),
        **{key: values.total() if records else None for key, values in counts.items()},
        "by_kind": {key: dict(values) for key, values in counts.items()},
    }


def _total(rows, field):
    values = [value for row in rows if (value := getattr(row, field)) is not None]
    return {"observed": len(values), "sum": sum(values) if values else None}


def _arm(rows: list[CallerObservation]) -> dict[str, Any]:
    status = Counter(row.status for row in rows)
    use = Counter(row.use for row in rows)
    gradeable = status["PASS"] + status["FAIL"]
    reviews = [row.diagnostics for row in rows if row.diagnostics is not None]
    return {
        "scheduled": len(rows),
        "status": {key: status[key] for key in _STATUSES},
        "use": {key: use[key] for key in _USE},
        "correct": status["PASS"], "gradeable": gradeable,
        "unknown_decisions": len(rows) - gradeable,
        "correct_per_scheduled": status["PASS"] / len(rows),
        "correct_per_gradeable": status["PASS"] / gradeable if gradeable else None,
        "measurements": {name: _total(rows, name)
                         for name in (*_COUNTS, *_TIMES, "tokens", "followups")},
        "diagnostics": {
            **{name: _total(reviews, name) for name in (*_FLAGS, "semantic_parity")},
            **{name: _locations([v for d in reviews if (v := getattr(d, name)) is not None])
               for name in ("exact", "possible")},
        },
    }


Pair = tuple[CallerObservation, CallerObservation]


def _cost(pairs: list[Pair], field: str) -> dict[str, Any]:
    measured = [(x, y) for a, b in pairs
                if (x := getattr(a, field)) is not None and (y := getattr(b, field)) is not None]
    base = sum(x for x, _ in measured)
    candidate = sum(y for _, y in measured)
    return {
        "matched": len(measured),
        "zero_denominators": sum(x == 0 for x, _ in measured),
        "comparator": base if measured else None,
        "candidate": candidate if measured else None,
        "difference": candidate - base if measured else None,
        "savings": 1 - candidate / base if base else None,
    }


def _paired(pairs: list[Pair]) -> dict[str, Any]:
    valid = [(a, b) for a, b in pairs if a.gradeable and b.gradeable]
    wins = sum(a.status == "FAIL" and b.status == "PASS" for a, b in valid)
    losses = sum(a.status == "PASS" and b.status == "FAIL" for a, b in valid)
    return {
        "scheduled": len(pairs), "gradeable": len(valid),
        "candidate_only_correct": wins, "comparator_only_correct": losses,
        "accuracy_difference": (wins - losses) / len(valid) if valid else None,
        "tokens": _cost(valid, "tokens"), "followups": _cost(valid, "followups"),
        "elapsed_ms": _cost(valid, "elapsed_ms"), "setup_ms": _cost(valid, "setup_ms"),
    }


def _stratum(slots: list[CallerSlot], rows: dict[str, CallerObservation]) -> dict[str, Any]:
    first = slots[0]
    arms = {arm: [rows[s.definition_id] for s in slots if s.arm == arm]
            for arm in (first.comparator, "candidate")}
    pairs = list(zip(arms[first.comparator], arms["candidate"], strict=True))
    cases = sorted({s.case for s in slots})
    repeats = []
    for a, b in pairs:
        item = _paired([(a, b)])
        repeats.append({
            "case": a.slot.case, "replicate_id": a.slot.replicate_id,
            "comparator_status": a.status, "candidate_status": b.status,
            "accuracy_difference": item["accuracy_difference"],
            "tokens_difference": item["tokens"]["difference"],
            "followups_difference": item["followups"]["difference"],
            **{f"{name}_difference": _cost([(a, b)], name)["difference"]
               if item["gradeable"] else None for name in _TIMES},
        })
    return {
        "split": first.split, "interface": first.interface, "cache": first.cache,
        "effort": first.effort, "comparator": first.comparator, "cases": len(cases),
        "arms": {arm: _arm(records) for arm, records in arms.items()},
        "paired": _paired(pairs), "repeats": repeats,
        "leave_one_case_out": [
            {"omitted": case, **_paired([(a, b) for a, b in pairs if a.slot.case != case])}
            for case in cases
        ],
    }


def caller_pair_report(
    slots: Iterable[CallerSlot], observations: Iterable[CallerObservation] = (),
    *, unlaunched: bool = False,
) -> dict[str, Any]:
    """Read verified assignments. Unobserved slots default to missing.

    Use unlaunched=True exclusively for a known zero-attempt schedule.
    No savings threshold or launch decision is inferred from matched subsets.
    """
    plan = list(slots)
    groups = _schedule(plan)
    by_definition = {s.definition_id: s for s in plan}
    rows = {}
    seen = set()
    if type(unlaunched) is not bool:
        raise ValueError("invalid unlaunched flag")
    for row in observations:
        if unlaunched:
            raise ValueError("unlaunched schedule cannot include observations")
        key = row.slot.definition_id
        if type(row.slot.replicate_id) is not int or by_definition.get(key) != row.slot or key in rows:
            raise ValueError("unassigned, mismatched or duplicate caller observation")
        _validate(row)
        if row.trial_id is not None:
            if row.trial_id in seen:
                raise ValueError("reused caller trial")
            seen.add(row.trial_id)
        rows[key] = row
    for key, slot in by_definition.items():
        if key not in rows:
            rows[key] = CallerObservation(slot, None, "UNLAUNCHED" if unlaunched else "MISSING")
    return {
        "schema": SCHEMA, "claim_scope": "descriptive-only",
        "scheduled": len(plan), "receipts": sum(r.status not in _ABSENT for r in rows.values()),
        "strata": [_stratum(group, rows) for _, group in sorted(groups.items())],
    }
