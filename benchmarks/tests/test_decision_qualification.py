"""Model-free qualification checks, including rejected and missing evidence."""

from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from benchmarks.decision_replay import qualification as q
from benchmarks.harness.runtime_authority import validate_hashmarks_bindings


class InputTests(unittest.TestCase):
    def test_distinct_builds(self):
        subjects = {}
        for role, ch in (("baseline", "1"), ("candidate", "2")):
            pin = dict(role=role, commit=ch*40, tree=ch*40, executable_sha256=ch*64)
            subjects[role] = dict(id=role, adapter="hashmarks", configuration=dict(source_binding=pin))
        self.assertEqual(set(validate_hashmarks_bindings(subjects)), set(subjects))
        for field in ("commit", "tree"):
            changed = deepcopy(subjects)
            changed["candidate"]["configuration"]["source_binding"][field] = "1"*40
            with self.assertRaisesRegex(ValueError, "distinct"):
                validate_hashmarks_bindings(changed)

    def test_archived_rubrics(self):
        from benchmarks.decision_replay.pilot_sensitivity import published_controls

        history = Path(__file__).resolve().parents[2] / "docs/native-observation-economics-20270101.md"
        cases = published_controls(history)["cases"]
        original = cases["mixed-literal-cap (negative)"]
        corrected = cases["mixed-literal-cap (negative-v2)"]
        self.assertNotEqual(original["recipe_sha256"], corrected["recipe_sha256"])
        self.assertEqual((original["verdicts"], corrected["verdicts"]), ("FAIL/FAIL", "PASS/FAIL"))
        for case in (original, corrected):
            estimate = case["per_repeat"]["o200k_text_estimate"]
            self.assertEqual(estimate["delta"], 20)
            self.assertIsNone(estimate["saved_percent"])
        self.assertEqual(cases["bounded-followup"]["per_repeat"]["calls"]["delta"], -1)
        self.assertEqual(cases["roomy-control"]["per_repeat"]["calls"]["delta"], 0)


class QualificationTests(unittest.TestCase):
    def test_each_claim_has_positive_negative_and_unknown_controls(self):
        self.assertEqual(set(q.CHECKS), set().union(*q.CLAIMS.values()))
        for claim, keys in q.CLAIMS.items():
            with self.subTest(claim=claim):
                results = {k: dict(status="PASS", planned=1, executed=1, input_sha256="1"*64) for k in keys}
                self.assertEqual(q.assess(keys, results)["status"], "ELIGIBLE")
                for name in keys:
                    subset = {k: v for k, v in results.items() if k != name}
                    self.assertEqual(q.assess(keys, subset)["unknown"], [name])
                    self.assertEqual(q.assess(keys, subset)["status"], "UNRESOLVED")
                    subset[name] = dict(status="PASS", planned=2, executed=1, input_sha256="1"*64)
                    self.assertEqual(q.assess(keys, subset)["status"], "UNRESOLVED")
                    subset[name] = dict(status="FAIL", planned=1, executed=1)
                    self.assertEqual(q.assess(keys, subset)["status"], "REJECTED")

    def test_missing_input_and_incomplete_selection(self):
        for origin, _, _ in q.CHECKS.values():
            self.assertIn(origin, q.INPUTS)
        with patch.object(Path, "read_bytes", side_effect=FileNotFoundError("sensitive path")):
            check = q._check("paging")
        self.assertEqual((check["status"], check["reason"]), ("UNKNOWN", "unavailable"))
        self.assertNotIn("sensitive path", str(check))
        self.assertEqual(q.assess(["paging"], {"paging": check})["status"], "UNRESOLVED")

    def test_one_failure_does_not_remove_other_claims(self):
        def probe(name):
            state = {"savings": "FAIL", "clipping": "UNKNOWN"}.get(name, "PASS")
            return dict(test=name, input_sha256="1"*64, status=state, planned=1, executed=1)

        with patch.object(q, "_check", side_effect=probe) as mock:
            report = q.run(["decision", "presentation", "efficiency"])
        self.assertEqual(mock.call_count, len(report["checks"]))
        self.assertNotIn("paging", report["checks"])
        self.assertEqual(report["claims"]["decision"]["status"], "ELIGIBLE")
        self.assertEqual(report["claims"]["efficiency"]["failed"], ["savings"])
        self.assertEqual(report["claims"]["efficiency"]["unknown"], ["clipping"])
        self.assertIsNone(report["provider_tokens"])
        self.assertIsNone(report["verified_participant_outcomes"])
        for bad in ([], ["delivery", "delivery"], ["custom.test"]):
            with self.assertRaises(ValueError):
                q.run(bad)

    def test_an_error_or_skip_cannot_supply_a_pass(self):
        result = unittest.TestResult()
        self.assertEqual(q._outcome(result, 0)[0], "UNKNOWN")
        self.assertEqual(q._outcome(result, 1)[0], "UNKNOWN")
        result.testsRun = 1
        self.assertEqual(q._outcome(result, 1)[0], "PASS")
        for field in ("errors", "skipped", "expectedFailures", "unexpectedSuccesses", "failures"):
            getattr(result, field).append(("control", "private data"))
            expected = "FAIL" if field == "failures" else "UNKNOWN"
            self.assertEqual(q._outcome(result, 1)[0], expected)
            getattr(result, field).clear()
