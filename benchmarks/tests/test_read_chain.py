"""Offline controls for the native read-chain diagnostic."""

import json
import unittest

from benchmarks.tool_probe_score import ReadChainRateLimit, read_chain_gate


class ReadChainTests(unittest.TestCase):
    files = ("start.txt", "second.txt", "third.txt")
    values = ("calm", "plain", "reed")

    def fixture(self):
        messages = [{"type": "user", "text": "read the chain"}]
        for i in range(4):
            turn = {
                "type": "assistant", "id": f"step-{i}", "cost": 0,
                "model": {"providerID": "fixture", "id": "test"},
                "finish": "tool-calls" if i < 3 else "stop",
            }
            if i == 3:
                turn["content"] = [{"type": "text", "text": " ".join(self.values)}]
            else:
                link = self.files[i + 1] if i < 2 else None
                text = "1: " + json.dumps({"value": self.values[i], "next": link})
                turn["content"] = [{
                    "type": "tool", "id": f"call-{i}", "name": "read",
                    "time": {"created": 3 * i, "ran": 3 * i + 1, "completed": 3 * i + 2},
                    "state": {
                        "status": "completed", "input": {"path": self.files[i]},
                        "content": [{"type": "text", "text": text}],
                    },
                }]
            messages.append(turn)
        return {"messages": messages}

    def check(self, export, terminal=True, failure_event=None, selector="fixture/test"):
        read_chain_gate(
            export, selector=selector, files=self.files, values=self.values,
            terminal_complete=terminal, failure_event=failure_event,
        )

    def refusal(self, delay):
        error = {
            "type": "provider.free-limit", "status": 429, "retryAfterMs": delay,
            "response": {"body": "PRIVATE"},
        }
        event = {"sessionID": "session", "type": "error", "error": error}
        export = self.fixture()
        export["info"] = {"id": "session", "outcome": "failed"}
        messages = export["messages"][:2]
        messages[-1].update(content=[], finish="error", error=error.copy())
        messages.append({"type": "idle", "outcome": "failed", "error": error.copy()})
        export["messages"] = messages
        return export, event

    def test_limit_is_a_redacted_failure_even_when_delay_is_unknown(self):
        for value in (3807000, None, False, True, 0, -1, 1.0, "1000"):
            export, event = self.refusal(value)
            with self.subTest(value=value), self.assertRaises(ReadChainRateLimit) as caught:
                self.check(export, False, event)
            self.assertEqual(caught.exception.retry_after_ms, 3807000 if value == 3807000 else None)
            self.assertNotIn("PRIVATE", str(caught.exception))

    def test_refusal_requires_matching_terminal_evidence_and_selector(self):
        for fault in (
            "session", "status", "mixed", "selector", "idle",
            "delay", "complete", "missing", "body",
        ):
            export, event = self.refusal(1000)
            selector = "fixture/other" if fault == "selector" else "fixture/test"
            if fault == "session":
                event["sessionID"] = "other"
            if fault == "status":
                event["error"]["status"] = 500
            if fault == "mixed":
                export["messages"][1]["info"] = {"role": "assistant"}
            if fault == "idle":
                export["messages"].pop()
            if fault == "delay":
                export["messages"][-1]["error"]["retryAfterMs"] = 1
            if fault == "missing":
                event = None
            if fault == "body":
                event["error"]["response"] = "\ud800PRIVATE"
            with self.subTest(fault=fault), self.assertRaises(ValueError) as caught:
                self.check(export, fault == "complete", event, selector)
            self.assertNotIsInstance(caught.exception, ReadChainRateLimit)
            self.assertNotIn("PRIVATE", str(caught.exception))

    def test_completed_dependent_reads(self):
        export = self.fixture()
        export["messages"][1]["content"][0]["state"]["input"]["path"] = "/workspace/start.txt"
        self.check(export)

    def test_calls_in_one_batch_cannot_prove_multiple_rounds(self):
        export = self.fixture()
        messages = export["messages"]
        messages[1]["content"].extend(messages[2]["content"])
        messages[2]["content"].clear()
        with self.assertRaises(ValueError):
            self.check(export)

    def test_terminal_failure_or_charge_cannot_be_hidden_by_clean_turns(self):
        export = self.fixture()
        export["info"] = {"outcome": "succeeded", "cost": 0}
        export["messages"].append({"type": "idle", "outcome": "succeeded"})
        self.check(export)
        for info in ({"outcome": "failed"}, {"cost": 1}, {"cost": True}, {"cost": None}):
            with self.subTest(info=info), self.assertRaises(ValueError):
                self.check(dict(export, info=info))
        export["messages"][-1]["outcome"] = "failed"
        with self.assertRaises(ValueError):
            self.check(export)

    def test_follow_up_prompt_cannot_supply_a_missing_link(self):
        export = self.fixture()
        export["messages"].insert(2, {"type": "user", "text": "read second.txt"})
        with self.assertRaises(ValueError):
            self.check(export)

    def test_correct_text_cannot_rescue_failed_or_unverified_turns(self):
        with self.assertRaises(ValueError):
            self.check(self.fixture(), terminal=False)
        for change in (
            {"error": {"status": 429}}, {"cost": None}, {"cost": False}, {"cost": 1},
            {"model": {"providerID": "fixture", "id": "other"}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                export = self.fixture()
                export["messages"][2].update(change)
                self.check(export)

    def test_reject_replayed_calls_missing_links_or_wrong_answer(self):
        for fault in ("duplicate", "link", "answer", "failed", "path", "tool", "overlap"):
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                export = self.fixture()
                turns = export["messages"]
                call = turns[2]["content"][0]
                if fault == "duplicate":
                    call["id"] = "call-0"
                if fault == "link":
                    call["state"]["content"][0]["text"] = self.values[1]
                if fault == "answer":
                    turns[-1]["content"][0]["text"] = "unrelated"
                if fault == "failed":
                    call["state"]["status"] = "error"
                if fault == "path":
                    call["state"]["input"]["path"] = "other/second.txt"
                if fault == "tool":
                    call["name"] = "shell"
                if fault == "overlap":
                    call["time"]["created"] = 1
                self.check(export)
