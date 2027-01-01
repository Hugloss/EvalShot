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
from dataclasses import KW_ONLY, asdict, dataclass
from typing import Any

from benchmarks.decision_replay.costs import comparison
from benchmarks.harness.model import TrialStatus


SCHEMA = "evalshot.caller-pairs.v1"
PAIRED_REVIEW_SCHEMA = "evalshot.paired-review.v2"
_ABSENT = ("UNLAUNCHED", "MISSING")
_STATUSES = tuple(s.value for s in TrialStatus) + ("FAILED", "UNAVAILABLE", *_ABSENT)
_USE = ("unknown", "bare", "used", "non_use", "failed", "unavailable")
_COUNTS = ("input_tokens", "output_tokens", "worker_requests", "tool_errors",
           "wire_bytes", "estimated_tokens")
_TIMES = ("setup_ms", "edit_ms", "first_use_ms", "later_work_ms", "elapsed_ms")
_FLAGS = ("false_confirmations", "unsupported_absence", "qualified_uncertainty")
_KINDS = ("direct", "unknown-receiver", "callback", "dynamic", "decoy", "stale")
Location = tuple[str, int, str]
TargetLocation = tuple[str, str, int, str]


def _label(value: object) -> bool:
    return type(value) is str and bool(value.strip()) and value == value.strip() and "|" not in value


@dataclass(frozen=True, kw_only=True)
class PairedReviewDesign:
    """Explicit, predeclared comparison grid; no project or case dependency.

    Each case has a distinct candidate attempt for every comparator and repeat.
    Even repeat counts alternate order, with a deterministic first orientation.
    This describes analysis of verified assignments, not runtime admission.
    """

    namespace: str
    splits: tuple[str, ...]
    interfaces: tuple[str, ...]
    caches: tuple[str, ...]
    efforts: tuple[str, ...]
    comparators: tuple[str, ...]
    replicate_ids: tuple[int, ...]
    candidate_arm: str
    bare_arm: str | None = None
    cases_by_split: tuple[tuple[str, tuple[str, ...]], ...] | None = None

    def __post_init__(self) -> None:
        labels = (self.splits, self.interfaces, self.caches, self.efforts, self.comparators)
        if (not _label(self.namespace) or not _label(self.candidate_arm)
                or any(type(axis) is not tuple or not axis or not all(_label(v) for v in axis)
                       or len(set(axis)) != len(axis) for axis in labels)
                or self.candidate_arm in self.comparators
                or self.bare_arm is not None and self.bare_arm not in self.comparators
                or type(self.replicate_ids) is not tuple or not self.replicate_ids
                or len(self.replicate_ids) % 2
                or any(type(v) is not int or v < 0 for v in self.replicate_ids)
                or len(set(self.replicate_ids)) != len(self.replicate_ids)):
            raise ValueError("invalid paired review design")
        if self.cases_by_split is not None:
            membership = self.cases_by_split
            if (type(membership) is not tuple
                    or any(type(entry) is not tuple or len(entry) != 2 or not _label(entry[0])
                           or type(entry[1]) is not tuple or not entry[1]
                           or any(not _label(case) for case in entry[1])
                           or len(set(entry[1])) != len(entry[1]) for entry in membership)
                    or {split for split, _ in membership} != set(self.splits)
                    or len(membership) != len(self.splits)):
                raise ValueError("invalid paired review case membership")

    @property
    def axes(self) -> tuple[tuple[str, ...], ...]:
        return self.interfaces, self.caches, self.efforts, self.comparators


_CALLER_V1 = PairedReviewDesign(
    namespace="caller-851-v1", splits=("public", "private"), interfaces=("CLI", "MCP"),
    caches=("cold", "warm"), efforts=("low", "high"), comparators=("bare", "baseline"),
    replicate_ids=(85101, 85102), candidate_arm="candidate", bare_arm="bare",
)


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


@dataclass(frozen=True)
class TargetLocationEvidence:
    """Independently annotated (target, path, line, kind) locations.

    A target is a stable evaluator-owned identifier, not a spelling inferred
    from the agent's answer. Two targets on the same line are distinct.
    """

    expected: tuple[TargetLocation, ...]
    observed: tuple[TargetLocation, ...]


