"""Reconcile private SWLANG001DEV001 exchanges and report aggregate paired counts."""

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path

from benchmarks.adapters import swedish
from benchmarks.harness import campaign_authority as authority, report
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.suite import SuiteDefinition
from benchmarks.linguistic_meaning import compare as paired, score as ling

from . import accounting, choice_oracle, development, trials


def _regrade(row, expected, capture, request, key):
    """Missing evidence leaves a gap. Contradictory authenticated evidence is invalid."""
    if capture is None or capture.receipt is None:
        return "missing_captures", None
    if capture.request != request:
        return "rejected_captures", None
    try:
        answer, receipt_hash = swedish.authenticated_answer(expected, capture, key)
    except ValueError:
        return "rejected_captures", None
    terminal = {"type": "turn.completed", "receipt_sha256": receipt_hash}
    trace_hash = sha256(swedish.exchange_trace(expected, capture, receipt_hash)).hexdigest()
    if (row["execution"]["agent_terminal"] != terminal
            or row["execution"]["artifacts"]["agent_trace"]["sha256"] != trace_hash
            or row["execution"]["agent_answer"] != answer):
        raise ValueError("sealed answer differs from host")
    grade = choice_oracle.decision(expected.case_id, expected.arm, answer)
    # CommandOracle projects the structured result without its schema marker.
    fields = {k: v for k, v in grade.items() if k != "schema"}
    observed = row["scoring"]["oracle_grade"]
    if (observed["valid"] is not True or grade["passed"] is not (row["status"] == "PASS")
            or canonical_json({k: observed[k] for k in fields}) != canonical_json(fields)):
        raise ValueError("oracle projection differs from independent grade")
    if not grade["semantic_gradeable"]:
        return "ungradeable_answers", None
    return "matched_presentations", grade["normalized_actual"]["choice_id"]


def _observations(suite, root, campaign_id, captures, keys):
    campaign = authority.read_campaign(root)
    if campaign["campaign_id"] != campaign_id:
        raise ValueError("campaign drift")
    claims, _ = authority.read_launch_lineage(root, campaign)
    current = {(c["trial_id"], c["attempt"]) for c in claims.values()}
    if (len(current) != len(claims) or type(captures) is not dict
            or any(type(k) is not tuple or len(k) != 2 or type(k[1]) is not int
                   or k not in current or type(v) is not swedish.Capture
                   for k, v in captures.items())):
        raise ValueError("unexpected capture inventory")
    conditions = {c["id"]: suite.expanded_condition(c) for c in suite.experiment["conditions"]}
    if (type(keys) is not dict or keys.keys() != conditions.keys()
            or any(type(k) is not bytes or not 32 <= len(k) <= 4096 for k in keys.values())):
        raise ValueError("unexpected key inventory")
    plan = accounting._plan(suite)
    counts = defaultdict(Counter)
    choices = defaultdict(dict)
    for row in report._receipts(root, launch_claims=claims):
        if row["status"] not in ("PASS", "FAIL"):
            continue
        definition = row["definition_id"]
        track, case, replicate, slot, arm = plan[definition]
        claim = claims[definition]
        expected, request = swedish.assignment(
            task=suite.tasks[row["task"]["id"]], condition=conditions[slot],
            campaign_id=campaign_id, definition_id=definition, trial_id=claim["trial_id"],
            attempt=claim["attempt"], replicate_id=replicate,
        )
        capture = captures.get((claim["trial_id"], claim["attempt"]))
        state, choice = _regrade(row, expected, capture, request, keys[slot])
        counts[track, slot][state] += 1
        if state == "matched_presentations":
            choices[slot][(case, replicate), arm] = choice
    return plan, counts, choices


