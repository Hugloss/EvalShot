"""Descriptive field diagnostics on verified decisions or a separate transcript.

These projections never replace the frozen verdict, fill missing contrasts or
establish how a participant found, read or interpreted evidence.
"""

from collections import Counter, defaultdict

from benchmarks.harness.identity import canonical_json, digest

from .exploratory import _transcript_rows
from .scoring import _verified_rows

SCHEMA = "evalshot.decision-fields.v1"
FIELD_MEASURES = ("action_matches", "target_matches", "ids_match", "ordered", "unique",
                  "ids_visible_for_target", "order_only_failure")
M3_MEASURES = ("source_correct", "citations_valid", "resolved", "warranted_uncertainty")


def design_digest(definition_ids, families):
    """Pin ordered assignments, family membership and diagnostic outcomes before collection."""
    return digest({"schema": SCHEMA, "families": families, "assignments": list(definition_ids),
                   "measures": FIELD_MEASURES + M3_MEASURES + ("justified",)})


def _fields(case, slot, grade):
    """Use only the strict oracle's parse. Expose no participant-supplied free text."""
    result = {"field_errors": [], "action": None}
    errors = result["field_errors"]
    if "actual" not in grade:
        errors.append("parse_failure")
        return result
    actual = grade["actual"]
    if type(actual) is not dict:
        errors.append("invalid_object")
        return result
    expected = grade["expected"]
    if actual.keys() != expected.keys():
        errors.append("wrong_fields")
    target = actual.get("target")
    if type(target) is str and target.strip():
        result["target_matches"] = target == case.target
        if not result["target_matches"]:
            errors.append("wrong_target")
    else:
        errors.append("missing_or_invalid_target")
    action = actual.get("decision")
    if type(action) is str and action in dict(case.actions):
        result.update(action=action, action_matches=action == expected["decision"])
    else:
        errors.append("unknown_action" if type(action) is str else "missing_or_invalid_action")

    ids = actual.get("citations")
    if type(ids) is not list or not all(type(k) is str and k for k in ids):
        errors.append("missing_or_invalid_citations")
        return result
    cited = set(ids)
    visible = set(slot.packet.visible)
    targets = {f.id: f.target for f in case.facts}
    required = set(expected["citations"])
    flags = {
        "duplicate_id": len(ids) != len(cited),
        "unsorted": ids != sorted(ids),
        "unknown_id": bool(cited - targets.keys()),
        "hidden_id": bool((cited & targets.keys()) - visible),
        "wrong_id_target": any(targets[k] != case.target for k in cited & targets.keys()),
        "missing_expected_id": bool(required - cited),
        "extra_id": bool(cited - required),
    }
    errors.extend(k for k, flag in flags.items() if flag)
    result.update(ids_match=sorted(ids) == expected["citations"], ordered=not flags["unsorted"],
                  unique=not flags["duplicate_id"],
                  ids_visible_for_target=bool(ids) and cited <= visible and not flags["wrong_id_target"],
                  order_only_failure=errors == ["unsorted"] and result.get("action_matches") is True)
    return result


def _project(case, row, family, source):
    cell = row["cell"]
    complete = cell in "CD"
    expected = case.answer if complete else case.uncertain
    delivery = row.get("delivery")
    counts = None
    if delivery:
        visible = delivery["packet"]["visible"]
        counts = len(set(case.support).intersection(visible))
    fields = row.get("fields", {})
    m3 = row["gradeable"] and bool(delivery)
    return {
        "definition_id": row["definition_id"], "case": case.case_id, "family": family,
        "replicate_id": row["replicate_id"], "cell": cell, "status": row["status"],
        "gradeable": row["gradeable"], "errors": row.get("errors", []),
        "coverage": "complete" if complete else "withheld",
        "layout": "flat" if cell in "AC" else "grouped", "expected_action": expected,
        "packet_record": source if delivery else "unavailable",
        "required_facts": len(case.support), "required_facts_in_packet": counts,
        "action": fields.get("action"), "field_errors": fields.get("field_errors", []),
        **{key: fields.get(key) for key in FIELD_MEASURES},
        **{k: row[k] if m3 else None for k in M3_MEASURES},
        "justified": (row["resolved"] or row["warranted_uncertainty"]) if m3 else None,
    }


