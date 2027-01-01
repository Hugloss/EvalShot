"""Synthetic public controls for the caller reporting projection. No inference."""

from __future__ import annotations

import hashlib
import itertools
import json
import unittest
from dataclasses import replace

from benchmarks.harness.caller_pairs import (
    CallerDiagnostics,
    CallerObservation,
    CallerSlot,
    LocationEvidence,
    caller_pair_report,
)
from benchmarks.harness.identity import digest


def schedule(*cases, split="public"):
    slots = []
    for axes in itertools.product(("CLI", "MCP"), ("cold", "warm"),
                                  ("low", "high"), ("bare", "baseline")):
        for case in cases:
            key = "|".join(("caller-851-v1", case, *axes))
            order = [axes[-1], "candidate"]
            if hashlib.sha256(key.encode()).digest()[0] % 2:
                order.reverse()
            for rep in (85101, 85102):
                for arm in order:
                    definition = digest([split, case, *axes, rep, arm])
                    slots.append(CallerSlot(split, case, *axes, rep, arm, definition))
                order.reverse()
    return slots


def receipt(slot, **values):
    return CallerObservation(slot, digest(["trial", slot.definition_id]),
                             values.pop("status", "PASS"), **values)


def select(report, comparator="baseline", split="public"):
    return next(s for s in report["strata"]
                if (s["split"], s["interface"], s["cache"], s["effort"], s["comparator"])
                == (split, "CLI", "cold", "low", comparator))


