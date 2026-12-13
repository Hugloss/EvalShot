from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.model import Observation, TrialContext
from benchmarks.harness.report import _semantic_gradeable, _semantic_success


def semantic_result(*, success: bool | None) -> dict:
    gradeable = success is not None
    return {
        "schema": "evalshot-structured-semantic-oracle.v1",
        "passed": success is True,
        "reason": "model-free oracle contract fixture",
        "answer_shape": "object" if gradeable else "unscorable",
        "format_compliant": gradeable,
        "semantic_gradeable": gradeable,
        "semantic_success": success,
        "semantic_status": (
            "CORRECT" if success else "INCORRECT"
        ) if gradeable else "UNSCORABLE",
        "normalized_actual": {"path": "src/owner.py"} if gradeable else None,
        "rubric": {"fixture": True},
    }


class CommandSemanticOracleTests(unittest.TestCase):
    def grade(self, value: dict | str, *, exit_code: int, result_format: str = "structured-semantic-v1"):
        raw = json.dumps(value) if isinstance(value, dict) else value
        definition = {
            "adapter": "command",
            "identity": {"id": "contract-fixture", "version": "1"},
            "configuration": {
                "health_argv": ["{python}", "-c", "pass"],
                "grade_argv": [
                    "{python}", "-c",
                    "import sys; print(sys.argv[1]); raise SystemExit(int(sys.argv[2]))",
                    raw, str(exit_code),
                ],
                "valid_exit_codes": [0, 1],
                "result_format": result_format,
            },
        }
        adapter = build_oracle(definition, timeout_seconds=5)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            context = TrialContext(root, root, {"TMPDIR": str(root)})
            result = adapter.grade(context, Observation({"final_message": "fixture"}, ""))
        return result.payload

    def test_explicit_semantics_reach_the_canonical_grade(self):
        for success in (True, False, None):
            with self.subTest(success=success):
                value = semantic_result(success=success)
                result = self.grade(value, exit_code=0 if success else 1)
                self.assertTrue(result["valid"])
                for field in (
                    "semantic_gradeable", "semantic_success", "semantic_status",
                    "normalized_actual", "answer_shape", "format_compliant",
                ):
                    self.assertEqual(result[field], value[field])
                receipt = {"status": "PASS" if success else "FAIL", "scoring": {"oracle_grade": result}}
                self.assertIs(_semantic_success(receipt), success)
                self.assertIs(_semantic_gradeable(receipt), success is not None)

    def test_semantics_and_format_are_independent(self):
        value = semantic_result(success=True)
        value["format_compliant"] = False
        value["answer_shape"] = "single-json-fence"
        result = self.grade(value, exit_code=0)
        self.assertTrue(result["valid"])
        self.assertTrue(result["passed"])
        self.assertFalse(result["format_compliant"])

    def test_invalid_or_inconsistent_contracts_are_not_projected(self):
        base = semantic_result(success=True)
        invalid = []
        for patch in (
            {"schema": "unrecognized"},
            {"passed": 1},
            {"semantic_gradeable": 1},
            {"semantic_success": 1},
            {"semantic_success": None},
            {"semantic_status": "INCORRECT"},
            {"normalized_actual": None},
            {"normalized_actual": []},
            {"format_compliant": "yes"},
            {"answer_shape": ""},
            {"new_authority": True},
            {"rubric": {"semantic_gradeable": False}},
            {"rubric": {"semantic_gradeable": 1}},
        ):
            invalid.append({**base, **patch})
        missing = dict(base)
        del missing["semantic_gradeable"]
        invalid.append(missing)
        ungradeable = semantic_result(success=None)
        invalid.extend((
            {**ungradeable, "semantic_success": False},
            {**ungradeable, "normalized_actual": {}},
        ))
        for value in invalid:
            with self.subTest(value=value):
                result = self.grade(value, exit_code=0 if value["passed"] else 1)
                self.assertFalse(result["valid"])
                self.assertFalse(result["passed"])
                self.assertNotIn("semantic_gradeable", result)

    def test_duplicate_nonfinite_and_process_disagreement_fail(self):
        base = semantic_result(success=True)
        raw = json.dumps(base)
        duplicate = raw[:-1] + ', "semantic_success": false}'
        overflow = raw.replace('"src/owner.py"', '1e309')
        nonfinite = copy.deepcopy(base)
        nonfinite["normalized_actual"] = {"unavailable": float("nan")}
        for value, exit_code in ((duplicate, 0), (overflow, 0), (nonfinite, 0), (base, 1)):
            with self.subTest(value=value, exit_code=exit_code):
                result = self.grade(value, exit_code=exit_code)
                self.assertFalse(result["valid"])
                self.assertFalse(result["passed"])

    def test_rubric_cannot_publish_a_second_verdict_or_expected_answer(self):
        value = semantic_result(success=True)
        value["expected"] = {"path": "src/owner.py"}
        copied = {k: v for k, v in value.items() if k != "rubric"}
        self.assertTrue(self.grade({**value, "rubric": copied}, exit_code=0)["valid"])
        for field, conflicting in (
            ("passed", False),
            ("passed", 1),
            ("expected", {"path": "src/decoy.py"}),
            ("schema", "foreign"),
            ("reason", "wrong location"),
        ):
            with self.subTest(field=field, conflicting=conflicting):
                result = self.grade(
                    {**value, "rubric": {**copied, field: conflicting}}, exit_code=0
                )
                self.assertFalse(result["valid"])
                self.assertFalse(result["passed"])
                self.assertNotIn("rubric", result)

    def test_legacy_lexigram_projection_is_unchanged(self):
        value = {
            "schema": "agents-cookbook-lexigram-oracle.v1",
            "passed": False,
            "reason": "legacy rubric-only result",
            "rubric": {"semantic_gradeable": False, "semantic_success": None},
        }
        result = self.grade(value, exit_code=1, result_format="lexigram-v1")
        self.assertTrue(result["valid"])
        self.assertEqual(result["rubric"], value["rubric"])
        self.assertNotIn("semantic_gradeable", result)
        self.assertNotIn("semantic_success", result)
        receipt = {"status": "FAIL", "scoring": {"oracle_grade": result}}
        self.assertTrue(_semantic_gradeable(receipt))
        self.assertFalse(_semantic_success(receipt))


if __name__ == "__main__":
    unittest.main()