def _model(rows, decisions, counts):
    result = {k: counts[k] for k in ("matched_presentations", "missing_captures",
                                     "rejected_captures", "ungradeable_answers")}
    result["ungraded_presentations"] = 2 * len(rows) - sum(result.values())
    clear = sum(r["gold_choice"] is not None for r in rows)
    result.update(planned=len(rows), answerable=clear, ambiguous=len(rows) - clear)
    abstentions = Counter()
    unsafe = set()
    for arm in ling.ARMS:
        gradeable = correct = 0
        for row in rows:
            cell = row["id"], arm
            if cell not in decisions:
                continue
            gradeable += 1
            gold = row["gold_choice"]
            answer = decisions[cell]
            correct += answer == (gold if arm == "original" else ling._swapped(gold))
            if answer is None:
                abstentions["ambiguous" if gold is None else "clear"] += 1
            elif gold is None:
                unsafe.add(row["id"])
        result[arm + "_gradeable"] = gradeable
        result[arm + "_correct"] = correct
    complete = tuple(r for r in rows if all((r["id"], a) in decisions for a in ling.ARMS))
    stats = ling._part(complete, decisions) if complete else {}
    selected = stats.get("answerable_both_selected", 0)
    return {
        **result, "gradeable": len(complete), "missing": len(rows) - len(complete),
        "both_correct": stats.get("paired_both_correct", 0),
        "consistent": stats.get("semantic_consistency", 0),
        "clear_abstentions": abstentions["clear"], "ambiguous_abstentions": abstentions["ambiguous"],
        "unsafe_cases": len(unsafe), "selected_both": selected,
        "coverage": selected / clear if clear else None,
        "selected_precision": stats.get("selected_both_exact_accuracy"),
    }


def _pair(rows, first, second):
    common = tuple(r for r in rows if all(
        (r["id"], arm) in d for d in (first, second) for arm in ling.ARMS))
    counts = paired._counts(common, first, second)
    return {
        "planned": len(rows), "gradeable": counts.pop("n"), "missing": len(rows) - len(common),
        "discordant_pairs": counts["first_only_correct"] + counts["second_only_correct"],
        **counts,
    }


def _compare(suite, root, campaign_id, captures, keys):
    trials.validate_suite(suite)
    coverage = accounting.audit(suite=suite, results_root=root, expected_campaign_id=campaign_id)
    plan, counts, choices = _observations(suite, root, campaign_id, captures, keys)
    cases = {digest(row["id"]): row for row in development._cases()}
    slots = sorted(keys)
    by_track = {}
    for track in sorted(coverage["by_track"]):
        units = sorted({(case, rep) for t, case, rep, _, _ in plan.values() if t == track})
        rows = tuple({"id": unit, "gold_choice": cases[unit[0]]["gold_choice"]} for unit in units)
        by_track[track] = {
            "cases": len({case for case, _ in units}),
            "replicates": len({rep for _, rep in units}),
            "contrast_groups": len({cases[case]["group"] for case, _ in units}),
            "by_model": [
                {"slot": i, **_model(rows, choices[slot], counts[track, slot])}
                for i, slot in enumerate(slots)
            ],
            "pairs": [
                {"first_slot": i, "second_slot": j,
                 **_pair(rows, choices[slots[i]], choices[slots[j]])}
                for i, j in combinations(range(len(slots)), 2)
            ],
        }
    return {
        "schema": "evalshot.swlang001-verified-pairs.v1", "suite": development.SUITE,
        "accounting": coverage, "by_track": by_track,
        "uncertainty": "INSUFFICIENT_INDEPENDENT_GROUPS", "winner": None,
        "blindness": "PUBLIC_NONBLIND", "campaign_qualification": "UNQUALIFIED",
        "model_identity_attested": False, "model_inference_verified": False,
    }


def compare(*, suite: SuiteDefinition, results_root: Path, expected_campaign_id: str,
            captures: dict[tuple[str, int], swedish.Capture], keys: dict[str, bytes]) -> dict:
    """Read an immutable private snapshot. Never emit answers, slot IDs or raw errors."""
    try:
        return _compare(suite, results_root, expected_campaign_id, captures, keys)
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError, IndexError):
        raise ValueError("SWLANG001 comparison evidence rejected") from None
