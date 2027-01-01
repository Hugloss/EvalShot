"""Reconcile caller-review campaigns using only admitted bundles and launch records."""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from benchmarks.adapters.caller_review import READS, TRANSITION, caller_profile, tool_summary
from benchmarks.harness.caller_pairs import (
    CallerDiagnostics, CallerObservation, CallerSlot, caller_pair_report, paired_review_report,
)
from benchmarks.harness.caller_readback import (
    CallerReadbackError, common_runtime_digest, read_caller_campaign,
)
from benchmarks.harness.caller_transition import ToolEvidence, TurnEvidence, _check_turn
from benchmarks.harness.campaign_authority import read_campaign
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.suite import SuiteDefinition


@dataclass(frozen=True)
class CallerReview:
    """Independent post-run annotations. Reviews do not override the sealed grade."""
    receipt_sha256: str
    reviewer_id: str
    diagnostics: CallerDiagnostics


def _check(ok, reason):
    if not ok:
        raise CallerReadbackError(reason)


def _observe(slot, record, profile, reviews, sessions):
    if record.bundle is None:
        return CallerObservation(slot, record.trial_id, record.status.upper())
    receipt = record.bundle.receipt
    status = receipt["status"]
    raw = record.bundle.agent_trace
    execution = receipt["execution"]
    # Even an ungradeable attempt consumes its workspace and all observed
    # session/state identities. It must not donate state to a later worker.
    roots = {("workspace", execution["workspace_root"])}
    for line in (raw or b"").splitlines():
        obj = json.loads(line)
        for key in ("session_id", "state_id"):
            value = obj.get(key)
            if isinstance(value, str) and value.strip():
                roots.add((key, value))
    _check(sessions.isdisjoint(roots), "reused caller session, state or workspace")
    sessions.update(roots)
    if status not in ("PASS", "FAIL"):
        return CallerObservation(slot, record.trial_id, status)
    terminal = execution["agent_terminal"]
    proof = terminal["caller_review"]
    transition = profile.transitions.get(slot.case)
    prompt = receipt["task"]["prompt"]
    prompts = (prompt, TRANSITION) if transition else (prompt,)
    _check(
        terminal["type"] == "turn.completed" and proof["verified"] is True
        and proof["contract"] == "evalshot.caller-turns.v1"
        and proof["attempt_id"] == record.trial_id
        and proof["plan_sha256"] == (transition or hashlib.sha256(prompt.encode()).hexdigest())
        and proof["edit_verified"] is bool(transition)
        and proof["turns"] == len(prompts)
        and all(re.fullmatch("[a-f0-9]{64}", proof[name]) for name in ("before_sha256", "after_sha256"))
        and (proof["before_sha256"] != proof["after_sha256"]) == bool(transition)
        and raw and hashlib.sha256(raw).hexdigest() == proof["trace_sha256"],
        "invalid caller turn binding",
    )
    turns, ids = [], set()
    config = receipt["authority"]["agent"]["observed"]["native_config_observation"]
    for line, message in zip(raw.splitlines(keepends=True), prompts, strict=True):
        obj = json.loads(line)
        _check(canonical_json(obj) == line, "noncanonical caller evidence")
        obj["tools"] = tuple(ToolEvidence(**item) for item in obj["tools"])
        turn = TurnEvidence(**obj)
        turns.append(turn)
        _check_turn(turn, turns[0], record.trial_id, message, ids)
        for tool in turn.tools:
            _check(tool.name in config["tools"] and tool.channel == (
                "repository" if tool.name in READS else config["channel"]
            ), "unverified caller channel")
    _check(isinstance(turns[-1].final_message, str) and turns[-1].final_message.strip()
           and turns[-1].final_message == execution["agent_answer"], "different terminal answer")
    if transition:
        _check(any(t.request_id == proof["witness_request_id"] and t.path and t.line
                   for t in turns[0].tools), "missing original caller observation")
    tools = [tool for item in turns for tool in item.tools]
    observed = receipt["measurements"]["agent"]
    recomputed = {
        "input_tokens": sum(t.input_tokens for t in turns),
        "output_tokens": sum(t.output_tokens for t in turns),
        "duration_ms": sum(t.duration_ms for t in turns),
        "tool_calls": len(tools), "tool_errors": sum(t.error is not None for t in tools),
        "followups": max(0, len(tools) - 1), **tool_summary(tools, config["channel"]),
    }
    _check(canonical_json({k: observed[k] for k in recomputed}) == canonical_json(recomputed),
           "caller totals differ from the sealed turns")
    found = reviews.pop(record.bundle.receipt_sha256, [])
    diagnostics = None
    if found:
        _check(len(found) == 2 and len({r.reviewer_id.strip() for r in found}) == 2
               and all(r.reviewer_id.strip() for r in found)
               and found[0].diagnostics == found[1].diagnostics,
               "independent caller adjudication missing or disputed")
        diagnostics = found[0].diagnostics
    return CallerObservation(
        slot, record.trial_id, status, use=observed["subject_use"],
        input_tokens=observed["input_tokens"], output_tokens=observed["output_tokens"],
        worker_requests=observed["tool_calls"], tool_errors=observed["tool_errors"],
        setup_ms=observed["setup_ms"], edit_ms=observed["edit_ms"],
        first_use_ms=observed.get("first_use_ms"), later_work_ms=observed.get("later_work_ms"),
        elapsed_ms=observed["elapsed_ms"], diagnostics=diagnostics,
    )


