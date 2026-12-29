"""AC07 (#117) freeze-gate controls. Offline diagnostics only."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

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
    planning_evidence,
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


class PlanningTests(unittest.TestCase):
    def evidence(self, pairs, qualified=True, count=None, trials=None):
        rows = [
            {
                "task_id": key,
                "replicate_id": replicate,
                "baseline_success": a,
                "available_success": b,
                "delta": None if a is None or b is None else int(b) - int(a),
            }
            for key, replicate, a, b in pairs
        ]
        if trials is None:
            trials = [
                {
                    "task_id": key,
                    "replicate_id": replicate,
                    "condition_id": arm,
                    "status": {True: "PASS", False: "FAIL", None: "MISSING"}[value],
                }
                for key, replicate, a, b in pairs
                for arm, value in (("A", a), ("C", b))
            ]
        study = {
            "trials": trials,
            "campaign_id": "synthetic",
            "study_measurement_qualified": qualified,
            "voluntary_adoption": {"assigned_trials": len(rows)},
            "primary_availability_intention_to_treat": {
                "expected_pairs": len(rows) if count is None else count,
                "pairs": rows,
            },
        }
        suite = SimpleNamespace(
            tasks={"a": {"family": "flow"}, "b": {"family": "repair"}}
        )
        with patch(
            "benchmarks.ac07_preregistration.build_availability_study",
            return_value=study,
        ):
            return planning_evidence(
                suite=suite,
                results_root=Path("unused"),
                baseline_condition="A",
                available_condition="C",
            )

    def test_floor_is_known_zero_discordance_not_missing_data(self):
        facts = self.evidence([("a", 1, False, False)])
        row = facts["families"]["flow"]
        self.assertEqual(row["both_fail"], 1)
        self.assertIs(row["discordance_observed"], False)
        self.assertEqual(row["baseline_only_rate"], 0)
        self.assertFalse(facts["confirmation_authorized"])

    def test_opposite_directions_remain_separate(self):
        rows = self.evidence([("a", 1, True, False), ("b", 1, False, True)])["families"]
        self.assertEqual(rows["flow"]["baseline_only_rate"], 1)
        self.assertEqual(rows["repair"]["candidate_only_rate"], 1)

    def test_unqualified_evidence_cannot_become_zero_effect(self):
        result = self.evidence(
            [("a", 1, True, True), ("b", 1, None, False)], qualified=False
        )
        self.assertEqual(result["assigned_pairs"], 2)
        self.assertEqual(
            result["families"]["repair"]["assigned_statuses"],
            {"A": {"MISSING": 1}, "C": {"FAIL": 1}},
        )
        for row in result["families"].values():
            self.assertEqual(row["unresolved"], 1)
            self.assertIsNone(row["candidate_only_rate"])
            self.assertIsNone(row["discordance_observed"])

    def test_contamination_preserves_observations_without_qualifying_a_rate(self):
        pairs = [("a", 1, True, True), ("a", 2, True, None)]
        trials = [
            dict(task_id="a", replicate_id=i, condition_id=arm, status=status)
            for i, arm, status in (
                (2, "C", "CONTAMINATED"), (1, "A", "PASS"),
                (1, "C", "PASS"), (2, "A", "PASS"),
            )
        ]
        row = self.evidence(pairs, qualified=False, trials=trials)["families"]["flow"]
        self.assertEqual(row["assigned_statuses"], {
            "A": {"PASS": 2}, "C": {"PASS": 1, "CONTAMINATED": 1},
        })
        self.assertEqual(row["unresolved"], 2)
        self.assertIsNone(row["candidate_only_rate"])
        for invalid in (
            trials[:-1],
            trials[:-1] + [trials[0]],
            trials[:-1] + [dict(trials[-1], task_id="b")],
        ):
            with self.assertRaisesRegex(ValueError, "planning trial"):
                self.evidence(pairs, qualified=False, trials=invalid)

    def test_reject_duplicate_and_missing_assignments(self):
        row = ("a", 1, True, False)
        with self.assertRaises(ValueError):
            self.evidence([row, row])
        with self.assertRaises(ValueError):
            self.evidence([row], count=2)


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
            {"uncertainty_method": " Unknown "},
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
