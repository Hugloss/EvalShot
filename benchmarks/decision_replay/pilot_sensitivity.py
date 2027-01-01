"""Model-free budget sensitivity on frozen source, public aggregates and relay events."""

import argparse
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path

from benchmarks.harness.native_observation_economics import recipe_sha256, strict_json, validate_recipe

from .costs import comparison
from .pilot import PLAN, cases, schedule
from .pilot_observer import scoped
from .pilot_sources import source_case
from .relay_control import relay_report
from .retrieval import compare, search

PLAN_PIN = "f425ccfe92aa0c508cac213f2b7bfa5160c5e350f0f9f4655edbbcc8ea868995"
HISTORY_PIN = "2a9cf63c5eb3b50cf656e391f85127124f1d703eefa7c4fd92c37663b8b6fcc7"
RECIPES = Path(__file__).resolve().parents[1] / "suites" / "native-observation-economics"


def _pinned(path, pin):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != pin:
        raise ValueError(f"changed archived input: {path.name}")
    return raw


def _lossy(events):
    return any(e["budget_exceeded"] or e["clipped"] or e["truncated"] for e in events)


def budget_comparison(population, strategies, limit, budget):
    """Compare one matched budget across source-bound cases using the M5 query policy."""
    rows = {}
    if not population or len(strategies) < 2:
        raise ValueError("need cases and competing strategies")
    for case, sources in population:
        if case.case_id in rows:
            raise ValueError("repeated source case")
        rows[case.case_id] = compare(case, sources, strategies, limit=limit, budget=budget)
    totals = {}
    for name in strategies:
        trials = [r[name] for r in rows.values()]
        events = [e for trial in trials for e in trial]
        totals[name] = {
            "requests": len(events),
            "first_complete": sum(t[0]["complete"] for t in trials),
            "final_complete": sum(t[-1]["complete"] for t in trials),
            "final_support": sum(len(t[-1]["support"]) for t in trials),
            "final_decoys": sum(len(t[-1]["decoys"]) for t in trials),
            "missing": {k: v[name][-1]["missing"] for k, v in rows.items() if not v[name][-1]["complete"]},
            "stale_responses": sum(e.get("freshness") == "stale" for e in events),
            **{k: sum(e[k] for e in events) for k in (
                "response_bytes", "excerpt_bytes", "clipped", "truncated", "budget_exceeded")},
        }
    first, *others = strategies
    differences = {}
    for name in others:
        # Count only common rendered excerpts. Native representations and provider
        # input are different quantities. Keep truncated controls in the denominator.
        paired = []
        for by_arm in rows.values():
            before, after = by_arm[first], by_arm[name]
            exact = all(t[-1]["complete"] and not _lossy(t) for t in (before, after))
            exact &= before[-1]["decoys"] == after[-1]["decoys"]
            paired.append(({"bytes": sum(e["excerpt_bytes"] for e in before)},
                           {"bytes": sum(e["excerpt_bytes"] for e in after)}, exact))
        differences[name] = comparison(paired)["bytes"]
    return {"limit": limit, "budget": budget, "cases": rows, "totals": totals,
            "baseline": first, "common_excerpt_bytes": differences, "absence_certified": False}


def published_controls(report):
    """Recalculate from the immutable published table. No new native process receipts."""
    raw = _pinned(report, HISTORY_PIN).decode()
    table = {cells[0]: cells[1:] for line in raw.splitlines() if line.startswith("| ")
             for cells in [[v.strip() for v in line.strip("|").split("|")]]}
    out = {}
    for suffix, label in (("v1", ""), ("negative-v1", " (negative)"),
                          ("negative-v2", " (negative-v2)")):
        path = RECIPES / f"hashmarks-source-path-diversity-{suffix}.json"
        recipe = validate_recipe(strict_json(path.read_bytes()))
        pin = recipe_sha256(recipe)
        if pin not in raw:
            raise ValueError("native recipe differs from the published comparison")
        for case in recipe["cases"]:
            key = case["id"] + label
            calls, text, _, _, verdicts = table[key]
            counts = [len(case["arms"][arm]) for arm in ("baseline", "candidate")]
            if counts != [int(v) for v in calls.split("→")]:
                raise ValueError("native call counts differ from the plan")
            old, new = (int(t) for t in text.split("→"))
            before = {"calls": counts[0], "o200k_text_estimate": old}
            after = {"calls": counts[1], "o200k_text_estimate": new}
            out[key] = {"recipe_sha256": pin, "verdicts": verdicts,
                        "per_repeat": comparison([(before, after, verdicts == "PASS/PASS")])}
    return {"scope": "published aggregates per repeat", "report_sha256": HISTORY_PIN, "cases": out}


def relay_summary(ledger):
    """The original relay records offers and calls, without separate failed/unavailable telemetry."""
    delta = sum(g["metrics"]["relay_bytes"]["delta"] for g in ledger["groups"]
                if g["case"] == "review751" and g["comparator"] == "bare")
    return {"source": ledger["source"], "pins": ledger["sha256"],
            **{k: ledger[k] for k in ("offered", "used", "unused", "passed", "sessions", "syncs", "totals")},
            "failed": None, "unavailable": None, "provider_tokens": None,
            "unused_setup_us": ledger["totals"]["sync_us"] if not ledger["used"] else None,
            "review751_bare_delta_bytes": delta}


def rebuild(source_root, relay_root, report):
    if len(os.sched_getaffinity(0)) != 2:
        raise ValueError("select two CPUs")
    plan = strict_json(_pinned(Path(__file__).with_name("sensitivity-plan.json"), PLAN_PIN))
    slots = schedule()
    population = []
    for case in cases():
        target, question, sources = source_case(case.case_id, source_root)
        if (target, question) != (case.target, case.question):
            raise ValueError("mismatched retrieval task")
        population.append((case, sources))
    historical = published_controls(report)
    relay = relay_summary(relay_report(relay_root))
    strategies = {"search": search, "observer": scoped}
    budgets = product(plan["component_limits"], plan["rendered_bytes_per_response"])
    return {"schema": "evalshot.pilot-sensitivity.v1", "model_calls": 0,
            "plan": plan, "plan_sha256": PLAN_PIN, "pilot": PLAN, "pilot_slots": len(slots),
            "historical_native": historical, "historical_relay": relay,
            "retrieval": [budget_comparison(population, strategies, cap, size) for cap, size in budgets]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("relay", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    print(json.dumps(rebuild(args.sources, args.relay, args.report), indent=2, sort_keys=True))
