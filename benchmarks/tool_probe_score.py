"""Descriptive scoring for separate required-tool diagnostics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Never

from benchmarks.adapters.opencode_native import (
    _assistant_messages,
    _observed_model,
    _parts,
)
from benchmarks.harness.availability_study import NOTICE_SCHEMA, inspect_opencode_export
from benchmarks.harness.identity import canonical_json
from benchmarks.harness.report import build_report
from benchmarks.harness.suite import load_suite
from benchmarks.harness.trace_diagnostics import build_trace_diagnostics
from benchmarks.harness.subject_exposure import exposure_probe_required_tool
from benchmarks.tool_routing import (
    first_native_discovery,
    required_before_native_discovery,
    required_call_result,
)


class ReadChainRateLimit(ValueError):
    """A verified refusal. The provider delay is advisory, never admission."""

    def __init__(self, retry_after_ms: int | None):
        super().__init__("read-chain free usage limit reached (HTTP 429)")
        self.retry_after_ms = retry_after_ms


def _reject_failed_read_chain(export: dict, event: dict, selector: str) -> Never:
    """Join the terminal CLI event to the failed v2 export without leaking it."""
    info = export.get("info")
    messages = export.get("messages")
    if (
        not isinstance(info, dict) or info.get("outcome") != "failed"
        or not isinstance(info.get("id"), str) or not info["id"]
        or not isinstance(event, dict) or event.get("type") != "error"
        or event.get("sessionID") != info["id"]
        or not isinstance(messages, list) or len(messages) < 3
        or not all(isinstance(m, dict) for m in messages)
        or messages[0].get("type") != "user"
    ):
        raise ValueError("unverified read-chain failure")

    turns, idle = messages[1:-1], messages[-1]
    error = event.get("error")
    if (
        not isinstance(error, dict) or error.get("type") != "provider.free-limit"
        or type(error.get("status")) is not int or error["status"] != 429
        or idle.get("type") != "idle" or idle.get("outcome") != "failed"
        or turns[-1].get("finish") != "error"
        or any("error" in m for m in turns[:-1])
        or any(
            m.get("type") != "assistant" or "info" in m
            or _observed_model({"messages": [m]})[0] != selector
            for m in turns
        )
    ):
        raise ValueError("unverified read-chain failure")
    try:
        expected = canonical_json(error)
        matches = all(canonical_json(m.get("error")) == expected for m in (turns[-1], idle))
    except (TypeError, ValueError, RecursionError):
        matches = False
    if not matches:
        raise ValueError("unverified read-chain failure")
    delay = error.get("retryAfterMs")
    raise ReadChainRateLimit(delay if type(delay) is int and delay > 0 else None)


def read_chain_gate(
    export: dict,
    *,
    selector: str,
    files: tuple[str, ...],
    values: tuple[str, ...],
    terminal_complete: bool,
    failure_event: dict | None = None,
) -> None:
    """Verify three dependent native reads in a separate OpenCode v2 smoke run.

    The operator supplies the pinned selector and private fixture manifest.
    This checks one export only. It cannot grant admission or prove quota.
    """
    if (
        not isinstance(files, tuple) or not isinstance(values, tuple)
        or len(files) != 3 or len(values) != 3
        or not all(isinstance(s, str) and s and not any(c.isspace() for c in s)
                   for s in (*files, *values))
        or len(set(files)) != 3 or len(set(values)) != 3
        or any(Path(name).name != name or name == ".." for name in files)
        or not isinstance(selector, str) or not selector
    ):
        raise ValueError("invalid read-chain manifest")
    if failure_event is not None:
        if terminal_complete is not False or not isinstance(export, dict):
            raise ValueError("inconsistent read-chain terminal evidence")
        _reject_failed_read_chain(export, failure_event, selector)
    _, final, state = inspect_opencode_export(
        export, subject="none", terminal_complete=terminal_complete is True,
        schema=NOTICE_SCHEMA,
    )
    if state != "COMPLETE_MCP_TELEMETRY" or final != " ".join(values):
        raise ValueError("read-chain answer or telemetry incomplete")
    messages = export["messages"]
    info = export.get("info", {})
    if (
        not isinstance(info, dict)
        or info.get("outcome", "succeeded") != "succeeded"
        or "error" in info
        or ("cost" in info and (type(info["cost"]) not in (int, float) or info["cost"] != 0))
        or any(m.get("type") == "idle" and m.get("outcome") != "succeeded" for m in messages)
    ):
        raise ValueError("inconsistent read-chain terminal evidence")
    if (
        messages[0].get("type") != "user"
        or any(m.get("type") not in {"assistant", "idle"} for m in messages[1:])
        or any("info" in m or "error" in m for m in messages)
    ):
        raise ValueError("expected one independent read-chain request")
    turns = _assistant_messages(export)
    if len(turns) != 4 or turns[-1].get("finish") != "stop":
        raise ValueError("expected three separate read rounds and a final answer")
    call_ids = set()
    previous_end = 0
    for index, turn in enumerate(turns):
        cost = turn.get("cost")
        if (
            _observed_model({"messages": [turn]})[0] != selector
            or type(cost) not in (int, float) or cost != 0
        ):
            raise ValueError("unverified read-chain runtime or charge")
        calls = [part for part in _parts([turn]) if part.get("type") == "tool"]
        if index == 3:
            if calls:
                raise ValueError("unexpected tool call in final answer")
            break
        if len(calls) != 1 or turn.get("finish") != "tool-calls":
            raise ValueError("expected one read per round")
        call = calls[0]
        identity = call.get("id")
        result = call["state"]
        args = result.get("input")
        if (
            not isinstance(identity, str) or not identity or identity in call_ids
            or call.get("name") != "read" or "tool" in call or "toolName" in call
            or result.get("status") != "completed"
            or not isinstance(args, dict)
            or args.get("path") not in (files[index], "/workspace/" + files[index])
        ):
            raise ValueError("missing, repeated or out-of-order read")
        call_ids.add(identity)
        times = call.get("time")
        if (
            not isinstance(times, dict)
            or any(type(times.get(k)) is not int for k in ("created", "ran", "completed"))
            or not previous_end <= times["created"] <= times["ran"] <= times["completed"]
        ):
            raise ValueError("unverified read sequence")
        previous_end = times["completed"]
        content = result.get("content")
        if (
            "output" in result or not isinstance(content, list) or len(content) != 1
            or not isinstance(content[0], dict) or content[0].get("type") != "text"
            or not isinstance(content[0].get("text"), str)
        ):
            raise ValueError("invalid native read result")
        link = files[index + 1] if index < 2 else None
        line = json.dumps({"value": values[index], "next": link})
        if "1: " + line not in content[0]["text"].splitlines():
            raise ValueError("read did not return the expected link and value")


def smoke_gate(
    score: dict[str, object],
    *,
    subject: str,
    expected_trials: int = 3,
    required_tool: str | None = None,
) -> None:
    if score.get("schema") != "agents-cookbook-tool-probe-score.v3":
        raise ValueError("tool-probe smoke score v3 is required")
    if score.get("subject") != subject:
        raise ValueError("smoke score subject differs from selection")
    observed_required_tool = score.get("required_tool")
    if not isinstance(observed_required_tool, str) or not observed_required_tool:
        raise ValueError("smoke score has no required tool")
    if required_tool is not None and observed_required_tool != required_tool:
        raise ValueError("smoke score required tool differs from selection")
    rows = score.get("required_tool_results")
    if not isinstance(rows, list) or len(rows) != expected_trials or (
        score.get("expected_trials") != expected_trials or
        score.get("observed_trials") != expected_trials
    ):
        raise ValueError("smoke requires exactly three observed trials")
    if len({row.get("trial_id") for row in rows}) != expected_trials or len({
        row.get("task_id") for row in rows
    }) != 1 or any(
        not isinstance(row.get("trial_id"), str) or not row["trial_id"] or
        not isinstance(row.get("task_id"), str) or not row["task_id"]
        for row in rows
    ):
        raise ValueError("smoke trial identities or task selection are inconsistent")
    for row in rows:
        if row.get("status") not in {"PASS", "FAIL"} or row.get("required_call_succeeded") is not True or (
            row.get("required_before_native_discovery") is not True
        ):
            raise ValueError(
                "smoke requires completed nonempty subject calls before native "
                "repository discovery in all trials"
            )


def main(suite_root: Path) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--agent", action="append", required=True)
    parser.add_argument("--definition-id", action="append", default=[])
    args = parser.parse_args()
    suite = load_suite(suite_root)
    if args.agent != ["opencode-native"]:
        parser.error("tool-probe score requires only opencode-native")
    selected = set(args.definition_id) or {
        str(row["definition_id"]) for row in suite.trial_definitions()
    }
    report = build_report(
        suite=suite, results_root=args.results, selected_definitions=selected,
        require_complete=True,
    )
    traces = build_trace_diagnostics(args.results)
    subject = suite.experiment["conditions"][0]["subject"]
    required = exposure_probe_required_tool(suite, subject)
    rows = []
    for trial in traces["trials"]:
        if trial["definition_id"] not in selected:
            continue
        calls = trial["calls"]
        trace_observed = calls is not None
        attempted, successful = required_call_result(
            calls,
            subject=subject,
            required_tool=required,
        )
        first_class, first_tool = first_native_discovery(calls)
        rows.append({
            "trial_id": trial["trial_id"],
            "task_id": trial["task_id"],
            "status": trial["status"],
            "required_tool": required,
            "trace_observed": trace_observed,
            "required_call_attempted": attempted,
            "required_call_succeeded": successful,
            "required_before_native_discovery": required_before_native_discovery(
                calls,
                subject=subject,
                required_tool=required,
            ),
            "first_native_discovery_class": first_class,
            "first_native_discovery_tool": first_tool,
        })
    score = {
        "schema": "agents-cookbook-tool-probe-score.v3",
        "authority": {"diagnostic_only": True, "heldout_comparable": False},
        "subject": subject,
        "required_tool": required,
        "expected_trials": report["expected_trials"],
        "observed_trials": report["observed_trials"],
        "semantic_status_counts": report["status_counts"],
        "required_tool_results": sorted(rows, key=lambda row: row["trial_id"]),
        "required_call_successes": sum(row["required_call_succeeded"] is True for row in rows),
        "required_call_failures": sum(row["required_call_succeeded"] is False for row in rows),
        "required_call_unknown": sum(row["required_call_succeeded"] is None for row in rows),
        "required_before_native_discovery_successes": sum(
            row["required_before_native_discovery"] is True for row in rows
        ),
        "required_before_native_discovery_failures": sum(
            row["required_before_native_discovery"] is False for row in rows
        ),
        "required_before_native_discovery_unknown": sum(
            row["required_before_native_discovery"] is None for row in rows
        ),
    }
    args.output.write_text(json.dumps(score, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0
