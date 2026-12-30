"""Regrade private SVTEST001 exchanges and return only allowlisted counts."""

from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path

from benchmarks.adapters import completion
from benchmarks.harness.identity import canonical_json

from . import accounting, hidden, hidden_oracle


_DECISIONS = ("decisions", "correct", "abstentions", "answerable", "covered",
              "ambiguous", "unsafe_guesses")
_BINARY = ("positives", "negatives", "true_positives", "false_positives", "misses")
_BOUNDARY = ("words", "exact_words", "abstentions", "matched_gaps",
             "predicted_gaps", "reference_gaps")
_GAPS = ("missing_captures", "rejected_captures", "ungradeable_answers")


def _outcomes(suite, task):
    kind = task["oracle"]["configuration"]["kind"]
    if kind == "boundary":
        stratum = hidden.stratum(suite, task)
        if stratum not in ("compound", "derivation", "stem"):
            raise ValueError("invalid stratum")
        return ("boundary_" + stratum,)
    if kind == "synonym":
        return ("equivalent", "grammatical")
    if kind in ("choice", "compound_meaning", "figurative"):
        return (kind,)
    raise ValueError("invalid kind")


def _regrade(suite, task, condition, row, claim, campaign_id, replicate, capture, key):
    if row["status"] not in ("PASS", "FAIL"):
        return "ungraded_presentations", None
    if capture is None or capture.receipt is None:
        return "missing_captures", None
    expected, request = hidden.HiddenCompletion.assignment(
        suite=suite, task=task, condition=condition, campaign_id=campaign_id,
        definition_id=row["definition_id"], trial_id=claim["trial_id"],
        attempt=claim["attempt"], replicate_id=replicate, for_report=True,
    )
    if (capture.request != request or type(capture.response) is not bytes
            or len(capture.response) > completion.response_limit(task)):
        return "rejected_captures", None
    try:
        answer, pin = completion.authenticated_answer(expected, capture, key)
    except ValueError:
        return "rejected_captures", None
    execution = row["execution"]
    trace = completion.exchange_trace(expected, capture, pin)
    if (execution["agent_answer"] != answer
            or execution["agent_terminal"] != {"type": "turn.completed", "receipt_sha256": pin}
            or execution["artifacts"]["agent_trace"]["sha256"] != sha256(trace).hexdigest()):
        raise ValueError("inconsistent sealed exchange")
    grade = hidden.grade(suite, task, answer)
    if (grade["valid"] is not True or grade["passed"] is not (row["status"] == "PASS")
            or canonical_json(grade) != canonical_json(row["scoring"]["oracle_grade"])):
        raise ValueError("inconsistent sealed grade")
    if not grade["semantic_gradeable"]:
        return "ungradeable_answers", None
    return "matched_presentations", grade


def _pair(planned, first, second):
    common = first.keys() & second.keys()
    both = sum(first[u] and second[u] for u in common)
    left = sum(first[u] for u in common) - both
    right = sum(second[u] for u in common) - both
    return {
        "planned": planned, "gradeable": len(common), "missing": planned - len(common),
        "both_correct": both, "first_only_correct": left, "second_only_correct": right,
        "both_wrong": len(common) - both - left - right,
        "discordant_pairs": left + right, "second_minus_first_correct": right - left,
    }


def _summary(axis, units, slots, observations):
    """Keep arm-specific counts. Compare aligned decisions once per case and replicate."""
    boundary = axis.startswith("boundary_")
    arms = ("original",) if boundary else ("original", "swapped")
    width = 1 if boundary or axis == "choice" else 2
    fields = _BOUNDARY if boundary else (_DECISIONS if width == 1 else _DECISIONS + _BINARY)
    planned = len(units) * width
    models, results = [], []
    for i, slot in enumerate(slots):
        counts = Counter()
        totals = {arm: dict.fromkeys(fields, 0) for arm in arms}
        complete = {}
        for unit in units:
            ordered = []
            for arm in arms:
                # Cells keep only per-decision correctness and integer metrics.
                state, values = observations.get((slot, unit, arm), ("ungraded_presentations", None))
                counts[state] += 1
                if values is None:
                    continue
                correct, metrics = values[axis]
                if len(correct) != width or any(type(v) is not bool for v in correct):
                    raise ValueError("unexpected decision count")
                ordered.append(correct)
                for field in fields:
                    if type(metrics[field]) is not int or metrics[field] < 0:
                        raise ValueError("invalid count")
                    totals[arm][field] += metrics[field]
            if len(ordered) == len(arms):
                for index in range(width):
                    complete[unit, index] = all(decisions[index] for decisions in ordered)
        results.append(complete)
        models.append({
            "slot": i, "planned": planned, "gradeable": len(complete),
            "missing": planned - len(complete), "jointly_correct": sum(complete.values()),
            "planned_presentations": len(units) * len(arms),
            **{name: counts[name] for name in (*_GAPS, "matched_presentations", "ungraded_presentations")},
            **totals,
        })
    return {
        "by_model": models,
        "pairs": [{"first_slot": i, "second_slot": j, **_pair(planned, results[i], results[j])}
                  for i, j in combinations(range(len(slots)), 2)],
    }