@dataclass(frozen=True, kw_only=True)
class CallerDiagnostics:
    exact: LocationEvidence | TargetLocationEvidence | None = None
    possible: LocationEvidence | TargetLocationEvidence | None = None
    false_confirmations: int | None = None
    unsupported_absence: int | None = None
    qualified_uncertainty: int | None = None
    semantic_parity: bool | None = None
    # Independent evidence review, never inferred from a PASS or a tool call.
    supported_decision: bool | None = None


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
    cached_input_tokens: int | None = None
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
    return _ordered_arms(_CALLER_V1, case, (interface, cache, effort, comparator), replicate_id)


def paired_arm_order(design: PairedReviewDesign, case: str, interface: str, cache: str,
                     effort: str, comparator: str, replicate_id: int) -> tuple[str, str]:
    axes = interface, cache, effort, comparator
    if (type(design) is not PairedReviewDesign or not _label(case) or type(replicate_id) is not int
            or any(item not in choices for item, choices in zip(axes, design.axes))
            or replicate_id not in design.replicate_ids):
        raise ValueError("invalid paired review order inputs")
    return _ordered_arms(design, case, axes, replicate_id)


def _ordered_arms(design: PairedReviewDesign, case: str, axes: tuple[str, ...],
                  replicate_id: int) -> tuple[str, str]:
    key = "|".join((design.namespace, case, *axes))
    first = hashlib.sha256(key.encode()).digest()[0] % 2
    if first ^ (design.replicate_ids.index(replicate_id) % 2):
        return design.candidate_arm, axes[-1]
    return axes[-1], design.candidate_arm


def _identity(value: str | None) -> bool:
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _schedule(slots: list[CallerSlot], design: PairedReviewDesign, *,
              legacy: bool) -> dict[tuple[str, ...], list[CallerSlot]]:
    groups = defaultdict(list)
    cases = defaultdict(set)
    definitions = set()
    for slot in slots:
        axes = slot.interface, slot.cache, slot.effort, slot.comparator
        if (slot.split not in design.splits or not isinstance(slot.case, str)
                or not slot.case.strip() or "|" in slot.case
                or not legacy and not _label(slot.case)
                or type(slot.replicate_id) is not int
                or any(item not in choices for item, choices in zip(axes, design.axes))):
            raise ValueError("invalid caller assignment")
        if not _identity(slot.definition_id) or slot.definition_id in definitions:
            raise ValueError("invalid or duplicate caller definition")
        definitions.add(slot.definition_id)
        cases[slot.split].add(slot.case)
        groups[slot.split, *axes].append(slot)
    if not groups:
        raise ValueError("empty caller schedule")
    if not legacy and set(cases) != set(design.splits):
        raise ValueError("missing declared review split")
    membership = dict(design.cases_by_split or ())
    if not legacy and cases != {split: set(labels) for split, labels in membership.items()}:
        raise ValueError("review cases differ from declared membership")
    block = 2 * len(design.replicate_ids)
    for split, labels in cases.items():
        for axes in itertools.product(*design.axes):
            group = groups[split, *axes]
            if len(group) != block * len(labels) or {s.case for s in group[::block]} != labels:
                raise ValueError("incomplete caller schedule")
            if not legacy and tuple(s.case for s in group[::block]) != membership[split]:
                raise ValueError("review case order differs from declared membership")
            for i in range(0, len(group), block):
                case = group[i].case
                order = [(case, rep, arm) for rep in design.replicate_ids
                         for arm in _ordered_arms(design, case, axes, rep)]
                if [(s.case, s.replicate_id, s.arm) for s in group[i:i+block]] != order:
                    raise ValueError("caller assignment order or arm mismatch")
    return groups


def _validate(row: CallerObservation, design: PairedReviewDesign) -> None:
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
    if row.use != "unknown" and (row.slot.arm == design.bare_arm) != (row.use == "bare"):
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
    cached = row.cached_input_tokens
    if cached is not None and (type(cached) is not int or row.input_tokens is None
                               or not 0 <= cached <= row.input_tokens):
        raise ValueError("invalid cached input subset")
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
        if d.supported_decision is not None and (
            type(d.supported_decision) is not bool or d.supported_decision and row.status != "PASS"
        ):
            raise ValueError("invalid supported decision")


