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
    PairedReviewDesign,
    TargetLocationEvidence,
    caller_pair_report,
    paired_arm_order,
    paired_review_report,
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

    def test_existing_v1_report_is_unchanged(self):
        plan = schedule("first", "second") + schedule("other", split="private")
        rows = [receipt(s, status="FAIL" if s.arm == "baseline" else "PASS",
                        input_tokens=3, output_tokens=2, worker_requests=1,
                        diagnostics=CallerDiagnostics(exact=LocationEvidence(
                            (("source.py", 1, "direct"),), (("source.py", 1, "direct"),))))
                for s in plan]
        raw = json.dumps(caller_pair_report(plan, rows), sort_keys=True, separators=(",", ":"),
                         allow_nan=False).encode()
        # Captured on the original ead76c8 implementation before the refactor.
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "edb6a2d629191ddfb616c26987ff2830ffc95e023e4f2799ba86ae68226ba4bc")


def generic_schedule(design, *cases):
    slots = []
    for split in design.splits:
        for axes in itertools.product(*design.axes):
            for case in cases:
                # Construct independently rather than trusting the function under test.
                key = "|".join((design.namespace, case, *axes))
                order = [axes[-1], design.candidate_arm]
                if hashlib.sha256(key.encode()).digest()[0] % 2:
                    order.reverse()
                for rep in design.replicate_ids:
                    for arm in order:
                        definition = digest([split, case, *axes, rep, arm])
                        slots.append(CallerSlot(split, case, *axes, rep, arm, definition))
                    order.reverse()
    return slots


