"""Offline controls for the native read-chain diagnostic."""

import json
import unittest

from benchmarks.tool_probe_score import read_chain_gate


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

    def check(self, export, terminal=True):
        read_chain_gate(
            export, selector="fixture/test", files=self.files, values=self.values,
            terminal_complete=terminal,
        )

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
