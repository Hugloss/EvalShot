"""Model-free family-level controls for the SVSTUDY001 analysis protocol."""

import json
from math import comb, inf, nan
import random
import unittest

from benchmarks.swedish_language import study_stats as stats


def contrast(n):
    plan = {f"PRIVATE-{i}": i for i in range(n)}
    first = {k: (i % 2 == 0,) for k, i in plan.items()}
    second = {k: (i % 3 == 0,) for k, i in plan.items()}
    return plan, first, second


class FamilyStatisticsTests(unittest.TestCase):
    def test_equal_weight_first_within_case_then_within_component(self):
        plan = {"a": 0, "b": 0, "c": 1}
        first = {"a": (True, True), "b": (False, True), "c": (False, False)}
        second = {"a": (True, False), "b": (True, True), "c": (True, True)}
        result = stats.summarize(plan, first, second, minimum=2)
        self.assertEqual(result["planned_families"], 2)
        self.assertEqual(result["first_macro_accuracy"], 0.375)
        self.assertEqual(result["second_macro_accuracy"], 0.875)
        self.assertEqual(result["second_minus_first"], 0.5)
        self.assertEqual(result["planned_effect_bounds"], [0.5, 0.5])
        self.assertEqual(result["family_gains"], 1)
        self.assertEqual(result["neither_perfect"], 1)
        self.assertEqual(result["discordant_families"], 1)
        # Repeating every decision of one case adds no independent support.
        both = ({**d, "a": d["a"] * 8} for d in (first, second))
        self.assertEqual(result, stats.summarize(plan, *both, minimum=2))

    def test_incomplete_family_withholds_its_observed_sibling(self):
        plan = {"a": 0, "b": 0, "c": 1, "d": 2}
        first = {k: (False,) for k in plan}
        second = {"a": (True,), "c": (True,), "d": (False,)}
        result = stats.summarize(plan, first, second, minimum=2)
        self.assertEqual(result["complete_families"], 2)
        self.assertEqual(result["missing_families"], 1)
        self.assertEqual(result["support"], "INCOMPLETE")
        self.assertFalse(result["low_support"])
        self.assertEqual(result["second_minus_first"], 0.5)
        self.assertEqual(result["planned_effect_bounds"], [0, 2 / 3])
        self.assertIsNone(result["p_value"])
        self.assertIsNone(result["interval_95"])

    def test_no_observations_and_unrepresented_stratum(self):
        for plan, bounds in (({}, None), ({"a": 0}, [-1, 1])):
            result = stats.summarize(plan, {}, {}, minimum=2)
            self.assertEqual(result["planned_effect_bounds"], bounds)
            self.assertTrue(result["low_support"])
            for k in ("first_macro_accuracy", "second_macro_accuracy", "second_minus_first",
                      "interval_95", "p_value"):
                self.assertIsNone(result[k])

    def test_small_sample_is_inconclusive_even_with_unanimous_gains(self):
        for n, minimum in ((1, 1), (184, 185)):
            plan, _, _ = contrast(n)
            result = stats.summarize(plan, {k: (False,) for k in plan},
                                     {k: (True,) for k in plan}, minimum=minimum)
            self.assertEqual(result["support"], "INSUFFICIENT_SUPPORT")
            self.assertEqual(result["family_gains"], n)
            self.assertEqual(result["second_minus_first"], 1.0)
            self.assertIsNone(result["p_value"])
            self.assertIsNone(result["interval_95"])

    def test_relabeling_reordering_and_slot_reversal(self):
        plan, first, second = contrast(185)
        state = random.getstate()
        report = stats.summarize(plan, first, second, minimum=185)
        self.assertEqual(state, random.getstate())
        self.assertEqual(report["support"], "COMPLETE")
        self.assertEqual(report["interval_95"], [-49 / 185, -12 / 185])
        self.assertNotIn("PRIVATE", json.dumps(report, allow_nan=False))
        self.assertEqual(report["family_gains"], 31)
        self.assertEqual(report["family_losses"], 62)
        self.assertEqual(report["p_value"], sum(comb(93, i) for i in range(32)) / 2**92)
        other = {f"x{i}": 900 - i for i in reversed(range(185))}
        vectors = ({f"x{i}": d[k] for k, i in plan.items()} for d in (first, second))
        self.assertEqual(report, stats.summarize(other, *vectors, minimum=185))
        reversed_report = stats.summarize(plan, second, first, minimum=185)
        self.assertEqual(reversed_report["p_value"], report["p_value"])
        self.assertEqual(reversed_report["interval_95"], [12 / 185, 49 / 185])
        self.assertEqual(reversed_report["second_minus_first"], -report["second_minus_first"])

    def test_constant_effects_and_extreme_discordance(self):
        plan, first, _ = contrast(185)
        result = stats.summarize(plan, first, first, minimum=185)
        self.assertEqual(result["interval_status"], "CONSTANT_EFFECT")
        self.assertIsNone(result["interval_95"])
        self.assertEqual(result["discordant_families"], 0)
        self.assertEqual(result["p_value"], 1)
        self.assertFalse(result["p_value_underflow"])
        plan, _, _ = contrast(5000)
        result = stats.summarize(plan, {k: (False,) for k in plan},
                                 {k: (True,) for k in plan}, minimum=185)
        self.assertIsNone(result["interval_95"])
        self.assertTrue(result["p_value_underflow"])
        self.assertGreater(result["p_value"], 0)
        self.assertLess(result["p_value"], 1e-300)

    def test_exact_conditional_probabilities_and_capping(self):
        for n in range(1, 31):
            for gains in range(n + 1):
                losses = n - gains
                expected = sum(comb(n, k) for k in range(min(gains, losses) + 1)) / 2**(n - 1)
                self.assertEqual(stats._mcnemar(gains, losses), (min(1.0, expected), False))
        self.assertEqual(stats._mcnemar(2500, 2500), (1.0, False))

    def test_holm_keeps_unavailable_hypotheses_in_prespecified_family(self):
        values = [0.6, 0.01, None, 0.015, 0.015, 0.12]
        self.assertEqual(stats.holm(values), [1, 0.06, None, 0.075, 0.075, 0.36])
        self.assertEqual(stats.holm([None, 0.01, None]), [None, 0.03, None])
        self.assertEqual(stats.holm((None, None)), [None, None])
        self.assertEqual(stats.holm([]), [])
        self.assertEqual(stats.holm([0, 1]), [0, 1])

    def test_reject_foreign_unaligned_or_malformed_observations(self):
        for plan, first, second, minimum in (
            ({"PRIVATE": True}, {}, {}, 1), ({1: 0}, {}, {}, 1),
            ({"a": 0}, {}, {}, True), ({"a": 0}, {}, {}, 0),
            ({"a": 0}, {"PRIVATE": (True,)}, {}, 1),
            ({"a": 0}, {"a": (True,)}, {"a": (True, True)}, 1),
            ({"a": 0}, {}, {"a": (1,)}, 1), ({"a": 0}, {"a": ()}, {}, 1),
            ({"a": 0}, {"a": [True]}, {}, 1),
        ):
            with self.assertRaises(ValueError) as error:
                stats.summarize(plan, first, second, minimum=minimum)
            self.assertNotIn("PRIVATE", str(error.exception))
        for value in (inf, -inf, nan, True, 1.01, -0.01, "PRIVATE", {}):
            with self.assertRaises(ValueError):
                stats.holm([value])
