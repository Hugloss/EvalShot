"""Model-free sensitivity controls using the lightweight development projections."""

from itertools import product
from pathlib import Path
import tempfile
import unittest

from benchmarks.decision_replay.pilot import cases, inputs
from benchmarks.decision_replay.pilot_sensitivity import (
    budget_comparison, published_controls, relay_summary,
)
from benchmarks.decision_replay.relay_control import _summarize
from benchmarks.decision_replay.retrieval import search
from benchmarks.tests.test_decision_relay import ledger


class SensitivityTests(unittest.TestCase):
    def setUp(self):
        self.population = [(c, inputs(c.case_id)[1]) for c in cases()]
        self.strategies = {"search": search, "same": search}

    def test_only_raising_both_limits_reveals_the_late_registrations(self):
        for limit, budget in product((8, 500), (1024, 32768)):
            with self.subTest(limit=limit, budget=budget):
                result = budget_comparison(self.population, self.strategies, limit, budget)
                first, same = result["totals"].values()
                self.assertEqual(first, same)
                self.assertEqual(first["first_complete"], 8)
                complete = limit == 500 and budget == 32768
                self.assertEqual(first["final_complete"], 12 if complete else 10)
                self.assertEqual(first["missing"], {} if complete else
                                 {"H3": ["5824e97b"], "T3": ["6cb84ad2"]})
                self.assertEqual(first["requests"], 24)
                self.assertFalse(result["absence_certified"])
                self.assertEqual(result["common_excerpt_bytes"]["same"]["delta"], 0)

    def test_no_savings_for_truncated_or_clipped_content(self):
        item = self.population[0]
        def clipped(root, paths, query, *, limit):
            rows, event = search(root, paths, query, limit=limit)
            return [(p, n, s[:1], True) for p, n, s, _ in rows], dict(event, freshness="stale")
        result = budget_comparison([item], {"search": search, "short": clipped}, 8, 32768)
        metric = result["common_excerpt_bytes"]["short"]
        self.assertLess(metric["delta"], 0)
        self.assertIsNone(metric["saved_percent"])
        self.assertEqual(result["totals"]["short"]["stale_responses"], 2)
        self.assertFalse(result["absence_certified"])
        self.assertEqual(result["totals"]["short"]["final_support"], 0)
        self.assertGreater(result["totals"]["short"]["clipped"], 0)
        tied = budget_comparison([item], self.strategies, 8, 32768)
        self.assertEqual(tied["common_excerpt_bytes"]["same"]["saved_percent"], 0)

    def test_no_unplanned_or_repeated_cases_or_invalid_limits(self):
        for cap, size in ((0, 100), (1, -1), (True, 123), (10, 4.5)):
            with self.assertRaises(ValueError):
                budget_comparison(self.population, self.strategies, cap, size)
        with self.assertRaises(ValueError):
            budget_comparison([self.population[0]] * 2, self.strategies, 8, 1024)
        with tempfile.TemporaryDirectory() as root:
            changed = Path(root) / "changed.md"
            changed.write_text("invalid history")
            with self.assertRaisesRegex(ValueError, "changed archived"):
                published_controls(changed)

    def test_offers_do_not_establish_adoption_or_provider_cost(self):
        rows = ledger()
        result = relay_summary(dict(_summarize(rows), source="fixture", sha256={}))
        self.assertEqual((result["used"], result["offered"], result["passed"]), (0, 24, 32))
        self.assertEqual(result["unused_setup_us"], 12 * 3124)
        for key in ("unavailable", "failed", "provider_tokens"):
            self.assertIsNone(result[key])
        rows[1]["observations"].append({"op": "tool", "bytes": 20, "ms": 0.125})
        result = relay_summary(dict(_summarize(rows), source="fixture", sha256={}))
        self.assertEqual(result["used"], 1)
        self.assertIsNone(result["unused_setup_us"])
        self.assertEqual(result["review751_bare_delta_bytes"], 20)
