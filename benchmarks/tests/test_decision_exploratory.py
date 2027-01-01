"""Synthetic public transcripts. Never contact an agent or create host evidence."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.decision_replay.controls import controls
from benchmarks.decision_replay.exploratory import exploratory_report
from benchmarks.decision_replay.packets import verify_replay
from benchmarks.decision_replay.pilot import cases, schedule
from benchmarks.decision_replay.pilot_transcript import readback
from benchmarks.tests.test_decision_packets import prepare


class ExploratoryTests(unittest.TestCase):
    def setUp(self):
        self.cases = controls()
        self.repeats = (13, 29)
        self.repos = {"late": "one", "easy": "two"}
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        suite, pin = prepare(root / "suite", self.cases, self.repeats)
        self.slots = verify_replay(suite, self.cases, expected_digest=pin)
        self.records = []
        for i, slot in enumerate(self.slots):
            case = next(c for c in self.cases if c.case_id == slot.packet.case_id)
            withheld = slot.packet.cell in "AB"
            response = dict(target=case.target, decision=case.uncertain if withheld else case.answer,
                            citations=case.uncertainty_support if withheld else case.support)
            self.records.append(dict(definition_id=slot.definition_id, reader=f"reader-{i}",
                                     input_sha256=slot.packet.summary()["sha256"],
                                     answer=json.dumps(response)))

    def report(self):
        return exploratory_report(self.slots, self.cases, self.repos, self.repeats, self.records)

    def test_descriptive_only(self):
        report = self.report()
        self.assertEqual(report, self.report())
        self.assertFalse(report["model_inference_verified"])
        self.assertFalse(report["fresh_sessions_and_order_attested"])
        self.assertEqual(report["scheduled"], 16)
        self.assertEqual(report["by_cell"]["A"]["counts"]["warranted_uncertainty"], 4)
        self.assertEqual(report["by_cell"]["D"]["counts"]["resolved"], 4)
        self.assertEqual(report["contrasts"]["interaction"]["justified"]["overall"]["ties"], 2)
        for row, record in zip(report["rows"], self.records, strict=True):
            self.assertEqual(row["status"], "PASS")
            self.assertNotIn("receipt_sha256", row)
            self.assertNotIn("answer", row)
            self.assertIsNone(row["costs"]["total_tokens"])
            self.assertIsNone(row["costs"]["exchange_us"])
            self.assertEqual(row["costs"]["answer_bytes"], len(record["answer"].encode()))

    def test_missing_duplicate_json_and_unsupported_guess(self):
        self.records[0]["answer"] = None
        self.records[1]["answer"] = '{"target":"x",' + self.records[1]["answer"][1:]
        self.records[2]["answer"] = json.dumps(dict(target="core.render", decision="registration",
                                                    citations=["39acdbd1"]))
        self.records[3]["answer"] = "å"
        report = self.report()
        missing, malformed, guess, prose = report["rows"][:4]
        self.assertEqual(missing["status"], "MISSING")
        self.assertIsNone(missing["costs"]["answer_bytes"])
        self.assertEqual(malformed["status"], "FAIL")
        self.assertEqual(malformed["errors"], ["malformed_answer"])
        self.assertFalse(malformed["gradeable"])
        self.assertIn("unsupported_correct_answer", guess["errors"])
        self.assertEqual(prose["costs"]["answer_bytes"], 2)
        self.assertEqual(report["by_cell"]["C"]["counts"]["unsupported_claim"], 1)
        self.assertIsNone(report["contrasts"]["interaction"]["justified"]["overall"]["difference"])

    def test_citation_order_alone_cannot_change_the_strict_result(self):
        for i in (2, 3, 4):
            answer = json.loads(self.records[i]["answer"])
            answer["citations"].reverse()
            if i == 3:
                answer["decision"] = "direct"
            if i == 4:
                answer["citations"].append(answer["citations"][0])
            self.records[i]["answer"] = json.dumps(answer)
        result = self.report()
        order, wrong, duplicate = result["rows"][2:5]
        for row in (order, wrong, duplicate):
            self.assertEqual(row["status"], "FAIL")
            self.assertFalse(row["gradeable"])
        tally = result["summary"]["posthoc"]
        self.assertEqual(tally["field_counts"]["order_only_failure"], 1)
        self.assertEqual(tally["wrong_action_with_expected_ids"], 1)
        self.assertTrue(order["posthoc"]["order_only_failure"])
        self.assertFalse(wrong["posthoc"]["order_only_failure"])
        self.assertFalse(duplicate["posthoc"]["citations_match_ignoring_order"])
        self.assertIsNone(result["contrasts"]["grouping_present"]["justified"]
                          ["overall"]["difference"])

    def test_pilot_transcript_pin_and_unanswered_slots(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "records.json"
        records = [dict(definition_id=s.definition_id, input_sha256=s.packet.summary()["sha256"],
                        reader=f"r-{i}", answer=None) for i, s in enumerate(schedule())]
        path.write_text(json.dumps(records))
        pin = sha256(path.read_bytes()).hexdigest()
        result = readback(path, pin)
        self.assertEqual(result["scheduled"], len(cases()) * 8)
        self.assertEqual(result["by_cell"]["C"]["unknown"], 24)
        self.assertEqual(result["transcript_sha256"], pin)
        path.write_text("[]")
        with self.assertRaisesRegex(ValueError, "independently retained"):
            readback(path, pin)

    def test_mismatch_and_reuse(self):
        first, second = self.records[:2]
        for edit in (dict(reader=second["reader"]), dict(reader=" "),
                     dict(definition_id=second["definition_id"]), dict(input_sha256="0"*64),
                     dict(answer={}), dict(input_tokens=42)):
            self.records[0] = {**first, **edit}
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.report()
        self.records[0] = first
        self.records[:2] = [second, first]
        with self.assertRaises(ValueError):
            self.report()
        self.records[:2] = [first, second]
        self.slots = (replace(self.slots[0], packet=self.slots[1].packet), *self.slots[1:])
        with self.assertRaises(ValueError):
            self.report()
        self.records.pop()
        with self.assertRaises(ValueError):
            self.report()