class GenericPairedReviewTests(unittest.TestCase):
    def setUp(self):
        # No reserved #851 case, repeats, role names or axis values.
        self.design = PairedReviewDesign(
            namespace="library-review-2", splits=("development", "held-out"),
            interfaces=("shell",), caches=("fresh",), efforts=("standard",),
            comparators=("search", "old-index"), candidate_arm="new-index", bare_arm="search",
            replicate_ids=(11, 12, 13, 14),
            cases_by_split=(("development", ("calculate", "summarize")),
                            ("held-out", ("calculate", "summarize"))),
        )
        self.plan = generic_schedule(self.design, "calculate", "summarize")

    def group(self, report, comparator="old-index"):
        return next(s for s in report["strata"] if s["split"] == "development"
                    and s["comparator"] == comparator)

    def slot(self):
        return next(s for s in self.plan if s.split == "development"
                    and s.comparator == "old-index" and s.arm == "new-index")

    def test_explicit_matrix_preserves_separate_control_effects(self):
        d = self.design
        rows = [receipt(s, use="bare" if s.arm == d.bare_arm else "used",
                        input_tokens=50 if s.arm == d.candidate_arm else (
                            100 if s.comparator == "old-index" else 25),
                        output_tokens=0, worker_requests=3 if s.arm == d.candidate_arm else 5)
                for s in self.plan]
        report = paired_review_report(d, self.plan, reversed(rows))
        self.assertEqual(report["schema"], "evalshot.paired-review.v2")
        self.assertEqual(report["design"]["replicate_ids"], [11, 12, 13, 14])
        self.assertEqual(report["design"]["cases_by_split"]["development"], ["calculate", "summarize"])
        self.assertEqual(report["scheduled"], 64)
        self.assertEqual(report["receipts"], 64)
        self.assertEqual(self.group(report)["paired"]["tokens"]["saved_percent"], 50)
        self.assertEqual(self.group(report, "search")["paired"]["tokens"]["saved_percent"], -100)
        self.assertEqual(self.group(report)["paired"]["followups"]["saved_percent"], 50)
        self.assertEqual(self.group(report)["leave_one_case_out"][0]["gradeable"], 4)
        axes = "shell", "fresh", "standard", "old-index"
        order = [paired_arm_order(d, "calculate", *axes, rep) for rep in d.replicate_ids]
        self.assertEqual(order, [order[0], order[0][::-1], order[0], order[0][::-1]])
        json.dumps(report, allow_nan=False)

    def test_target_identity_does_not_conflate_same_line_or_wrong_target(self):
        one = ("module:price", "sales.py", 3, "direct")
        two = ("module:tax", "sales.py", 3, "direct")
        wrong = ("other:tax", "sales.py", 3, "direct")
        for observed, true, missed, spurious in (((one,), 1, 1, 0),
                                                  ((one, one, two), 2, 0, 0),
                                                  ((one, wrong), 1, 1, 1)):
            row = receipt(self.slot(), diagnostics=CallerDiagnostics(
                exact=TargetLocationEvidence((one, two), observed)))
            metrics = self.group(paired_review_report(self.design, self.plan, [row]))[
                "arms"]["new-index"]["diagnostics"]["exact"]
            self.assertEqual((metrics["true"], metrics["missed"], metrics["spurious"]),
                             (true, missed, spurious))
            self.assertEqual(metrics["by_target"]["true"]["module:price"], 1)
            if missed:
                self.assertEqual(metrics["by_target"]["missed"], {"module:tax": 1})
            if spurious:
                self.assertEqual(metrics["by_target"]["spurious"], {"other:tax": 1})

    def test_reject_mixed_line_only_and_target_qualified_diagnostics(self):
        target = ("module:price", "sales.py", 3, "direct")
        for bad in (LocationEvidence((("sales.py", 3, "direct"),), ()),
                    TargetLocationEvidence((target,), (target, (*target[:-1], "decoy"))),
                    TargetLocationEvidence((target,), (("", "sales.py", 3, "direct"),)),
                    TargetLocationEvidence((target,), (("module:price", "sales.py", True, "direct"),))):
            with self.assertRaises(ValueError):
                paired_review_report(self.design, self.plan, [receipt(
                    self.slot(), diagnostics=CallerDiagnostics(exact=bad))])
        legacy = schedule("case")
        with self.assertRaises(ValueError):
            caller_pair_report(legacy, [receipt(legacy[0], diagnostics=CallerDiagnostics(
                exact=TargetLocationEvidence((target,), (target,))))])
        with self.assertRaises(ValueError):
            caller_pair_report(legacy, [receipt(legacy[0], diagnostics=CallerDiagnostics(
                exact=LocationEvidence((target,), (target,))))])

    def test_invalid_design_and_incomplete_grid_fail_closed(self):
        d = self.design
        for changes in ({"replicate_ids": (1, 2, 3)}, {"replicate_ids": (True, 2)},
                        {"replicate_ids": (1, 1)}, {"interfaces": ("shell", "shell")},
                        {"namespace": "a|b"}, {"candidate_arm": "search"},
                        {"bare_arm": "unknown"}, {"splits": ()},
                        {"cases_by_split": (("development", ("calculate",)),)},
                        {"cases_by_split": (("development", ("calculate", "calculate")),
                                            ("held-out", ("calculate",)))}):
            with self.assertRaises(ValueError):
                replace(d, **changes)
        for plan in (self.plan[1:], [s for s in self.plan if s.split == "development"],
                     [s for s in self.plan if s.case != "summarize"],
                     generic_schedule(d, "summarize", "calculate"),
                     [self.plan[1], self.plan[0], *self.plan[2:]]):
            with self.assertRaises(ValueError):
                paired_review_report(d, plan)
        with self.assertRaises(ValueError):
            paired_review_report(replace(d, cases_by_split=None), self.plan)
        row = receipt(self.slot(), use="non_use")
        with self.assertRaises(ValueError):
            paired_review_report(d, self.plan, [row, replace(row, slot=self.plan[0])])

    def test_incomplete_measurements_stay_unknown_on_new_design(self):
        slot = self.slot()
        other = next(s for s in self.plan if s.split == slot.split and s.case == slot.case
                     and s.comparator == slot.comparator and s.replicate_id == slot.replicate_id
                     and s.arm == slot.comparator)
        report = paired_review_report(self.design, self.plan, [
            receipt(slot, input_tokens=10, output_tokens=0),
            receipt(other, input_tokens=0, output_tokens=0),
        ])
        group = self.group(report)
        self.assertEqual(group["paired"]["gradeable"], 1)
        self.assertIsNone(group["paired"]["tokens"]["saved_percent"])
        self.assertEqual(group["paired"]["tokens"]["zero_denominators"], 1)
        self.assertEqual(group["arms"]["new-index"]["status"]["MISSING"], 7)
        self.assertEqual(group["arms"]["new-index"]["correct_per_scheduled"], 0.125)

    def test_usage_reduction_cannot_hide_failed_answers(self):
        for passed in (True, False):
            rows = []
            for slot in self.plan:
                candidate = slot.arm == self.design.candidate_arm
                rows.append(receipt(
                    slot, status="FAIL" if candidate and not passed else "PASS",
                    input_tokens=10 if candidate else 100, output_tokens=0,
                    worker_requests=2 if candidate else 11, elapsed_ms=10 if candidate else 100,
                    setup_ms=10 if candidate else 100, later_work_ms=10 if candidate else 100,
                ))
            group = self.group(paired_review_report(self.design, self.plan, rows))
            costs = group["paired"]
            self.assertEqual(costs["accuracy_difference"], 0 if passed else -1)
            tokens = costs["tokens"]
            self.assertEqual((tokens["before"], tokens["after"], tokens["delta"]), (800, 80, -720))
            self.assertEqual(tokens["accuracy_change_per_unit_saved"], 0 if passed else -1/720)
            for name in ("tokens", "followups", "elapsed_ms", "setup_ms", "later_work_ms"):
                self.assertNotIn("savings", costs[name])
                self.assertEqual(costs[name]["qualified_pairs"], 8 if passed else 0)
                self.assertEqual(costs[name]["saved_percent"], 90 if passed else None)
                for leave_out in group["leave_one_case_out"]:
                    self.assertEqual(leave_out[name]["saved_percent"], 90 if passed else None)
            self.assertIsNone(group["arms"]["new-index"]["cost_per_supported_decision"]["tokens"])

    def test_per_supported_decision_includes_failed_and_unsupported_work(self):
        rows = []
        for slot in self.plan:
            success = slot.case == "calculate"
            rows.append(receipt(
                slot, status="PASS" if success else "FAIL", use="bare" if slot.arm == "search" else "non_use",
                input_tokens=8, output_tokens=2, cached_input_tokens=5, setup_ms=4, elapsed_ms=11,
                wire_bytes=30, estimated_tokens=12, worker_requests=2,
                diagnostics=CallerDiagnostics(supported_decision=slot.replicate_id < 14) if success else None,
            ))
        def arm():
            return self.group(paired_review_report(self.design, self.plan, rows))["arms"]["new-index"]
        observed = arm()
        self.assertEqual(observed["supported_decisions"], 3)
        self.assertEqual(observed["reviewed_passes"], 4)
        self.assertEqual(observed["cached_input_tokens"]["sum"], 40)
        self.assertEqual(observed["unused_setup_ms"], {"non_use": 8, "observed": 8, "sum": 32})
        rates = observed["cost_per_supported_decision"]
        self.assertEqual(rates["tokens"], 80 / 3)
        self.assertEqual(rates["estimated_tokens"], 96 / 3)
        self.assertEqual(rates["wire_bytes"], 240 / 3)
        self.assertEqual(rates["setup_ms"], 32 / 3)
        self.assertEqual(rates["elapsed_ms"], 88 / 3)
        self.assertIsNone(rates["first_use_ms"])
        i = self.plan.index(self.slot())
        saved = rows[i]
        rows[i] = replace(saved, diagnostics=None)
        self.assertIsNone(arm()["cost_per_supported_decision"]["tokens"])
        rows[i] = replace(saved, output_tokens=None)
        self.assertIsNone(arm()["cost_per_supported_decision"]["tokens"])
        for bad in (replace(saved, cached_input_tokens=9), replace(saved, cached_input_tokens=True),
                    replace(saved, status="FAIL"), replace(saved, diagnostics=CallerDiagnostics(
                        supported_decision=1))):
            rows[i] = bad
            with self.assertRaises(ValueError):
                arm()

    def test_incomplete_costs_ungraded_attempts_zero_and_regressions(self):
        rows = [receipt(s, input_tokens=120 if s.arm == "new-index" else 100, output_tokens=0,
                        worker_requests=0, setup_ms=10) for s in self.plan]

        def metrics():
            return self.group(paired_review_report(self.design, self.plan, rows))["paired"]
        costs = metrics()
        self.assertEqual(costs["tokens"]["saved_percent"], -20)
        self.assertEqual(costs["tokens"]["delta"], 160)
        self.assertIsNone(costs["tokens"]["accuracy_change_per_unit_saved"])
        self.assertIsNone(costs["setup_ms"]["accuracy_change_per_unit_saved"])
        self.assertIsNone(costs["followups"]["saved_percent"])
        self.assertEqual(costs["followups"]["zero_denominators"], 8)
        i = self.plan.index(self.slot())
        one = rows[i]
        rows[i] = replace(one, output_tokens=None)
        self.assertIsNone(metrics()["tokens"]["saved_percent"])
        self.assertEqual(metrics()["setup_ms"]["saved_percent"], 0)
        rows[i] = replace(one, setup_ms=0, status="INCOMPLETE")
        self.assertEqual(metrics()["setup_ms"]["delta"], -10)
        self.assertIsNone(metrics()["setup_ms"]["accuracy_change_per_unit_saved"])
        self.assertIsNone(metrics()["setup_ms"]["saved_percent"])
        del rows[i]
        tokens = metrics()["tokens"]
        self.assertEqual((tokens["measured_pairs"], tokens["qualified_pairs"]), (7, 7))
        self.assertIsNone(tokens["delta"])
        self.assertIsNone(tokens["saved_percent"])
