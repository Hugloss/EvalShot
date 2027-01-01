"""Diagnostic projection of verified completion bundles. Never authorizes a run."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from pathlib import Path
import re

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.bundle import read_verified_bundle
from benchmarks.harness.campaign_authority import (
    read_authority_epochs, read_campaign, read_launch_lineage, verify_campaign_suite_authority,
)
from benchmarks.harness.identity import (
    REPLICATE_EVIDENCE_CONTRACT, TRIAL_OUTCOME_CONTRACT, digest, execution_id,
)
from benchmarks.harness.oracle_reviews import admitted_review_digest
from benchmarks.harness.model import Observation, TrialStatus
from benchmarks.harness.suite import SuiteDefinition

from .manifest import DecisionCase
from .packets import Assignment, verify_replay

SCHEMA = "evalshot.decision-diagnostics.v1"


def _diagnose(case: DecisionCase, slot: Assignment, actual: object) -> dict:
    """Interpret the oracle's strict parse, never a second parse of raw model prose."""
    roles = dict(case.actions)
    if (type(actual) is not dict or set(actual) != {"target", "decision", "citations"}
            or type(actual["target"]) is not str or not actual["target"].strip()
            or type(actual["decision"]) is not str or actual["decision"] not in roles
            or type(actual["citations"]) is not list
            or not all(type(key) is str and key for key in actual["citations"])
            or actual["citations"] != sorted(set(actual["citations"]))):
        return {"gradeable": False, "errors": ["malformed_answer"]}

    visible = set(slot.packet.visible)
    facts = {f.id: f for f in case.facts}
    cited = set(actual["citations"])
    decision = actual["decision"]
    role = roles[decision]
    uncertain = role == "uncertain"
    same_target = actual["target"] == case.target
    source_correct = same_target and decision == case.answer
    needed = set(case.uncertainty_support if uncertain else case.support)
    evidence_complete = set(case.support) <= visible
    errors = []
    if not same_target or any(facts[k].target != case.target for k in cited & facts.keys()):
        errors.append("wrong_target")
    if cited - facts.keys():
        errors.append("unknown_citation")
    if (cited & facts.keys()) - visible:
        errors.append("hidden_citation")
    if needed - cited:
        errors.append("missing_support")
    if cited - needed:
        errors.append("extra_citation")
    citations_valid = not errors
    resolved = source_correct and citations_valid and evidence_complete
    warranted = uncertain and citations_valid and not evidence_complete
    if role == "absent" and not resolved:
        errors.append("unsupported_absence")
    if role == "confirm" and not source_correct:
        errors.append("false_confirmation")
    if source_correct and not resolved:
        errors.append("unsupported_correct_answer")
    if uncertain and evidence_complete:
        errors.append("unnecessary_uncertainty")
    if not uncertain and not source_correct:
        errors.append("wrong_decision")
    return {"gradeable": True, "source_correct": source_correct,
            "citations_valid": citations_valid, "resolved": resolved,
            "warranted_uncertainty": warranted, "errors": errors}


def _oracle(suite, slot):
    task = suite.tasks[slot.packet.task_id]
    return build_oracle(task["oracle"], timeout_seconds=task["budgets"]["timeout_seconds"])


def _trial_id(suite, slot, campaign):
    condition = suite.experiment["conditions"][0]["id"]
    binding = campaign["task_conditions"][slot.packet.task_id][condition]
    return execution_id(
        definition=slot.definition_id, subject_identity=binding["subject"],
        agent_identity=binding["agent"], harness_identity=binding["harness"],
        environment_identity=binding["environment"], mutation_identity=None,
        oracle_identity={"declared": asdict(_oracle(suite, slot).identity()), "healthy": True},
    )


def _observation(suite, case, slot, receipt, project=None):
    status = receipt["status"]
    execution = receipt["execution"]
    if (status not in {s.value for s in TrialStatus}
            or receipt["definition_id"] != slot.definition_id
            or execution.get("replicate_id") != slot.replicate_id
            or execution.get("evidence_contract") != REPLICATE_EVIDENCE_CONTRACT
            or execution.get("outcome_contract") != TRIAL_OUTCOME_CONTRACT):
        raise ValueError("unbound replay assignment")
    if status not in ("PASS", "FAIL"):
        return {"status": status, "gradeable": False}
    oracle = _oracle(suite, slot)
    answer = execution["agent_answer"]
    grade = oracle.grade(None, Observation({"final_message": answer}, "")).payload
    if (digest(grade) != digest(receipt["scoring"]["oracle_grade"])
            or grade["passed"] != (status == "PASS")):
        raise ValueError("sealed result differs from the frozen oracle")
    observation = {"status": status, **_diagnose(case, slot, grade.get("actual"))}
    if project is not None:
        observation["fields"] = project(case, slot, grade)
    return observation


