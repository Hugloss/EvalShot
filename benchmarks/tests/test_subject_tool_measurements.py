from __future__ import annotations

import json
import unittest

from benchmarks.adapters.codex import _metrics
from benchmarks.adapters.opencode_native import _token_metrics
from benchmarks.harness.availability_study import inspect_native_trace
from benchmarks.harness.tool_results import tool_result_evidence
from benchmarks.harness.treatment_attribution import contracted_treatment_evidence


class SubjectToolMeasurementTests(unittest.TestCase):
    def test_codex_missing_or_invalid_usage_stays_unknown(self) -> None:
        for usage in ({}, {"input_tokens": True, "output_tokens": -1},
                      {"input_tokens": "10", "output_tokens": 1.5}):
            with self.subTest(usage=usage):
                metrics = _metrics(
                    [{"type": "turn.completed", "usage": usage}],
                    subject_server=None,
                )
                self.assertIsNone(metrics["input_tokens"])
                self.assertIsNone(metrics["output_tokens"])
                self.assertIsNone(metrics["cached_input_tokens"])
        self.assertIsNone(_metrics([], subject_server=None)["input_tokens"])

    def test_codex_explicit_zero_is_observed_usage(self) -> None:
        metrics = _metrics([{"type": "turn.completed", "usage": {
            "input_tokens": 0, "output_tokens": 0, "cached_input_tokens": 0,
        }}], subject_server=None)
        for key in ("input_tokens", "output_tokens", "cached_input_tokens"):
            self.assertEqual(metrics[key], 0)

    def test_opencode_partial_usage_does_not_become_a_total(self) -> None:
        def message(tokens):
            return {"info": {"role": "assistant", "tokens": tokens}, "parts": []}

        self.assertEqual(_token_metrics({"messages": []}), (None, None, None))
        self.assertEqual(_token_metrics({"messages": [message({
            "input": 0, "output": 0, "cache": {"read": 0},
        })]}), (0, 0, 0))
        self.assertEqual(_token_metrics({"messages": [
            message({"input": 10, "output": 2, "cache": {"read": 1}}),
            message({"output": 3, "cached": 0}),
        ]}), (None, 5, 1))
        self.assertEqual(_token_metrics({"messages": [
            message({"input": 10, "output": 2, "cached": 1}),
            message(None),
        ]}), (None, None, None))
        for invalid in (True, -1, "2", 1.5):
            self.assertEqual(_token_metrics({"messages": [message({
                "input": invalid, "output": invalid, "cached": invalid,
            })]}), (None, None, None))

    def test_explicit_failure_overrides_nonempty_tool_payload(self) -> None:
        evidence = tool_result_evidence(
            operation="context",
            status="completed",
            result_present=True,
            result="diagnostic error payload",
            error={"message": "boom"},
            basis="test",
        )
        self.assertEqual(evidence["outcome"], "failed")
        self.assertTrue(evidence["error_present"])
        self.assertGreater(evidence["result_bytes"], 0)

    def test_empty_completed_tool_payload_is_not_usable_result(self) -> None:
        evidence = tool_result_evidence(
            operation="context",
            status="completed",
            result_present=True,
            result="",
            error=None,
            basis="test",
        )
        self.assertEqual(evidence["outcome"], "empty-result")
        self.assertEqual(evidence["result_bytes"], 0)

    def test_completed_mcp_error_counts_the_call_without_awarding_treatment(self) -> None:
        result = {"isError": True, "content": [{"type": "text", "text": "failed"}]}
        events = [
            {"type": "thread.started", "thread_id": "fixture"},
            {"type": "turn.started"},
            {"type": "item.completed", "item": {
                "id": "tool", "type": "mcp_tool_call", "server": "hashmarks",
                "tool": "find", "status": "completed", "result": result,
            }},
            {"type": "item.completed", "item": {
                "id": "answer", "type": "agent_message", "text": "Unknown",
            }},
            {"type": "turn.completed"},
        ]
        metrics = _metrics(events, subject_server="hashmarks")
        self.assertEqual(metrics["subject_mcp_calls"], 1)
        evidence, = metrics["subject_tool_result_evidence"]
        size = len(json.dumps(result, separators=(",", ":")).encode())
        self.assertEqual(metrics["mcp_result_bytes"], size)
        self.assertEqual(evidence["result_bytes"], size)
        self.assertEqual(evidence["outcome"], "failed")
        self.assertIs(evidence["error_present"], True)
        receipt = {
            "condition": {"subject_definition": {
                "id": "hashmarks", "exposure_probe": {"required_tool": "hashmarks_find"},
            }},
            "measurements": {"agent": metrics},
        }
        treatment = contracted_treatment_evidence(receipt)
        self.assertEqual(treatment["state"], "contracted-no-usable-result")
        observed = inspect_native_trace(
            "\n".join(map(json.dumps, events)), adapter="codex",
            subject="hashmarks", terminal_complete=True,
        )
        self.assertIs(observed["subject_invoked"], True)
        self.assertIsNone(observed["successful_return_observed"])

    def test_no_success_from_framing_bytes_or_alternate_error_spelling(self) -> None:
        for result, outcome in (
            ({"is_error": True, "content": "failed"}, "failed"),
            ({"is_error": True, "isError": False, "content": "failed"}, "failed"),
            ({"is_error": "false", "content": "data"}, "result-unobserved"),
            ({"isError": False, "content": []}, "empty-result"),
            ({"content": [{"type": "text", "text": ""}]}, "empty-result"),
            ({"content": [], "structuredContent": None}, "empty-result"),
            ({}, "empty-result"),
            ([], "empty-result"),
            ({"content": [], "structured_content": {"count": 0}}, "successful-result-observed"),
            ({"content": "evidence"}, "successful-result-observed"),
            ({"is_error": False, "content": [{"type": "text", "text": "ok"}]},
             "successful-result-observed"),
        ):
            with self.subTest(result=result):
                evidence = tool_result_evidence(
                    operation="find", status="completed", result_present=True,
                    result=result, basis="test",
                )
                self.assertEqual(evidence["outcome"], outcome)
                self.assertGreater(evidence["result_bytes"], 0)

    def test_only_the_mcp_envelope_controls_error_status(self) -> None:
        nested = {"structuredContent": {"isError": True}}
        for result in (nested, {"isError": False, **nested}, '{"isError":true}'):
            with self.subTest(result=result):
                evidence = tool_result_evidence(
                    operation="find", status="completed", result_present=True,
                    result=result, basis="test",
                )
                self.assertEqual(evidence["outcome"], "successful-result-observed")
                self.assertIs(evidence["error_present"], False)

    def test_invalid_mcp_error_flag_cannot_prove_success_or_override_failure(self) -> None:
        for flag in (None, 0, 1, "false", "true"):
            for status, expected in (("completed", "result-unobserved"), ("failed", "failed")):
                with self.subTest(flag=flag, status=status):
                    evidence = tool_result_evidence(
                        operation="find", status=status, result_present=True,
                        result={"isError": flag, "content": []}, basis="test",
                    )
                    self.assertEqual(evidence["outcome"], expected)
                    self.assertGreater(evidence["result_bytes"], 0)

    def test_codex_reports_exact_subject_operation_names_as_complete(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "futuremcp",
                    "tool": "context",
                    "result": {"ok": True},
                    "error": None,
                    "status": "completed",
                },
            },
            {
                "type": "turn.completed",
                "usage": {
                    "input_tokens": 10,
                    "output_tokens": 2,
                    "cached_input_tokens": 0,
                },
            },
        ]

        metrics = _metrics(events, subject_server="futuremcp")

        self.assertTrue(metrics["subject_tool_invoked"])
        self.assertEqual(metrics["subject_mcp_calls"], 1)
        self.assertEqual(metrics["subject_tool_names"], ["context"])
        self.assertEqual(metrics["subject_tool_observability"], "complete")
        evidence = metrics["subject_tool_result_evidence"]
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["operation"], "context")
        self.assertEqual(evidence[0]["status"], "completed")
        self.assertGreater(evidence[0]["result_bytes"], 0)
        self.assertFalse(evidence[0]["error_present"])
        self.assertEqual(
            evidence[0]["outcome"],
            "successful-result-observed",
        )


if __name__ == "__main__":
    unittest.main()
