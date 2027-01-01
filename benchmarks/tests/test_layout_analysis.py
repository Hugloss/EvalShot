"""Public scripted observations for layout comparisons. No provider calls."""

from dataclasses import replace
import json
import unittest

from benchmarks.decision_replay.layout_analysis import Slot, analyze, grade
from benchmarks.decision_replay.pilot_pairs import pairs


class LayoutAnalysisTests(unittest.TestCase):
    def setUp(self):
        # A late registration and its direct-call twin, then a direct call
        # and a stable parameter rename in a different repository.
        by_name = {p.name: p for p in pairs()}
        controls = [by_name["H3"], by_name["T2"]]
        self.slots, self.answers, self.packets = [], {}, {}
        self.pairs = [(p.left.case_id, p.right.case_id, p.change) for p in controls]
        for pair in controls:
            for level, cell in (("complete", "C"), ("withheld", "A")):
                for case, packet in zip((pair.left, pair.right), pair.presentations(cell), strict=True):
                    self.packets[case.case_id, level] = case, packet
                    for repeat in (1, 2):
                        for name in ("flat", "source"):
                            slot = Slot(case.case_id, level, repeat, name, pair.name[0])
                            self.slots.append(slot)
                            self.answers[slot] = self.result(slot)

    def result(self, slot, action=None, *, unsorted=False):
        case, packet = self.packets[slot.case, slot.coverage]
        if slot.coverage == "withheld":
            default, citations = "insufficient", case.uncertainty_support
        else:
            default = "registration" if slot.case == "H3" else "direct"
            citations = case.support
        raw = json.dumps(dict(target=case.target, citations=citations[::-1] if unsorted else citations,
                              decision=action or default))
        return grade(case, packet, raw)

    def report(self):
        return analyze(self.slots, self.answers, pairs=self.pairs)

    def test_paired_units_corrections_regressions_and_identical_layout_variation(self):
        for slot in self.slots:
            if slot.coverage == "complete" and slot.repeat == 1:
                if slot.case == "H3" and slot.layout == "flat":
                    self.answers[slot] = self.result(slot, "direct")
                if slot.case == "T2-variation" and slot.layout == "source":
                    self.answers[slot] = self.result(slot, "absent")
        report = self.report()
        self.assertEqual(report["scheduled"], 32)
        self.assertFalse(report["model_inference_verified"])
        complete = report["strata"]["complete"]
        contrast = complete["contrasts"]["source"]
        self.assertEqual(contrast["transitions"]["wrong_to_correct"], 1)
        self.assertEqual(contrast["transitions"]["correct_to_wrong"], 1)
        self.assertEqual(contrast["transitions"]["action_changed"], 2)
        self.assertEqual(contrast["transitions"]["action_gain"], 1)
        self.assertEqual(contrast["transitions"]["action_loss"], 1)
        self.assertEqual(contrast["overall"]["difference"], 0)
        self.assertEqual(contrast["overall"]["bounds"], [0, 0])
        self.assertAlmostEqual(contrast["overall"]["descriptive_se"], .25)
        self.assertEqual(contrast["overall"]["leave_one_out"], {"H3": -.25, "T2": .25})
        self.assertEqual(contrast["sources"]["T"]["difference"], -.25)
        flat, source = complete["arms"]["flat"], complete["arms"]["source"]
        self.assertEqual(flat["repeat_variation"]["wrong_to_correct"], 1)
        self.assertEqual(flat["wrong_with_exact_ids"], 1)
        self.assertEqual(flat["errors"]["false_confirmation"], 1)
        self.assertEqual(source["errors"]["unsupported_absence"], 1)
        self.assertEqual(source["answer_changes"]["both_correct"], 2)
        self.assertEqual(source["answer_stable"]["correct_to_wrong"], 1)
        partial = report["strata"]["withheld"]["arms"]["flat"]
        self.assertEqual(partial["warranted_uncertainty"]["true"], 8)
        self.assertEqual(partial["answer_changes"]["scheduled"], 0)

    def test_unknowns_keep_strict_and_action_diagnostics_and_identification_bounds(self):
        incomplete, malformed = self.slots[0], self.slots[3]
        del self.answers[incomplete]
        self.answers[malformed] = self.result(malformed, unsorted=True)
        report = self.report()
        full = report["strata"]["complete"]
        flat, source = full["arms"]["flat"], full["arms"]["source"]
        self.assertEqual(flat["missing"], 1)
        self.assertEqual(source["justified"]["unknown"], 1)
        self.assertEqual(source["strict"]["false"], 1)
        self.assertEqual(source["action_matches"]["true"], 8)
        self.assertEqual(source["field_errors"]["unsorted"], 1)
        comparison = full["contrasts"]["source"]
        self.assertEqual(comparison["transitions"]["unknown"], 2)
        self.assertEqual(comparison["transitions"]["action_unknown"], 1)
        self.assertEqual(comparison["transitions"]["action_stable"], 7)
        self.assertEqual(comparison["transitions"]["action_changed"], 0)
        self.assertEqual(comparison["overall"]["bounds"], [-.125, .125])
        self.assertIsNone(comparison["overall"]["difference"])
        self.assertIsNone(comparison["overall"]["descriptive_se"])
        self.assertEqual(comparison["overall"]["leave_one_out"]["H3"], 0)
        self.assertEqual(report["strata"]["withheld"]["contrasts"]["source"]["overall"]["difference"], 0)

    def test_failed_decisions_can_switch_errors_or_keep_guessing(self):
        for slot, action in zip(self.slots[:4], ("direct", "absent", "direct", "direct"), strict=True):
            self.answers[slot] = self.result(slot, action)
        self.answers[self.slots[8]] = self.result(self.slots[8], "registration")
        full = self.report()["strata"]["complete"]
        transitions = full["contrasts"]["source"]["transitions"]
        self.assertEqual(transitions["stable_wrong"], 1)
        self.assertEqual(transitions["changed_wrong"], 1)
        partial = self.report()["strata"]["withheld"]["arms"]["flat"]
        self.assertEqual(partial["errors"]["unsupported_correct_answer"], 1)
        self.assertEqual(partial["wrong_with_exact_ids"], 1)

    def test_fail_closed_on_unmatched_slots_and_wrong_coverage(self):
        a, b = self.slots[:2]
        case, packet = self.packets[a.case, a.coverage]
        with self.assertRaises(ValueError):
            grade(case, replace(packet, prompt=packet.prompt + "more"), None)
        with self.assertRaises(ValueError):
            analyze(self.slots[:-1], {})
        with self.assertRaises(ValueError):
            analyze([*self.slots, a], {})
        with self.assertRaises(ValueError):
            analyze(self.slots, {a: self.answers[self.slots[8]]})
        with self.assertRaises(ValueError):
            analyze(self.slots, {a: self.answers[a], b: replace(self.answers[b], packet="other")})
        with self.assertRaises(ValueError):
            analyze(self.slots, self.answers, pairs=self.pairs * 2)
        with self.assertRaises(ValueError):
            analyze(self.slots, self.answers, pairs=[("H3", "H3-variation", False)])
        empty = analyze(self.slots, {})
        for stratum in empty["strata"].values():
            effect = stratum["contrasts"]["source"]["overall"]
            self.assertEqual(effect["bounds"], [-1, 1])
            self.assertIsNone(effect["difference"])