def _locations(records: list[LocationEvidence | TargetLocationEvidence], *,
               legacy: bool) -> dict[str, Any]:
    counts = {key: Counter() for key in ("true", "missed", "spurious")}
    targets = {key: Counter() for key in counts}
    for record in records:
        if not isinstance(record, LocationEvidence if legacy else TargetLocationEvidence):
            raise ValueError("invalid location evidence")
        for items in (record.expected, record.observed):
            if legacy and any(not isinstance(item, tuple) or len(item) != 3 for item in items):
                raise ValueError("invalid caller location")
            if not legacy and (type(items) is not tuple or any(
                    type(item) is not tuple or len(item) != 4 or not _label(item[0]) for item in items)):
                raise ValueError("invalid target-qualified location")
            if any(not isinstance(path, str) or not path or type(line) is not int
                   or line <= 0 or kind not in _KINDS for path, line, kind in
                   (item[-3:] for item in items)):
                raise ValueError("invalid caller location")
            if len({item[:-1] for item in items}) != len(set(items)):
                raise ValueError("conflicting kinds at one caller location")
        expected, observed = set(record.expected), set(record.observed)
        for key, items in (("true", expected & observed), ("missed", expected - observed),
                           ("spurious", observed - expected)):
            counts[key].update(item[-1] for item in items)
            if not legacy:
                targets[key].update(item[0] for item in items)
    return {
        "reviewed": len(records),
        **{key: values.total() if records else None for key, values in counts.items()},
        "by_kind": {key: dict(values) for key, values in counts.items()},
        **({"by_target": {key: dict(values) for key, values in targets.items()}} if not legacy else {}),
    }


def _total(rows, field):
    values = [value for row in rows if (value := getattr(row, field)) is not None]
    return {"observed": len(values), "sum": sum(values) if values else None}


def _arm(rows: list[CallerObservation], *, legacy: bool) -> dict[str, Any]:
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
        **({} if legacy else _support_costs(rows)),
        "diagnostics": {
            **{name: _total(reviews, name) for name in (*_FLAGS, "semantic_parity")},
            **{name: _locations([v for d in reviews if (v := getattr(d, name)) is not None],
                               legacy=legacy)
               for name in ("exact", "possible")},
        },
    }


_RESOURCES = ("tokens", "followups", *_TIMES, "wire_bytes", "estimated_tokens")


