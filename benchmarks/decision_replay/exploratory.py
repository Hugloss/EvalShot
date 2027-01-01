"""Descriptive transcript readback. No campaign, host receipts or inferred usage."""

from collections import Counter
from hashlib import sha256

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.model import Observation

from .factorial import COSTS, _aggregate
from .packets import _grid, _oracle
from .scoring import _diagnose

SCHEMA = "evalshot.exploratory-decisions.v1"
FIELDS = {"definition_id", "reader", "input_sha256", "answer"}


def _components(grade):
    """Post-hoc field agreement only. Never repair, re-grade or populate missing cells."""
    actual = grade.get("actual")
    if (type(actual) is not dict or set(actual) != {"target", "decision", "citations"}
            or type(actual["target"]) is not str or type(actual["decision"]) is not str
            or type(actual["citations"]) is not list
            or not all(type(k) is str for k in actual["citations"])):
        return None
    expected = grade["expected"]
    # Preserve multiplicity. An extra duplicate is not an ordering error.
    matches = sorted(actual["citations"]) == expected["citations"]
    target = actual["target"] == expected["target"]
    action = actual["decision"] == expected["decision"]
    return {"target_matches": target, "action_matches": action,
            "citations_match_ignoring_order": matches,
            "unsorted": actual["citations"] != sorted(actual["citations"]),
            "order_only_failure": matches and target and action and not grade["passed"]}


def _transcript_rows(slots, cases, repeats, records, *, project=None):
    """Share assignment validation and the original strict parse across projections."""
    grid, order = _grid(cases, repeats)
    if len(slots) != len(order) or len(records) != len(order):
        raise ValueError("one transcript record required per scheduled assignment")
    seen, readers, rows = set(), set(), []
    for slot, assignment, record in zip(slots, order, records, strict=True):
        case, packet = grid[assignment["task_id"]]
        summary = packet.summary()
        if (slot.packet != packet or slot.replicate_id != assignment["replicate_id"]
                or slot.definition_id in seen or type(record) is not dict or set(record) != FIELDS
                or record["definition_id"] != slot.definition_id
                or record["input_sha256"] != summary["sha256"]):
            raise ValueError("unmatched or repeated transcript assignment")
        reader, answer = record["reader"], record["answer"]
        if type(reader) is not str or not reader.strip() or reader != reader.strip() or reader in readers:
            raise ValueError("expected a distinct reader ID")
        seen.add(slot.definition_id)
        readers.add(reader)
        row = dict(definition_id=slot.definition_id, reader=reader, case=case.case_id,
                   cell=packet.cell, replicate_id=slot.replicate_id, input_sha256=summary["sha256"],
                   delivery=None, status="MISSING", gradeable=False, errors=[],
                   posthoc=None, costs=dict.fromkeys(COSTS))
        if answer is not None:
            if type(answer) is not str:
                raise ValueError("expected original answer text or None")
            oracle = build_oracle(_oracle(case, packet), timeout_seconds=30)
            grade = oracle.grade(None, Observation({"final_message": answer}, "")).payload
            row.update(_diagnose(case, slot, grade.get("actual")))
            row.update(status="PASS" if grade["passed"] else "FAIL", posthoc=_components(grade),
                       delivery={"source": "transcript", "packet": summary})
            if project is not None:
                row["fields"] = project(case, slot, grade)
            row["costs"]["packet_bytes"] = summary["bytes"]
            try:
                raw = answer.encode()
            except UnicodeEncodeError:
                # The strict oracle rejects lone surrogates. No valid UTF-8 bytes exist.
                pass
            else:
                row["costs"]["answer_bytes"] = len(raw)
                row["answer_sha256"] = sha256(raw).hexdigest()
        rows.append(row)
    return rows


def exploratory_report(slots, cases, repositories, repeats, records):
    """Match one record per verified assignment in order. Use None for a missing answer.

    An input digest matches the declared packet only. It cannot prove delivery,
    reader isolation, model settings or the order in which sessions ran.
    """
    rows = _transcript_rows(slots, cases, repeats, records)
    components = [r["posthoc"] for r in rows if r["posthoc"] is not None]
    summary = {
        "statuses": dict(Counter(r["status"] for r in rows)),
        "gradeable": sum(r["gradeable"] for r in rows),
        "errors": dict(Counter(e for r in rows for e in r["errors"])),
        "posthoc": {
            "comparable": len(components),
            "field_counts": dict(Counter(k for c in components for k, matched in c.items() if matched)),
            "wrong_action_with_expected_ids": sum(c["citations_match_ignoring_order"]
                                                  and not c["action_matches"] for c in components),
        },
    }
    return {"schema": SCHEMA, "scope": "exploratory transcript only",
            "model_inference_verified": False, "fresh_sessions_and_order_attested": False,
            "host": None, "environment": None, "repositories": dict(repositories),
            "summary": summary, "rows": rows, **_aggregate(rows, repositories, repeats)}
