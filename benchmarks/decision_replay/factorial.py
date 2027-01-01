"""Case-level contrasts for the reviewed two-by-two evidence replay."""

from collections import Counter
from statistics import mean

from benchmarks.harness.identity import digest

from .costs import replay_costs

SCHEMA = "evalshot.decision-factorial.v1"
# Keys are shared cells within one repeat. The interaction is (D-C)-(B-A).
CONTRASTS = {
    "coverage_flat": {"C": 1, "A": -1},
    "coverage_grouped": {"D": 1, "B": -1},
    "grouping_withheld": {"B": 1, "A": -1},
    "grouping_present": {"D": 1, "C": -1},
    "interaction": {"D": 1, "C": -1, "B": -1, "A": 1},
}
DECISIONS = ("resolved", "warranted_uncertainty", "justified", "source_correct",
             "unsupported_claim", "unsupported_absence", "false_confirmation",
             "wrong_target", "unsupported_correct_answer")
COSTS = ("packet_bytes", "answer_bytes", "input_tokens", "output_tokens",
         "total_tokens", "cached_tokens", "exchange_us")
LOWER = frozenset(DECISIONS[4:])


def analysis_digest(plan, repositories):
    """Freeze the grouping and estimands alongside the model-specific plan."""
    if not repositories or any(type(r) is not str or not r.strip() for r in repositories.values()):
        raise ValueError("missing repository grouping")
    return digest({"schema": SCHEMA, "plan": plan, "repositories": repositories,
                   "contrasts": CONTRASTS, "decisions": DECISIONS, "costs": COSTS,
                   "lower_is_better": sorted(LOWER), "primary": "resolved",
                   "sign_only": [*COSTS, "interaction", "warranted_uncertainty"],
                   "unit": "case", "missing": "require-every-matched-repeat"})


def _values(row):
    # Costs are descriptive even on failures. Do not infer savings from them.
    values = {key: row["costs"].get(key) for key in COSTS}
    if row["gradeable"] and row["status"] in ("PASS", "FAIL") and row.get("delivery"):
        errors = set(row["errors"])
        values.update({key: int(row[key]) for key in DECISIONS[:4] if key != "justified"})
        values["justified"] = int(row["resolved"] or row["warranted_uncertainty"])
        values["unsupported_claim"] = int(bool(errors & {"wrong_decision", "unsupported_correct_answer"}))
        values.update({key: int(key in errors) for key in DECISIONS[5:]})
    return values


def _cell(rows):
    values = [_values(r) for r in rows]
    decisions = [v for v in values if "resolved" in v]
    counts = {key: sum(v[key] for v in decisions) for key in DECISIONS}
    return {
        "scheduled": len(rows), "statuses": dict(Counter(r["status"] for r in rows)),
        "gradeable": len(decisions), "unknown": len(rows) - len(decisions),
        "counts": counts,
        "resolved_per_scheduled": counts["resolved"] / len(rows),
        "resolved_per_gradeable": counts["resolved"] / len(decisions) if decisions else None,
        "costs": {k: {"observed": sum(v[k] is not None for v in values),
                      "mean": mean(v[k] for v in values) if all(v[k] is not None for v in values)
                      else None} for k in COSTS},
    }


def _estimate(group, metric, interaction):
    observed = [v for v in group if v is not None]
    positive = sum(v > 0 for v in observed)
    ties = observed.count(0)
    negative = len(observed) - positive - ties
    if interaction or metric in COSTS or metric == "warranted_uncertainty":
        direction = {"positive": positive, "negative": negative}
    elif metric in LOWER:
        direction = {"wins": negative, "losses": positive}
    else:
        direction = {"wins": positive, "losses": negative}
    return {"cases": len(group), "complete": len(observed), "ties": ties, **direction,
            "difference": mean(observed) if group and len(group) == len(observed) else None}


def _contrast(cells, repeats, repositories, weights, metric):
    effects = {}
    for case in repositories:
        matched = []
        for rep in repeats:
            measures = {c: cells[case, rep, c].get(metric) for c in weights}
            if all(x is not None for x in measures.values()):
                matched.append(sum(weights[c] * x for c, x in measures.items()))
        effects[case] = {"matched_repeats": len(matched),
                         "difference": mean(matched) if len(matched) == len(repeats) else None}

    def estimate(names):
        return _estimate([effects[k]["difference"] for k in names], metric, len(weights) == 4)

    return {
        "overall": estimate(repositories), "cases": effects,
        "repositories": {repo: estimate(k for k, r in repositories.items() if r == repo)
                         for repo in sorted(set(repositories.values()))},
        "leave_one_out": {case: estimate(k for k in repositories if k != case)["difference"]
                          for case in repositories},
    }


def _aggregate(rows, repositories, repeats):
    """Private arithmetic shared by readback and model-free controls."""
    cells = {(r["case"], r["replicate_id"], r["cell"]): _values(r) for r in rows}
    expected = {(case, rep, cell) for case in repositories for rep in repeats for cell in "ABCD"}
    if not expected or len(cells) != len(rows) or cells.keys() != expected:
        raise ValueError("missing, duplicate or unplanned factorial slot")
    return {
        "scheduled": len(rows), "cases": len(repositories), "repeats": len(repeats),
        "by_cell": {c: _cell([r for r in rows if r["cell"] == c]) for c in "ABCD"},
        "contrasts": {name: {metric: _contrast(cells, repeats, repositories, weights, metric)
                             for metric in DECISIONS + COSTS}
                      for name, weights in CONTRASTS.items()},
    }


def factorial_report(suite, cases, *, repositories, expected_digest, expected_analysis, results_root):
    """Consume only M4 readback. The trial receipts do not prove model identity or freshness."""
    if analysis_digest(expected_digest, repositories) != expected_analysis:
        raise ValueError("analysis differs from freeze")
    costs = replay_costs(suite, cases, expected_digest=expected_digest, results_root=results_root)
    repeats = suite.experiment["conditions"][0]["replicate_ids"]
    stats = _aggregate(costs["decisions"]["rows"], repositories, repeats)
    return {"schema": SCHEMA, "analysis_sha256": expected_analysis,
            "plan_sha256": expected_digest, "repositories": dict(repositories),
            "scope": "descriptive sealed replay", "fresh_sessions_and_order_attested": False,
            "model_inference_verified": False, "readback": costs, **stats}


def collect(*, suite, cases, repositories, expected_digest, expected_analysis, campaign,
            completion_host, results_root, harness_root, local_source, cache_root, work_root):
    """Run a new, admitted campaign in order using the operator's explicit host.

    Never called during validation or CLI readback. A stopped campaign is
    still readable. Do not retry failed attempts or replace missing ones.
    """
    from benchmarks.harness.runner import run_trial

    def report():
        return factorial_report(suite, cases, repositories=repositories,
                                expected_digest=expected_digest, expected_analysis=expected_analysis,
                                results_root=results_root)

    initial = report()
    verified = initial["readback"]["decisions"]
    if (verified["campaign_id"] != campaign["campaign_id"]
            or verified["summary"]["statuses"] != {"UNLAUNCHED": initial["scheduled"]}):
        raise ValueError("expected a fresh admitted replay")
    for row in suite.trial_definitions():
        run_trial(suite=suite, task_id=row["task_id"], condition_id=row["condition_id"],
                  trial_index=row["trial"], campaign=campaign, completion_host=completion_host,
                  results_root=results_root, harness_root=harness_root, local_source=local_source,
                  cache_root=cache_root, work_root=work_root)
    return report()