def _support_costs(rows: list[CallerObservation]) -> dict:
    """Charge the whole arm, including failures, for its reviewed successes."""
    unused = [r for r in rows if r.use == "non_use"]
    passing = [r for r in rows if r.status == "PASS"]
    reviewed = [r.diagnostics.supported_decision for r in passing
                if r.diagnostics is not None and r.diagnostics.supported_decision is not None]
    known = all(r.gradeable for r in rows) and len(reviewed) == len(passing)
    supported = sum(reviewed) if known else None
    costs = {}
    for field in _RESOURCES:
        total = _total(rows, field)
        costs[field] = total["sum"] / supported if supported and total["observed"] == len(rows) else None
    return {
        "supported_decisions": supported,
        "reviewed_passes": len(reviewed),
        "cost_per_supported_decision": costs,
        "unused_setup_ms": {"non_use": len(unused), **_total(unused, "setup_ms")},
        "cached_input_tokens": _total(rows, "cached_input_tokens"),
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


def _resources(pairs: list[Pair], accuracy: float | None) -> dict:
    """Compare every scheduled pair. Costs and gradeability have separate denominators."""
    def costs(row):
        return {key: getattr(row, key) for key in _RESOURCES}

    if not pairs:  # Leaving out the only case gives no comparison.
        return {}
    metrics = comparison([(costs(a), costs(b), a.status == b.status == "PASS") for a, b in pairs])
    for metric in metrics.values():
        delta = metric["delta"]
        metric["accuracy_change_per_unit_saved"] = (
            accuracy / -delta if delta is not None and delta < 0 and accuracy is not None else None
        )
    return metrics


def _paired(pairs: list[Pair], *, legacy: bool) -> dict[str, Any]:
    valid = [(a, b) for a, b in pairs if a.gradeable and b.gradeable]
    wins = sum(a.status == "FAIL" and b.status == "PASS" for a, b in valid)
    losses = sum(a.status == "PASS" and b.status == "FAIL" for a, b in valid)
    accuracy = (wins - losses) / len(valid) if valid else None
    result = {
        "scheduled": len(pairs), "gradeable": len(valid),
        "candidate_only_correct": wins, "comparator_only_correct": losses,
        "accuracy_difference": accuracy,
    }
    if legacy:
        # Keep the original descriptive subset fractions at their original schema.
        result.update({k: _cost(valid, k) for k in ("tokens", "followups", "elapsed_ms", "setup_ms")})
    else:
        result.update(_resources(pairs, accuracy if len(valid) == len(pairs) else None))
    return result


def _stratum(slots: list[CallerSlot], rows: dict[str, CallerObservation],
             design: PairedReviewDesign, *, legacy: bool) -> dict[str, Any]:
    first = slots[0]
    arms = {arm: [rows[s.definition_id] for s in slots if s.arm == arm]
            for arm in (first.comparator, design.candidate_arm)}
    pairs = list(zip(arms[first.comparator], arms[design.candidate_arm], strict=True))
    cases = sorted({s.case for s in slots})
    repeats = []
    for a, b in pairs:
        gradeable = a.gradeable and b.gradeable
        repeats.append({
            "case": a.slot.case, "replicate_id": a.slot.replicate_id,
            "comparator_status": a.status, "candidate_status": b.status,
            "accuracy_difference": (float(b.status == "PASS") - float(a.status == "PASS")
                                    if gradeable else None),
            **{f"{name}_difference": _cost([(a, b)], name)["difference"]
               if gradeable or not legacy else None for name in ("tokens", "followups", *_TIMES)},
        })
    return {
        "split": first.split, "interface": first.interface, "cache": first.cache,
        "effort": first.effort, "comparator": first.comparator, "cases": len(cases),
        "arms": {arm: _arm(records, legacy=legacy) for arm, records in arms.items()},
        "paired": _paired(pairs, legacy=legacy), "repeats": repeats,
        "leave_one_case_out": [
            {"omitted": case, **_paired([(a, b) for a, b in pairs if a.slot.case != case], legacy=legacy)}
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
    return _pair_report(_CALLER_V1, slots, observations, unlaunched=unlaunched, legacy=True)


def paired_review_report(
    design: PairedReviewDesign, slots: Iterable[CallerSlot],
    observations: Iterable[CallerObservation] = (), *, unlaunched: bool = False,
) -> dict[str, Any]:
    """Versioned generic projection for a separately frozen review design.

    Callers must verify assignment/receipt authority independently, before
    passing it here. Target-qualified diagnostics do not admit an experiment.
    """
    if type(design) is not PairedReviewDesign or design.cases_by_split is None:
        raise ValueError("paired review requires a declared design and case membership")
    return _pair_report(design, slots, observations, unlaunched=unlaunched, legacy=False)


def _pair_report(
    design: PairedReviewDesign, slots: Iterable[CallerSlot], observations: Iterable[CallerObservation],
    *, unlaunched: bool, legacy: bool,
) -> dict[str, Any]:
    plan = list(slots)
    groups = _schedule(plan, design, legacy=legacy)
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
        _validate(row, design)
        if row.trial_id is not None:
            if row.trial_id in seen:
                raise ValueError("reused caller trial")
            seen.add(row.trial_id)
        rows[key] = row
    for key, slot in by_definition.items():
        if key not in rows:
            rows[key] = CallerObservation(slot, None, "UNLAUNCHED" if unlaunched else "MISSING")
    return {
        "schema": SCHEMA if legacy else PAIRED_REVIEW_SCHEMA, "claim_scope": "descriptive-only",
        **({"design": {**{k: list(v) if isinstance(v, tuple) else v for k, v in asdict(design).items()},
                       "cases_by_split": {split: list(labels) for split, labels in design.cases_by_split or ()}},
            "location_identity": "target-path-line-kind"} if not legacy else {}),
        "scheduled": len(plan), "receipts": sum(r.status not in _ABSENT for r in rows.values()),
        "strata": [_stratum(group, rows, design, legacy=legacy) for _, group in sorted(groups.items())],
    }
