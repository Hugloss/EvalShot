"""Model-free controls for provider-scoped file thresholds."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .__main__ import main
from .probe_contract_qualification import navigation_packet, provider
from .refactor_focus_workflow import refactor_focus_audit


class RefactorFocusTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def audit(self, packet, **options):
        return refactor_focus_audit(
            repository_root=self.root,
            source_root=Path("pkg"),
            hashmarks_executable=str(provider(self.root, packet)),
            state_dir=Path("state"),
            **options,
        )

    def test_file_threshold_and_preview(self):
        packet = navigation_packet()
        packet["targets"][0]["verification_paths_omitted"] = 1
        packet["targets"][0]["dimensions"]["verifier_file_count"] = 2
        with patch("ast.parse", side_effect=AssertionError("local parsing")):
            result = self.audit(packet, top_n=1, limit=2)
        self.assertEqual(result["evidence"]["packet"], packet)
        (row,) = result["candidates"]
        self.assertEqual(row["target"], "pkg/a.py")
        self.assertIsNone(row["facts"]["confirmed_tests"])
        self.assertEqual(row["derived"]["long_sampled_callables"], ["pkg/a.py::f"])
        self.assertEqual(row["uncertainty"][0]["code"], "bounded_verification")
        self.assertEqual(
            result["deferred_evidence"], [{"target": "pkg/b.py", "reason": "top_n"}]
        )
        self.assertEqual(
            self.audit(packet, file_line_threshold=1100)["candidates"][0]["target"],
            "pkg/b.py",
        )

    def test_unknown_file_length_defers_candidate(self):
        packet = navigation_packet()
        packet["targets"][0]["file"]["lines"] = None
        result = self.audit(packet)
        self.assertEqual(
            result["deferred_evidence"][0]["reason"], "file_lines_unavailable"
        )
        self.assertFalse(result["interpretation"]["negative_evidence_admissible"])

    def test_stale_mismatched_truncated_or_malformed(self):
        packet = navigation_packet()
        packet["freshness"]["state"] = "stale"
        stale = self.audit(packet)
        self.assertEqual(stale["evidence"]["packet"], packet)
        self.assertEqual(stale["evidence"]["status"], "INCOMPLETE")
        self.assertEqual(stale["candidates"], [])
        malformed = navigation_packet()
        malformed["targets"][0]["target"] = "other/x.py::f"
        for report in [
            self.audit(navigation_packet("wrong")),
            self.audit(malformed),
            self.audit(navigation_packet(), limit=1),
            self.audit(navigation_packet(), max_output_bytes=50),
        ]:
            self.assertEqual(report["candidates"], [])
            self.assertNotEqual(report["evidence"]["status"], "OBSERVED")

    def test_conflicting_file_metrics_and_unknown_freshness(self):
        packet = navigation_packet()
        packet["targets"][1]["target"] = "pkg/a.py::g"
        self.assertEqual(self.audit(packet)["evidence"]["status"], "INVALID")
        packet["targets"][1]["file"]["lines"] = 1000
        packet["freshness"]["state"] = "unknown"
        result = self.audit(packet)
        self.assertEqual([row["target"] for row in result["candidates"]], ["pkg/a.py"])
        self.assertIn(
            "unknown_freshness", [row["code"] for row in result["uncertainty"]]
        )

    def test_cli_and_retired_options(self):
        args = [
            "refactor-focus",
            "--repository-root",
            str(self.root),
            "--source-root",
            "pkg",
            "--hashmarks-executable",
            str(provider(self.root, navigation_packet())),
            "--state-dir",
            "state",
            "--artifact",
            "report.json",
            "--quiet",
        ]
        main(args)
        result = json.loads((self.root / "report.json").read_text())
        self.assertEqual(result["evidence"]["status"], "OBSERVED")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main([*args, "--discovery-mode", "git"])


if __name__ == "__main__":
    unittest.main()
