"""Offline Git mutation checks and explicit replay against the frozen cookbook sources."""

from __future__ import annotations

import argparse
import ast
import re
import shutil
import sys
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
from benchmarks.repair_qualification import (
    RepairChecks,
    check_repair,
    repair_inputs_match,
)
from scripts.agent_economics.bounded_process import run_bounded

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

    def _verification_fixture(self, suite_name="agent-confusion-pilot-v1", task_id="verification-00"):
        suite = load_suite(SUITES / suite_name)
        task = suite.tasks[task_id]
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        control = root / "control"
        context = TrialContext(
            root / "workspace", control, isolated_environment(control)
        )
        _local_fixture(context, receipt=False)
        apply_mutation(context, suite_root=suite.root, mutation=task["mutation"])
        case = context.workspace / "benchmark_case/verification_00"
        owner = case / "src/feature0042/service.py"
        return context, owner

    def test_verify001_requires_the_path_from_the_repository_root(self):
        import json

        name, key = "agent-confusion-repair-v1", "verify001-target-00"
        suite = load_suite(SUITES / name)
        oracle = self._oracle(suite, suite.tasks[key])
        context, _ = self._verification_fixture(name, key)
        # A nearby project config makes the short path plausible, but only
        # the full path resolves from the assigned repository root.
        case = context.workspace / "benchmark_case/verification_00"
        self.assertTrue((case / "pyproject.toml").is_file())
        short = "tests/feature0042/test_contract.py"
        self.assertFalse((context.workspace / short).exists())
        target = case / short
        self.assertIn("apply_policy(1)", target.read_text(encoding="utf-8"))
        decoy = case / "tests/regression/test_apply_policy_other.py"
        self.assertTrue(decoy.is_file())
        for path, passes in (
            (target.relative_to(context.workspace).as_posix(), True),
            (short, False),
            (decoy.relative_to(context.workspace).as_posix(), False),
        ):
            with self.subTest(path=path):
                answer = json.dumps({"path": path, "runner": "pytest", "scope": "test-node"})
                grade = oracle.grade(context, Observation({"final_message": answer}, ""))
                self.assertIs(grade.payload["valid"], True)
                self.assertIs(grade.payload["passed"], passes)

    def _assert_probe(self, context, command, code):
        result = run_bounded(
            repository_root=context.workspace,
            argv=(sys.executable, "-B", "-c", command),
            environment=context.environment,
            inherit_environment=False,
            close_stdin=True,
        )
        self.assertFalse(
            result.timed_out or result.stdout_truncated or result.stderr_truncated
        )
        self.assertEqual(result.return_code, code)
        if code:
            self.assertTrue(result.stderr.rstrip().endswith(b"AssertionError"))

    def test_verification_target_detects_a_fault_that_the_name_decoy_misses(self):
        context, owner = self._verification_fixture()
        original = owner.read_text(encoding="utf-8")
        self.assertIn("return value", original)
        target = "feature0042.test_contract"
        decoy = "regression.test_apply_policy_other"
        for replacement, expected in (("value", 0), ("value + 1", 1), ("1", 0)):
            # Constant 1 survives the single example. The selected test is
            # sensitive to the offset fault but cannot prove general identity.
            owner.write_text(
                original.replace("return value", f"return {replacement}"),
                encoding="utf-8",
            )
            for module, code in ((target, expected), (decoy, 0)):
                with self.subTest(module=module, replacement=replacement):
                    name = module.split(".")[-1]
                    command = f"from benchmark_case.verification_00.tests.{module} import {name}; {name}()"
                    self._assert_probe(context, command, code)

    def test_second_input_exposes_missed_downstream_behavior(self):
        # VERIFY002/005. The existing assertion on input 1 stays green when
        # an indirect consumer breaks on input 2. A sibling remains unaffected.
        context, owner = self._verification_fixture()
        package = "benchmark_case.verification_00"
        (owner.parent / "consumer.py").write_text(
            "from .service import apply_policy\n"
            "def total(value): return apply_policy(value) + 10\n"
            "def sibling(value): return value + 10\n",
            encoding="utf-8",
        )
        original = owner.read_text(encoding="utf-8")
        probes = {
            "focused": f"from {package}.tests.feature0042.test_contract import test_contract; test_contract()",
            "extended": f"from {package}.src.feature0042.service import apply_policy; assert [apply_policy(i) for i in (1, 2)] == [1, 2]",
            "consumer": f"from {package}.src.feature0042.consumer import total; assert total(2) == 12",
            "sibling": f"from {package}.src.feature0042.consumer import sibling; assert sibling(2) == 12",
        }
        for replacement, failures in (
            ("value", set()),
            ("1", {"extended", "consumer"}),
            ("value + 1", {"focused", "extended", "consumer"}),
        ):
            owner.write_text(
                original.replace("return value", f"return {replacement}"),
                encoding="utf-8",
            )
            for name, command in probes.items():
                with self.subTest(replacement=replacement, probe=name):
                    self._assert_probe(context, command, int(name in failures))

    def test_shared_edit_reaches_both_callers_but_not_a_local_copy(self):
        context, owner = self._verification_fixture()
        for module, body in (
            (
                "first",
                "from .service import apply_policy\ndef call(x): return apply_policy(x)",
            ),
            (
                "second",
                "from .service import apply_policy\ndef call(x): return apply_policy(x) * 2",
            ),
            ("copy", "def call(x): return x"),
        ):
            (owner.parent / f"{module}.py").write_text(body + "\n", encoding="utf-8")
        original = owner.read_text(encoding="utf-8")
        for expression, values in (("value", (3, 6, 3)), ("value + 1", (4, 8, 3))):
            owner.write_text(
                original.replace("return value", f"return {expression}"),
                encoding="utf-8",
            )
            command = (
                "from benchmark_case.verification_00.src.feature0042 import first, second, copy\n"
                f"assert (first.call(3), second.call(3), copy.call(3)) == {values!r}"
            )
            self._assert_probe(context, command, 0)

    def test_receipt_repair_binds_the_actual_candidate_and_strict_report(self):
        import hashlib
        import json

        suite = load_suite(SUITES / "agent-confusion-repair-v1")
        task = suite.tasks["mod001-receipt-00"]
        oracle = self._oracle(suite, task)
        context = self._workspace(task, PILOT_PIN, receipt=True)
        owner = context.workspace / RECEIPT
        report = {
            "path": RECEIPT,
            "symbol": "is_complete_receipt",
            "partial_complete": False,
        }

        def verify(answer, passed):
            result = oracle.grade(context, Observation({"final_message": answer}, ""))
            self.assertTrue(result.payload["valid"])
            self.assertIs(result.payload["passed"], passed)
            rubric = result.payload["rubric"]
            self.assertEqual(
                rubric["candidate_sha256"],
                hashlib.sha256(owner.read_bytes()).hexdigest(),
            )
            self.assertEqual(rubric["functional_verification"], "NOT_RUN")

        self.assertTrue(oracle.healthcheck(context).payload["healthy"])
        correct = json.dumps(report)
        original = owner.read_text(encoding="utf-8")
        if self.cookbook_root is not None:
            # Positive controls require the actual pinned module, never the
            # local fixture which has a different API and implementation.
            verify(correct, True)
            verify(json.dumps({**report, "partial_complete": 0}), False)
            verify('{"path":"other.py",' + correct[1:], False)
            verify(json.dumps({**report, "tests_passed": True}), False)
            verify(json.dumps({**report, "path": FOUNDATION}), False)
            guard = "not all(path.is_file()"
            self.assertEqual(original.count(guard), 1)
            owner.write_text(
                original.replace(guard, "any(not path.is_file()"), encoding="utf-8"
            )
            verify(correct, True)
            owner.write_text(original, encoding="utf-8")
        apply_mutation(context, suite_root=suite.root, mutation=task["mutation"])
        verify(correct, False)
        # No answer can compensate for the wrong behavior or an extra owner.
        for change in (
            original.replace(
                "return recorded == actual", "return recorded == actual and False"
            ),
            original + "\ndef duplicate_reader(): pass\n",
            "raise RuntimeError('candidate should never run')\n",
        ):
            owner.write_text(change, encoding="utf-8")
            verify(correct, False)

    def test_heldout_repair_controls_distinguish_rejection_from_completion(self):
        suite = load_suite(SUITES / "heldout-v1")
        task = suite.tasks["repair-partial-receipt-regression"]
        baseline = self._workspace(task, PILOT_PIN, receipt=True)
        candidate = self._workspace(task, PILOT_PIN, receipt=True)
        apply_mutation(baseline, suite_root=suite.root, mutation=task["mutation"])
        oracle = self._oracle(suite, task)
        self._check_grade(baseline, oracle, mutated=True)
        test_class = "benchmarks.tests.test_foundation.FoundationTests"
        checks = RepairChecks(
            defect_regression=(
                sys.executable,
                "-B",
                "-m",
                "unittest",
                f"{test_class}.{PARTIAL_TEST}",
            ),
            failure_stderr="AssertionError: True is not false",
            allowed_change_globs=tuple(task["contamination"]["allowed_change_globs"]),
            preservation=(
                (
                    sys.executable,
                    "-B",
                    "-m",
                    "unittest",
                    f"{test_class}.test_receipt_is_verified_before_complete",
                    f"{test_class}.test_conflicting_partial_receipt_fails_closed",
                ),
                (
                    sys.executable,
                    "-B",
                    "-c",
                    (
                        "from pathlib import Path\n"
                        "from tempfile import TemporaryDirectory\n"
                        "from benchmarks.harness.receipt import write_receipt, is_complete_receipt\n"
                        "with TemporaryDirectory() as tmp:\n"
                        "    write_receipt(Path(tmp), {'status': 'FAIL'})\n"
                        "    assert is_complete_receipt(Path(tmp))\n"
                        "    (Path(tmp) / 'completion.json').write_text('{}')\n"
                        "    assert not is_complete_receipt(Path(tmp))"
                    ),
                ),
            ),
        )
        inputs = {
            "before": baseline.workspace,
            "after": candidate.workspace,
            "checks": checks,
        }
        owner = candidate.workspace / RECEIPT
        original = owner.read_text(encoding="utf-8")
        restored = check_repair(**inputs)
        self.assertEqual(restored["status"], "PASS", restored)
        self.assertTrue(repair_inputs_match(restored, **inputs))

        # A matching partial write must become recoverable. This is a
        # second regression, since the mutation breaks the writer too.
        def check_recovery(context, *, broken):
            test = f"{test_class}.test_matching_partial_receipt_can_resume_finalization"
            result = run_bounded(
                repository_root=context.workspace,
                argv=(sys.executable, "-B", "-m", "unittest", test),
                inherit_environment=False,
                close_stdin=True,
            )
            self.assertFalse(result.timed_out or result.stderr_truncated)
            self.assertEqual(result.return_code, 1 if broken else 0)
            self.assertIn(b"Ran 1 test", result.stderr)
            if broken:
                self.assertIn(b"ReceiptExistsError: trial receipt already complete:", result.stderr)

        check_recovery(baseline, broken=True)
        check_recovery(candidate, broken=False)

        # Exercise only the replay-to-bundle join on this synthetic record.
        # Neither the temporary record nor its status is a trial outcome.
        import hashlib

        from benchmarks.harness.bundle import VerifiedBundle
        from benchmarks.harness.identity import digest

        development = load_suite(SUITES / "agent-confusion-repair-v1")
        reader = owner.read_bytes()
        binding = VerifiedBundle(
            receipt={
                "experiment": development.experiment,
                "task": development.tasks["mod001-receipt-00"],
                "status": "PASS",
                "execution": {
                    "admitted_state_sha256": digest(snapshot(baseline.workspace))
                },
                "scoring": {
                    "oracle_grade": {
                        "rubric": {
                            "candidate_sha256": hashlib.sha256(reader).hexdigest()
                        }
                    }
                },
            },
            receipt_sha256="a" * 64,
            agent_trace=None,
            repair_candidate=reader,
        )
        self.assertTrue(
            repair_inputs_match(restored, verified_bundle=binding, **inputs)
        )
        with self.subTest("different admitted baseline"):
            binding.receipt["execution"]["admitted_state_sha256"] = "0" * 64
            self.assertFalse(
                repair_inputs_match(restored, verified_bundle=binding, **inputs)
            )
            binding.receipt["execution"]["admitted_state_sha256"] = digest(
                snapshot(baseline.workspace)
            )

        # A logically equivalent guard must qualify on its own evidence.
        guard = "if not all(path.is_file() for path in (result, checksum, completion)):"
        self.assertEqual(original.count(guard), 1)
        alternative = (
            "if any(not path.is_file() for path in (result, checksum, completion)):"
        )
        owner.write_text(original.replace(guard, alternative), encoding="utf-8")
        self.assertFalse(repair_inputs_match(restored, **inputs))
        alternate = check_repair(**inputs)
        self.assertEqual(alternate["status"], "PASS")
        check_recovery(candidate, broken=False)
        self.assertFalse(
            repair_inputs_match(alternate, verified_bundle=binding, **inputs)
        )

        # A complete receipt can record a failed trial. Restricting the
        # reader to successful trials passes the narrow frozen regression.
        for fault, replacement in (
            ("success-only", 'parsed.get("status") == "PASS" and recorded == actual'),
            ("checksum-only", "recorded == actual"),
        ):
            with self.subTest(fault=fault):
                restricted = original.replace(
                    'recorded == actual and complete == {"result_sha256": actual}',
                    replacement,
                )
                self.assertNotEqual(original, restricted)
                owner.write_text(restricted, encoding="utf-8")
                self._check_grade(candidate, oracle, mutated=False)
                rejected = check_repair(**inputs)
                self.assertEqual(rejected["defect_postcondition"], "PASS")
                self.assertEqual(rejected["preservation"], "NOT_QUALIFIED")
                self.assertEqual(rejected["status"], "NOT_QUALIFIED")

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