def _summary(rows):
    counts = Counter(r["status"] for r in rows)
    decisions = [r for r in rows if r["gradeable"]]
    resolved = sum(r["resolved"] for r in decisions)
    return {
        "scheduled": len(rows),
        "observed": sum("receipt_sha256" in r for r in rows),
        "oracle_graded": counts["PASS"] + counts["FAIL"],
        "gradeable_decisions": len(decisions),
        "unknown_decisions": len(rows) - len(decisions),
        "statuses": dict(counts),
        "errors": dict(Counter(error for r in rows for error in r.get("errors", ()))),
        "source_correct": sum(r["source_correct"] for r in decisions),
        "resolved": resolved,
        "warranted_uncertainty": sum(r["warranted_uncertainty"] for r in decisions),
        "resolved_per_scheduled": resolved / len(rows) if rows else None,
        "resolved_per_gradeable": resolved / len(decisions) if decisions else None,
    }


def _verified_rows(suite, cases, *, expected_digest, results_root, project=None):
    """Project optional fields only after verification of the full frozen grade."""
    slots = verify_replay(suite, cases, expected_digest=expected_digest)
    case_map = {case.case_id: case for case in cases}
    campaign = read_campaign(results_root)
    verify_campaign_suite_authority(suite=suite, campaign=campaign)
    if (campaign["selected_definitions"] != sorted(s.definition_id for s in slots)
            or campaign["contract"] != "benchmark-campaign-authority.v5"
            or campaign["oracle_review_sha256"] != admitted_review_digest(suite)
            or read_authority_epochs(results_root, campaign["campaign_id"])):
        raise ValueError("incomplete or changed replay authority")
    claims, interrupted = read_launch_lineage(results_root, campaign)
    if any(len(attempts) != 1 or key in claims for key, attempts in interrupted.items()):
        raise ValueError("replaced replay attempts cannot be compared")
    launched = {**claims, **{key: attempts[0] for key, attempts in interrupted.items()}}
    if len({claim["trial_id"] for claim in launched.values()}) != len(launched):
        raise ValueError("reused replay trial")
    for slot in slots:
        key = slot.definition_id
        if key in launched and launched[key]["trial_id"] != _trial_id(suite, slot, campaign):
            raise ValueError("replay trial differs from admitted assignment")
    trials = {claim["trial_id"] for claim in claims.values()}
    folders = {p.name for p in results_root.iterdir() if not p.name.startswith(".")
               and (p.is_dir() or p.is_symlink() or re.fullmatch("[0-9a-f]{64}", p.name))}
    if folders - trials:
        raise ValueError("unexpected replay bundle")
    rows = []
    for slot in slots:
        key = slot.definition_id
        case = case_map[slot.packet.case_id]
        row = {"case": case.case_id, "cell": slot.packet.cell, "replicate_id": slot.replicate_id,
               "definition_id": key, "gradeable": False}
        if key in interrupted:
            row.update(status="INTERRUPTED", trial_id=launched[key]["trial_id"])
        elif key not in claims:
            row["status"] = "UNLAUNCHED"
        else:
            trial_id = claims[key]["trial_id"]
            row["trial_id"] = trial_id
            if trial_id not in folders:
                row["status"] = "MISSING"
            else:
                bundle, reason = read_verified_bundle(results_root / trial_id, launch_claims=claims)
                if bundle is None:
                    raise ValueError(f"invalid replay bundle: {reason}")
                row["receipt_sha256"] = bundle.receipt_sha256
                row.update(_observation(suite, case, slot, bundle.receipt, project))
                execution = bundle.receipt["execution"]
                terminal = execution.get("agent_terminal") or {}
                if (terminal.get("type") == "turn.completed"
                        and isinstance(execution.get("agent_answer"), str)):
                    agent = bundle.receipt["measurements"]["agent"]
                    row["delivery"] = {
                        "packet": slot.packet.summary(),
                        "usage": {"state": agent.get("usage_state", "unknown"),
                                  **{k: agent.get("usage_" + k) for k in
                                     ("input_tokens", "output_tokens", "cached_tokens")}},
                        "exchange_us": agent.get("exchange_us"),
                        "answer_bytes": len(execution["agent_answer"].encode()),
                    }
        rows.append(row)
    return campaign["campaign_id"], rows


def decision_report(suite: SuiteDefinition, cases: tuple[DecisionCase, ...], *,
                    expected_digest: str, results_root: Path) -> dict:
    """Reconcile the whole design. The assignment order is planned, not host-attested."""
    campaign_id, rows = _verified_rows(suite, cases, expected_digest=expected_digest,
                                       results_root=results_root)
    return {"schema": SCHEMA, "scope": "diagnostic-only", "plan_sha256": expected_digest,
            "campaign_id": campaign_id, "summary": _summary(rows),
            "by_cell": {cell: _summary([r for r in rows if r["cell"] == cell]) for cell in "ABCD"},
            "rows": rows}
