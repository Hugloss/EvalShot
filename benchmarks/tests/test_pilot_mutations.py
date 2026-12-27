"""Offline Git mutation checks and explicit replay against the frozen cookbook sources."""

from __future__ import annotations

import argparse
import ast
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.model import Observation, TrialContext
from benchmarks.harness.mutation import apply_mutation
from benchmarks.harness.source import materialize_repository
from benchmarks.harness.suite import load_suite
from benchmarks.harness.workspace import (
    _run_git,
    diff_snapshots,
    isolated_environment,
    snapshot,
)

ROOT = Path(__file__).resolve().parents[2]
SUITES = ROOT / "benchmarks/suites/repository-intelligence"
RECEIPT = "benchmarks/harness/receipt.py"
FOUNDATION = "benchmarks/tests/test_foundation.py"
PARTIAL_TEST = "test_partial_or_corrupt_receipt_is_not_complete"
PILOT_PIN = ("0841a8822f417b8fd03af61c03779df8f1cdc941", "65a32888329e308615647dda194f0e36c2afe2ac")
MATRIX_PIN = (
    "6ce8b0d9230dd9bc5369ddf495ad9404766fbbaf",
    "1e253d251f8e0a874aeca0b05358b36253a714cc",
)


def _local_fixture(context: TrialContext, *, receipt: bool) -> None:
    """Stage just the imports needed by the real test. The cycle patch only adds files."""
    root = context.workspace
    root.mkdir()
    _run_git(root, ("git", "init", "--template=", "-q"), environment=context.environment)
    if receipt:
        for name in (
            "benchmarks/__init__.py",
            "benchmarks/harness/__init__.py",
            "benchmarks/harness/identity.py",
            "benchmarks/harness/model.py",
            RECEIPT,
            "benchmarks/tests/__init__.py",
            FOUNDATION,
        ):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        _run_git(root, ("git", "add", "benchmarks"), environment=context.environment)