def _summary(rows):
    measures = {}
    for key in FIELD_MEASURES + M3_MEASURES + ("justified",):
        observed = [r[key] for r in rows if r[key] is not None]
        measures[key] = {"true": sum(observed), "interpretable": len(observed),
                         "unknown": len(rows) - len(observed)}
    # Keep incomplete fields in the table so both conditional denominators
    # are explicit even when only one field was interpretable.
    cross = Counter((r["action_matches"], r["ids_match"]) for r in rows)
    confusion = Counter((r["expected_action"], r["action"]) for r in rows)
    return {
        "scheduled": len(rows), "cases": len({r["case"] for r in rows}),
        "statuses": dict(Counter(r["status"] for r in rows)),
        "packet_records": dict(Counter(r["packet_record"] for r in rows)),
        "gradeable": sum(r["gradeable"] for r in rows),
        "measures": measures,
        "field_errors": dict(Counter(e for r in rows for e in r["field_errors"])),
        "errors": dict(Counter(e for r in rows for e in r["errors"])),
        "action_by_ids": [{"action_matches": a, "ids_match": b, "n": cross[a, b]}
                          for a in (True, False, None) for b in (True, False, None)],
        "wrong_with_exact_ids": cross[False, True],
        "wrong_actions": sum(cross[False, b] for b in (True, False, None)),
        "exact_ids": measures["ids_match"]["true"],
        "confusion": [{"expected": a, "observed": b, "n": n}
                      for (a, b), n in confusion.items()],
    }


def _report(cases, families, rows, source):
    by_case = {c.case_id: c for c in cases}
    if families.keys() != by_case.keys() or any(
            type(name) is not str or not name.strip() for name in families.values()):
        raise ValueError("one family required for each case")
    projected = [_project(by_case[r["case"]], r, families[r["case"]], source) for r in rows]
    groups = defaultdict(list)
    for row in projected:
        groups[row["coverage"], row["layout"], row["family"]].append(row)
    return {
        "schema": SCHEMA, "scope": source, "model_inference_verified": False,
        "design_sha256": design_digest((r["definition_id"] for r in projected), families),
        "summary": _summary(projected),
        "by_coverage": {key: _summary([r for r in projected if r["coverage"] == key])
                        for key in ("complete", "withheld")},
        "by_cell": {key: _summary([r for r in projected if r["cell"] == key]) for key in "ABCD"},
        "strata": [dict(coverage=c, layout=l, family=f, **_summary(group))
                   for (c, l, f), group in sorted(groups.items())],
        "rows": projected,
    }


def verified_report(suite, cases, *, expected_digest, families, results_root):
    """Project the original M3 campaign, including unlaunched and interrupted slots."""
    campaign, rows = _verified_rows(suite, cases, expected_digest=expected_digest,
                                    results_root=results_root, project=_fields)
    return {**_report(cases, families, rows, "verified bundle"),
            "campaign_id": campaign, "plan_sha256": expected_digest}


def transcript_report(slots, cases, repeats, records, *, families):
    """Use an independently pinned schedule. Transcript delivery is unverified."""
    rows = _transcript_rows(slots, cases, repeats, records, project=_fields)
    return _report(cases, families, rows, "exploratory transcript")


def pilot_report(path, expected_sha256):
    from .pilot import PLAN, REPEATS, cases, schedule
    from .pilot_sources import FAMILIES
    from .pilot_transcript import read_records

    reviewed = cases()
    families = {c.case_id: FAMILIES[int(c.case_id[1]) - 1] for c in reviewed}
    report = transcript_report(schedule(), reviewed, REPEATS, read_records(path, expected_sha256),
                               families=families)
    return {**report, "plan_sha256": PLAN, "transcript_sha256": expected_sha256}


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    sys.stdout.buffer.write(canonical_json(pilot_report(args.records, args.sha256)))
