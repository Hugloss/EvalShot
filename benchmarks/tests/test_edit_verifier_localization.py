"""Frozen migration data, independent oracle bounds, and shared-adapter wiring."""

from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from benchmarks.adapters.registry import build_agent, build_oracle
from benchmarks.harness.admission import _materialize_fixtures
from benchmarks.harness.contamination import classify_contamination
from benchmarks.harness.model import Observation, TrialContext
from benchmarks.harness.suite import load_suite
from benchmarks.harness.workspace import WorkspaceError, snapshot


SUITE = Path(__file__).resolve().parents[1] / "suites/repository-intelligence/edit-verifier-localization-v1"


def _module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SUITE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


oracle = _module("edit_verifier_oracle", "oracle.py")
scorer = _module("edit_verifier_score", "score.py")


class EditVerifierLocalizationTests(unittest.TestCase):
    def setUp(self):
        self.suite = load_suite(SUITE)

    def _workspace(self, root: Path, task_id: str) -> TrialContext:
        workspace = root / "workspace"
        control = root / "control"
        temporary = root / "tmp"
        workspace.mkdir()
        control.mkdir()
        temporary.mkdir()
        _materialize_fixtures(SUITE, workspace, self.suite.tasks[task_id]["fixtures"])
        return TrialContext(workspace, control, {"TMPDIR": str(temporary)})

    def test_population_uses_shared_native_runtime_without_legacy_interventions(self):
        definitions = self.suite.trial_definitions()
        self.assertEqual(len(self.suite.tasks), 18)
        self.assertEqual(len(definitions), 108)
        self.assertEqual(len({row["definition_id"] for row in definitions}), 108)
        self.assertEqual(Counter(row["condition_id"] for row in definitions), {
            "none-codex-native": 54, "hashmarks-codex-native": 54,
        })
        first_conditions = Counter()
        for i in range(0, len(definitions), 2):
            pair = definitions[i:i + 2]
            self.assertEqual(len({(r["task_id"], r["replicate_id"]) for r in pair}), 1)
            first_conditions[pair[0]["condition_id"]] += 1
        self.assertEqual(set(first_conditions.values()), {27})
        config = self.suite.agents["codex-native"]["configuration"]
        self.assertTrue(config["native_host"])
        self.assertEqual(config["controlled_subject"], "hashmarks")
        self.assertFalse(set(config) & {"model", "reasoning_effort", "sandbox", "diagnostic_required_tool"})
        agent = build_agent(self.suite.agents["codex-native"], budgets={"timeout_seconds": 600}, suite_root=SUITE)
        self.assertEqual(type(agent).__module__, "benchmarks.adapters.codex")
        self.assertEqual(self.suite.experiment["version"], 3)
        self.assertEqual(self.suite.experiment["scoring"]["version"], 3)
        for task in self.suite.tasks.values():
            self.assertEqual(task["version"], 3)
            self.assertEqual(task["oracle"]["identity"]["version"], "3")
            self.assertEqual(task["oracle"]["configuration"]["result_format"], "structured-semantic-v1")
            self.assertEqual(task["contamination"]["allowed_generated_globs"], [])

    def test_case_snapshot_excludes_gold_and_preserves_negative_inventory(self):
        self.assertEqual(len(oracle.DATA["fixtures"]), 39)
        self.assertEqual(sum(c["expected"]["verification_target"] is None for c in oracle.CASES.values()), 10)
        for task_id, case in oracle.CASES.items():
            with self.subTest(task=task_id), tempfile.TemporaryDirectory() as temporary:
                context = self._workspace(Path(temporary), task_id)
                self.assertEqual(oracle.healthcheck(task_id, context.workspace), [])
                self.assertEqual(set(case["fixture_paths"]), {
                    p.relative_to(context.workspace).as_posix()
                    for p in context.workspace.rglob("*") if p.is_file()
                })
                self.assertFalse(list(context.workspace.rglob("cases.json")))
                self.assertFalse(list(context.workspace.rglob("oracle.py")))
                assertion = case["source_assertion"]
                lines = (context.workspace / assertion["path"]).read_text().splitlines()
                self.assertEqual(lines[assertion["line"] - 1], assertion["quote"])
                self.assertNotIn("expected", self.suite.tasks[task_id]["prompt"])
                self.assertEqual(self.suite.tasks[task_id]["repository"]["commit"], "7e5cfe865f2edf4dbaea7bab35607bf39e3b5f76")
                self.assertEqual(self.suite.tasks[task_id]["repository"]["history"], "commit-only")

    def test_every_case_grades_locations_and_rejects_the_historical_note(self):
        for task_id, case in oracle.CASES.items():
            with self.subTest(task=task_id):
                result = oracle.grade_answer(task_id, json.dumps(case["expected"]))
                self.assertTrue(result["passed"])
                self.assertFalse(result["rubric"]["test_adequacy_established"])
                self.assertFalse(result["rubric"]["actual_edit_observed"])
                wrong = dict(case["expected"])
                wrong["first_edit_target"] = f"{case['case_root']}/docs/historical-search-notes/{task_id}.md"
                result = oracle.grade_answer(task_id, json.dumps(wrong))
                self.assertFalse(result["passed"])
                self.assertTrue(result["rubric"]["semantic_gradeable"])
                self.assertFalse(result["rubric"]["first_edit_localization_correct"])

    def test_negative_verifier_does_not_inherit_the_repository_default_test(self):
        for task_id, unrelated in (
            ("py-validation", "tests/test_orders.py"),
            ("ts-selection", "tests/MetricsPanel.test.tsx"),
            ("rel-schema", "tests/test_release_contract.py"),
        ):
            with self.subTest(task=task_id):
                case = oracle.CASES[task_id]
                answer = dict(case["expected"])
                self.assertIsNone(answer["verification_target"])
                answer["verification_target"] = f"{case['case_root']}/{unrelated}"
                result = oracle.grade_answer(task_id, json.dumps(answer))
                self.assertTrue(result["rubric"]["first_edit_localization_correct"])
                self.assertFalse(result["rubric"]["related_verification_localization_correct"])

    def test_fenced_answer_keeps_semantics_separate_from_format(self):
        answer = json.dumps(oracle.CASES["py-service"]["expected"])
        result = oracle.grade_answer("py-service", "```json\n" + answer + "\n```")
        self.assertTrue(result["passed"])
        self.assertTrue(result["rubric"]["semantic_gradeable"])
        self.assertFalse(result["rubric"]["format_compliant"])

    def test_malformed_answers_do_not_become_wrong_location_observations(self):
        answer = json.dumps(oracle.CASES["py-service"]["expected"])
        malformed = [None, "[]", "{}", answer + answer, "prose " + answer,
                     answer[:-1] + ', "first_edit_target":"x"}',
                     '{"first_edit_target":NaN,"verification_target":null}',
                     '{"first_edit_target":"../escape","verification_target":null}',
                     '{"first_edit_target":"/absolute","verification_target":null}',
                     '{"first_edit_target":{},"verification_target":null}',
                     '{"first_edit_target":"x","verification_target":null,"notes":"extra"}',
                     "```json\n" + answer + "\n```\n```json\n" + answer + "\n```"]
        for value in malformed:
            with self.subTest(value=value):
                result = oracle.grade_answer("py-service", value)
                self.assertFalse(result["passed"])
                self.assertFalse(result["rubric"]["semantic_gradeable"])
                self.assertIsNone(result["rubric"]["semantic_success"])
                self.assertIsNone(result["rubric"]["first_edit_localization_correct"])
                self.assertIsNone(result["rubric"]["related_verification_localization_correct"])

    def test_closed_case_health_rejects_added_changed_and_missing_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            context = self._workspace(Path(temporary), "py-validation")
            extra = context.workspace / "benchmark_case/python-orders/tests/test_validation.py"
            extra.write_text("from orders.validation import validate_order_id\n")
            self.assertIn(extra.relative_to(context.workspace).as_posix(), oracle.healthcheck("py-validation", context.workspace))
            extra.unlink()
            owner = context.workspace / oracle.CASES["py-validation"]["expected"]["first_edit_target"]
            original = owner.read_bytes()
            owner.write_bytes(original + b"# changed\n")
            self.assertTrue(oracle.healthcheck("py-validation", context.workspace))
            owner.unlink()
            self.assertTrue(oracle.healthcheck("py-validation", context.workspace))
            owner.write_bytes(original)
            self.assertEqual(oracle.healthcheck("py-validation", context.workspace), [])

    def test_read_only_case_rejects_source_symlinks_and_bytecode_under_cache_paths(self):
        for kind, filename in (
            ("source", "tests/__pycache__/test_validation.py"),
            ("symlink", "tests/__pycache__/owner.py"),
            ("bytecode", "src/orders/__pycache__/validation.cpython-311.pyc"),
            ("pytest-cache", ".pytest_cache/CACHEDIR.TAG"),
        ):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                context = self._workspace(Path(temporary), "py-validation")
                before = snapshot(context.workspace)
                case = context.workspace / "benchmark_case/python-orders"
                added = case / filename
                added.parent.mkdir(parents=True, exist_ok=True)
                if kind == "symlink":
                    added.symlink_to(case / "src/orders/validation.py")
                else:
                    added.write_bytes(b"from orders.validation import validate_order_id\n")
                relative = added.relative_to(context.workspace).as_posix()
                self.assertIn(relative, oracle.healthcheck("py-validation", context.workspace))
                policy = self.suite.tasks["py-validation"]["contamination"]
                evidence = classify_contamination(
                    before=before,
                    after=snapshot(context.workspace),
                    allowed_change_globs=tuple(policy["allowed_change_globs"]),
                    allowed_generated_globs=tuple(policy["allowed_generated_globs"]),
                )
                self.assertTrue(evidence["contaminated"])
                self.assertIn(relative, evidence["unexpected"]["added"])

    def test_shared_command_oracle_retains_rubric_and_fails_source_drift(self):
        task = self.suite.tasks["py-validation"]
        adapter = build_oracle(task["oracle"], timeout_seconds=30, suite_root=SUITE)
        with tempfile.TemporaryDirectory() as temporary:
            context = self._workspace(Path(temporary), "py-validation")
            self.assertTrue(adapter.healthcheck(context).payload["healthy"])
            answer = json.dumps(oracle.CASES["py-validation"]["expected"])
            result = adapter.grade(context, Observation({"final_message": answer}, ""))
            self.assertTrue(result.payload["valid"])
            self.assertTrue(result.payload["passed"])
            self.assertTrue(result.payload["rubric"]["related_verification_localization_correct"])
            owner = context.workspace / oracle.CASES["py-validation"]["expected"]["first_edit_target"]
            owner.write_text("changed source\n")
            result = adapter.grade(context, Observation({"final_message": answer}, ""))
            self.assertFalse(result.payload["valid"])
            self.assertFalse(result.payload["passed"])

    def test_incomplete_inventory_cannot_support_a_null_verifier(self):
        task = self.suite.tasks["py-validation"]
        adapter = build_oracle(task["oracle"], timeout_seconds=5, suite_root=SUITE)
        expected = oracle.CASES["py-validation"]["expected"]
        self.assertIsNone(expected["verification_target"])
        observation = Observation({"final_message": json.dumps(expected)}, "")
        with tempfile.TemporaryDirectory() as temporary:
            context = self._workspace(Path(temporary), "py-validation")
            workspace = context.workspace
            before = snapshot(workspace)
            nested = workspace / "benchmark_case/python-orders/tests/nested"
            nested.mkdir()
            extra = nested / "test_validation.py"
            extra.write_text("from orders import validation\n")
            self.assertFalse(adapter.grade(context, observation).payload["valid"])
            evidence = classify_contamination(
                before=before, after=snapshot(workspace),
                allowed_change_globs=(), allowed_generated_globs=(),
            )
            self.assertIn(extra.relative_to(workspace).as_posix(), evidence["unexpected"]["added"])

            # Privileged test hosts can still read a mode-000 directory.
            scandir = os.scandir

            def denied(path):
                if Path(path) == nested:
                    raise PermissionError("test directory is unreadable")
                return scandir(path)

            with patch("os.scandir", side_effect=denied):
                with self.subTest(check="case inventory"):
                    self.assertTrue(oracle.healthcheck("py-validation", workspace))
                with self.subTest(check="workspace inventory"):
                    with self.assertRaises(WorkspaceError):
                        snapshot(workspace)
            original_mode = nested.stat().st_mode
            try:
                nested.chmod(0)
                self.assertFalse(adapter.healthcheck(context).payload["healthy"])
                grade = adapter.grade(context, observation)
                self.assertFalse(grade.payload["valid"])
                self.assertFalse(grade.payload["passed"])
            finally:
                nested.chmod(original_mode)

    def test_display_reuses_report_and_does_not_promote_incomplete_rubrics(self):
        definitions = self.suite.trial_definitions()[:2]
        rubric = oracle.grade_answer("py-service", json.dumps(oracle.CASES["py-service"]["expected"]))["rubric"]
        receipt = {"definition_id": definitions[0]["definition_id"], "status": "INCOMPLETE", "scoring": {"oracle_grade": {"rubric": rubric}}}
        with patch.object(scorer, "_receipts", return_value=[receipt]), patch.object(scorer, "build_report", return_value={"status_counts": {"INCOMPLETE": 1}}) as build:
            report = scorer.score(suite_root=SUITE, results=Path("unused"), agents=("codex-native",), definition_ids=tuple(r["definition_id"] for r in definitions))
        build.assert_called_once()
        self.assertNotIn("projected_receipts", build.call_args.kwargs)
        rows = report["localization_outcomes"]
        self.assertEqual([r["status"] for r in rows], ["INCOMPLETE", "UNKNOWN"])
        self.assertTrue(all(r["oracle_rubric"] is None for r in rows))
        self.assertEqual(report["status_counts"], {"INCOMPLETE": 1})


if __name__ == "__main__":
    unittest.main()
