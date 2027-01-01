"""One reviewed edit per pair. Evaluate decisions independently of their stability."""

from collections import Counter
from dataclasses import asdict, dataclass

from benchmarks.harness.identity import digest
from .manifest import DecisionCase
from .packets import packets
from .shortcuts import grade


@dataclass(frozen=True)
class SourcePair:
    name: str
    left: DecisionCase
    right: DecisionCase
    changed_ids: tuple[str, ...]
    change: bool
    last: bool

    def __post_init__(self):
        a, b = self.left, self.right
        if (not self.name or type(self.change) is not bool or type(self.last) is not bool
                or a.identity == b.identity or a.revision == b.revision
                or (a.answer != b.answer) != self.change):
            raise ValueError("invalid source pair")
        same = ("question", "target", "actions", "support", "uncertainty_support", "decisive", "substitute")
        if any(getattr(a, k) != getattr(b, k) for k in same):
            raise ValueError("question, answer menu or citation contract changed")
        changed = []
        for x, y in zip(a.facts, b.facts, strict=True):
            if (x.id, x.path, x.line, x.target) != (y.id, y.path, y.line, y.target):
                raise ValueError("visible metadata changed")
            if x.text != y.text:
                changed.append(x.id)
        if not changed or tuple(changed) != self.changed_ids:
            raise ValueError("unexpected source changes")
        if self.change and not set(changed).intersection(a.support):
            raise ValueError("no changed support for a different answer")

    def presentations(self, cell):
        def select(case):
            return {p.cell: p for p in packets(case, last=self.last)}[cell]
        x, y = select(self.left), select(self.right)
        if x.visible != y.visible or x.task_id == y.task_id:
            raise ValueError("unmatched presentations")
        return x, y


def comparison(pair, cell, answers):
    """Missing or undecodable actions stay unknown. Keep every observed strict grade."""
    grades, decisions, errors = [], [], []
    for case, packet, answer in zip((pair.left, pair.right), pair.presentations(cell), answers, strict=True):
        if answer is None:
            grades.append(None)
            decisions.append(None)
            errors.append(None)
            continue
        result = grade(case, packet, answer)
        grades.append(result["passed"])
        actual = result.get("actual")
        action = actual.get("decision") if type(actual) is dict else None
        known = type(action) is str and action in dict(case.actions)
        decisions.append(action if known else None)
        if not known:
            errors.append("unknown_action")
        elif result["passed"]:
            errors.append(None)
        elif actual.get("target") != case.target:
            errors.append("wrong_target")
        elif action == result["expected"]["decision"]:
            errors.append("unsupported_or_malformed")
        elif action == case.uncertain:
            errors.append("unnecessary_uncertainty")
        elif dict(case.actions)[action] == "absent":
            errors.append("unsupported_absence")
        else:
            errors.append("false_alarm")
    should_change = pair.change and cell in "CD"
    switched = None if None in decisions else decisions[0] != decisions[1]
    if None in grades or switched is None:
        outcome = "unknown"
    elif all(grades):
        outcome = "both_correct"
    elif grades[0]:
        outcome = "correct_to_wrong"
    elif grades[1]:
        outcome = "wrong_to_correct"
    else:
        outcome = "changed_wrong" if switched else "stable_wrong"
    return dict(pair=pair.name, cell=cell, expected_change=should_change, actions=decisions,
                switched=switched, errors=errors, strict=grades, outcome=outcome,
                inappropriate_invariance=should_change and switched is False,
                false_switch=not should_change and switched is True)


def compare(pairs, cell, reader):
    """One result per distinct source pair, regardless of repeated presentations."""
    pairs = tuple(pairs)
    rows = []
    for pair in pairs:
        x, y = pair.presentations(cell)
        rows.append(comparison(pair, cell, (reader(x.prompt), reader(y.prompt))))
    if (not rows or len({p["pair"] for p in rows}) != len(rows)
            or len({(p.left.identity, p.right.identity) for p in pairs}) != len(rows)):
        raise ValueError("expected distinct source pairs")
    return dict(schema="evalshot.source-pairs.v1", plan=digest([asdict(p) for p in pairs]), cell=cell,
                outcomes=dict(Counter(r["outcome"] for r in rows)), rows=rows)
