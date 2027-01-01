"""Model-free coverage and interpretation checks. No transcript fixtures required."""

from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.decision_replay.controls import controls
from benchmarks.decision_replay.interpretation import design_digest, transcript_report, verified_report
from benchmarks.decision_replay.manifest import resolve_case
from benchmarks.decision_replay.packets import verify_replay
from benchmarks.harness.identity import digest
from benchmarks.tests.test_decision_manifest import inventory_case
from benchmarks.tests.test_decision_packets import prepare
from benchmarks.tests.test_decision_scoring import exercise


class DecisionInterpretationTests(unittest.TestCase):
    def assert_reconciles(self, report):
        rows = report["rows"]
        n = len(rows)
        totals = report["summary"]
        self.assertEqual(totals["scheduled"], n)
        self.assertEqual(len({r["definition_id"] for r in rows}), n)
        self.assertEqual(totals["statuses"], Counter(r["status"] for r in rows))
        for groups in (report["by_cell"].values(), report["by_coverage"].values(), report["strata"]):
            self.assertEqual(sum(r["scheduled"] for r in groups), n)
            self.assertEqual(sum(r["wrong_with_exact_ids"] for r in groups), totals["wrong_with_exact_ids"])
            for group in groups:
                for key in ("confusion", "action_by_ids"):
                    self.assertEqual(sum(c["n"] for c in group[key]), group["scheduled"])
                for m in group["measures"].values():
                    self.assertEqual(m["interpretable"] + m["unknown"], group["scheduled"])

    def test_verified_grade_delivery_and_interruption(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        _, _, original, reread, suite, slots, _ = exercise(root)
        families = {"late": "deferred", "easy": "routine"}
        report = verified_report(suite, controls(), expected_digest=original["plan_sha256"],
                                 families=families, results_root=root / "results")
        self.assert_reconciles(report)
        self.assertEqual(reread(), original)
        self.assertEqual(report["design_sha256"],
                         design_digest((s.definition_id for s in slots), families))
        self.assertEqual(report["summary"]["statuses"], {"PASS": 7, "FAIL": 8, "INCOMPLETE": 1})
        self.assertEqual(report["summary"]["field_errors"]["parse_failure"], 1)
        self.assertEqual(report["summary"]["errors"]["unsupported_correct_answer"], 5)
        self.assertEqual(report["summary"]["measures"]["justified"],
                         {"true": 7, "interpretable": 14, "unknown": 2})
        for row, prior in zip(report["rows"], original["rows"], strict=True):
            for key in ("definition_id", "status", "gradeable"):
                self.assertEqual(row[key], prior[key])
            if row["status"] == "INCOMPLETE":
                self.assertEqual(row["packet_record"], "unavailable")
                self.assertIsNone(row["required_facts_in_packet"])
                self.assertIsNone(row["action_matches"])
        self.assertNotIn("core.render", json.dumps(report))
        self.assertNotIn(str(root), json.dumps(report))

    def inventory(self, answers, families=None):
        manifest, sources = inventory_case()
        cases = (resolve_case(manifest, sources, expected_digest=digest(manifest)),)
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        suite, pin = prepare(root / "suite", cases)
        slots = verify_replay(suite, cases, expected_digest=pin)
        records = []
        for i, slot in enumerate(slots):
            value = answers.get((slot.packet.cell, slot.replicate_id))
            text = json.dumps(value) if type(value) is dict else value
            records.append(dict(definition_id=slot.definition_id, input_sha256=slot.packet.summary()["sha256"],
                                reader=f"synthetic-{i}", answer=text))
        return transcript_report(slots, cases, (13, 29), records,
                                 families={"stock": "inventory"} if families is None else families)

    def test_duplicate_order_target_visibility_and_unknown_action(self):
        a, b = "ab1200de", "be544348"

        def answer(action, ids, target="one"):
            return dict(target=target, decision=action, citations=ids)

        report = self.inventory({
            ("A", 13): answer("empty", [a, b]),  # Correct source guess with hidden evidence.
            ("B", 13): answer("empty", [a]),  # Wrong action despite matching partial support.
            ("C", 13): answer("empty", [b, a]),
            ("D", 13): answer("stocked", [b, a]),
            ("A", 29): answer("inspect", [a, a]),
            ("B", 29): answer("do not echo this", [a]),
            ("C", 29): answer("empty", [a, "deadbeef"], target="two"),
            ("D", 29): answer("empty", [a, b]),
        })
        self.assert_reconciles(report)
        by_slot = {(r["cell"], r["replicate_id"]): r for r in report["rows"]}
        guess = by_slot["A", 13]
        self.assertTrue(guess["source_correct"])
        self.assertFalse(guess["action_matches"])
        self.assertIn("hidden_id", guess["field_errors"])
        self.assertIn("unsupported_correct_answer", guess["errors"])
        partial = by_slot["B", 13]
        self.assertTrue(partial["ids_match"])
        self.assertFalse(partial["citations_valid"])
        self.assertEqual(partial["required_facts_in_packet"], 1)
        self.assertEqual(partial["required_facts"], 2)
        for key in ("C", "D"):
            row = by_slot[key, 13]
            self.assertEqual(row["status"], "FAIL")
            self.assertFalse(row["gradeable"])
            self.assertIsNone(row["justified"])
            self.assertTrue(row["ids_match"])
            self.assertEqual(row["order_only_failure"], key == "C")
        duplicate = by_slot["A", 29]
        self.assertFalse(duplicate["ids_match"])
        self.assertTrue(duplicate["ordered"])
        self.assertFalse(duplicate["unique"])
        self.assertFalse(duplicate["order_only_failure"])
        self.assertIn("duplicate_id", duplicate["field_errors"])
        self.assertIsNone(by_slot["B", 29]["action_matches"])
        self.assertIn("unknown_action", by_slot["B", 29]["field_errors"])
        self.assertNotIn("do not echo this", json.dumps(report))
        self.assertFalse(by_slot["C", 29]["target_matches"])
        self.assertIn("unknown_id", by_slot["C", 29]["field_errors"])
        self.assertTrue(by_slot["D", 29]["resolved"])
        self.assertEqual(report["summary"]["wrong_with_exact_ids"], 2)
        self.assertEqual(report["summary"]["wrong_actions"], 3)
        self.assertEqual(report["summary"]["exact_ids"], 5)
        for coverage in ("complete", "withheld"):
            self.assertEqual(report["by_coverage"][coverage]["wrong_with_exact_ids"], 1)

    def test_field_availability_and_missing_records(self):
        report = self.inventory({
            ("A", 13): '{"decision":"empty","decision":"inspect"}',
            ("B", 13): dict(decision="inspect", target="one", citations=[False]),
            ("C", 13): "null",
        })
        self.assert_reconciles(report)
        self.assertEqual(report["summary"]["statuses"], {"FAIL": 3, "MISSING": 5})
        self.assertEqual(report["summary"]["measures"]["action_matches"]["interpretable"], 1)
        self.assertEqual(report["summary"]["measures"]["ids_match"]["unknown"], 8)
        self.assertEqual(report["summary"]["measures"]["justified"]["unknown"], 8)
        self.assertEqual(report["summary"]["field_errors"], {
            "parse_failure": 1, "missing_or_invalid_citations": 1, "invalid_object": 1})
        with self.assertRaisesRegex(ValueError, "family"):
            self.inventory({}, families={})
