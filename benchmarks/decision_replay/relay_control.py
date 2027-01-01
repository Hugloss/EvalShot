"""Reproduce the public #871 relay ledger. No model or subject execution."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from .costs import comparison

SOURCE = "Hugloss/Hashmarks@12d5868fbcf0214e8be287f94829d4a387627d05"
DIRECTORY = "docs/qualification/evidence/chatgpt-caller-observations-20270101"
PINS = {
    "PLAN.md.txt": "e880b5a31525ad5464912c1fbaf30ed289c7ea793d78dd7c12af7d77bceec29d",
    "observations.jsonl": "7edd4c4cda4114d0c50e688fcf46a77083616164c934d32f19a07a4ffdf99c4b",
}
CASES = {"review751": ("CLI", "cold"), "mixed": ("MCP", "warm")}
REPLICATES = (85101, 85102)
FIELDS = set("""
    id case cache interface comparator role effort replicate handoff job_before_partner
    handoff_bytes answer_bytes answer_sha256 observations passed sync_ms job_to_first_ms
    first_to_last_ms
""".split())


def _us(ms):
    # The ledger is precise to 0.001 ms. Sum integer microseconds.
    return None if ms is None else round(ms * 1000)


def _metrics(row):
    ops = row["observations"]
    return {
        "handoff_bytes": row["handoff_bytes"], "answer_bytes": row["answer_bytes"],
        "relay_bytes": sum(op["bytes"] for op in ops),
        "requests": len(ops), "follow_ups": max(0, len(ops) - 1),
        "repeated_kinds": len(ops) - len({op["op"] for op in ops}),
        "sync_us": _us(row["sync_ms"]),
        "first_request_service_us": _us(ops[0]["ms"]) if ops else None,
        "service_us": sum(_us(op["ms"]) for op in ops),
        "job_to_first_us": _us(row["job_to_first_ms"]),
        "first_to_last_us": _us(row["first_to_last_ms"]),
    }


def _summarize(rows):
    groups = list(product(CASES, ("low", "high"), ("bare", "baseline")))
    expected = {(*group, rep, arm) for group in groups for rep in REPLICATES
                for arm in (group[2], "candidate")}
    ids, slots, operations = set(), {}, Counter()
    for row in rows:
        if set(row) != FIELDS or any(
            set(op) != {"op", "bytes", "ms"} for op in row["observations"]
        ):
            raise ValueError("unexpected relay fields")
        key = (row["case"], row["effort"], row["comparator"], row["replicate"], row["role"])
        if key not in expected or (row["interface"], row["cache"]) != CASES[row["case"]]:
            raise ValueError("unplanned relay assignment")
        if row["id"] in ids or key in slots:
            raise ValueError("reused relay trial or assignment")
        ids.add(row["id"])
        slots[key] = row
        operations.update(op["op"] for op in row["observations"])
    if slots.keys() != expected:
        raise ValueError("missing relay partner or pair")

    strata = []
    standard = 0
    for case, effort, comparator in groups:
        pairs, repeats = [], []
        for rep in REPLICATES:
            before, after = (slots[case, effort, comparator, rep, arm]
                             for arm in (comparator, "candidate"))
            standard += before["handoff"] == after["handoff"] == "standard"
            old, new = _metrics(before), _metrics(after)
            pairs.append((old, new, before["passed"] and after["passed"]))
            repeats.append({"replicate": rep, "before_passed": before["passed"],
                            "after_passed": after["passed"], "before_follow_ups": old["follow_ups"],
                            "after_follow_ups": new["follow_ups"],
                            "delta": new["follow_ups"] - old["follow_ups"]})
        interface, cache = CASES[case]
        strata.append({"case": case, "effort": effort, "comparator": comparator,
                       "interface": interface, "cache": cache, "replicates": repeats,
                       "metrics": comparison(pairs)})

    # Totals describe collection only. Never pool reductions across different menus.
    offered = [r for r in rows if r["role"] != "bare"]
    used = sum(any(op["op"] not in {"list", "read", "search"} for op in r["observations"])
               for r in offered)
    totals = Counter()
    for row in rows:
        totals.update({k: v for k, v in _metrics(row).items() if v is not None})
    return {
        "sessions": len(rows), "pairs": len(slots) // 2, "passed": sum(r["passed"] for r in rows),
        "standard_pairs": standard, "handoffs": dict(Counter(r["handoff"] for r in rows)),
        "opened_out_of_order": [r["id"] for i, r in enumerate(rows)
                                if r["job_before_partner"] != (i % 2 == 0)],
        "offered": len(offered), "used": used, "unused": len(offered) - used,
        "operations": dict(operations), "syncs": sum(r["sync_ms"] is not None for r in rows),
        "totals": dict(totals), "groups": strata,
    }


def relay_report(directory: Path) -> dict:
    """Only the fixed original plan and ledger can enter this historical control."""
    data = {}
    for name, pin in PINS.items():
        with (directory / name).open("rb") as stream:
            raw = stream.read(64 * 1024)
        if sha256(raw).hexdigest() != pin:
            raise ValueError(f"public relay pin mismatch: {name}")
        data[name] = raw
    rows = [json.loads(line) for line in data["observations.jsonl"].splitlines()]
    return {
        "schema": "evalshot.public-relay-control.v1", "source": SOURCE, "directory": DIRECTORY,
        "sha256": dict(PINS), "scope": "descriptive relay observations only",
        "planned_subjects": {
            "bare": None, "baseline": "6bb411e1bcc7f206ef71b4952d4f5a09662891ca",
            "candidate": "ea5a2d7a16c44b6074ccb29301eccdc52f4e1274",
        },
        "timing": "Intervals overlap. Service includes the first request.",
        "unknown": ["exact_query_repeats", "cold_setup", "optional_tool_first_use",
                    "end_to_end_latency", "tool_description_tokens", "input_tokens",
                    "output_tokens", "cached_tokens", "token_savings", "effective_effort"],
        **_summarize(rows),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help=f"export of {DIRECTORY} at {SOURCE}")
    print(json.dumps(relay_report(parser.parse_args().directory), sort_keys=True, indent=2))