def build_caller_study(
    campaigns: Iterable[tuple[SuiteDefinition, Path]], *, reviews: Iterable[CallerReview] = (),
) -> dict:
    """Require the full comparison grid for each supplied split. No live verdict."""
    annotations = {}
    for review in reviews:
        annotations.setdefault(review.receipt_sha256, []).append(review)
    slots, outcomes, sessions = [], [], set()
    scopes, identities, sources, grids = set(), set(), {}, set()
    inputs, surfaces = {}, {}
    profiles = set()
    for suite, root in campaigns:
        p = caller_profile(suite)
        profiles.add((p.schema, p.design))
        _check(len(profiles) == 1, "mixed caller study designs")
        records = read_caller_campaign(suite=suite, results_root=root)
        campaign = read_campaign(root)
        _check(records[0].campaign_id == campaign["campaign_id"], "campaign changed during read")
        grid = (p.split, p.channel, p.effort, p.cache, p.comparator)
        _check(grid not in grids, "duplicate caller campaign")
        grids.add(grid)
        scopes.add(p.scope)
        for role, subject in suite.subjects.items():
            _check(sources.setdefault(role, digest(subject)) == digest(subject),
                   "mixed caller subject definitions")
        for record in records:
            task, arm = record.task_id, record.subject_id
            authority = campaign["task_conditions"][task][record.condition_id]
            identities.add((p.host, p.host_sha256, p.model, common_runtime_digest(authority)))
            obs = authority["agent"]["native_config_observation"]
            surface = (obs["catalog_sha256"], tuple(obs["tools"]))
            _check(surfaces.setdefault((arm, p.channel), surface) == surface,
                   "caller tool exposure changed across campaigns")
            case_identity = (digest(suite.tasks[task]), campaign["task_inputs"][task],
                             p.transitions.get(task), obs["guidance_sha256"])
            _check(inputs.setdefault((p.split, task), case_identity) == case_identity,
                   "caller prompt, oracle, mutation or inputs changed across campaigns")
            slot = CallerSlot(p.split, task, p.channel, p.cache, p.effort, p.comparator,
                              record.replicate_id, arm, record.definition_id)
            slots.append(slot)
            try:
                outcomes.append(_observe(slot, record, p, annotations, sessions))
            except (TypeError, KeyError, ValueError, AttributeError) as exc:
                raise CallerReadbackError("inconsistent caller observation") from exc
    _check(len(scopes) == len(identities) == 1, "mixed or absent caller runtime authority")
    _check(not annotations, "reviews outside the gradeable caller population")
    _, design = profiles.pop()
    report = (paired_review_report(design, slots, outcomes) if design
              else caller_pair_report(slots, outcomes))
    report["evidence_scope"] = scopes.pop()
    return report
