"""One Codex exec attempt must supply one coherent completion."""

from __future__ import annotations

import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from benchmarks.adapters.codex import CodexAgent, _final_message, _metrics
from benchmarks.harness.availability_study import inspect_native_trace
from benchmarks.harness.model import McpExposure, TrialContext
from benchmarks.harness.runner import _agent_failure
from scripts.agent_economics.bounded_process import ProcessResult


THREAD = {"type": "thread.started", "thread_id": "test"}
START = {"type": "turn.started"}
ANSWER = {"type": "item.completed", "item": {
    "type": "agent_message", "id": "a", "text": '{"reviewed":true}',
}}
END = {"type": "turn.completed", "usage": {
    "input_tokens": 9, "output_tokens": 4, "cached_input_tokens": 0,
}}
CALL = {"id": "c", "type": "mcp_tool_call", "server": "hashmarks", "tool": "find"}


def item(phase, **changes):
    return {"type": "item." + phase, "item": {**CALL, **changes}}


def execute(events, *, extra=b""):
    raw = b"".join(json.dumps(event).encode() + b"\n" for event in events) + extra
    result = ProcessResult(
        argv=(), cwd=".", command_identity="", environment_identity="",
        environment_variables=(), return_code=0, signal=None, timed_out=False,
        executable_missing=False, stdout=raw, stderr=b"", stdout_truncated=False,
        stderr_truncated=False, elapsed_ms=1, process_tree_termination="none",
    )
    ctx = TrialContext(Path("."), Path("."), {})
    subject = Mock()
    subject.mcp_exposure.return_value = McpExposure("hashmarks", "fixture", (), Path("."), {})
    with patch.object(CodexAgent, "_executable", return_value="fixture"), patch(
        "benchmarks.adapters.codex.run_bounded", return_value=result,
    ):
        return CodexAgent().run(ctx, "question", subject)


class CodexTraceIntegrityTests(unittest.TestCase):
    def test_an_earlier_answer_cannot_grade_a_second_turn(self):
        second = {"type": "turn.completed", "usage": {"input_tokens": 21, "output_tokens": 10}}
        for suffix in ([START, second], [START], [second], [item("started")],
                       [START, ANSWER, second]):
            events = [THREAD, START, ANSWER, END, *suffix]
            with self.subTest(suffix=suffix):
                result = execute(events)
                self.assertIsNotNone(_agent_failure(result))
                self.assertIsNone(_final_message(events))
                self.assertIsNone(result.payload["final_message"])
                for key in ("input_tokens", "output_tokens", "cached_input_tokens"):
                    self.assertIsNone(result.measurements[key])

    def test_incomplete_or_conflicting_streams_cannot_prove_non_use(self):
        for evidence in (
            [item("started")], [item("updated")],
            [item("started"), item("completed", server="other")],
            [item("started"), item("completed", type="command_execution")],
            [item("completed", server="other"), item("updated", server="other")],
            [item("completed", id=[], server="other")],
            [{"type": "turn.failed"}], [{"type": "error"}], [START],
        ):
            with self.subTest(evidence=evidence):
                result = execute([THREAD, START, *evidence, ANSWER, END])
                self.assertIsNotNone(_agent_failure(result))
                self.assertIsNone(result.payload["final_message"])
                self.assertIsNone(result.measurements["subject_tool_invoked"])
                self.assertIsNone(result.measurements["tool_calls"])
                self.assertEqual(result.measurements["subject_routing_timing"], "UNKNOWN")
                self.assertNotEqual(result.measurements["subject_tool_observability"], "complete")
                view = inspect_native_trace(
                    result.raw, adapter="codex", subject="hashmarks", terminal_complete=True,
                )
                self.assertEqual(view["trace_state"], "UNKNOWN")
                self.assertIsNone(view["subject_invoked"])

    def test_malformed_stream_cannot_supply_a_negative(self):
        result = execute([THREAD, START, ANSWER, END], extra=b"broken\n")
        self.assertEqual(_agent_failure(result)[0], "agent-jsonl-malformed")
        self.assertIsNone(result.measurements["subject_tool_invoked"])
        self.assertIsNone(result.payload["final_message"])

    def test_real_completion_stays_observed_even_when_a_later_tool_is_pending(self):
        result = execute([THREAD, START, item("completed", result={"content": "found"}),
                          item("started", id="pending"), ANSWER, END])
        self.assertIsNotNone(_agent_failure(result))
        self.assertTrue(result.measurements["subject_tool_invoked"])
        self.assertEqual(result.measurements["subject_tool_names"], ["find"])
        self.assertEqual(result.measurements["subject_routing_timing"], "UNKNOWN")
        self.assertIsNone(result.measurements["subject_mcp_calls"])

    def test_single_turn_and_historical_completion_only_traces(self):
        result = execute([THREAD, START, item("started"), item("updated"),
                          item("completed", result={"ok": True}), ANSWER, END])
        self.assertIsNone(_agent_failure(result))
        self.assertEqual(result.measurements["subject_mcp_calls"], 1)
        self.assertEqual(result.measurements["cached_input_tokens"], 0)
        self.assertEqual(result.measurements["subject_routing_timing"], "FIRST_CHOICE")
        historic = [{"type": "item.completed", "item": {
            "type": "agent_message", "text": "answer",
        }}, END]
        self.assertEqual(_final_message(historic), "answer")
        self.assertEqual(_metrics(historic, subject_server="hashmarks")["tool_calls"], 0)
        self.assertIsNone(_agent_failure(execute(historic)))
