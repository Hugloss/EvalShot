"""Rebuild the development comparison with the two pinned source trees."""

import argparse
import json
import os
from pathlib import Path

from .pilot import PLAN, cases, schedule
from .pilot_observer import scoped
from .pilot_sources import source_case
from .retrieval import BUDGET, MATCHES, compare, search


def rebuild(root):
    if len(os.sched_getaffinity(0)) != 2:
        raise ValueError("select two CPUs for the pilot comparison")
    slots = schedule()
    rows = {}
    for case in cases():
        target, question, sources = source_case(case.case_id, root)
        if (target, question) != (case.target, case.question):
            raise ValueError("unexpected retrieval task")
        rows[case.case_id] = compare(case, sources, {"search": search, "observer": scoped})
    return {"plan": PLAN, "planned": len(slots), "model_calls": 0, "matches": MATCHES,
            "excerpt_budget_bytes": BUDGET, "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    print(json.dumps(rebuild(parser.parse_args().source_root), indent=2, sort_keys=True))
