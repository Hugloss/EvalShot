"""AC07 (#117) freeze-gate controls. Offline diagnostics only."""

import tempfile
import unittest
from pathlib import Path

from benchmarks.ac07_preregistration import (
    CONCLUSIONS,
    HYPOTHESES,
    PROVISIONAL_TARGETS,
    _z_quantile,
    account_definitions,
    check_regression_bound,
    conclusion_for,
    expected_definitions,
    freeze_blockers,
    paired_difference_interval,
    paired_sample_size,
)

MAP = (
    Path(__file__).resolve().parents[2]
    / "docs/agent-confusion-ac04-ac05-coverage-map.md"
)


class DefinitionAccountingTests(unittest.TestCase):
    def test_all_30_definitions_accounted_and_none_qualified(self):
        result = account_definitions(MAP)
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["total"], 30)
        self.assertEqual(set(result["fits"]), expected_definitions())
        self.assertTrue(set(result["fits"].values()) <= {"gap", "partial", "mapped"})
        self.assertEqual(result["qualified"], [])

    def test_unknown_fit_is_not_accounted_as_coverage(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "map.md"
            path.write_text(MAP.read_text().replace("| mapped |", "| approved |", 1))
            with self.assertRaises(ValueError):
                account_definitions(path)


class FreezeGateTests(unittest.TestCase):
    def test_current_state_blocks_freeze(self):
        # AC03 closed with no successful baseline or useful discordance
        # and no invocation or qualified AC04/AC05/AC06 scopes;
        # no private reserve, no budget.
        blockers = freeze_blockers(
            ac03={"stable_matched_pilot": True, "paired_base_rates": False},
            qualified_scopes=[],
            ac06_arms=[],
            reserve={
                "frozen_before_tuning": False,
                "independent_oracle_reviews": 0,
                "private_custody_verified": False,
            },
            thresholds_justified=False,
            sample_size_justified=False,
            uncertainty_method=None,
            regression_bounds_justified=False,
            budget_authorized=False,
        )
        self.assertGreaterEqual(len(blockers), 10)
        joined = " ".join(blockers)
        for fragment in (
            "paired base",
            "AC04",
            "AC05",
            "AC06",
            "reserve",
            "thresholds",
            "sample size",
            "uncertainty",
            "budget",
        ):
            self.assertIn(fragment, joined)

    def test_fully_justified_inputs_pass(self):
        self.assertEqual(
            freeze_blockers(
                ac03={"stable_matched_pilot": True, "paired_base_rates": True},
                qualified_scopes=["AC04", "AC05", "AC06"],
                ac06_arms=["A", "C"],
                reserve={
                    "frozen_before_tuning": True,
                    "independent_oracle_reviews": 2,
                    "private_custody_verified": True,
                },
                thresholds_justified=True,
                sample_size_justified=True,
                uncertainty_method="paired bootstrap interval",
                regression_bounds_justified=True,
                budget_authorized=True,
            ),
            [],
        )

    def test_truthy_unknowns_and_confounded_arms_cannot_clear_checklist(self):
        positive = {
            "ac03": {"stable_matched_pilot": True, "paired_base_rates": True},
            "qualified_scopes": ["AC04", "AC05", "AC06"],
            "ac06_arms": ["A", "C"],
            "reserve": {
                "frozen_before_tuning": True,
                "independent_oracle_reviews": 2,
                "private_custody_verified": True,
            },
            "thresholds_justified": True,
            "sample_size_justified": True,
            "uncertainty_method": "cluster bootstrap",
            "regression_bounds_justified": True,
            "budget_authorized": True,
        }
        for change in (
            {"budget_authorized": "UNKNOWN"},
            {"thresholds_justified": 1},
            {"uncertainty_method": " "},
            {"ac06_arms": ["A", "D"]},
            {"reserve": {**positive["reserve"], "independent_oracle_reviews": True}},
            {"ac03": {**positive["ac03"], "paired_base_rates": "unknown"}},
        ):
            self.assertTrue(freeze_blockers(**{**positive, **change}))

    def test_provisional_targets_are_not_thresholds(self):
        # The 20%/25% figures exist only as discussion targets.
        self.assertEqual(PROVISIONAL_TARGETS["confusion_events_reduction"], 0.20)
        self.assertEqual(set(HYPOTHESES), {"H1", "H2", "H3", "H4"})
        self.assertEqual(CONCLUSIONS, ("positive", "negative", "inconclusive"))

    def test_small_sample_is_inconclusive_not_positive(self):
        self.assertEqual(
            conclusion_for(
                paired_evidence=True, powered=False, independently_accepted="positive"
            ),
            "inconclusive",
        )
        self.assertEqual(
            conclusion_for(
                paired_evidence=False, powered=True, independently_accepted="positive"
            ),
            "inconclusive",
        )
        self.assertEqual(
            conclusion_for(
                paired_evidence=True, powered=True, independently_accepted=None
            ),
            "inconclusive",
        )
        self.assertEqual(
            conclusion_for(
                paired_evidence=True, powered=True, independently_accepted="positive"
            ),
            "positive",
        )


class PairedSampleSizeTests(unittest.TestCase):
    def test_z_quantile_matches_known_values(self):
        self.assertAlmostEqual(_z_quantile(0.975), 1.959964, places=4)
        self.assertAlmostEqual(_z_quantile(0.8), 0.841621, places=4)
        self.assertAlmostEqual(_z_quantile(0.5), 0.0, places=6)

    def test_refuses_without_pilot_discordance(self):
        # AC03 outcome: 0/6 both arms -> no discordance rates at all.
        with self.assertRaises(ValueError):
            paired_sample_size(p_baseline_only=0.0, p_candidate_only=0.0)
        with self.assertRaises(ValueError):
            paired_sample_size(p_baseline_only=0.1, p_candidate_only=0.1)

    def test_larger_imbalance_needs_fewer_pairs(self):
        small = paired_sample_size(p_baseline_only=0.10, p_candidate_only=0.30)
        large = paired_sample_size(p_baseline_only=0.05, p_candidate_only=0.45)
        self.assertLess(large, small)
        self.assertGreater(small, 10)


class PairedDifferenceIntervalTests(unittest.TestCase):
    def pairs(self, n):
        return [
            {
                "task_id": str(i),
                "family": "MOD",
                "host": "h",
                "engine_revision": "r",
                "replicate_id": 1,
                "baseline_success": False,
                "available_success": i % 2 == 0,
            }
            for i in range(n)
        ]

    def test_clustered_interval(self):
        rows = self.pairs(10)
        rows.extend([{**rows[0], "replicate_id": n} for n in range(2, 12)])
        result = paired_difference_interval(rows)
        self.assertEqual(result, paired_difference_interval(rows))
        self.assertEqual(result["task_clusters"], 10)
        self.assertEqual(result["point_estimate"], 0.5)
        self.assertIsNotNone(result["interval_95"])

    def test_sparse_or_constant_evidence_withholds_interval(self):
        self.assertIsNone(paired_difference_interval(self.pairs(6))["interval_95"])
        for value in (True, False):
            rows = [{**r, "available_success": value} for r in self.pairs(10)]
            self.assertIsNone(paired_difference_interval(rows)["interval_95"])

    def test_invalid_inputs(self):
        rows = self.pairs(10)
        for changes in (
            {"family": "FLOW"},
            {"host": "other"},
            {"task_id": "0"},
            {"baseline_success": None},
            {"available_success": 1},
        ):
            with self.assertRaises(ValueError):
                paired_difference_interval(rows[:-1] + [{**rows[-1], **changes}])
        for a, b in [(0.8, 0.7), (True, 0.0), (float("nan"), 0.1)]:
            with self.assertRaises(ValueError):
                paired_sample_size(p_baseline_only=a, p_candidate_only=b)


class RegressionBoundTests(unittest.TestCase):
    def test_refuses_without_baseline_successes(self):
        # AC03: 0/6 in both arms - no easy-task baseline exists.
        with self.assertRaises(ValueError):
            check_regression_bound(
                baseline_successes=0,
                candidate_successes=0,
                baseline_assigned=6,
                candidate_assigned=6,
                max_regression=0.1,
            )

    def test_invalid_counts_do_not_pass(self):
        for a, b, n in [(7, 1, 6), (5, -1, 6), (5, 5, 7), (True, 5, 6)]:
            with self.assertRaises(ValueError):
                check_regression_bound(
                    baseline_successes=a,
                    candidate_successes=b,
                    baseline_assigned=6,
                    candidate_assigned=n,
                    max_regression=0.1,
                )

    def test_bound_is_absolute_and_per_family(self):
        ok = check_regression_bound(
            baseline_successes=5,
            candidate_successes=5,
            baseline_assigned=6,
            candidate_assigned=6,
            max_regression=0.1,
        )
        self.assertTrue(ok["within_bound"])
        bad = check_regression_bound(
            baseline_successes=5,
            candidate_successes=3,
            baseline_assigned=6,
            candidate_assigned=6,
            max_regression=0.1,
        )
        self.assertFalse(bad["within_bound"])
        self.assertAlmostEqual(bad["regression"], 2 / 6)


if __name__ == "__main__":
    unittest.main()
