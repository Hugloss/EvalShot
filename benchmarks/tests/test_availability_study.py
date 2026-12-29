"""Native-format readback and assignment-preserving availability measurement.

Fixtures are representative synthetic CLI/export records, not authenticated live
captures. They test format handling without asserting host/model delivery.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.harness.availability_study import (
    CAMPAIGN_SCHEMA,
    NOTICE_SCHEMA,
    SCHEMA,
    _completed_tool_order_diagnostic,
    _tool_order_summary,
    build_availability_study,
    inspect_native_trace,
)
from benchmarks.harness.identity import digest
from benchmarks.harness.campaign_authority import campaign_suite_identity
from benchmarks.harness.bundle import VerifiedBundle
from benchmarks.harness.bundle_writer import publish_bundle
from benchmarks.harness.identity import canonical_json
from benchmarks.harness.report import ReportError, _verified_bundles
from benchmarks.harness.suite import SuiteDefinition
from benchmarks.adapters.codex import _metrics, parse_codex_jsonl
from benchmarks.adapters.oracles import observe_repository_location, score_repository_location


FIXTURES = Path(__file__).with_name("fixtures")
ANSWER = '{"path":"src/owner.py","symbol":"resolve"}'


def native(adapter="codex", *, invoked=False, opaque=False):
    name = "availability-codex.jsonl" if adapter == "codex" else "availability-opencode.json"
    raw = (FIXTURES / name).read_text(encoding="utf-8")
    if adapter == "codex" and invoked:
        events = [json.loads(line) for line in raw.splitlines()]
        events.insert(2, {"type": "item.completed", "item": {
            "id": "hm-1", "type": "mcp_tool_call", "server": "hashmarks",
            "tool": "task_evidence", "status": "completed",
            "result": {"content": [{"type": "text", "text": '{"schema":"hashmarks.task-evidence.v4"}'}]},
        }})
        raw = "\n".join(json.dumps(e) for e in events)
    elif adapter == "opencode-native":
        exported = json.loads(raw)
        if opaque:
            exported["messages"][0]["parts"][0]["tool"] = "execute"
        if invoked:
            exported["messages"][0]["parts"].insert(0, {
                "type": "tool", "tool": "hashmarks_task_evidence", "callID": "hm-1",
                "state": {"status": "completed", "output": '{"schema":"hashmarks.task-evidence.v4"}'},
            })
        raw = json.dumps(exported)
    return raw


def suite(adapter="codex"):
    conditions = [{"id": c, "subject": s, "agent": "native", "trials": 2, "seed": 10}
                  for c, s in (("bare", "none"), ("available", "hashmarks"))]
    return SuiteDefinition(
        Path("."), {"id": "availability-test", "version": 1, "tasks": ["task"], "conditions": conditions},
        {"task": {"id": "task", "version": 1}},
        {"none": {"id": "none", "kind": "control"}, "hashmarks": {"id": "hashmarks"}},
        {"native": {"id": "native", "adapter": adapter, "configuration": {"native_host": True}}},
    )


def catalog():
    identity = {"subject_id": "hashmarks", "required_tool": "hashmarks_task_evidence",
                "required_operation": "task_evidence", "protocol_version": "2024-11-05",
                "tool_names": ["task_evidence"]}
    return {**identity, "catalog_sha256": digest(identity), "required_tool_visible": True}


class AvailabilityStudyTests(unittest.TestCase):
    def inspect(self, raw, adapter="codex", complete=True):
        return inspect_native_trace(raw, adapter=adapter, subject="hashmarks", terminal_complete=complete)

    def test_instruction_notice_is_neither_a_call_nor_an_answer(self):
        sources = ["core/codemode", "core/mcp-guidance"]
        notice = {
            "type": "system", "id": "msg_notice", "time": {"created": 100},
            "description": "Instructions updated: " + ", ".join(sources),
            "metadata": {
                "notice": "instructions", "instructionSources": sources,
                "instructionDelta": dict.fromkeys(sources, "1" * 64),
            },
            "text": "Code Mode catalog updated.\nhashmarks_task_evidence",
        }
        call = {"type": "tool", "name": "read", "state": {"status": "completed"}}
        first = {"type": "assistant", "content": [call]}
        last = {"type": "assistant", "content": [{"type": "text", "text": ANSWER}]}

        def inspect(messages, complete=True):
            return inspect_native_trace(
                json.dumps({"messages": messages}), adapter="opencode-native",
                subject="hashmarks", terminal_complete=complete, schema=NOTICE_SCHEMA,
            )

        messages = [first, notice, last]
        old = self.inspect(json.dumps({"messages": messages}), "opencode-native")
        self.assertEqual(old["trace_state"], "UNKNOWN")
        result = inspect(messages)
        self.assertEqual(result["final_answer"], ANSWER)
        self.assertIs(result["subject_invoked"], False)
        self.assertEqual(result["trace_state"], "COMPLETE_MCP_TELEMETRY")
        self.assertEqual(inspect(messages, False)["trace_state"], "UNKNOWN")
        self.assertIsNone(inspect([first, notice])["final_answer"])
        duplicate = json.dumps({"messages": messages}).replace(
            '"type": "system"', '"type": "assistant", "type": "system"'
        )
        self.assertEqual(
            inspect_native_trace(
                duplicate, adapter="opencode-native", subject="hashmarks",
                terminal_complete=True, schema=NOTICE_SCHEMA,
            )["trace_state"],
            "UNKNOWN",
        )
        for invalid in (
            dict(notice, content=[call]), dict(notice, parts=[call]),
            dict(notice, type="other"), dict(notice, text="unknown event"),
            dict(notice, metadata=dict(notice["metadata"], instructionDelta={})),
            dict(notice, metadata=dict(notice["metadata"], tool=call)),
        ):
            unknown = inspect([first, invalid, last])
            self.assertEqual(unknown["trace_state"], "UNKNOWN")
            self.assertIsNone(unknown["subject_invoked"])
        call["name"] = "hashmarks_task_evidence"
        self.assertTrue(inspect(messages)["subject_invoked"])

    def test_both_native_formats_prove_observed_zero_but_never_model_delivery(self):
        for adapter in ("codex", "opencode-native"):
            with self.subTest(adapter=adapter):
                observed = self.inspect(native(adapter), adapter)
                self.assertEqual(observed["trace_state"], "COMPLETE_MCP_TELEMETRY")
                self.assertIs(observed["subject_invoked"], False)
                self.assertEqual(observed["final_answer"], ANSWER)
                self.assertEqual(observed["model_request_inclusion"], "UNKNOWN")

    def test_completed_tool_order_is_observation_not_model_tool_choice(self):
        for adapter in ("codex", "opencode-native"):
            with self.subTest(adapter=adapter):
                baseline = self.inspect(native(adapter), adapter)
                first = baseline["completed_tool_order"]
                self.assertEqual(first["state"], "OBSERVED_COMPLETION_ORDER")
                self.assertFalse(first["subject_first_completed"])
                self.assertIsNone(first["subject_first_completed_ordinal"])
                assisted = self.inspect(native(adapter, invoked=True), adapter)
                routing = assisted["completed_tool_order"]
                self.assertEqual(routing["state"], "OBSERVED_COMPLETION_ORDER")
                self.assertTrue(routing["subject_first_completed"])
                self.assertEqual(routing["subject_first_completed_ordinal"], 1)
                self.assertEqual(
                    routing["first_completed_class"],
                    "subject-repository-intelligence",
                )
                self.assertEqual(assisted["model_request_inclusion"], "UNKNOWN")

    def test_completed_subject_ordinals_must_match_canonical_tool_sequence(self):
        sequence = [
            "command_execution",
            "mcp:hashmarks/task_evidence",
            "mcp:other/find",
            "mcp:hashmarks/source_observation",
        ]
        valid = {
            "tool_sequence": sequence,
            "subject_tool_call_ordinals": [2, 4],
        }
        qualified = _completed_tool_order_diagnostic(
            valid, "COMPLETE_MCP_TELEMETRY", "hashmarks"
        )
        self.assertEqual(qualified["state"], "OBSERVED_COMPLETION_ORDER")
        self.assertEqual(qualified["subject_first_completed_ordinal"], 2)
        self.assertIs(qualified["subject_first_completed"], False)

        for ordinals in ([], [2], [4, 2], [2, 2], [2, 3], [1, 4], [2, 4, 4]):
            with self.subTest(ordinals=ordinals):
                invalid = _completed_tool_order_diagnostic(
                    {**valid, "subject_tool_call_ordinals": ordinals},
                    "COMPLETE_MCP_TELEMETRY", "hashmarks",
                )
                self.assertEqual(invalid["state"], "UNKNOWN")
                self.assertIsNone(invalid["subject_first_completed"])
                self.assertIsNone(invalid["subject_first_completed_ordinal"])
        self.assertEqual(
            _completed_tool_order_diagnostic(
                valid, "UNKNOWN", "hashmarks"
            )["state"],
            "UNKNOWN",
        )

    def test_completed_zero_calls_must_be_supported_by_exact_sequence_correspondence(self):
        clean = _completed_tool_order_diagnostic(
            {
                "tool_sequence": ["command_execution", "mcp:other/find"],
                "subject_tool_call_ordinals": [],
            },
            "COMPLETE_MCP_TELEMETRY", "hashmarks",
        )
        self.assertEqual(clean["state"], "OBSERVED_COMPLETION_ORDER")
        self.assertIs(clean["subject_first_completed"], False)
        self.assertIsNone(clean["subject_first_completed_ordinal"])

    def test_partial_trace_does_not_claim_first_tool_order(self):
        observed = self.inspect(native("opencode-native", invoked=True, opaque=True), "opencode-native")
        self.assertTrue(observed["subject_invoked"])
        self.assertEqual(
            observed["completed_tool_order"],
            {
                "state": "UNKNOWN",
                "first_completed_tool": None,
                "first_completed_class": None,
                "subject_first_completed": None,
                "subject_first_completed_ordinal": None,
            },
        )

    def test_codex_start_order_is_not_inferred_from_completion_order(self):
        events = [json.loads(line) for line in native("codex").splitlines()]
        # Hashmarks starts first but the native command completes first.
        events[2:2] = [
            {"type": "item.started", "item": {
                "id": "hm-1", "type": "mcp_tool_call",
                "server": "hashmarks", "tool": "task_evidence",
            }},
            {"type": "item.started", "item": {
                "id": "cmd-1", "type": "command_execution",
            }},
        ]
        events.insert(5, {"type": "item.completed", "item": {
            "id": "hm-1", "type": "mcp_tool_call",
            "server": "hashmarks", "tool": "task_evidence",
            "status": "completed", "result": {"content": []},
        }})
        result = self.inspect("\n".join(json.dumps(row) for row in events))
        self.assertEqual(result["trace_state"], "COMPLETE_MCP_TELEMETRY")
        self.assertTrue(result["subject_invoked"])
        self.assertEqual(
            result["started_tool_order"], {
                "state": "OBSERVED_START_ORDER",
                "first_started_tool": "mcp:hashmarks/task_evidence",
                "first_started_class": "subject-repository-intelligence",
                "subject_first_started": True,
                "subject_first_started_ordinal": 1,
            },
        )
        self.assertEqual(
            result["completed_tool_order"]["first_completed_tool"],
            "command_execution",
        )
        self.assertEqual(
            result["completed_tool_order"]["subject_first_completed_ordinal"], 2
        )
        self.assertEqual(result["model_request_inclusion"], "UNKNOWN")

    def test_codex_start_completion_item_binding_rejects_changed_tool_identity(self):
        baseline = [json.loads(row) for row in native("codex").splitlines()]
        for label, started, completed in (
            (
                "mcp-becomes-command",
                {"id": "cmd-1", "type": "mcp_tool_call",
                 "server": "hashmarks", "tool": "task_evidence"},
                {"id": "cmd-1", "type": "command_execution"},
            ),
            (
                "command-becomes-mcp",
                {"id": "cmd-1", "type": "command_execution"},
                {"id": "cmd-1", "type": "mcp_tool_call",
                 "server": "hashmarks", "tool": "task_evidence"},
            ),
            (
                "mcp-tool-changes",
                {"id": "cmd-1", "type": "mcp_tool_call",
                 "server": "hashmarks", "tool": "find"},
                {"id": "cmd-1", "type": "mcp_tool_call",
                 "server": "hashmarks", "tool": "task_evidence"},
            ),
            (
                "mcp-server-changes",
                {"id": "cmd-1", "type": "mcp_tool_call",
                 "server": "hashmarks", "tool": "task_evidence"},
                {"id": "cmd-1", "type": "mcp_tool_call",
                 "server": "foreign", "tool": "task_evidence"},
            ),
        ):
            with self.subTest(label=label):
                events = json.loads(json.dumps(baseline))
                events.insert(2, {"type": "item.started", "item": started})
                events[3]["item"] = completed
                observed = self.inspect("\n".join(json.dumps(e) for e in events))
                self.assertEqual(observed["trace_state"], "UNKNOWN")
                # A genuine completed subject event remains positive
                # operational evidence even when the start/completion binding
                # makes the whole trial unsuitable for rate qualification.
                completed_subject = (
                    completed["type"] == "mcp_tool_call"
                    and completed.get("server") == "hashmarks"
                )
                self.assertIs(
                    observed["subject_invoked"],
                    True if completed_subject else None,
                )
                started_subject = (
                    started["type"] == "mcp_tool_call"
                    and started.get("server") == "hashmarks"
                )
                self.assertIs(
                    observed["subject_start_observed"],
                    True if started_subject else None,
                )
                self.assertEqual(observed["started_tool_order"]["state"], "UNKNOWN")
                self.assertEqual(observed["completed_tool_order"]["state"], "UNKNOWN")
                self.assertEqual(observed["model_request_inclusion"], "UNKNOWN")

    def test_codex_matching_start_completion_allows_historical_completion_scope(self):
        events = [json.loads(row) for row in native("codex").splitlines()]
        events.insert(2, {"type": "item.started", "item": {
            "id": "cmd-1", "type": "command_execution"
        }})
        observed = self.inspect("\n".join(json.dumps(e) for e in events))
        self.assertEqual(observed["trace_state"], "COMPLETE_MCP_TELEMETRY")
        self.assertFalse(observed["subject_invoked"])
        self.assertEqual(
            observed["started_tool_order"]["first_started_tool"],
            "command_execution",
        )
        self.assertEqual(
            observed["completed_tool_order"]["first_completed_tool"],
            "command_execution",
        )

    def test_codex_item_updates_must_keep_native_mcp_operation_identity(self):
        original = [json.loads(line) for line in native(invoked=True).splitlines()]
        base = {"id": "hm-1", "type": "mcp_tool_call",
                "server": "hashmarks", "tool": "task_evidence"}
        for label, update in (
            ("operation-drift", {**base, "tool": "find"}),
            ("server-drift", {**base, "server": "other"}),
            ("item-type-drift", {"id": "hm-1", "type": "command_execution"}),
        ):
            with self.subTest(label=label):
                events = json.loads(json.dumps(original))
                events.insert(2, {"type": "item.started", "item": base})
                events.insert(3, {"type": "item.updated", "item": update})
                result = self.inspect("\n".join(json.dumps(e) for e in events))
                self.assertEqual(result["trace_state"], "UNKNOWN")
                self.assertIs(result["subject_invoked"], True)
                self.assertIs(result["subject_start_observed"], True)
                self.assertIs(result["successful_return_observed"], True)
                self.assertEqual(result["completed_tool_order"]["state"], "UNKNOWN")
                self.assertEqual(result["started_tool_order"]["state"], "UNKNOWN")
                self.assertEqual(result["model_request_inclusion"], "UNKNOWN")

    def test_codex_matching_updates_are_valid_but_postcompletion_updates_are_not(self):
        events = [json.loads(line) for line in native(invoked=True).splitlines()]
        base = {"id": "hm-1", "type": "mcp_tool_call",
                "server": "hashmarks", "tool": "task_evidence"}
        events.insert(2, {"type": "item.started", "item": base})
        events.insert(3, {"type": "item.updated", "item": base})
        observed = self.inspect("\n".join(json.dumps(e) for e in events))
        self.assertEqual(observed["trace_state"], "COMPLETE_MCP_TELEMETRY")
        self.assertIs(observed["subject_invoked"], True)
        # The historical command in this fixture has only a completion.
        # Matching MCP updates can qualify telemetry, but cannot turn that
        # missing command-start record into observed native start ordering.
        self.assertEqual(observed["started_tool_order"]["state"], "UNKNOWN")
        self.assertIs(observed["subject_start_observed"], True)

        events.insert(5, {"type": "item.updated", "item": base})
        invalid = self.inspect("\n".join(json.dumps(e) for e in events))
        self.assertEqual(invalid["trace_state"], "UNKNOWN")
        self.assertIs(invalid["subject_invoked"], True)
        self.assertEqual(invalid["started_tool_order"]["state"], "UNKNOWN")

    def test_codex_missing_start_and_duplicate_item_ids_are_not_first_choice_proof(self):
        # Historical completion-only native exports cannot prove start order.
        baseline = self.inspect(native("codex"))
        self.assertEqual(baseline["trace_state"], "COMPLETE_MCP_TELEMETRY")
        self.assertEqual(baseline["started_tool_order"]["state"], "UNKNOWN")
        self.assertFalse(baseline["subject_invoked"])

        events = [json.loads(line) for line in native("codex").splitlines()]
        duplicate = dict(events[2])
        events.insert(3, duplicate)
        result = self.inspect("\n".join(json.dumps(row) for row in events))
        self.assertEqual(result["trace_state"], "UNKNOWN")
        self.assertIsNone(result["subject_invoked"])
        self.assertEqual(result["started_tool_order"]["state"], "UNKNOWN")
        self.assertEqual(result["completed_tool_order"]["state"], "UNKNOWN")

        reversed_lifecycle = [json.loads(line) for line in native("codex").splitlines()]
        reversed_lifecycle.insert(3, {"type": "item.started", "item": {
            "id": "cmd-1", "type": "command_execution",
        }})
        late_start = self.inspect(
            "\n".join(json.dumps(row) for row in reversed_lifecycle)
        )
        self.assertEqual(late_start["trace_state"], "UNKNOWN")
        self.assertIsNone(late_start["subject_invoked"])
        self.assertEqual(late_start["started_tool_order"]["state"], "UNKNOWN")

        empty_id = [json.loads(line) for line in native("codex").splitlines()]
        empty_id[2]["item"]["id"] = ""
        rejected = self.inspect(
            "\n".join(json.dumps(row) for row in empty_id)
        )
        self.assertEqual(rejected["trace_state"], "UNKNOWN")
        self.assertIsNone(rejected["subject_invoked"])

        unsupported = self.inspect(native("opencode-native"), "opencode-native")
        self.assertEqual(unsupported["started_tool_order"]["state"], "UNKNOWN")

    def test_started_order_summary_separates_observed_and_unknown_assignments(self):
        summary = _tool_order_summary(
            [
                {"started_tool_order": {
                    "state": "OBSERVED_START_ORDER", "first_started_tool": "mcp:hashmarks/task_evidence",
                    "subject_first_started": True,
                }},
                {"started_tool_order": {
                    "state": "OBSERVED_START_ORDER", "first_started_tool": "command_execution",
                    "subject_first_started": False,
                }},
                {"started_tool_order": {
                    "state": "OBSERVED_START_ORDER", "first_started_tool": None,
                    "subject_first_started": False,
                }},
                {"started_tool_order": {
                    "state": "UNKNOWN", "first_started_tool": None,
                    "subject_first_started": None,
                }},
            ],
            field="started_tool_order",
            phase="started",
            observed_state="OBSERVED_START_ORDER",
        )
        self.assertEqual(summary, {
            "assigned_trials": 4,
            "subject_first_started": 1,
            "other_tool_first_started": 1,
            "no_tracked_tool": 1,
            "unknown": 1,
            "claim_scope": (
                "observed-started-tool-order-only;"
                "not-native-tool-choice-or-model-request-proof"
            ),
        })
        legacy = self.report(invoked=True)
        self.assertEqual(
            legacy["started_tool_order_diagnostic"]["unknown"], 2
        )
        self.assertEqual(
            legacy["started_tool_order_diagnostic"]["assigned_trials"], 2
        )
        self.assertEqual(
            legacy["completed_tool_order_diagnostic"]["unknown"], 0
        )
        self.assertEqual(legacy["host_catalog_inclusion"], "UNKNOWN")

    def test_v2_export_separates_tool_invocation_from_result_content(self):
        for content, returned in (
            ([], None), ([{}], None), (None, None),
            ([{"type": "text", "text": ""}], None),
            ([{"type": "text", "text": "source"}], True),
        ):
            with self.subTest(content=content):
                trace = {"messages": [
                    {"type": "user", "text": "find owner"},
                    {"type": "assistant", "content": [
                        {"type": "tool", "name": "hashmarks_task_evidence",
                         "state": {"status": "completed", "content": content}},
                        {"type": "text", "text": ANSWER},
                    ]},
                    {"type": "idle"},
                ]}
                observed = self.inspect(json.dumps(trace), "opencode-native")
                self.assertIs(observed["subject_invoked"], True)
                self.assertIs(observed["successful_return_observed"], returned)
                self.assertEqual(observed["final_answer"], ANSWER)

    def test_partial_missing_and_malformed_traces_never_prove_zero(self):
        for raw in ("", "{}", "\n".join(native().splitlines()[2:]), native() + '\n{broken', native() + '\n{"type":"turn.started"}', native() + '\n{"type":"item.started","item":{"id":"pending","type":"mcp_tool_call","server":"hashmarks","tool":"find"}}'):
            with self.subTest(raw=raw[:30]):
                self.assertIsNone(self.inspect(raw)["subject_invoked"])
        self.assertIsNone(self.inspect(native(), complete=False)["subject_invoked"])
        self.assertIsNone(self.inspect(native("opencode-native", opaque=True), "opencode-native")["subject_invoked"])
        unknown_tool = native().replace('"type":"command_execution"', '"type":"future_tool_call"')
        self.assertIsNone(self.inspect(unknown_tool)["subject_invoked"])
        exported = json.loads(native("opencode-native"))
        exported["messages"][0]["parts"].insert(0, {"type": "future-tool-event", "tool": "hashmarks_task_evidence"})
        self.assertIsNone(self.inspect(json.dumps(exported), "opencode-native")["subject_invoked"])
        exported = json.loads(native("opencode-native", invoked=True))
        exported["messages"][0]["parts"][0]["tool"] = "mcp__hashmarks__task_evidence"
        self.assertIsNone(self.inspect(json.dumps(exported), "opencode-native")["subject_invoked"])

    def test_native_subject_start_survives_incomplete_return_without_inventing_success(self):
        raw = "\n".join(json.dumps(event) for event in (
            {"type": "thread.started", "thread_id": "fixture"},
            {"type": "turn.started"},
            {"type": "item.started", "item": {
                "id": "hm-start", "type": "mcp_tool_call",
                "server": "hashmarks", "tool": "task_evidence",
            }},
        ))
        observed = self.inspect(raw, complete=False)
        self.assertEqual(observed["trace_state"], "UNKNOWN")
        self.assertIs(observed["subject_start_observed"], True)
        self.assertIsNone(observed["subject_invoked"])
        self.assertIsNone(observed["successful_return_observed"])
        self.assertEqual(observed["started_tool_order"]["state"], "UNKNOWN")
        self.assertEqual(observed["model_request_inclusion"], "UNKNOWN")
        self.assertEqual(observed["model_attention"], "UNKNOWN")

    def test_native_start_requires_one_live_thread_and_turn(self):
        started = {"type": "item.started", "item": {
            "id": "hm", "type": "mcp_tool_call",
            "server": "hashmarks", "tool": "task_evidence",
        }}
        thread = {"type": "thread.started", "thread_id": "test"}
        turn = {"type": "turn.started"}
        terminal = {"type": "turn.failed", "reason": "interrupted"}
        scenarios = (
            ([started], False),
            ([thread, started, turn], False),
            ([thread, turn, terminal, started], False),
            ([thread, turn, started, terminal], True),
            ([thread, turn, started], True),
            ([thread, turn, turn, started], False),
        )
        for events, expected in scenarios:
            with self.subTest(events=events):
                report = self.inspect(
                    "\n".join(json.dumps(event) for event in events),
                    complete=False,
                )
                self.assertEqual(report["trace_state"], "UNKNOWN")
                self.assertIs(report["subject_start_observed"], True if expected else None)
                self.assertIsNone(report["subject_invoked"])
                self.assertIsNone(report["successful_return_observed"])

    def test_completed_call_does_not_fabricate_native_start_or_host_delivery(self):
        observed = self.inspect(native("codex", invoked=True))
        self.assertTrue(observed["subject_invoked"])
        self.assertIsNone(observed["subject_start_observed"])
        self.assertEqual(observed["started_tool_order"]["state"], "UNKNOWN")
        for adapter in ("codex", "opencode-native"):
            with self.subTest(adapter=adapter):
                neutral = self.inspect(native(adapter), adapter)
                self.assertIsNone(neutral["subject_start_observed"])
        foreign = self.inspect(
            "\n".join(json.dumps(event) for event in (
                {"type": "thread.started", "thread_id": "fixture"},
                {"type": "turn.started"},
                {"type": "item.started", "item": {
                    "id": "foreign", "type": "mcp_tool_call",
                    "server": "unrelated", "tool": "task_evidence",
                }},
            )), complete=False,
        )
        self.assertIsNone(foreign["subject_start_observed"])

    def test_start_summary_keeps_missing_start_proof_unknown(self):
        report = self.report(invoked=True)
        self.assertEqual(
            report["native_subject_start_diagnostic"],
            {
                "assigned_trials": 2,
                "observed_starts": 0,
                "not_established": 2,
                "claim_scope": "observed-native-mcp-start-only;not-adoption-or-return",
            },
        )
        self.assertEqual(report["voluntary_adoption"]["invoked"], 1)

    def test_codex_items_outside_native_turn_never_qualify_complete_telemetry(self):
        for subject in (False, True):
            with self.subTest(subject=subject):
                events = [json.loads(row) for row in native(invoked=subject).splitlines()]
                # The exported item has a valid native name but occurs before
                # turn.started; a final turn.completed cannot rescue the scope.
                item = events.pop(2)
                events.insert(1, item)
                observed = self.inspect("\n".join(json.dumps(e) for e in events))
                self.assertEqual(observed["trace_state"], "UNKNOWN")
                self.assertIs(
                    observed["subject_invoked"], True if subject else None
                )
                self.assertEqual(observed["started_tool_order"]["state"], "UNKNOWN")
                self.assertEqual(
                    observed["completed_tool_order"]["state"], "UNKNOWN"
                )
                self.assertEqual(observed["model_request_inclusion"], "UNKNOWN")

        events = [json.loads(row) for row in native(invoked=True).splitlines()]
        events.insert(1, {"type": "item.started", "item": {
            "id": "hm-1", "type": "mcp_tool_call",
            "server": "hashmarks", "tool": "task_evidence",
        }})
        observed = self.inspect("\n".join(json.dumps(e) for e in events))
        self.assertEqual(observed["trace_state"], "UNKNOWN")
        self.assertIsNone(observed["subject_start_observed"])
        self.assertIs(observed["subject_invoked"], True)
        self.assertEqual(observed["started_tool_order"]["state"], "UNKNOWN")

    def test_native_failure_signal_cannot_be_hidden_by_later_turn_completion(self):
        for signal in ("turn.failed", "error"):
            for invoked in (False, True):
                with self.subTest(signal=signal, invoked=invoked):
                    events = [
                        json.loads(row)
                        for row in native("codex", invoked=invoked).splitlines()
                    ]
                    events.insert(-1, {"type": signal, "message": "native failure"})
                    observed = self.inspect(
                        "\n".join(json.dumps(event) for event in events)
                    )
                    self.assertEqual(observed["trace_state"], "UNKNOWN")
                    self.assertIs(
                        observed["subject_invoked"], True if invoked else None
                    )
                    self.assertIs(
                        observed["successful_return_observed"],
                        True if invoked else None,
                    )
                    self.assertEqual(
                        observed["completed_tool_order"]["state"], "UNKNOWN"
                    )
                    self.assertEqual(
                        observed["started_tool_order"]["state"], "UNKNOWN"
                    )
                    self.assertEqual(observed["model_request_inclusion"], "UNKNOWN")

    def test_positive_in_partial_native_trace_is_retained(self):
        observed = self.inspect(native("opencode-native", invoked=True, opaque=True), "opencode-native")
        self.assertIs(observed["subject_invoked"], True)
        self.assertIs(observed["successful_return_observed"], True)
        self.assertEqual(observed["trace_state"], "UNKNOWN")

    def report(self, *, missing=False, invoked=False, catalog_known=True, mismatch=False,
               tainted=False, incomplete=False, baseline_started=False, baseline_answer=None,
               baseline_grade=None, schema=SCHEMA, admitted=None, include_extra=False,
               change_campaign=False, review=None):
        frozen = suite()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            receipts = []
            for i, definition in enumerate(frozen.trial_definitions()):
                if admitted is not None and i not in admitted and not include_extra:
                    continue
                if missing and i == 3:
                    continue
                trial = f"trial-{i}"
                directory = root / trial
                directory.mkdir()
                has_subject = definition["condition_id"] == "available"
                (directory / "trace.jsonl").write_text(native(invoked=invoked and has_subject and i == 2), encoding="utf-8")
                receipts.append({
                    "definition_id": definition["definition_id"], "trial_id": trial, "status": "PASS",
                    "authority": {"subject": {"available": True}},
                    "execution": {"agent_answer": "different" if mismatch and i == 2 else ANSWER,
                                  "campaign_id": "frozen-test-campaign",
                                  "agent_terminal": {"type": "turn.completed"},
                                  "artifacts": {"agent_trace": {"path": "trace.jsonl"}}},
                    "scoring": {"oracle_grade": {"valid": True, "passed": True}},
                    "measurements": {"agent": {"subject_tool_configured": has_subject}},
                })
                if not has_subject and baseline_answer is not None:
                    observed = observe_repository_location(baseline_answer, workspace=root)
                    grade = score_repository_location(observed, expected=json.loads(ANSWER))
                    receipts[-1]["scoring"]["oracle_grade"] = grade
                    receipts[-1]["status"] = "PASS" if grade["passed"] else "FAIL"
                    receipts[-1]["execution"]["agent_answer"] = baseline_answer
                    (directory / "trace.jsonl").write_text(
                        native().replace(json.dumps(ANSWER), json.dumps(baseline_answer)),
                        encoding="utf-8",
                    )
                if not has_subject and baseline_grade is not None:
                    receipts[-1]["scoring"]["oracle_grade"] = baseline_grade
                if incomplete and i == 2:
                    receipts[-1]["status"] = "INCOMPLETE"
                    receipts[-1]["execution"]["agent_terminal"] = None
                    receipts[-1]["execution"]["agent_answer"] = None
                    (directory / "trace.jsonl").write_text("")
                if baseline_started and not has_subject and i == 0:
                    # A positive native start is retained on an incomplete
                    # *control* trial, even though no completion can prove
                    # a returned MCP result or model delivery.
                    events = (
                        {"type": "thread.started", "thread_id": "control"},
                        {"type": "turn.started"},
                        {"type": "item.started", "item": {
                            "id": "unexpected", "type": "mcp_tool_call",
                            "server": "hashmarks", "tool": "task_evidence",
                        }},
                    )
                    (directory / "trace.jsonl").write_text(
                        "\n".join(json.dumps(event) for event in events)
                    )
                    receipts[-1]["status"] = "INCOMPLETE"
                    receipts[-1]["execution"]["agent_terminal"] = None
                    receipts[-1]["execution"]["agent_answer"] = None
            manifest = {"campaign_id": "frozen-test-campaign", "subject_tool_catalog_proofs": [catalog()] if catalog_known else [],
                        "suite_identity": campaign_suite_identity(frozen),
                        "selected_definitions": [d["definition_id"] for d in frozen.trial_definitions()]}
            if admitted is not None:
                ids = manifest["selected_definitions"]
                manifest["selected_definitions"] = [ids[i] for i in admitted]
            if review:
                manifest["oracle_review_sha256"] = review
            second = dict(manifest, campaign_id="other") if change_campaign else manifest
            canonical = {"campaign_qualification": {"evidence_tainted": tainted, "subject_exposure": {"status": "FAIL"}}}
            # Existing canonical report/bundle validation is tested independently;
            # these seams isolate study semantics from publication scaffolding.
            bundles = [
                VerifiedBundle(r, digest(r), (root / r["trial_id"] / "trace.jsonl").read_bytes())
                for r in receipts
            ]
            # Only the checked snapshot is available to this projection.
            for path in root.glob("trial-*/trace.jsonl"):
                path.unlink()
            with patch("benchmarks.harness.availability_study._verified_bundles", return_value=bundles), \
                 patch("benchmarks.harness.availability_study.build_report", return_value=canonical), \
                 patch("benchmarks.harness.availability_study.read_campaign", side_effect=[manifest, second]):
                return build_availability_study(suite=frozen, results_root=root, schema=schema,
                                                baseline_condition="bare", available_condition="available")

    def test_campaign_scope_uses_every_admitted_slot_even_without_a_receipt(self):
        complete = self.report(schema=CAMPAIGN_SCHEMA, admitted=[1, 3])
        self.assertTrue(complete["study_measurement_qualified"])
        self.assertEqual(complete["schema"], CAMPAIGN_SCHEMA)
        self.assertEqual(len(complete["trials"]), 2)
        partial = self.report(schema=CAMPAIGN_SCHEMA, admitted=[1, 3], missing=True)
        self.assertFalse(partial["study_measurement_qualified"])
        self.assertEqual([row["status"] for row in partial["trials"]], ["PASS", "MISSING"])
        primary = partial["primary_availability_intention_to_treat"]
        self.assertEqual(primary["expected_pairs"], 1)
        self.assertIsNone(primary["mean_paired_delta"])
        for schema in (SCHEMA, NOTICE_SCHEMA):
            with self.assertRaisesRegex(ReportError, "exceed"):
                self.report(schema=schema, admitted=[1, 3])

    def test_campaign_scope_rejects_mismatched_selection_and_drift(self):
        for ids in ([], [0], [0, 3], [0, 2, 2]):
            with self.subTest(ids=ids), self.assertRaises(ReportError):
                self.report(schema=CAMPAIGN_SCHEMA, admitted=ids)
        for option in (dict(include_extra=True), dict(change_campaign=True), dict(review="unbound")):
            with self.subTest(option=option), self.assertRaises(ReportError):
                self.report(schema=CAMPAIGN_SCHEMA, admitted=[0, 2], **option)

    def test_zero_adoption_is_valid_only_for_explicit_availability_study(self):
        report = self.report()
        self.assertTrue(report["study_measurement_qualified"])
        self.assertEqual(report["historical_subject_use_qualification"], "FAIL")
        self.assertEqual(
            report["voluntary_adoption"],
            {
                "assigned_trials": 2,
                "invoked": 0,
                "not_invoked": 2,
                "unknown": 0,
                "rate": 0.0,
                "rate_qualification": "qualified",
            },
        )
        self.assertEqual(report["primary_availability_intention_to_treat"]["expected_pairs"], 2)

    def test_ungradeable_baseline_cannot_establish_a_measured_gain(self):
        study = self.report(baseline_answer="{}")
        self.assertEqual(study["schema"], "evalshot.native-availability-study.v3")
        primary = study["primary_availability_intention_to_treat"]
        bare = primary["conditions"]["bare"]
        self.assertEqual(bare["assigned_trials"], 2)
        self.assertEqual(bare["failures"], 0)
        self.assertEqual(bare["unknown_outcomes"], 2)
        self.assertIsNone(bare["success_rate"])
        self.assertEqual(bare["success_rate_bounds"], [0.0, 1.0])
        self.assertEqual(primary["known_pair_deltas"], 0)
        self.assertIsNone(primary["mean_paired_delta"])
        self.assertFalse(study["study_measurement_qualified"])
        self.assertEqual(
            [row["issues"] for row in study["trials"] if row["condition_id"] == "bare"],
            [["oracle-outcome-unknown"]] * 2,
        )

    def test_nested_command_rubric_cannot_turn_unknown_into_a_gain(self):
        for rubric in (None, {"semantic_gradeable": False}, {"semantic_success": None},
                       {"semantic_success": True}):
            with self.subTest(rubric=rubric):
                study = self.report(baseline_grade={
                    "valid": True, "passed": False, "rubric": rubric,
                })
                primary = study["primary_availability_intention_to_treat"]
                self.assertEqual(primary["conditions"]["bare"]["unknown_outcomes"], 2)
                self.assertEqual(primary["known_pair_deltas"], 0)
                self.assertIsNone(primary["mean_paired_delta"])

    def test_gradeable_wrong_location_still_counts_as_a_failure(self):
        study = self.report(baseline_answer='{"path":"other.py","symbol":"resolve"}')
        primary = study["primary_availability_intention_to_treat"]
        self.assertTrue(study["study_measurement_qualified"])
        self.assertEqual(primary["conditions"]["bare"]["failures"], 2)
        self.assertEqual(primary["known_pair_deltas"], 2)
        self.assertEqual(primary["mean_paired_delta"], 1.0)

    def test_native_study_requires_a_known_valid_verdict_even_for_terminal_pass(self):
        for grade in ({}, {"valid": False, "passed": True},
                      {"valid": True, "passed": True, "semantic_success": None}):
            with self.subTest(grade=grade):
                study = self.report(baseline_grade=grade)
                primary = study["primary_availability_intention_to_treat"]
                self.assertEqual(primary["conditions"]["bare"]["unknown_outcomes"], 2)
                self.assertFalse(study["study_measurement_qualified"])
                self.assertIsNone(primary["mean_paired_delta"])

    def test_completed_tool_order_summary_preserves_assigned_arms_and_unknowns(self):
        normal = self.report(invoked=True)
        self.assertEqual(
            normal["completed_tool_order_diagnostic"],
            {
                "assigned_trials": 2,
                "subject_first_completed": 1,
                "other_tool_first_completed": 1,
                "no_tracked_tool": 0,
                "unknown": 0,
                "claim_scope": (
                    "observed-completed-tool-order-only;"
                    "not-native-tool-choice-or-model-request-proof"
                ),
            },
        )
        incomplete = self.report(incomplete=True, invoked=True)
        summary = incomplete["completed_tool_order_diagnostic"]
        self.assertEqual(summary["assigned_trials"], 2)
        self.assertEqual(summary["subject_first_completed"], 0)
        self.assertEqual(summary["other_tool_first_completed"], 1)
        self.assertEqual(summary["unknown"], 1)
        self.assertFalse(incomplete["study_measurement_qualified"])
        self.assertEqual(incomplete["host_catalog_inclusion"], "UNKNOWN")

    def test_duplicate_paired_assignments_reject_before_scoring_or_receipts(self):
        frozen = suite()
        original = frozen.trial_definitions()
        for arm in ("bare", "available"):
            with self.subTest(arm=arm):
                duplicate = dict(
                    next(row for row in original if row["condition_id"] == arm)
                )
                # Distinct definition identifiers must not hide the same
                # semantic task/replicate slot within one frozen arm.
                duplicate["definition_id"] = "synthetic-duplicate-" + arm
                with patch.object(
                    SuiteDefinition,
                    "trial_definitions",
                    return_value=[*original, duplicate],
                ), patch(
                    "benchmarks.harness.availability_study.build_report"
                ) as grade:
                    with self.assertRaisesRegex(
                        ReportError, "duplicate task/replicate assignments"
                    ):
                        build_availability_study(
                            suite=frozen,
                            results_root=Path("unread-frozen-results"),
                            baseline_condition="bare",
                            available_condition="available",
                        )
                    grade.assert_not_called()

    def test_duplicate_definition_ids_reject_before_receipt_projection(self):
        frozen = suite()
        rows = frozen.trial_definitions()
        # Keep task/replicate pairs distinct; an identity collision across
        # frozen arms must still reject independently of the pair-key check.
        other = next(row for row in rows if row["condition_id"] == "available")
        baseline = next(row for row in rows if row["condition_id"] == "bare")
        mutated = [
            {**row, "definition_id": baseline["definition_id"]}
            if row is other else row
            for row in rows
        ]
        with patch.object(
            SuiteDefinition, "trial_definitions", return_value=mutated
        ), patch("benchmarks.harness.availability_study.build_report") as grade:
            with self.assertRaisesRegex(
                ReportError, "duplicate trial definition identities"
            ):
                build_availability_study(
                    suite=frozen,
                    results_root=Path("unread-frozen-results"),
                    baseline_condition="bare",
                    available_condition="available",
                )
            grade.assert_not_called()

    def test_missing_trial_keeps_assigned_denominator_and_unknown_outcome(self):
        report = self.report(missing=True)
        arm = report["primary_availability_intention_to_treat"]["conditions"]["available"]
        self.assertEqual(arm["assigned_trials"], 2)
        self.assertEqual(arm["unknown_outcomes"], 1)
        self.assertIsNone(arm["success_rate"])
        self.assertEqual(arm["success_rate_bounds"], [0.5, 1.0])
        self.assertFalse(report["study_measurement_qualified"])

    def test_process_failure_with_null_terminal_keeps_unknown_outcome_and_adoption(self):
        report = self.report(incomplete=True)
        self.assertFalse(report["study_measurement_qualified"])
        arm = report["primary_availability_intention_to_treat"]["conditions"]["available"]
        self.assertEqual(arm["assigned_trials"], 2)
        self.assertEqual(arm["unknown_outcomes"], 1)
        self.assertEqual(arm["success_rate_bounds"], [0.5, 1.0])
        self.assertIsNone(arm["success_rate"])
        self.assertEqual(report["voluntary_adoption"]["unknown"], 1)
        self.assertIsNone(report["voluntary_adoption"]["rate"])

    def test_bare_control_subject_start_is_contamination_even_without_a_return(self):
        report = self.report(baseline_started=True)
        self.assertFalse(report["study_measurement_qualified"])
        bare = next(row for row in report["trials"] if row["condition_id"] == "bare"
                    and "baseline-subject-start-contamination" in row["issues"])
        self.assertIs(bare["subject_start_observed"], True)
        self.assertIsNone(bare["subject_invoked"])
        self.assertIsNone(bare["successful_return_observed"])
        self.assertIn("native-mcp-telemetry-incomplete", bare["issues"])
        self.assertNotIn("baseline-subject-contamination", bare["issues"])
        self.assertEqual(report["host_catalog_inclusion"], "UNKNOWN")
        self.assertIsNone(report["voluntary_adoption"]["rate"])
        self.assertFalse(report["causal_effect_proven"])

    def test_unqualified_adoption_counts_cannot_be_reported_as_a_rate(self):
        # A complete trace can count a call even if the experiment's
        # independently graded answer, catalog, or authority is unqualified.
        for reason in ("answer-mismatch", "catalog-missing", "authority-tainted"):
            with self.subTest(reason=reason):
                report = self.report(
                    invoked=True,
                    mismatch=reason == "answer-mismatch",
                    catalog_known=reason != "catalog-missing",
                    tainted=reason == "authority-tainted",
                )
                self.assertFalse(report["study_measurement_qualified"])
                adoption = report["voluntary_adoption"]
                self.assertEqual(adoption["assigned_trials"], 2)
                self.assertEqual(adoption["invoked"], 1)
                self.assertEqual(adoption["not_invoked"], 1)
                self.assertEqual(adoption["unknown"], 0)
                self.assertIsNone(adoption["rate"])
                self.assertEqual(
                    adoption["rate_qualification"],
                    "unqualified-operational-counts-only",
                )

    def test_returned_subset_cannot_replace_primary_or_become_delivered_subset(self):
        report = self.report(invoked=True)
        self.assertEqual(report["successful_return_subset_diagnostic"]["assigned_trials"], 1)
        self.assertEqual(report["primary_availability_intention_to_treat"]["conditions"]["available"]["assigned_trials"], 2)
        self.assertEqual(report["model_delivered_subset_diagnostic"]["state"], "UNKNOWN")
        self.assertFalse(report["causal_effect_proven"])

    def test_catalog_and_answer_join_are_independent_qualification_requirements(self):
        self.assertFalse(self.report(catalog_known=False)["study_measurement_qualified"])
        report = self.report(mismatch=True)
        self.assertFalse(report["study_measurement_qualified"])
        self.assertIn("native-answer-receipt-join-unproven", report["trials"][2]["issues"])

    def test_authority_epoch_taint_suppresses_paired_comparison(self):
        report = self.report(tainted=True)
        self.assertFalse(report["study_measurement_qualified"])
        self.assertIsNone(report["primary_availability_intention_to_treat"]["mean_paired_delta"])
        self.assertTrue(all(p["delta"] is None for p in report["primary_availability_intention_to_treat"]["pairs"]))

    def test_forced_or_nonnative_configuration_is_not_optional_availability(self):
        frozen = suite()
        frozen.agents["native"]["configuration"]["native_host"] = False
        with self.assertRaisesRegex(ReportError, "optional-tool native"):
            build_availability_study(suite=frozen, results_root=Path("missing"), baseline_condition="bare", available_condition="available")

    def test_real_checksum_bound_bundles_keep_zero_adoption_valid_and_reject_tampering(self):
        frozen = suite()
        frozen.experiment.update(suite="test", scoring={"id": "test", "version": 1, "metrics": ["success"]})
        frozen.tasks["task"].update(prompt="find owner", oracle={"adapter": "expected-json"})
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = {"contract": "benchmark-campaign-authority.v5",
                        "suite_identity": campaign_suite_identity(frozen),
                        "selected_definitions": [d["definition_id"] for d in frozen.trial_definitions()],
                        "subject_tool_catalog_proofs": [catalog()]}
            manifest["campaign_id"] = digest(manifest)
            (root / ".campaign").mkdir()
            (root / ".campaign/authority.json").write_bytes(canonical_json(manifest))
            for i, definition in enumerate(frozen.trial_definitions()):
                condition = next(c for c in frozen.experiment["conditions"] if c["id"] == definition["condition_id"])
                raw = native()
                seal = {"events_sha256": hashlib.sha256(b"").hexdigest(), "event_count": 0}
                receipt = {
                    "definition_id": definition["definition_id"], "trial_id": f"trial-{i}",
                    "experiment": frozen.experiment, "task": frozen.tasks["task"],
                    "condition": frozen.expanded_condition(condition), "status": "PASS",
                    "authority": {"subject": {"available": True}},
                    "execution": {"trial_index": definition["trial"], "seed": definition["seed"],
                                  "campaign_id": manifest["campaign_id"],
                                  "events": seal, "agent_terminal": {"type": "turn.completed"}, "agent_answer": ANSWER},
                    "scoring": {"oracle_grade": {"valid": True, "passed": True}},
                    "measurements": {"agent": _metrics(parse_codex_jsonl(raw.encode())[0], subject_server="hashmarks" if condition["subject"] == "hashmarks" else None)},
                }
                publish_bundle(results_root=root, trial_id=receipt["trial_id"], receipt=receipt, artifacts={
                    "events": ("events.jsonl", b""), "events_seal": ("events-seal.json", canonical_json(seal)),
                    "agent_trace": ("agent-trace.jsonl", raw.encode()),
                })
            report = build_availability_study(suite=frozen, results_root=root, baseline_condition="bare", available_condition="available")
            self.assertTrue(report["study_measurement_qualified"])
            self.assertEqual(report["historical_subject_use_qualification"], "FAIL")
            # A replacement between the companion and canonical reads
            # must fail even when the new bundle validates independently.
            def changed_snapshot(path):
                for bundle in _verified_bundles(path):
                    other = dict(bundle.receipt, reason="different generation")
                    yield VerifiedBundle(other, digest(other), bundle.agent_trace)

            with patch("benchmarks.harness.availability_study._verified_bundles", changed_snapshot):
                with self.assertRaisesRegex(ReportError, "differ from the companion report"):
                    build_availability_study(
                        suite=frozen, results_root=root,
                        baseline_condition="bare", available_condition="available",
                    )
            (root / "trial-0/agent-trace.jsonl").write_text("tampered", encoding="utf-8")
            with self.assertRaisesRegex(ReportError, "invalid published result bundle"):
                build_availability_study(suite=frozen, results_root=root, baseline_condition="bare", available_condition="available")


if __name__ == "__main__":
    unittest.main()
