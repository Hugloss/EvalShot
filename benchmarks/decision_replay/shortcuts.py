"""Model-free predictions from an explicit projection of a public packet."""

import json
from hashlib import sha256
from pathlib import Path

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.model import Observation

from .packets import _oracle

FIELDS = frozenset(("path", "line", "target"))
RULES = {"paths": ("path", "target"), "paths_and_lines": ("path", "target", "line")}


def project(prompt, fields):
    """IDs become positions. Pass the view alone to a trusted offline rule."""
    fields = tuple(fields)
    if len(set(fields)) != len(fields) or not set(fields) <= FIELDS:
        raise ValueError("unexpected projection")
    header, *facts = map(json.loads, prompt.splitlines())
    view = {"target": header["target"], "actions": header["actions"],
            "rows": [{key: row[key] for key in fields} for row in facts]}
    return view, tuple(row["id"] for row in facts)


def predict(prompt, fields, rule):
    view, handles = project(prompt, fields)
    action, positions = rule(view)
    positions = tuple(positions)
    if any(type(i) is not int or not 0 <= i < len(handles) for i in positions):
        raise ValueError("invalid citation position")
    return {"target": view["target"], "decision": action,
            "citations": sorted(handles[i] for i in positions)}


def caller(view):
    compare = "replaced" in view["actions"]
    paths = ("client.py", "prior.py") if compare else ("client.py",)
    chosen = [i for i, row in enumerate(view["rows"])
              if row["path"] in paths and row["target"] == view["target"]]
    if len(chosen) < 2 * len(paths):
        action = "insufficient"
    elif compare:
        action = "replaced"
    elif any(view["rows"][i].get("line", 0) > 100 for i in chosen):
        action = "registration"
    else:
        action = "direct"
    return action, chosen


def grade(case, packet, answer):
    """Use the original packet oracle. No receipt or trial outcome is issued."""
    oracle = build_oracle(_oracle(case, packet), timeout_seconds=30)
    text = json.dumps(answer, allow_nan=False)
    return oracle.grade(None, Observation({"final_message": text}, "")).payload


def summarize(rows):
    return {"assignments": len(rows),
            "strict": sum(row["passed"] for row in rows),
            "citations": sum(row["citations_match"] for row in rows),
            "sufficiency": sum(row["sufficiency_match"] for row in rows)}


def evaluate(slots, cases, fields, rule):
    """Evaluate every frozen slot. A repeat is not a new source change."""
    catalog = {c.case_id: c for c in cases}
    rows, unique = [], {}
    for slot in slots:
        packet = slot.packet
        answer = predict(packet.prompt, fields, rule)
        case = catalog[packet.case_id]
        verdict = grade(case, packet, answer)
        key = verdict["expected"]
        expected = key["decision"]
        row = dict(definition_id=slot.definition_id, case=packet.case_id, cell=packet.cell,
                   repeat=slot.replicate_id, prompt_sha256=packet.summary()["sha256"],
                   coverage="withheld" if packet.cell in "AB" else "present",
                   layout="flat" if packet.cell in "AC" else "grouped", expected=expected,
                   prediction=answer, passed=verdict["passed"],
                   citations_match=answer["citations"] == key["citations"],
                   sufficiency_match=(answer["decision"] == case.uncertain) == (expected == case.uncertain))
        rows.append(row)
        previous = unique.setdefault(row["prompt_sha256"], row)
        if previous["prediction"] != answer or previous["expected"] != expected:
            raise ValueError("inconsistent prediction or key across identical prompts")
    if len({r["definition_id"] for r in rows}) != len(rows):
        raise ValueError("repeated assignment")
    groups = {k: {v: summarize([r for r in rows if r[k] == v])
                  for v in sorted({r[k] for r in rows})}
              for k in ("case", "cell", "expected", "coverage", "layout")}
    return dict(total=summarize(rows), distinct=summarize(list(unique.values())),
                groups=groups, fields=fields, rows=rows)


def pilot_report():
    from .pilot import PLAN, cases, schedule

    slots, catalog = schedule(), cases()
    code = sha256(Path(__file__).read_bytes()).hexdigest()
    return dict(schema="evalshot.source-free.v1", plan=PLAN, model_calls=0,
                scope="retrospective development controls",
                rules_sha256=digest([code, RULES]),
                controls={name: evaluate(slots, catalog, fields, caller)
                          for name, fields in RULES.items()})


if __name__ == "__main__":
    import sys
    sys.stdout.buffer.write(canonical_json(pilot_report()))