class PilotMutationTests(unittest.TestCase):
    cookbook_root: Path | None = None

    def _workspace(self, task: dict, pin: tuple[str, str], *, receipt: bool) -> TrialContext:
        repo = task["repository"]
        self.assertEqual((repo["commit"], repo["tree"]), pin)
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        control = root / "control"
        context = TrialContext(root / "workspace", control, isolated_environment(control))
        if self.cookbook_root is None:
            _local_fixture(context, receipt=receipt)
        else:
            materialize_repository(
                repository=repo,
                destination=context.workspace,
                cache_root=root / "cache",
                local_source=self.cookbook_root,
            )
        return context

    def test_cycle_fixture_mutation_accounts_for_new_files(self):
        suite = load_suite(SUITES / "enola-cycle-reproduction-v1")
        task = suite.tasks["recent-orders-without-cycle"]
        context = self._workspace(task, PILOT_PIN, receipt=False)
        before = snapshot(context.workspace)
        mutation = apply_mutation(context, suite_root=suite.root, mutation=task["mutation"])
        added = sorted(task["mutation"]["changed_paths"])
        self.assertEqual(mutation.payload["changed_paths"], added)
        self.assertEqual(
            diff_snapshots(before, snapshot(context.workspace)),
            {"added": added, "removed": [], "changed": []},
        )

    def _check_grade(self, context: TrialContext, oracle, *, mutated: bool) -> None:
        # compileall can reuse bytecode when edits share a timestamp. Give each
        # phase an empty cache outside the workspace and its mutation inventory.
        context.environment["PYTHONPYCACHEPREFIX"] = tempfile.mkdtemp(dir=context.control_root)
        health = oracle.healthcheck(context)
        self.assertTrue(
            health.payload["healthy"], f"unhealthy oracle: {health.raw} {health.payload}"
        )
        grade = oracle.grade(context, Observation({}, "")).payload
        self.assertTrue(grade["valid"], grade)
        self.assertIs(grade["passed"], not mutated, grade)
        self.assertEqual(grade["process"]["return_code"], 1 if mutated else 0, grade)
        stderr = grade["stderr"]
        self.assertIn("Ran 1 test in ", stderr)
        if not mutated:
            self.assertTrue(stderr.rstrip().endswith("\nOK"), stderr)
            return

        self.assertIn(
            f"FAIL: {PARTIAL_TEST} (benchmarks.tests.test_foundation.FoundationTests.{PARTIAL_TEST})",
            stderr,
            f"wrong unittest failure: {stderr}",
        )
        self.assertIn("AssertionError: True is not false", stderr)
        self.assertEqual(stderr.strip().splitlines()[-1], "FAILED (failures=1)")

        # Both cases in this unittest can raise the same AssertionError. Locate
        # the failing block without pinning a line number or source formatting.
        test_file = context.workspace / FOUNDATION
        frame = re.search(r'File "([^"]+)", line (\d+), in ' + PARTIAL_TEST, stderr)
        self.assertIsNotNone(frame, stderr)
        self.assertTrue(test_file.samefile(frame[1]), stderr)
        line = int(frame[2])
        source = ast.parse(test_file.read_text(encoding="utf-8"))
        self.assertTrue(
            any(
                isinstance(node, ast.Constant) and node.value == "result.json"
                for block in ast.walk(source)
                if isinstance(block, ast.With) and block.lineno < line <= block.end_lineno
                for node in ast.walk(block)
            ),
            "wrong receipt case",
        )

    @staticmethod
    def _oracle(suite, task):
        return build_oracle(
            task["oracle"],
            timeout_seconds=task["budgets"]["timeout_seconds"],
            suite_root=suite.root,
        )

    def _receipt_regression(self, name, pin):
        suite = load_suite(SUITES / name)
        task = suite.tasks["repair-partial-receipt-regression"]
        context = self._workspace(task, pin, receipt=True)
        oracle = self._oracle(suite, task)
        self._check_grade(context, oracle, mutated=False)
        before = snapshot(context.workspace)
        mutation = apply_mutation(context, suite_root=suite.root, mutation=task["mutation"])
        self.assertEqual(mutation.payload["changed_paths"], [RECEIPT])
        self.assertEqual(
            diff_snapshots(before, snapshot(context.workspace)),
            {"added": [], "removed": [], "changed": [RECEIPT]},
        )
        self._check_grade(context, oracle, mutated=True)
        _run_git(
            context.workspace, ("git", "restore", "--", RECEIPT), environment=context.environment
        )
        self.assertEqual(snapshot(context.workspace), before)
        self._check_grade(context, oracle, mutated=False)

    def test_pilot_mutation_is_exact_and_oracle_discriminates(self):
        self._receipt_regression("pilot-v1", PILOT_PIN)

    def test_agent_matrix_v2_mutation_is_exact_and_oracle_discriminates(self):
        self._receipt_regression("agent-matrix-v2", MATRIX_PIN)

    def test_missing_grade_target_is_not_a_detected_mutation(self):
        suite = load_suite(SUITES / "pilot-v1")
        task = suite.tasks["repair-partial-receipt-regression"]
        context = self._workspace(task, PILOT_PIN, receipt=True)
        apply_mutation(context, suite_root=suite.root, mutation=task["mutation"])
        task["oracle"]["configuration"]["grade_argv"][-1] += "_missing"
        with self.assertRaisesRegex(AssertionError, "wrong unittest failure"):
            self._check_grade(context, self._oracle(suite, task), mutated=True)

    def test_syntax_error_is_not_a_detected_mutation(self):
        suite = load_suite(SUITES / "pilot-v1")
        task = suite.tasks["repair-partial-receipt-regression"]
        context = self._workspace(task, PILOT_PIN, receipt=True)
        oracle = self._oracle(suite, task)
        self._check_grade(context, oracle, mutated=False)
        (context.workspace / RECEIPT).write_text("def broken(:\n", encoding="utf-8")
        with self.assertRaisesRegex(AssertionError, "unhealthy oracle"):
            self._check_grade(context, oracle, mutated=True)

    def test_failure_on_corrupt_checksum_is_not_the_partial_receipt_defect(self):
        suite = load_suite(SUITES / "pilot-v1")
        task = suite.tasks["repair-partial-receipt-regression"]
        context = self._workspace(task, PILOT_PIN, receipt=True)
        # Ignore checksum corruption but still reject a lone result.json.
        with (context.workspace / RECEIPT).open("a", encoding="utf-8") as source:
            source.write(
                '\ndef is_complete_receipt(directory):\n    return (directory / "completion.json").is_file()\n'
            )
        with self.assertRaisesRegex(AssertionError, "wrong receipt case"):
            self._check_grade(context, self._oracle(suite, task), mutated=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cookbook-root", type=Path, required=True)
    PilotMutationTests.cookbook_root = parser.parse_args().cookbook_root.resolve(strict=True)
    unittest.main(argv=[__file__], verbosity=2)
