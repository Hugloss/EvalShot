"""Model-free repair qualification regressions."""

import os
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from benchmarks.harness.workspace import WorkspaceError
from benchmarks.repair_qualification import (
    RepairChecks,
    check_repair,
    repair_inputs_match,
)
from scripts.agent_economics.bounded_process import ProcessLimits


class RepairQualificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.before = Path(self.temp.name) / "before"
        self.after = Path(self.temp.name) / "after"
        self.before.mkdir()
        self.after.mkdir()

    def write(self, before, after):
        for target, code in [(self.before, before), (self.after, after)]:
            (target / "logic.py").write_text(code, encoding="utf8")
            (target / "test_defect.py").write_text(
                "from logic import identity\nassert identity({'manifest': 'correct', 'artifact': 'wrong.zip'}) == 'correct'\n",
                encoding="utf8",
            )
            (target / "test_preservation.py").write_text(
                "from logic import identity\nassert identity({'manifest': 'same', 'artifact': 'same.zip'}) == 'same'\n",
                encoding="utf8",
            )

    def checks(self):
        return RepairChecks(
            (sys.executable, "-B", "test_defect.py"),
            ((sys.executable, "-B", "test_preservation.py"),),
            allowed_change_globs=("logic.py",),
            failure_stderr="AssertionError",
        )

    def test_behavioral_repair_passes_without_claiming_semantic_proof(self):
        self.write(
            "def identity(x): return x['artifact'].split('.')[0]\n",
            "def identity(x): return x['manifest']\n",
        )
        result = check_repair(
            before=self.before, after=self.after, checks=self.checks()
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["semantic_root_cause"], "NOT_ADJUDICATED")

    def test_no_defect_baseline_cannot_qualify(self):
        self.write(
            "def identity(x): return x['manifest']\n",
            "def identity(x): return x['manifest']\n",
        )
        self.assertEqual(
            check_repair(before=self.before, after=self.after, checks=self.checks())[
                "status"
            ],
            "NOT_QUALIFIED",
        )

    def test_preservation_regression_blocks_repair(self):
        self.write(
            "def identity(x): return x['artifact'].split('.')[0]\n",
            "def identity(x): return 'correct'\n",
        )
        self.assertEqual(
            check_repair(before=self.before, after=self.after, checks=self.checks())[
                "status"
            ],
            "NOT_QUALIFIED",
        )

    def repaired_inputs(self):
        self.write(
            "def identity(x): return x['artifact'].split('.')[0]\n",
            "def identity(x): return x['manifest']\n",
        )
        return {"before": self.before, "after": self.after, "checks": self.checks()}

    def test_infrastructure_and_unrelated_failures_are_not_the_defect(self):
        for fault in ("missing", "exit-two", "unrelated", "embedded"):
            with self.subTest(fault=fault):
                inputs = self.repaired_inputs()
                script = self.before / "test_defect.py"
                if fault == "missing":
                    script.unlink()
                    # Isolate exit status from the independent edit-scope gate.
                    inputs["checks"] = replace(
                        self.checks(),
                        allowed_change_globs=("logic.py", "test_defect.py"),
                    )
                else:
                    code = {
                        "exit-two": "import sys; print('AssertionError', file=sys.stderr); sys.exit(2)",
                        "unrelated": "raise ImportError('unavailable')",
                        "embedded": "raise RuntimeError('AssertionError')",
                    }[fault]
                    (self.before / "logic.py").write_text(code, encoding="utf-8")
                result = check_repair(**inputs)
                self.assertEqual(
                    result["before"]["return_code"],
                    2 if fault in ("missing", "exit-two") else 1,
                )
                self.assertEqual(result["defect_precondition"], "NOT_ESTABLISHED")
                self.assertEqual(result["status"], "NOT_QUALIFIED")

    def test_wrong_owner_and_test_changes_block_execution(self):
        for name in ("decoy.py", "test_defect.py"):
            with self.subTest(name=name):
                inputs = self.repaired_inputs()
                path = self.after / name
                path.write_text("pass\n", encoding="utf-8")
                result = check_repair(**inputs)
                self.assertEqual(result["reason"], "outside-edit-scope")
                self.assertEqual(result["status"], "NOT_QUALIFIED")
                self.assertIsNone(result["before"])
                path.unlink()

    def test_changed_candidate_stops_before_preservation(self):
        inputs = self.repaired_inputs()
        for root in (self.before, self.after):
            with (root / "test_defect.py").open("a", encoding="utf-8") as script:
                script.write(
                    "open('logic.py', 'w').write('def identity(x): return 42')\n"
                )
        result = check_repair(**inputs)
        self.assertEqual(result["after"]["return_code"], 0)
        self.assertEqual(result["reason"], "verification-input-drift")
        self.assertEqual(result["controls"], [])
        self.assertEqual(result["status"], "NOT_QUALIFIED")
        self.assertFalse(repair_inputs_match(result, **inputs))

    def test_last_control_cannot_mutate_the_other_workspace(self):
        inputs = self.repaired_inputs()
        before_path = self.before / "logic.py"
        program = (
            "from pathlib import Path\n"
            "if Path.cwd().name == 'after':\n"
            f"    Path({str(before_path)!r}).write_text('drift')"
        )
        inputs["checks"] = replace(
            self.checks(),
            preservation=self.checks().preservation + ((sys.executable, "-c", program),),
        )
        result = check_repair(**inputs)
        self.assertEqual(result["controls"][-1]["after"]["return_code"], 0)
        self.assertEqual(result["reason"], "verification-input-drift")
        self.assertEqual(result["status"], "NOT_QUALIFIED")

    def test_stale_evidence_binds_both_workspaces_checks_and_limits(self):
        inputs = self.repaired_inputs()
        result = check_repair(**inputs)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(repair_inputs_match(result, **inputs))
        self.assertFalse(repair_inputs_match({}, **inputs))
        self.assertFalse(
            repair_inputs_match(
                result, **inputs, limits=ProcessLimits(timeout_seconds=20)
            )
        )
        for changed in (
            replace(self.checks(), failure_stderr="different diagnostic"),
            replace(self.checks(), allowed_change_globs=("*.py",)),
            replace(self.checks(), preservation=((sys.executable, "-V"),)),
        ):
            self.assertFalse(repair_inputs_match(result, **dict(inputs, checks=changed)))
        for root in (self.before, self.after):
            with self.subTest(root=root.name):
                path = root / "logic.py"
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                self.assertFalse(repair_inputs_match(result, **inputs))
                path.write_bytes(original)

    @unittest.skipUnless(os.name == "posix", "requires POSIX file modes")
    def test_mode_change_invalidates_evidence_and_unrelated_chmod_blocks_execution(
        self,
    ):
        inputs = self.repaired_inputs()
        result = check_repair(**inputs)
        script = self.after / "test_defect.py"
        script.chmod(script.stat().st_mode ^ 0o100)
        self.assertFalse(repair_inputs_match(result, **inputs))
        self.assertEqual(check_repair(**inputs)["reason"], "outside-edit-scope")

    @unittest.skipUnless(os.name == "posix", "requires symlinks")
    def test_indirect_candidate_is_not_a_regular_file_snapshot(self):
        inputs = self.repaired_inputs()
        owner = self.after / "logic.py"
        owner.unlink()
        owner.symlink_to(self.before / "logic.py")
        with self.assertRaises(WorkspaceError):
            check_repair(**inputs)

    def test_truncated_diagnostic_cannot_qualify(self):
        result = check_repair(
            **self.repaired_inputs(), limits=ProcessLimits(max_stderr_bytes=4)
        )
        self.assertTrue(result["before"]["stderr_truncated"])
        self.assertEqual(result["status"], "NOT_QUALIFIED")

    def test_nested_workspace_rejected(self):
        nested = self.before / "nested"
        nested.mkdir()
        for old, new in ((nested, self.before), (self.before, nested)):
            with self.assertRaisesRegex(ValueError, "disjoint"):
                check_repair(before=old, after=new, checks=self.checks())

    def test_same_workspace_rejected(self):
        with self.assertRaises(ValueError):
            check_repair(before=self.before, after=self.before, checks=self.checks())

    def test_missing_controls_rejected(self):
        with self.assertRaises(ValueError):
            check_repair(
                before=self.before,
                after=self.after,
                checks=replace(self.checks(), preservation=()),
            )


if __name__ == "__main__":
    unittest.main()
