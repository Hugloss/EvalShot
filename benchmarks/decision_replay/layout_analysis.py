"""Descriptive contrasts for preassigned neutral layouts and independent repeats.

The caller verifies the frozen schedule, participant exposures and transcript
joins. This module never authenticates a host or authorizes collection.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from math import sqrt
from statistics import mean, stdev

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.identity import digest
from benchmarks.harness.model import Observation

from .interpretation import _fields
from .layouts import LAYOUTS
from .manifest import DecisionCase
from .packets import Packet, _oracle, packets
from .scoring import _diagnose

SCHEMA = "evalshot.neutral-layout-analysis.v1"


@dataclass(frozen=True)
class Slot:
    case: str
    coverage: str
    repeat: int
    layout: str
    source: str


@dataclass(frozen=True)
class Decision:
    case: str
    coverage: str
    packet: str
    expected: str
    strict: bool | None = None
    justified: bool | None = None
    action: str | None = None
    action_matches: bool | None = None
    target_matches: bool | None = None
    ids_match: bool | None = None
    citations_valid: bool | None = None
    warranted_uncertainty: bool | None = None
    errors: tuple[str, ...] = ()
    field_errors: tuple[str, ...] = ()

    @property
    def gradeable(self):
        return self.justified is not None


@dataclass(frozen=True)
class _Visible:
    packet: Packet


def grade(case: DecisionCase, packet: Packet, answer: str | None) -> Decision:
    """Apply the existing strict oracle and independent field checks to a raw answer."""
    if not any(packet in packets(case, last=direction) for direction in (False, True)):
        raise ValueError("unmatched original packet")
    spec = _oracle(case, packet)
    binding = (case.case_id, "complete" if packet.cell in "CD" else "withheld",
               packet.task_id, spec["configuration"]["expected"]["decision"])
    if answer is None:
        return Decision(*binding)
    if type(answer) is not str:
        raise ValueError("expected original answer text")
    result = build_oracle(spec, timeout_seconds=30).grade(None, Observation({"final_message": answer}, "")).payload
    visible = _Visible(packet)
    m3 = _diagnose(case, visible, result.get("actual"))
    fields = _fields(case, visible, result)
    justified = (m3["resolved"] or m3["warranted_uncertainty"]) if m3["gradeable"] else None
    return Decision(*binding, strict=result["passed"], justified=justified, action=fields["action"],
                    action_matches=fields.get("action_matches"), target_matches=fields.get("target_matches"),
                    ids_match=fields.get("ids_match"), citations_valid=m3.get("citations_valid"),
                    warranted_uncertainty=m3.get("warranted_uncertainty"), errors=tuple(m3["errors"]),
                    field_errors=tuple(fields["field_errors"]))


def _transitions(matches):
    counts = Counter()
    for left, right in matches:
        counts["scheduled"] += 1
        # A citation change can affect support without changing the action.
        # An action may still be readable after a strict format failure.
        if left is None or right is None or left.action is None or right.action is None:
            counts["action_unknown"] += 1
        else:
            counts["action_changed" if left.action != right.action else "action_stable"] += 1
            if left.action_matches != right.action_matches:
                counts["action_gain" if right.action_matches else "action_loss"] += 1
        if left is None or right is None or not left.gradeable or not right.gradeable:
            counts["unknown"] += 1
        elif left.justified and right.justified:
            counts["both_correct"] += 1
        elif left.justified:
            counts["correct_to_wrong"] += 1
        elif right.justified:
            counts["wrong_to_correct"] += 1
        else:
            counts["both_wrong"] += 1
            counts["changed_wrong" if left.action != right.action else "stable_wrong"] += 1
    return {k: counts[k] for k in ("scheduled", "unknown", "both_correct", "correct_to_wrong",
                                   "wrong_to_correct", "both_wrong", "changed_wrong", "stable_wrong",
                                   "action_changed", "action_stable", "action_unknown", "action_gain", "action_loss")}


def _arm(rows):
    observed = [r for r in rows if r is not None and r.strict is not None]
    output = {"scheduled": len(rows), "missing": len(rows) - len(observed),
              "gradeable": sum(r.gradeable for r in observed),
              "wrong_with_exact_ids": sum(r.action_matches is False and r.ids_match is True for r in observed),
              "errors": dict(Counter(e for r in observed for e in r.errors)),
              "field_errors": dict(Counter(e for r in observed for e in r.field_errors))}
    for key in ("strict", "justified", "action_matches", "target_matches", "ids_match",
                "citations_valid", "warranted_uncertainty"):
        values = [getattr(row, key) for row in observed]
        output[key] = {"true": values.count(True), "false": values.count(False),
                       "unknown": len(rows) - len(values) + values.count(None)}
    return output


def _effect(groups):
    # Average repeats and both sides of any declared source pair inside a
    # single unit. Never silently omit a missing repeat or a malformed answer.
    units = {}
    for case, matches in groups.items():
        deltas = []
        bounds = []
        for left, right in matches:
            a = left.justified if left else None
            b = right.justified if right else None
            if a is not None and b is not None:
                deltas.append(int(b) - int(a))
            bounds.append((int(b is True) - int(a is not False), int(b is not False) - int(a is True)))
        units[case] = {"matched": len(deltas), "scheduled": len(matches),
                       "difference": mean(deltas) if len(deltas) == len(matches) else None,
                       "bounds": [mean(side) for side in zip(*bounds)]}

    def aggregate(names):
        values = [units[n]["difference"] for n in names]
        return mean(values) if values and None not in values else None

    effect = aggregate(units)
    return {
        "units": units, "difference": effect,
        "bounds": [mean(u["bounds"][i] for u in units.values()) for i in (0, 1)],
        "descriptive_se": (stdev(u["difference"] for u in units.values()) / sqrt(len(units))
                           if effect is not None and len(units) > 1 else None),
        "leave_one_out": {case: aggregate(k for k in units if k != case) for case in units},
    }


def _stratum(slots, decisions, reference, pairs):
    sources = {s.case: s.source for s in slots}
    repeats = sorted({s.repeat for s in slots})
    names = sorted({s.layout for s in slots})
    cells = {(s.case, s.layout, s.repeat): decisions.get(s) for s in slots}
    if (len(repeats) != 2 or len(names) < 2 or reference not in names or len(cells) != len(slots)
            or len(cells) != len(sources) * len(names) * len(repeats)):
        raise ValueError("incomplete or duplicated layout schedule")
    units = {key: (key,) for key in sources}
    complete = slots[0].coverage == "complete"
    active = []
    for left, right, changed in pairs:
        if left not in sources and right not in sources:
            continue
        if left not in sources or right not in sources:
            raise ValueError("partial source pair")
        units[left] = (left, right)
        del units[right]
        active.append((left, right, complete and changed))
    for key in sources:
        if len({r.packet for (c, _, _), r in cells.items() if c == key and r}) > 1:
            raise ValueError("original packet changed between arms or repeats")

    arms, contrasts = {}, {}
    for name in names:
        arm = _arm([r for (_, layout, _), r in cells.items() if name == layout])
        arms[name] = arm
        arm["repeat_variation"] = _transitions(
            (cells[c, name, repeats[0]], cells[c, name, repeats[1]]) for c in sources)
        for group, change in (("answer_changes", True), ("answer_stable", False)):
            matches = [(cells[a, name, i], cells[b, name, i]) for a, b, delta in active if delta == change
                       for i in repeats]
            if any(a and b and (a.expected != b.expected) != change for a, b in matches):
                raise ValueError("paired expectation differs from design")
            arm[group] = _transitions(matches)
        if name != reference:
            groups = {key: [(cells[c, reference, i], cells[c, name, i]) for c in members for i in repeats]
                      for key, members in units.items()}
            contrasts[name] = {
                "transitions": _transitions(pair for group in groups.values() for pair in group),
                "overall": _effect(groups),
                "sources": {source: _effect({k: g for k, g in groups.items() if sources[k] == source})
                            for source in sorted(set(sources.values()))},
            }
    return {"scheduled": len(slots), "repeats": repeats, "arms": arms, "contrasts": contrasts}


def analyze(slots, decisions, *, reference="flat", pairs=()):
    """Two repeats in each coverage stratum. Pairs are (left case, right case, answer changes)."""
    slots, pairs = tuple(slots), tuple(pairs)
    if not slots or len(set(slots)) != len(slots) or not set(decisions) <= set(slots):
        raise ValueError("missing, duplicate or unplanned slots")
    sources = {}
    for s in slots:
        r = decisions.get(s)
        if (s.layout not in LAYOUTS or s.coverage not in ("complete", "withheld")
                or type(s.repeat) is not int or any(type(v) is not str or not v.strip() for v in (s.source, s.case))
                or sources.setdefault(s.case, s.source) != s.source
                or (r is not None and (r.case, r.coverage) != (s.case, s.coverage))):
            raise ValueError("unmatched layout assignment")
    used = set()
    for a, b, change in pairs:
        if (type(change) is not bool or a == b or a in used or b in used
                or a not in sources or b not in sources or sources[a] != sources[b]):
            raise ValueError("invalid or reused source pair")
        used.update((a, b))
    return {
        "schema": SCHEMA, "reference": reference, "scheduled": len(slots),
        "model_inference_verified": False, "scope": "descriptive layout contrasts",
        "design_sha256": digest([SCHEMA, reference, pairs, [asdict(s) for s in slots]]),
        "strata": {level: _stratum([s for s in slots if s.coverage == level], decisions, reference, pairs)
                   for level in sorted({s.coverage for s in slots})},
    }
