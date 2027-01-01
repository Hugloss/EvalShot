"""End-to-end cost controls with synthetic responses and private disposable receipts."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.adapters.completion import _completion_usage
from benchmarks.decision_replay.controls import controls
from benchmarks.decision_replay.costs import comparison, native_costs, replay_costs
from benchmarks.harness.native_observation_economics import recipe_sha256
from benchmarks.harness.receipt import write_receipt
from benchmarks.tests.test_decision_scoring import answer, exercise, scripted_answers
from benchmarks.tests.test_native_observation_economics import count, fixture, population


def usage(key):
    case, cell, repeat = key
    if case == "late" and cell == "C":
        return {"prompt_tokens": 12, "completion_tokens": 7, "total_tokens": 999}
    if case == "late" and cell == "D":
        return None
    n = 100 if cell in "AC" else 120
    return {"prompt_tokens": n, "completion_tokens": 12, "total_tokens": n + 12,
            "prompt_tokens_details": {"cached_tokens": 10}}


class CostTests(unittest.TestCase):
    def test_unknowns_negative_and_zero(self):
        pair = ({"n": 10}, {"n": 12}, True)
        self.assertEqual(comparison([pair])["n"]["saved_percent"], -20)
        for tail in (({"n": 0}, {"n": None}, True), ({"n": 1}, {"n": 2}, False)):
            self.assertIsNone(comparison([pair, tail])["n"]["saved_percent"])
        zero = comparison([({"n": 0}, {"n": 1}, True)])["n"]
        self.assertEqual((zero["delta"], zero["zero_denominators"]), (1, 1))
        self.assertIsNone(zero["saved_percent"])

    def test_bad_usage_does_not_invalidate_decision_or_supply_tokens(self):
        for override in ({"completion_tokens": True}, {"prompt_tokens": -1},
                         {"completion_tokens": 9}, {"completion_tokens": 0},
                         {"total_tokens": 99}, {"prompt_tokens_details": {"cached_tokens": 3}},
                         {"prompt_tokens_details": []}):
            claim = {"prompt_tokens": 2, "completion_tokens": 4, **override}
            raw = json.dumps({"usage": claim}).encode()
            self.assertEqual(_completion_usage(raw, 8), {"state": "invalid"})
        self.assertEqual(_completion_usage(b'{"usage":{"prompt_tokens":1}}', 8)["state"], "partial")
        self.assertEqual(_completion_usage(b'{}', 8)["state"], "unknown")

    def test_authenticated_usage_and_decisions(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        scripts = scripted_answers()
        # Correct one intentionally bad response to obtain a fully qualified stratum.
        scripts["easy", "D", 13] = answer("direct", "39acdbd1", "127aa9d3")
        with patch("benchmarks.tests.test_decision_scoring.scripted_answers", return_value=scripts):
            _, _, full, _, suite, _, _ = exercise(root, usage)
        kwargs = dict(results_root=root / "results", expected_digest=full["plan_sha256"])
        result = replay_costs(suite, controls(), **kwargs)
        self.assertEqual(result, replay_costs(suite, controls(), **kwargs))
        self.assertEqual(result["decisions"]["summary"], full["summary"])
        groups = {(g["case"], g["before"]): g["metrics"] for g in result["groups"]}
        easy = groups["easy", "C"]
        self.assertEqual(easy["input_tokens"]["before"], 200)
        self.assertEqual(easy["total_tokens"]["before"], 224)
        self.assertEqual(easy["cached_tokens"]["before"], 20)
        self.assertEqual(easy["input_tokens"]["saved_percent"], -20)
        self.assertEqual(easy["packet_bytes"]["delta"], 0)
        self.assertIsNone(groups["easy", "A"]["input_tokens"]["saved_percent"])
        self.assertEqual(groups["late", "C"]["total_tokens"]["measured_pairs"], 0)
        self.assertEqual(sum(g["packet_bytes"]["pairs"] for g in groups.values()), 8)
        kwargs["expected_digest"] = "0"*64
        with self.assertRaisesRegex(ValueError, "frozen"):
            replay_costs(suite, controls(), **kwargs)

    def test_verified_native_estimates_stay_separate(self):
        recipe = fixture()
        pin = recipe_sha256(recipe)
        capture = population(recipe)
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for i, row in enumerate(capture["attempts"]):
            write_receipt(root / f"attempt-{i:04d}", row)
        write_receipt(root, capture)
        with patch("benchmarks.native_observation_economics.token_counter", return_value=count):
            result = native_costs(recipe, root, expected_digest=pin)
            m = result["groups"][0]["metrics"]
            self.assertEqual(m["output_tokens_estimate.o200k_base"]["saved_percent"], 50)
            self.assertEqual(m["follow_ups"]["delta"], -2)
            self.assertIsNone(m["catalog_tokens_estimate.o200k_base"]["before"])
            self.assertIsNone(result["observations"]["observed_model_input_tokens"])
            self.assertNotIn("total_tokens", m)
            recipe["subjects"]["candidate"]["commit"] = "d"*40
            with self.assertRaisesRegex(ValueError, "freeze"):
                native_costs(recipe, root, expected_digest=pin)
