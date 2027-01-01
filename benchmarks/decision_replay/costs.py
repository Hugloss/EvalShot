"""Descriptive comparisons. Each verified trial belongs to one pair per report."""

from math import isfinite


def comparison(pairs):
    """Compare totals over the entire group. Unknowns never become free work."""
    if not pairs:
        raise ValueError("empty comparison")
    fields = pairs[0][0].keys()
    for before, after, passed in pairs:
        if before.keys() != fields or after.keys() != fields or type(passed) is not bool:
            raise ValueError("unmatched metrics")
        for value in (*before.values(), *after.values()):
            if value is not None and (type(value) not in (int, float)
                                      or not isfinite(value) or value < 0):
                raise ValueError("invalid cost")
    result = {}
    for key in fields:
        left = [a[key] for a, _, _ in pairs if a[key] is not None]
        right = [b[key] for _, b, _ in pairs if b[key] is not None]
        measured = [(a, b, ok) for a, b, ok in pairs if None not in (a[key], b[key])]
        qualified = sum(ok for _, _, ok in measured)
        old = sum(left) if len(left) == len(pairs) else None
        new = sum(right) if len(right) == len(pairs) else None
        delta = new - old if len(measured) == len(pairs) else None
        result[key] = {
            "before": old, "after": new, "delta": delta, "pairs": len(pairs),
            "measured_pairs": len(measured), "qualified_pairs": qualified,
            "zero_denominators": sum(a[key] == 0 for a, _, _ in measured),
            "saved_percent": -100 * delta / old if qualified == len(pairs) and old else None,
        }
    return result


def _costs(row):
    delivery = row.get("delivery", {})
    usage = delivery.get("usage", {})
    reported = usage.get("state") == "reported"
    inputs = usage.get("input_tokens") if reported else None
    outputs = usage.get("output_tokens") if reported else None
    return {
        "packet_bytes": delivery.get("packet", {}).get("bytes"),
        "answer_bytes": delivery.get("answer_bytes"),
        "input_tokens": inputs, "output_tokens": outputs,
        "total_tokens": inputs + outputs if reported else None,
        "cached_tokens": usage.get("cached_tokens") if reported else None,
        "exchange_us": delivery.get("exchange_us"),
        # The admitted tool-free condition has no catalog or tool calls.
        "tool_description_tokens": 0 if delivery else None,
        "follow_ups": 0 if delivery else None,
    }


def _groups(slots, cases, repeats, contrasts):
    result = []
    for case in cases:
        for before, after in contrasts:
            pairs = []
            for repeat in repeats:
                a, b = (slots[case, repeat, arm] for arm in (before, after))
                pairs.append((a["costs"], b["costs"], a["status"] == b["status"] == "PASS"))
            result.append({"case": case, "before": before, "after": after,
                           "metrics": comparison(pairs)})
    return result


def replay_costs(suite, cases, *, expected_digest, results_root):
    """Match presentation at fixed coverage. Read only the sealed M3 population."""
    from .scoring import decision_report

    verified = decision_report(suite, cases, expected_digest=expected_digest, results_root=results_root)
    slots = {}
    for row in verified["rows"]:
        row["costs"] = _costs(row)
        slots[row["case"], row["replicate_id"], row["cell"]] = row
    if len(slots) != len(verified["rows"]):
        raise ValueError("duplicate cost slot")
    groups = _groups(slots, [c.case_id for c in cases],
                     suite.experiment["conditions"][0]["replicate_ids"], ("AB", "CD"))
    return {"schema": "evalshot.replay-costs.v1", "decisions": verified, "groups": groups,
            "scope": "response-reported usage", "model_inference_verified": False}


def native_costs(recipe, directory, *, expected_digest):
    """Project verified #178 readback. Local estimates stay on the observation side."""
    from benchmarks.harness.native_observation_economics import recipe_sha256
    from benchmarks.native_observation_economics import readback

    if recipe_sha256(recipe) != expected_digest:
        raise ValueError("native recipe differs from freeze")
    report = readback(recipe, directory)
    slots = {}
    for row in report["attempts"]:
        n = row["observations"]
        costs = {field: row[field] for field in ("output_text_bytes", "setup_ms", "elapsed_ms")}
        costs["requests"] = n
        costs["follow_ups"] = max(0, n - 1) if n is not None else None
        for field in ("output_tokens_estimate", "request_descriptor_tokens_estimate",
                      "catalog_tokens_estimate", "structured_tokens_estimate"):
            for encoding in recipe["tokenizer"]["encodings"]:
                costs[f"{field}.{encoding}"] = (row[field] or {}).get(encoding)
        slots[row["case"], row["replicate"], row["arm"]] = dict(status=row["status"], costs=costs)
    groups = _groups(slots, [c["id"] for c in recipe["cases"]], recipe["replicates"],
                     [("baseline", "candidate")])
    return {"schema": "evalshot.observation-costs.v1", "cache": recipe["cache"],
            "observations": report, "groups": groups}