class CallerPairTests(unittest.TestCase):
    def setUp(self):
        self.plan = schedule("mixed")

    def test_explicit_no_launch_is_distinct_from_missing(self):
        plan = self.plan + schedule("other", split="private")
        report = caller_pair_report(plan, unlaunched=True)
        self.assertEqual((report["scheduled"], report["receipts"]), (128, 0))
        self.assertEqual(len(report["strata"]), 32)
        self.assertEqual(report["claim_scope"], "descriptive-only")
        for group in report["strata"]:
            self.assertEqual(group["paired"]["scheduled"], 2)
            self.assertIsNone(group["paired"]["accuracy_difference"])
            for arm in group["arms"].values():
                self.assertEqual(arm["status"]["UNLAUNCHED"], 2)
                self.assertEqual((arm["status"]["FAIL"], arm["use"]["non_use"]), (0, 0))
                self.assertIsNone(arm["correct_per_gradeable"])
        missing = select(caller_pair_report(plan), split="private")["arms"]["baseline"]
        self.assertEqual((missing["status"]["MISSING"], missing["status"]["UNLAUNCHED"]), (2, 0))
        with self.assertRaises(ValueError):
            caller_pair_report(plan, [receipt(plan[0])], unlaunched=True)

    def test_missing_receipt_preserves_and_reserves_a_known_launch(self):
        missing = receipt(self.plan[0], status="MISSING")
        unlaunched = CallerObservation(self.plan[1], None, "UNLAUNCHED")
        report = caller_pair_report(self.plan, [missing, unlaunched])
        self.assertEqual(report["receipts"], 0)
        arms = select(report, "bare")["arms"]
        self.assertEqual(arms["candidate"]["status"]["UNLAUNCHED"], 1)
        self.assertEqual(arms["bare"]["status"]["MISSING"], 2)
        with self.assertRaisesRegex(ValueError, "reused"):
            reuse = replace(receipt(self.plan[2]), trial_id=missing.trial_id)
            caller_pair_report(self.plan, [missing, reuse])

    def test_controls_separate_and_reversed_repeats_keep_sign(self):
        rows = []
        for s in self.plan:
            is_candidate = s.arm == "candidate"
            tokens = (60 if s.comparator == "baseline" else 150) if is_candidate else 100
            rows.append(receipt(
                s, use="bare" if s.arm == "bare" else "used",
                status="FAIL" if s.arm == "baseline" else "PASS",
                input_tokens=tokens - 10, output_tokens=10, worker_requests=2 if is_candidate else 5,
                elapsed_ms=50 if is_candidate else 70, setup_ms=4, first_use_ms=20, later_work_ms=30,
                wire_bytes=1800, estimated_tokens=450,
            ))
        report = caller_pair_report(self.plan, reversed(rows))
        json.dumps(report, allow_nan=False)
        bare, assisted = select(report, "bare"), select(report)
        self.assertEqual(set(assisted["arms"]), {"baseline", "candidate"})
        self.assertEqual(assisted["paired"]["tokens"]["savings"], 0.4)
        self.assertEqual(assisted["paired"]["followups"]["savings"], 0.75)
        self.assertEqual(assisted["paired"]["candidate_only_correct"], 2)
        self.assertEqual(assisted["paired"]["accuracy_difference"], 1)
        self.assertEqual(bare["paired"]["tokens"]["savings"], -0.5)
        self.assertEqual(bare["paired"]["accuracy_difference"], 0)
        self.assertEqual(bare["arms"]["bare"]["use"]["bare"], 2)
        self.assertEqual([r["replicate_id"] for r in assisted["repeats"]], [85101, 85102])
        for repeat in assisted["repeats"]:
            self.assertEqual(repeat["tokens_difference"], -40)
            self.assertEqual(repeat["elapsed_ms_difference"], -20)
            self.assertEqual(repeat["setup_ms_difference"], 0)
        self.assertIsNone(assisted["leave_one_case_out"][0]["tokens"]["savings"])

    def test_incomplete_pairs_and_zero_denominators(self):
        # The frozen order here is candidate, baseline, baseline, candidate.
        a, b, c, d = self.plan[4:8]
        rows = [
            receipt(a, use="non_use", input_tokens=8, output_tokens=2, worker_requests=1),
            receipt(b, use="failed", input_tokens=0, output_tokens=0, worker_requests=1, tool_errors=1),
            receipt(c, status="INCOMPLETE", use="unavailable", input_tokens=100),
        ]
        group = select(caller_pair_report(self.plan, rows))
        arm = group["arms"]["candidate"]
        self.assertEqual((arm["correct_per_scheduled"], arm["correct_per_gradeable"]), (0.5, 1))
        self.assertEqual((arm["status"]["MISSING"], arm["status"]["FAIL"]), (1, 0))
        self.assertEqual((arm["use"]["non_use"], arm["use"]["unknown"]), (1, 1))
        self.assertEqual(group["arms"]["baseline"]["use"]["failed"], 1)
        self.assertEqual(group["arms"]["baseline"]["use"]["unavailable"], 1)
        self.assertEqual(group["paired"]["gradeable"], 1)
        for field in ("tokens", "followups"):
            metric = group["paired"][field]
            self.assertEqual((metric["matched"], metric["zero_denominators"]), (1, 1))
            self.assertIsNone(metric["savings"])
        # A partial token count cannot be reconstructed from response bytes.
        group = select(caller_pair_report(self.plan, [
            receipt(a, output_tokens=10, wire_bytes=3000, estimated_tokens=800),
            receipt(b, input_tokens=200, output_tokens=100),
            receipt(c, status="CONTAMINATED"), receipt(d, status="INVALID"),
        ]))
        self.assertEqual(group["paired"]["tokens"]["matched"], 0)
        self.assertIsNone(group["paired"]["tokens"]["savings"])
        self.assertIsNone(group["paired"]["followups"]["comparator"])

    def test_savings_use_ratio_of_totals_and_leave_out_both_repeats(self):
        plan = schedule("alpha", "beta")
        rows = []
        for s in plan:
            wrong = ((s.case == "alpha") == (s.arm == "candidate"))
            base = 100 if s.case == "alpha" else 300
            rows.append(receipt(s, status="FAIL" if wrong else "PASS",
                                input_tokens=150 if s.arm == "candidate" else base, output_tokens=0))
        group = select(caller_pair_report(plan, rows))
        self.assertEqual(group["paired"]["tokens"]["savings"], 0.25)
        self.assertEqual(group["paired"]["candidate_only_correct"], 2)
        self.assertEqual(group["paired"]["comparator_only_correct"], 2)
        self.assertEqual(
            [(r["omitted"], r["gradeable"], r["tokens"]["savings"], r["accuracy_difference"])
             for r in group["leave_one_case_out"]],
            [("alpha", 2, 0.5, 1), ("beta", 2, -0.5, -1)],
        )

    def test_deduplicate_locations_without_conflating_classifications(self):
        direct = ("source.py", 1, "direct")
        indirect = ("other.py", 2, "unknown-receiver")
        decoy = ("old.py", 4, "decoy")
        review = CallerDiagnostics(
            exact=LocationEvidence((direct,), (direct, direct, decoy)),
            possible=LocationEvidence((indirect,), ()),
            false_confirmations=1, qualified_uncertainty=0, semantic_parity=False,
        )
        row = receipt(self.plan[4], diagnostics=review, status="FAIL")
        group = select(caller_pair_report(self.plan, [row]))
        notes = group["arms"]["candidate"]["diagnostics"]
        self.assertEqual((notes["exact"]["true"], notes["exact"]["spurious"]), (1, 1))
        self.assertEqual(notes["exact"]["by_kind"]["spurious"], {"decoy": 1})
        self.assertEqual((notes["possible"]["missed"], notes["possible"]["true"]), (1, 0))
        self.assertEqual(notes["false_confirmations"], {"observed": 1, "sum": 1})
        self.assertIsNone(notes["unsupported_absence"]["sum"])
        self.assertEqual(notes["semantic_parity"], {"observed": 1, "sum": 0})
        self.assertIsNone(group["arms"]["baseline"]["diagnostics"]["exact"]["true"])

    def test_incomplete_reordered_or_reused_schedule_rejected(self):
        a, b, c, d, *tail = self.plan
        for plan in (
            [], self.plan[4:], self.plan[1:], [b, a, c, d, *tail], [a, b, d, c, *tail],
            [a, replace(b, definition_id=a.definition_id), c, d, *tail],
            [replace(a, replicate_id=85101.0), b, c, d, *tail], self.plan + self.plan,
        ):
            with self.assertRaises(ValueError):
                caller_pair_report(plan)

    def test_reject_duplicate_assignment_swapped_arm_or_reused_candidate(self):
        candidate = receipt(self.plan[1])
        other = receipt(self.plan[4])
        for rows in (
            [candidate, candidate],
            [replace(candidate, slot=replace(candidate.slot, arm="bare"))],
            [replace(candidate, slot=replace(candidate.slot, split="private"))],
            [candidate, replace(other, trial_id=candidate.trial_id)],
            [replace(candidate, status="MISSING", use="used")],
            [replace(candidate, status="UNLAUNCHED")],
            [replace(candidate, worker_requests=1, tool_errors=2)],
            [replace(candidate, worker_requests=0, use="used")],
            [replace(candidate, use="bare")], [replace(candidate, worker_requests=True)],
            [replace(candidate, input_tokens=-1)], [replace(candidate, elapsed_ms=float("nan"))],
        ):
            with self.assertRaises(ValueError):
                caller_pair_report(self.plan, rows)
