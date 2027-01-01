"""Audit visible shortcuts and exposure before observing participant answers."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

from benchmarks.harness.identity import canonical_json, digest

from .shortcuts import RULES, caller, predict

SCHEMA = "evalshot.cue-audit.v1"


@dataclass(frozen=True)
class Example:
    unit: str                 # hold out *all* variants of one edit together
    source: str
    prompt: str
    action: str
    sufficient: bool


def features(prompt):
    """Controller diagnostics. Return no raw fields in the public report."""
    head, *rows = map(json.loads, prompt.splitlines())
    target = head["target"]
    names = tuple(sorted(r["path"] for r in rows))
    tags = tuple(r["target"] == target for r in rows)
    locations = tuple((r["path"], r["line"]) for r in rows)
    # One structural probe for the development snippets. Never inspect code.
    return {
        "menu": tuple(head["actions"]), "question": head["question"],
        "paths": names, "tags": tags, "ids": tuple(sorted(r["id"] for r in rows)),
        "positions": locations, "row_count": len(rows),
        "bytes": len(prompt.encode()),
        "catalog_filler": "catalog.py" in names,
        "late_client": any(path == "client.py" and line > 100 for path, line in locations),
        "focal_client_rows": sum(r["path"] == "client.py" and r["target"] == target for r in rows),
    }


def _mode(labels):
    counts = Counter(labels)
    return min(counts, key=lambda x: (-counts[x], x))


def associations(rows, labels):
    """Show in-sample fit and grouped cross-validation with training-only fallback."""
    if not rows or len(labels) != len(rows):
        raise ValueError("unmatched cue population")
    units = sorted({r.unit for r in rows})
    named = [features(r.prompt) for r in rows]
    metrics = {}
    for key in (*named[0], "joint", "majority"):
        values = [tuple(f.values()) if key == "joint" else f.get(key) for f in named]
        groups = defaultdict(list)
        for value, label in zip(values, labels, strict=True):
            groups[value].append(label)
        fitted = sum(Counter(g).most_common(1)[0][1] for g in groups.values())
        correct = seen = scored = 0
        for unit in units:
            train = defaultdict(list)
            pooled = []
            for item, x, y in zip(rows, values, labels, strict=True):
                if item.unit != unit:
                    train[x].append(y)
                    pooled.append(y)
            if not pooled:
                continue
            for item, x, y in zip(rows, values, labels, strict=True):
                if item.unit == unit:
                    seen += x in train
                    scored += 1
                    correct += _mode(train.get(x, pooled)) == y
        metrics[key] = dict(fitted=fitted, held_out_correct=correct if scored else None,
                            held_out=scored, previously_seen_feature=seen)
    return dict(n=len(rows), units=len(units), counts=dict(Counter(labels)), features=metrics)


def audit(examples):
    rows = tuple(examples)
    if not rows or any(type(r.sufficient) is not bool or not r.unit or not r.source for r in rows):
        raise ValueError("missing cue audit inputs")
    def summarize(items):
        complete = [r for r in items if r.sufficient]
        return dict(action=associations(items, [r.action for r in items]),
                    action_when_complete=associations(complete, [r.action for r in complete]) if complete else None,
                    coverage=associations(items, ["full" if r.sufficient else "partial" for r in items]))
    return {"schema": SCHEMA, "scope": "public development, descriptive only",
            "policy": sha256(Path(__file__).read_bytes()).hexdigest(),
            "overall": summarize(rows),
            "by_source": {s: summarize([r for r in rows if r.source == s])
                          for s in sorted({r.source for r in rows})}}


@dataclass(frozen=True)
class Exposure:
    """Controller-only source group, normalized content and prior exposure review."""
    unit: str
    module: str
    change: str
    excerpts: frozenset[str]
    public: bool | None


def check_split(development, confirmation, *, threshold=0.8):
    """Review candidates for exact reuse or high overlap. Never publish source names."""
    if not 0 < threshold <= 1:
        raise ValueError("invalid similarity threshold")
    previous = list(development)
    outcomes = []
    for item in confirmation:
        flags = set()
        if item.public is True:
            flags.add("previously_exposed")
        if (item.public is not False and item.public is not True) or not all(
                (item.unit, item.module, item.change, item.excerpts)):
            flags.add("unknown_provenance")
        for other in previous:
            if other.unit == item.unit or other.change == item.change:
                flags.add("same_edit")
            if other.module == item.module:
                flags.add("same_module")
            union = item.excerpts | other.excerpts
            if union and len(item.excerpts & other.excerpts) / len(union) >= threshold:
                flags.add("near_duplicate")
        outcomes.append(sorted(flags))
        previous.append(item)
    return {"threshold": threshold, "reviewed": len(outcomes),
            "flagged": sum(bool(v) for v in outcomes), "reasons_by_position": outcomes}


def pilot_audit():
    from .pilot_pairs import pairs
    from .layouts import variants
    from .pilot_sources import REPOS, ANCHORS

    originals, paired = [], []
    exposures = []
    verified = Counter()
    for pair in pairs():
        repo = REPOS[pair.name[0]][0]
        for case in (pair.left, pair.right):
            # One content signature per complete edit, independent of layout.
            support = frozenset(digest(" ".join(f.text.split())) for f in case.facts if f.id in case.support)
            exposures.append(Exposure(pair.name, repo + "/" + ANCHORS[pair.name][0],
                                      digest(sorted(support)), support, True))
        for cell in "AC":
            for case, packet in zip((pair.left, pair.right), pair.presentations(cell), strict=True):
                action = case.answer if cell == "C" else case.uncertain
                row = Example(pair.name, repo, packet.prompt, action, cell == "C")
                paired.append(row)
                if case is pair.left:
                    originals.append(row)
                for reverse in (False, True):
                    for name, prompt in variants(packet.prompt, reverse=reverse).items():
                        for rule, fields in RULES.items():
                            if predict(prompt, fields, caller) != predict(packet.prompt, fields, caller):
                                raise ValueError("layout changes metadata-only prediction")
                            verified[rule, name] += 1
    return dict(original=audit(originals), with_variants=audit(paired),
                disposition={"citation_as_understanding": "reject",
                             "coverage_as_understanding": "reject",
                             "layout": "exploratory within fixed coverage only",
                             "independent_confirmation": "exclude public controls"},
                public_as_confirmation=check_split(exposures[::2], exposures[1::2]),
                layout_checks={rule: {n: v for (r, n), v in verified.items() if r == rule}
                               for rule in RULES})


if __name__ == "__main__":
    sys.stdout.buffer.write(canonical_json(pilot_audit()))