def _verified_data(suite, root, campaign_id, captures, keys, *, study_commit=None):
    """Reconstruct once. Only internal study reporting needs the individual grades."""
    hidden.check_store(root)
    hidden.validate_suite(suite, for_report=True)
    hidden.verify_keys(suite, keys)
    slots = {c["id"]: suite.expanded_condition(c) for c in suite.experiment["conditions"]}
    plan = {}
    units = defaultdict(set)
    for row in suite.trial_definitions():
        task = suite.tasks[row["task_id"]]
        ref = task["oracle"]["configuration"]
        if row["definition_id"] in plan or ref["track"] not in accounting.TRACKS:
            raise ValueError("invalid plan")
        unit = (ref["case_id"], row["replicate_id"])
        for axis in _outcomes(suite, task):
            units[ref["track"], axis].add(unit)
        plan[row["definition_id"]] = (row["condition_id"], unit, task)
    claims, history, receipts, summary = accounting._native_evidence(
        suite, root, campaign_id, plan, study_commit=study_commit)
    current = {(c["trial_id"], c["attempt"]) for c in claims.values()}
    if (len(current) != len(claims) or type(captures) is not dict
            or any(type(k) is not tuple or len(k) != 2 or type(k[1]) is not int
                   or k not in current or type(v) is not completion.Capture
                   for k, v in captures.items())):
        raise ValueError("foreign capture")

    observations, grades = {}, {}
    counts = Counter()
    for row in receipts:
        definition = row["definition_id"]
        slot, unit, task = plan[definition]
        claim = claims[definition]
        ref = task["oracle"]["configuration"]
        cell = (slot, unit, ref["arm"])
        capture = captures.get((claim["trial_id"], claim["attempt"]))
        state, grade = _regrade(suite, task, slots[slot], row, claim, campaign_id,
                                unit[1], capture, keys[slot])
        counts[state] += 1
        values = None
        if grade is not None:
            if study_commit is not None:
                grades[slot, *unit, ref["arm"]] = grade
            if ref["kind"] == "boundary":
                axis, = _outcomes(suite, task)
                values = {axis: ([grade["passed"]], grade["metrics"]["boundary"])}
            else:
                vectors = hidden_oracle.axis_outcomes(
                    ref["kind"], hidden.gold_bytes(suite, task), grade["normalized_actual"], ref["arm"])
                values = {axis: (vectors[axis], grade["metrics"][axis])
                          for axis in _outcomes(suite, task)}
        observations[cell] = state, values

    summary.update({name: counts[name] for name in _GAPS})
    summary["gradeable"] = counts["matched_presentations"]
    summary["ungradeable_published"] = len(receipts) - summary["gradeable"]
    snapshot = (claims, history, receipts) if study_commit is not None else None
    return sorted(slots), units, observations, summary, grades, snapshot


def _compare(suite, root, campaign_id, captures, keys):
    slots, units, observations, summary, _, _ = _verified_data(suite, root, campaign_id, captures, keys)
    by_track = {}
    for track in sorted({t for t, _ in units}):
        group = {axis: items for (t, axis), items in units.items() if t == track}
        by_track[track] = {
            "cases": len({case for items in group.values() for case, _ in items}),
            "replicates": len({rep for items in group.values() for _, rep in items}),
            "by_outcome": {axis: _summary(axis, items, sorted(slots), observations)
                           for axis, items in sorted(group.items())},
        }
    return {
        "schema": "evalshot.svtest001-report.v1", "accounting": summary, "by_track": by_track,
        "campaign_qualification": "UNQUALIFIED", "model_inference_verified": False,
        "publication_authorized": False, "winner": None,
    }


def compare(*, suite: hidden.HiddenSuite, results_root: Path, expected_campaign_id: str,
            captures: dict[tuple[str, int], completion.Capture], keys: dict[str, bytes]) -> dict:
    """Read an immutable private snapshot. Disclose no private data on failure."""
    try:
        return _compare(suite, results_root, expected_campaign_id, captures, keys)
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError, IndexError):
        pass
    raise ValueError("SVTEST001 comparison evidence rejected")
