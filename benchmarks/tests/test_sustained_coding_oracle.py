"""Model-free checks of the frozen cases and the replay oracle."""

from __future__ import annotations

import ast
import copy
import unittest

from benchmarks.harness.identity import canonical_json
from benchmarks.sustained_coding.oracle import CONTROL, TASKS, check_ids, grade


def _complete(task: str) -> dict:
    return {case["id"]: copy.deepcopy(case["expected"]) for case in TASKS[task]["cases"]}


class SustainedCodingOracleTests(unittest.TestCase):
    def test_starting_fixtures_pass_only_the_guard(self):
        self.assertEqual(set(TASKS), {"orders-import", "stock-ledger", "build-waves", CONTROL})
        for name, task in TASKS.items():
            with self.subTest(task=name):
                self.assertEqual(task["version"], 1)
                self.assertEqual(task["write_roots"], ["solution.py"])
                self.assertEqual(list(task["fixture"]), task["write_roots"])
                # Inspect only the constant return in our committed starter. Never
                # import, compile or run a submitted solution.
                module = ast.parse(task["fixture"]["solution.py"])
                (function,) = module.body
                self.assertEqual(function.name, "solve")
                (statement,) = function.body
                self.assertIsInstance(statement, ast.Return)
                starter = ast.literal_eval(statement.value)
                ids = check_ids(name)
                self.assertEqual(len(ids), 2 if name == CONTROL else 7)
                self.assertEqual(len({canonical_json(c["input"]) for c in task["cases"]}), len(ids))
                self.assertEqual(grade(name, dict.fromkeys(ids, starter)), {ids[0]})

    def test_each_behavior_can_be_lost_independently(self):
        for name in TASKS:
            ids = check_ids(name)
            actual = _complete(name)
            self.assertEqual(grade(name, actual), frozenset(ids))
            for key in ids:
                with self.subTest(task=name, check=key):
                    changed = dict(actual, **{key: {"passed": True, "check_id": key}})
                    self.assertEqual(grade(name, changed), set(ids) - {key})
            self.assertEqual(grade(name, dict.fromkeys(ids, None)), frozenset())

    def test_import_must_preserve_raw_rejections_and_exact_cents(self):
        actual = _complete("orders-import")
        malformed = actual["m-28eb13"]["rejected"][2]
        del malformed["raw"]["extra2"]
        actual["m-3121af"]["new_cents"] = 9007199254740992
        actual["m-ded918"]["duplicates"].reverse()
        self.assertEqual(
            set(actual) - grade("orders-import", actual),
            {"m-28eb13", "m-3121af", "m-ded918"},
        )

    def test_ledger_requires_complete_rollback_and_type_sensitive_replay(self):
        actual = _complete("stock-ledger")
        actual["m-fac2a1"]["stock"]["B"] = [0, 0]
        actual["m-11173b"]["replays"] = [2, 3, 5]
        actual["m-2406ac"]["stock"]["A"] = [3, False]
        self.assertEqual(
            set(actual) - grade("stock-ledger", actual),
            {"m-fac2a1", "m-11173b", "m-2406ac"},
        )

    def test_schedule_distinguishes_cycles_and_dependency_failures(self):
        actual = _complete("build-waves")
        actual["m-3deaf2"]["blocked"]["leaf"] = "cycle"
        actual["m-bbe308"]["blocked"]["release"] = "missing"
        actual["m-60da88"]["runs"][2]["start"] = 3.0
        # JSON object property order has no effect on a behavior check.
        actual["m-c17075"] = dict(reversed(actual["m-c17075"].items()))
        self.assertEqual(
            set(actual) - grade("build-waves", actual),
            {"m-3deaf2", "m-bbe308", "m-60da88"},
        )

    def test_missing_foreign_or_invalid_evidence_cannot_be_scored(self):
        actual = _complete(CONTROL)
        first, last = check_ids(CONTROL)
        for invalid in (
            None,
            [],
            {},
            {first: actual[first]},
            {**actual, "passed": True},
            _complete("orders-import"),
            {**actual, last: (1, 2)},
            {**actual, last: {1: "not a JSON key"}},
            {**actual, last: {"slug": float("nan")}},
            {**actual, last: {"slug": float("inf")}},
        ):
            with self.subTest(observation=invalid), self.assertRaises(ValueError):
                grade(CONTROL, invalid)
        with self.assertRaises(ValueError):
            grade("unfrozen-task", actual)

    def test_control_requires_the_transformed_result(self):
        first, second = check_ids(CONTROL)
        values = {first: {"slug": ""}, second: {"slug": "d-v-2-0-beta"}}
        self.assertEqual(grade(CONTROL, values), {first, second})
        values[second]["slug"] = "dev-2-0-beta"
        self.assertEqual(grade(CONTROL, values), {first})


if __name__ == "__main__":
    unittest.main()
