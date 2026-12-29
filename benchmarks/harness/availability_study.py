"""Explicit native availability study; historical subject-use reports stay unchanged.

This read-only projection keeps every frozen assignment in the primary analysis.
Server catalog admission and native tool returns do not attest model input.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from benchmarks.adapters.codex import (
    _final_message,
    _metrics as codex_metrics,
    _tracked_tool_name,
    parse_codex_jsonl,
)
from benchmarks.adapters.opencode_native import (
    _assistant_messages,
    _metrics as opencode_metrics,
    _parts,
    _tool_name,
)
from benchmarks.adapters.oracles import _unique_json_object
from benchmarks.harness.campaign_authority import (
    CampaignAuthorityError,
    read_campaign,
    verify_campaign_suite_authority,
)
from benchmarks.harness.identity import digest
from benchmarks.harness.oracle_reviews import admitted_review_digest
from benchmarks.harness.report import (
    ReportError, _native_semantic_success, _verified_bundles, build_report,
)
from benchmarks.harness.suite import SuiteDefinition, load_suite
from benchmarks.tool_routing import classify_tool, is_subject_tool


SCHEMA = "evalshot.native-availability-study.v3"
NOTICE_SCHEMA = "evalshot.native-availability-study.v4"
CAMPAIGN_SCHEMA = "evalshot.native-availability-study.v5"
SCHEMAS = (SCHEMA, NOTICE_SCHEMA, CAMPAIGN_SCHEMA)



def _completed_tool_order_diagnostic(
    metrics: dict[str, Any], trace_state: str, subject: str
) -> dict[str, Any]:
    """Observations of completed tools, not decision, request, or attention proof."""
    unknown = {
        "state": "UNKNOWN",
        "first_completed_tool": None,
        "first_completed_class": None,
        "subject_first_completed": None,
        "subject_first_completed_ordinal": None,
    }
    if trace_state != "COMPLETE_MCP_TELEMETRY":
        return unknown
    sequence = metrics.get("tool_sequence")
    ordinals = metrics.get("subject_tool_call_ordinals")
    if (
        not isinstance(sequence, list)
        or not all(isinstance(item, str) and item for item in sequence)
        or not isinstance(ordinals, list)
        or not all(type(item) is int and 1 <= item <= len(sequence) for item in ordinals)
        # Recheck adapter-supplied ordinals against the same canonical routing
        # classifier used for the displayed tool names. Ordinals that disagree
        # with the observed completion sequence cannot qualify as first-tool
        # evidence, including false zero, duplicates and reordered calls.
        or ordinals != [
            i for i, name in enumerate(sequence, 1)
            if is_subject_tool(name, subject)
        ]
    ):
        return unknown
    first = sequence[0] if sequence else None
    return {
        "state": "OBSERVED_COMPLETION_ORDER",
        "first_completed_tool": first,
        "first_completed_class": (
            classify_tool(first, subject=subject) if first is not None else None
        ),
        "subject_first_completed": (
            is_subject_tool(first, subject) if first is not None else False
        ),
        "subject_first_completed_ordinal": ordinals[0] if ordinals else None,
    }


def _codex_tool_lifecycle_conflict(events: list[dict[str, Any]]) -> bool:
    """Require stable item/tool identity through starts, updates and completions.

    Historical completion-only traces remain valid evidence of completion.
    Updates may occur without a visible start but cannot rewrite an item ID's
    type, MCP server, or operation, nor follow a completion.
    """
    identities: dict[str, tuple[object, str | None]] = {}
    completions: set[str] = set()
    for event in events:
        phase = event.get("type")
        if phase not in {"item.started", "item.updated", "item.completed"}:
            continue
        item = event.get("item")
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            return True
        identity = item["id"]
        kind = (item.get("type"), _tracked_tool_name(item))
        if identity in identities and identities[identity] != kind:
            return True
        if phase == "item.started":
            if identity in identities:
                return True
        elif phase == "item.updated":
            if identity in completions:
                return True
        else:
            if identity in completions:
                return True
            completions.add(identity)
        identities[identity] = kind
    return False


def _codex_started_tool_order(
    events: list[dict[str, Any]], trace_state: str, subject: str
) -> dict[str, Any]:
    """Only complete, matching native start/completion pairs prove start order.

    This records observable tool starts, not the model's internal decision order,
    delivery of tool results to a model, or tool usefulness. Older completion-
    only JSONL does not claim a start order.
    """
    unknown = {
        "state": "UNKNOWN",
        "first_started_tool": None,
        "first_started_class": None,
        "subject_first_started": None,
        "subject_first_started_ordinal": None,
    }
    if trace_state != "COMPLETE_MCP_TELEMETRY":
        return unknown
    started: dict[str, str] = {}
    completed: dict[str, str] = {}
    order: list[str] = []
    for event in events:
        phase = event.get("type")
        if phase not in {"item.started", "item.completed"}:
            continue
        item = event.get("item")
        if not isinstance(item, dict):
            return unknown
        name = _tracked_tool_name(item)
        if name is None:
            continue
        identity = item.get("id")
        if not isinstance(identity, str) or not identity:
            return unknown
        if phase == "item.started":
            if identity in started:
                return unknown
            started[identity] = name
            order.append(name)
        else:
            if identity in completed or identity not in started:
                return unknown
            completed[identity] = name
    if started != completed:
        return unknown
    first = order[0] if order else None
    ordinal = next(
        (i for i, name in enumerate(order, 1) if is_subject_tool(name, subject)),
        None,
    )
    return {
        "state": "OBSERVED_START_ORDER",
        "first_started_tool": first,
        "first_started_class": (
            classify_tool(first, subject=subject) if first is not None else None
        ),
        "subject_first_started": (
            is_subject_tool(first, subject) if first is not None else False
        ),
        "subject_first_started_ordinal": ordinal,
    }


def _codex_subject_start_observed(
    events: list[dict[str, Any]], subject: str
) -> bool | None:
    """Observe a start within one native thread/turn, never return or model use."""
    if not events or events[0].get("type") != "thread.started":
        return None
    # An isolated tool event without its turn boundary, or a post-terminal
    # event, cannot establish that the selected native run initiated the call.
    turns = [
        index for index, event in enumerate(events)
        if event.get("type") == "turn.started"
    ]
    if len(turns) != 1:
        return None
    start = turns[0]
    if start <= 0:
        return None
    terminal = next(
        (
            index for index in range(start + 1, len(events))
            if events[index].get("type") in {"turn.completed", "turn.failed", "error"}
        ),
        len(events),
    )
    for event in events[start + 1 : terminal]:
        if event.get("type") != "item.started":
            continue
        item = event.get("item")
        if (
            isinstance(item, dict)
            and isinstance(item.get("id"), str)
            and item["id"]
            and item.get("type") == "mcp_tool_call"
            and item.get("server") == subject
            and isinstance(item.get("tool"), str)
            and item["tool"]
        ):
            return True
    # Completion-only hosts and incomplete exports cannot prove no start.
    return None


def _codex_items_within_turn(events: list[dict[str, Any]]) -> bool:
    """Native item telemetry must occur after turn start and before its end."""
    turn_start = next(
        (i for i, event in enumerate(events) if event.get("type") == "turn.started"),
        None,
    )
    return turn_start is not None and all(
        turn_start < i < len(events) - 1
        for i, event in enumerate(events)
        if event.get("type") in {"item.started", "item.updated", "item.completed"}
    )


def _instruction_notice(message: dict[str, Any]) -> bool:
    """Recognize only a text-only native catalog update, never a tool event."""
    if set(message) != {"type", "id", "time", "metadata", "description", "text"}:
        return False
    meta = message["metadata"]
    if not isinstance(meta, dict) or set(meta) != {
        "notice", "instructionSources", "instructionDelta",
    }:
        return False
    sources = meta["instructionSources"]
    delta = meta["instructionDelta"]
    timestamp = message["time"]
    return (
        message["type"] == "system"
        and isinstance(message["id"], str) and message["id"].startswith("msg_")
        and isinstance(timestamp, dict) and set(timestamp) == {"created"}
        and type(timestamp["created"]) is int
        and meta["notice"] == "instructions"
        and sources == ["core/codemode", "core/mcp-guidance"]
        and isinstance(delta, dict) and set(delta) == set(sources)
        and all(isinstance(v, str) and re.fullmatch(r"[a-f0-9]{64}", v) for v in delta.values())
        and message["description"] == "Instructions updated: " + ", ".join(sources)
        and isinstance(message["text"], str)
        and message["text"].startswith("Code Mode catalog updated.\n")
    )


def inspect_opencode_export(
    exported: object, *, subject: str, terminal_complete: bool,
    schema: str = SCHEMA,
) -> tuple[dict[str, Any], str | None, str]:
    """Use the same telemetry completeness gate for availability and confusion."""
    if not isinstance(exported, dict) or not isinstance(exported.get("messages"), list):
        return {}, None, "UNKNOWN"
    messages = exported["messages"]
    for message in messages:
        if not isinstance(message, dict):
            return {}, None, "UNKNOWN"
        if schema in (NOTICE_SCHEMA, CAMPAIGN_SCHEMA) and message.get("type") == "system":
            if not _instruction_notice(message):
                return {}, None, "UNKNOWN"
            continue
        if isinstance(message.get("info"), dict) and "parts" in message:
            role = message["info"].get("role")
            parts = message["parts"]
        else:
            role = message.get("type")
            parts = message.get("content", [] if role in ("user", "idle") else None)
        if (
            role not in ("assistant", "user", "idle")
            or not isinstance(parts, list)
            or any(not isinstance(part, dict) for part in parts)
            or ("parts" in message and "content" in message)
            or (role != "assistant" and any(p.get("type") == "tool" for p in parts))
        ):
            return {}, None, "UNKNOWN"

    assistants = _assistant_messages(exported)
    if not assistants:
        return {}, None, "UNKNOWN"
    metrics = opencode_metrics(exported, mcp_servers=(subject,), selected_server=subject)
    last = _parts(assistants[-1:])
    last_tool = max((i for i, p in enumerate(last) if p.get("type") == "tool"), default=-1)
    final = "\n".join(
        p["text"] for p in last[last_tool + 1:]
        if p.get("type") == "text" and isinstance(p.get("text"), str)
    ).strip() or None
    complete = terminal_complete and bool(final) and metrics.get("subject_tool_observability") == "complete"
    for part in _parts(messages):
        if part.get("type") == "tool":
            name = _tool_name(part)
            state = part.get("state")
            if (
                not name or not isinstance(state, dict)
                or state.get("status") not in ("completed", "error")
                or (is_subject_tool(name, subject) and metrics.get("subject_tool_invoked") is not True)
            ):
                complete = False
        elif part.get("type") not in (
            "text", "reasoning", "step-start", "step-finish", "snapshot", "patch", "file"
        ):
            complete = False
    return metrics, final, "COMPLETE_MCP_TELEMETRY" if complete else "UNKNOWN"


def inspect_native_trace(
    raw: str, *, adapter: str, subject: str, terminal_complete: bool,
    schema: str = SCHEMA,
) -> dict[str, Any]:
    """Read native formats using the production adapters, without host attestations.

    Complete means supported MCP telemetry in this trace, never exhaustive shell
    activity, provider request capture, or proof the model read returned content.
    """
    metrics: dict[str, Any] = {}
    final = None
    state = "UNKNOWN"
    events: list[dict[str, Any]] = []
    if adapter == "codex":
        events, errors = parse_codex_jsonl(raw.encode("utf-8"))
        final = _final_message(events)
        malformed = any(event.get("type") not in {
            "thread.started", "turn.started", "turn.completed", "turn.failed", "error",
            "item.started", "item.updated", "item.completed",
        } for event in events) or any(
            event.get("type") in {"item.started", "item.updated", "item.completed"}
            and (not isinstance(event.get("item"), dict)
                 or not isinstance(event["item"].get("id"), str)
                 or not event["item"]["id"]
                 or event["item"].get("type") not in {
                     "reasoning", "agent_message", "command_execution", "file_change",
                     "mcp_tool_call", "web_search", "todo_list", "error",
                 }
                 or event["item"].get("type") == "mcp_tool_call" and not all(
                     isinstance(event["item"].get(key), str) and event["item"][key]
                     for key in ("server", "tool")
                 ))
            for event in events
        )
        unfinished = {
            event["item"].get("id") for event in events
            if event.get("type") in {"item.started", "item.updated"}
            and isinstance(event.get("item"), dict)
        } - {
            event["item"].get("id") for event in events
            if event.get("type") == "item.completed"
            and isinstance(event.get("item"), dict)
        }
        metrics = codex_metrics(events, subject_server=subject)
        boundaries = (
            bool(events) and events[0].get("type") == "thread.started"
            and sum(event.get("type") == "thread.started" for event in events) == 1
            and sum(event.get("type") == "turn.started" for event in events) == 1
            and sum(event.get("type") == "turn.completed" for event in events) == 1
            and events[-1].get("type") == "turn.completed"
        )
        if (
            not errors
            and not malformed
            and not unfinished
            # An explicit terminal/error event cannot be erased by an
            # eventual turn.completed marker in the same native trace.
            and not any(
                event.get("type") in {"turn.failed", "error"}
                for event in events
            )
            and not _codex_tool_lifecycle_conflict(events)
            and boundaries
            and _codex_items_within_turn(events)
            and final
            and terminal_complete
        ):
            state = "COMPLETE_MCP_TELEMETRY"
    elif adapter == "opencode-native":
        try:
            exported = json.loads(
                raw, object_pairs_hook=_unique_json_object if schema in (NOTICE_SCHEMA, CAMPAIGN_SCHEMA) else None
            )
        except ValueError:
            exported = None
        metrics, final, state = inspect_opencode_export(
            exported, subject=subject, terminal_complete=terminal_complete, schema=schema
        )
    invoked = metrics.get("subject_tool_invoked")
    # An explicit positive remains observable in a partial trace. A negative
    # needs a complete supported scope; an absent/unsupported trace is unknown.
    invocation = True if invoked is True else False if state == "COMPLETE_MCP_TELEMETRY" else None
    returned = any(
        row.get("outcome") == "successful-result-observed"
        for row in metrics.get("subject_tool_result_evidence", [])
    )
    return {
        "trace_state": state,
        "subject_invoked": invocation,
        "subject_start_observed": (
            _codex_subject_start_observed(events, subject)
            if adapter == "codex"
            else None
        ),
        "successful_return_observed": returned if returned else False if invocation is False else None,
        "final_answer": final,
        "model_request_inclusion": "UNKNOWN",
        "model_attention": "UNKNOWN",
        "completed_tool_order": _completed_tool_order_diagnostic(metrics, state, subject),
        "started_tool_order": (
            _codex_started_tool_order(events, state, subject)
            if adapter == "codex"
            else {
                "state": "UNKNOWN",
                "first_started_tool": None,
                "first_started_class": None,
                "subject_first_started": None,
                "subject_first_started_ordinal": None,
            }
        ),
    }


def _catalog_observed(campaign: dict[str, Any], subject: str) -> bool:
    proofs = campaign.get("subject_tool_catalog_proofs", [])
    if not isinstance(proofs, list):
        return False
    for proof in proofs:
        if not isinstance(proof, dict) or proof.get("subject_id") != subject:
            continue
        keys = ("subject_id", "required_tool", "required_operation", "protocol_version", "tool_names")
        identity = {key: proof.get(key) for key in keys}
        names = identity["tool_names"]
        if (all(isinstance(identity[key], str) and identity[key] for key in keys[:-1])
                and isinstance(names, list) and names and all(isinstance(n, str) and n for n in names)
                and names == sorted(set(names))
                and identity["required_operation"] in names
                and identity["required_tool"] == subject + "_" + str(identity["required_operation"])
                and proof.get("required_tool_visible") is True
                and proof.get("catalog_sha256") == digest(identity)):
            return True
    return False


def _outcomes(rows: list[dict[str, Any]]) -> dict[str, Any]:
    values = Counter("success" if row["success"] is True else "failure"
                     if row["success"] is False else "unknown" for row in rows)
    count = len(rows)
    return {
        "assigned_trials": count,
        "successes": values["success"], "failures": values["failure"],
        "unknown_outcomes": values["unknown"],
        "success_rate": values["success"] / count if count and not values["unknown"] else None,
        "success_rate_bounds": [values["success"] / count,
                                (values["success"] + values["unknown"]) / count] if count else None,
    }


def _tool_order_summary(
    rows: list[dict[str, Any]], *, field: str, phase: str, observed_state: str
) -> dict[str, Any]:
    """Keep one assigned population across both passive tool-order projections."""
    records = [row[field] for row in rows]
    first_key = "first_" + phase + "_tool"
    subject_key = "subject_first_" + phase
    return {
        "assigned_trials": len(rows),
        subject_key: sum(row[subject_key] is True for row in records),
        "other_tool_first_" + phase: sum(
            row["state"] == observed_state
            and row[first_key] is not None
            and row[subject_key] is False
            for row in records
        ),
        "no_tracked_tool": sum(
            row["state"] == observed_state and row[first_key] is None
            for row in records
        ),
        "unknown": sum(row["state"] != observed_state for row in records),
        "claim_scope": (
            "observed-" + phase + "-tool-order-only;"
            "not-native-tool-choice-or-model-request-proof"
        ),
    }


def build_availability_study(
    *, suite: SuiteDefinition, results_root: Path,
    baseline_condition: str, available_condition: str,
    schema: str = SCHEMA,
) -> dict[str, Any]:
    """Compare one native configuration with and without optional Hashmarks.

    The explicit command is the study opt-in. It does not reinterpret historical
    campaign qualification or exclude assigned non-invokers from the comparison.
    """
    if schema not in SCHEMAS:
        raise ReportError("unsupported availability study schema")
    conditions = {c["id"]: c for c in suite.experiment["conditions"]}
    if baseline_condition == available_condition or any(
        name not in conditions for name in (baseline_condition, available_condition)
    ):
        raise ReportError("select distinct existing baseline and availability conditions")
    bare, available = conditions[baseline_condition], conditions[available_condition]
    if (suite.subjects[bare["subject"]].get("kind") != "control"
            or available["subject"] != "hashmarks"
            or bare["agent"] != available["agent"]
            or bare.get("context") != available.get("context")):
        raise ReportError("availability comparison requires matching native agent/context and control/Hashmarks")
    agent = suite.agents[bare["agent"]]
    adapter = agent.get("adapter")
    config = agent.get("configuration", {})
    if (adapter not in {"codex", "opencode-native"}
            or adapter == "codex" and config.get("native_host") is not True
            or config.get("diagnostic_required_tool")):
        raise ReportError("availability requires an optional-tool native configuration")
    expected = [d for d in suite.trial_definitions()
                if d["condition_id"] in {baseline_condition, available_condition}]
    # A receipt is keyed by definition_id. Duplicate definitions would
    # collapse silently when the frozen selection becomes a set and receipts
    # become a dictionary, even if the task/replicate pairs differ.
    definition_ids = [row["definition_id"] for row in expected]
    if len(definition_ids) != len(set(definition_ids)):
        raise ReportError(
            "availability conditions contain duplicate trial definition identities"
        )
    # v5 takes the entire admitted population, never a filter over results.
    # Keep the older full-suite projections stable for existing studies.
    admission = None
    review_digest = None
    if schema == CAMPAIGN_SCHEMA:
        admission = read_campaign(results_root)
        verify_campaign_suite_authority(suite=suite, campaign=admission)
        ids = admission.get("selected_definitions")
        if (
            not isinstance(ids, list) or not ids
            or not all(isinstance(key, str) for key in ids)
            or len(ids) != len(set(ids)) or not set(ids).issubset(definition_ids)
        ):
            raise ReportError("expected a nonempty campaign confined to the two arms")
        review_digest = admitted_review_digest(suite)
        if admission.get("oracle_review_sha256") != review_digest:
            raise ReportError("campaign review binding differs from the suite")
        admitted = set(ids)
        expected = [d for d in expected if d["definition_id"] in admitted]

    def pair_key(row: dict[str, Any]) -> tuple[str, int]:
        return str(row["task_id"]), row.get("replicate_id", row.get("seed"))
    assignments = [
        [pair_key(d) for d in expected if d["condition_id"] == name]
        for name in (baseline_condition, available_condition)
    ]
    # Set equality alone can collapse duplicate frozen task/replicate slots
    # and silently replace one receipt in the later by-arm key projection.
    if any(len(rows) != len(set(rows)) for rows in assignments):
        raise ReportError(
            "availability conditions contain duplicate task/replicate assignments"
        )
    assignment_sets = [set(rows) for rows in assignments]
    if assignment_sets[0] != assignment_sets[1]:
        raise ReportError("availability conditions must select identical task/replicate assignments")
    selected = {d["definition_id"] for d in expected}
    # Project only the bytes verified with each receipt. The canonical
    # read below must see the same trial population and receipt digests.
    receipts = {}
    observations = {}
    for bundle in _verified_bundles(results_root):
        receipt = bundle.receipt
        key = receipt["definition_id"]
        if key not in selected:
            if admission is not None:
                raise ReportError("receipt outside the admitted availability campaign")
            continue
        if key in receipts:
            raise ReportError("multiple executions found for frozen definition")
        receipts[key] = receipt
        terminal = receipt.get("execution", {}).get("agent_terminal")
        observations[key] = inspect_native_trace(
            (bundle.agent_trace or b"").decode("utf-8"),
            schema=schema,
            adapter=str(adapter), subject="hashmarks",
            terminal_complete=isinstance(terminal, dict) and terminal.get("type") == "turn.completed",
        )
    canonical = build_report(
        suite=suite, results_root=results_root, require_complete=False,
        selected_definitions=selected,
        expected_review_digest=review_digest,
        expected_receipt_digests={r["trial_id"]: digest(r) for r in receipts.values()},
    )
    campaign = read_campaign(results_root)
    verify_campaign_suite_authority(suite=suite, campaign=campaign)
    if admission is not None and admission != campaign:
        raise ReportError("campaign authority changed during availability readback")
    if not selected.issubset(set(campaign.get("selected_definitions", []))):
        raise ReportError("availability assignments exceed the frozen campaign")
    catalog = _catalog_observed(campaign, "hashmarks")
    rows = []
    for definition in expected:
        receipt = receipts.get(definition["definition_id"])
        issues = []
        success = None
        if receipt is None:
            issues.append("missing-assigned-trial")
            observation = inspect_native_trace(
                "", adapter=str(adapter), subject="hashmarks", terminal_complete=False,
            )
        else:
            execution = receipt.get("execution", {})
            if execution.get("campaign_id") != campaign["campaign_id"]:
                issues.append("trial-campaign-binding-unproven")
            observation = observations[definition["definition_id"]]
            if observation["trace_state"] != "COMPLETE_MCP_TELEMETRY":
                issues.append("native-mcp-telemetry-incomplete")
            if observation["final_answer"] != execution.get("agent_answer") or observation["final_answer"] is None:
                issues.append("native-answer-receipt-join-unproven")
            success = _native_semantic_success(receipt)
            if definition["condition_id"] == available_condition:
                if not catalog:
                    issues.append("admitted-server-catalog-unproven")
                if receipt.get("authority", {}).get("subject", {}).get("available") is not True:
                    issues.append("subject-availability-unproven")
                if receipt.get("measurements", {}).get("agent", {}).get("subject_tool_configured") is not True:
                    issues.append("subject-configuration-unproven")
            else:
                # A native subject start in the control arm is already
                # contaminated, even when the tool never completed and the
                # invocation state correctly remains unknown.
                if observation["subject_start_observed"] is True:
                    issues.append("baseline-subject-start-contamination")
                if observation["subject_invoked"] is True:
                    issues.append("baseline-subject-contamination")
                if receipt.get("measurements", {}).get("agent", {}).get("subject_tool_configured") is not False:
                    issues.append("baseline-subject-configuration-unproven")
        if success is None:
            issues.append("oracle-outcome-unknown")
        rows.append({**definition, "success": success,
                     "status": receipt.get("status") if receipt else "MISSING",
                     **{k: v for k, v in observation.items() if k != "final_answer"},
                     "issues": issues})
    arm_rows = {c: [r for r in rows if r["condition_id"] == c]
                for c in (baseline_condition, available_condition)}
    subject_rows = arm_rows[available_condition]
    invoked = sum(r["subject_invoked"] is True for r in subject_rows)
    started = sum(r["subject_start_observed"] is True for r in subject_rows)
    unknown = sum(r["subject_invoked"] is None for r in subject_rows)
    first_order_summary = _tool_order_summary(
        subject_rows, field="completed_tool_order",
        phase="completed", observed_state="OBSERVED_COMPLETION_ORDER",
    )
    started_order_summary = _tool_order_summary(
        subject_rows, field="started_tool_order",
        phase="started", observed_state="OBSERVED_START_ORDER",
    )
    pair_rows = []
    tainted = canonical["campaign_qualification"]["evidence_tainted"]
    by_arm = {c: {pair_key(r): r for r in rs} for c, rs in arm_rows.items()}
    for key in sorted(assignment_sets[0]):
        left, right = by_arm[baseline_condition][key], by_arm[available_condition][key]
        before, after = left["success"], right["success"]
        pair_rows.append({"task_id": key[0], "replicate_id": key[1],
                          "baseline_success": before, "available_success": after,
                          "delta": int(after) - int(before) if not tainted and before is not None and after is not None else None})
    qualified = not tainted and all(not r["issues"] for r in rows)
    return {
        "schema": schema, "campaign_id": campaign["campaign_id"],
        "study_measurement_qualified": qualified,
        "historical_subject_use_qualification": canonical["campaign_qualification"]["subject_exposure"]["status"],
        "authority_epoch_tainted": tainted,
        "primary_availability_intention_to_treat": {
            "conditions": {c: _outcomes(rs) for c, rs in arm_rows.items()},
            "pairs": pair_rows, "expected_pairs": len(pair_rows),
            "known_pair_deltas": sum(p["delta"] is not None for p in pair_rows),
            "mean_paired_delta": sum(p["delta"] for p in pair_rows) / len(pair_rows)
            if qualified and pair_rows else None,
            "claim_scope": "all-frozen-assignments-descriptive-only",
        },
        "native_subject_start_diagnostic": {
            "assigned_trials": len(subject_rows),
            "observed_starts": started,
            "not_established": len(subject_rows) - started,
            "claim_scope": "observed-native-mcp-start-only;not-adoption-or-return",
        },
        "voluntary_adoption": {
            "assigned_trials": len(subject_rows),
            "invoked": invoked,
            "not_invoked": len(subject_rows) - invoked - unknown,
            "unknown": unknown,
            # Operational counts may survive invalid/contaminated receipts,
            # but only a qualified study may publish an adoption rate.
            "rate": (
                invoked / len(subject_rows)
                if qualified and subject_rows and not unknown
                else None
            ),
            "rate_qualification": (
                "qualified" if qualified else "unqualified-operational-counts-only"
            ),
        },
        "completed_tool_order_diagnostic": first_order_summary,
        "started_tool_order_diagnostic": started_order_summary,
        "successful_return_subset_diagnostic": {
            **_outcomes([r for r in subject_rows if r["successful_return_observed"] is True]),
            "claim_scope": "post-assignment-selected-subset-descriptive-only",
            "evidence_of_model_delivery": False,
        },
        "model_delivered_subset_diagnostic": {"state": "UNKNOWN", "trials": None,
                                              "reason": "native trace does not capture submitted model requests"},
        "server_catalog_observed": catalog, "host_catalog_inclusion": "UNKNOWN",
        "trials": rows, "causal_effect_proven": False, "model_attention_proven": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--results-root", type=Path, required=True)
    parser.add_argument("--baseline-condition", required=True)
    parser.add_argument("--available-condition", required=True)
    parser.add_argument("--schema", choices=SCHEMAS, default=SCHEMA)
    args = parser.parse_args()
    try:
        report = build_availability_study(
            suite=load_suite(args.suite), results_root=args.results_root,
            schema=args.schema,
            baseline_condition=args.baseline_condition, available_condition=args.available_condition,
        )
    except (OSError, ValueError, KeyError, TypeError, CampaignAuthorityError) as exc:
        print(json.dumps({"schema": args.schema, "study_measurement_qualified": False, "error": str(exc)}))
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["study_measurement_qualified"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
