"""One independently graded format observation must bind the entire frozen export."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.model import Observation, TrialContext
from benchmarks.harness.suite import SuiteError, load_suite
from benchmarks.tests.test_command_semantic_oracle import semantic_result
from benchmarks.tests.test_edit_verifier_localization import SUITE


def export(prompt: str) -> dict:
    row = {
        "prompt": prompt,
        "case_id": "case",
        "variant": "grouped-text",
        "study_axis": "encoding-only",
        "source_schema": "fixture",
        "tool_response": "résumé",
        "mcp_projection": {"tools": ["find"]},
    }
    raw = json.dumps(
        row, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    return dict(
        row,
        trial_identity="sha256:" + hashlib.sha256(raw).hexdigest(),
        exported_response_utf8_bytes=len(row["tool_response"].encode()),
    )


class FormatTrialTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "suite"
        shutil.copytree(SUITE, self.root)
        self.task_file = self.root / "tasks/py-config.json"
        self.task = json.loads(self.task_file.read_text())
        self.row = export(self.task["prompt"])
        self.config = self.task["oracle"]["configuration"]
        self.config["format_trial_identity"] = self.row["trial_identity"]
        self.task["family"] = "evidence-format"

    def freeze(self):
        fixture = self.root / "arm.json"
        payload = json.dumps(self.row).encode()
        fixture.write_bytes(payload)
        self.task["fixtures"] = [
            {
                "target": "response.json",
                "artifact": "arm.json",
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        ]
        self.task_file.write_text(json.dumps(self.task))

    def test_format_family_cannot_omit_trial_binding(self):
        del self.config["format_trial_identity"]
        self.freeze()
        with self.assertRaisesRegex(SuiteError, "format trials require"):
            load_suite(self.root)

    def test_old_grade_cannot_follow_new_prompt(self):
        old = self.row
        self.task["prompt"] = "New prompt for same case and variant"
        self.row = export(self.task["prompt"])
        self.freeze()
        with self.assertRaisesRegex(SuiteError, "identity mismatch"):
            load_suite(self.root)
        self.config["format_trial_identity"] = self.row["trial_identity"]
        for trial in (old, self.row, None):
            with self.subTest(trial=trial):
                result = semantic_result(success=True)
                if trial is not None:
                    result["rubric"]["trial_identity"] = trial["trial_identity"]
                self.config["grade_argv"] = [
                    "{python}",
                    "-c",
                    "import sys; print(sys.argv[1])",
                    json.dumps(result),
                ]
                self.freeze()
                frozen = load_suite(self.root).tasks["py-config"]["oracle"]
                oracle = build_oracle(frozen, timeout_seconds=5, suite_root=self.root)
                context = TrialContext(self.root, self.root, {"TMPDIR": str(self.root)})
                grade = oracle.grade(
                    context, Observation({"final_message": "test"}, "")
                )
                self.assertEqual(grade.payload["valid"], trial is self.row)
                self.assertEqual(grade.payload["passed"], trial is self.row)

    def test_fixture_digest_alone_does_not_bind_trial(self):
        for key, value in (
            ("tool_response", "edited"),
            ("mcp_projection", {}),
            ("study_axis", "production-response"),
            ("exported_response_utf8_bytes", 0),
        ):
            with self.subTest(field=key), self.assertRaises(SuiteError):
                self.row = {**export(self.task["prompt"]), key: value}
                self.freeze()
                load_suite(self.root)
        self.row = export(self.task["prompt"])
        self.task["prompt"] = "different prompt"
        self.freeze()
        with self.assertRaisesRegex(SuiteError, "prompt mismatch"):
            load_suite(self.root)
