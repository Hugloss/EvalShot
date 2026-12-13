"""Check investigation ranking, provider scope and optional bounded history."""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .__main__ import main
from .hotspot_focus import HotspotFocusError, hotspot_focus_audit
from .probe_contract_qualification import (
    navigation_packet,
    navigation_provider,
    provider,
)


class HotspotFocusTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.provider = navigation_provider(self.root)

    def audit(self, **options):
        return hotspot_focus_audit(
            repository_root=self.root,
            source_root=Path("pkg"),
            hashmarks_executable=str(self.provider),
            state_dir=Path("state"),
            **options,
        )

    def test_history_unavailable_unknown_and_projection_bounded(self):
        result = self.audit(top_n=1)
        self.assertFalse(result["evidence"]["history"]["available"])
        (candidate,) = result["candidates"]
        self.assertIsNone(candidate["facts"]["churn_commits"])
        self.assertIsNone(candidate["facts"]["confirmed_tests"])
        self.assertEqual(candidate["target"], "pkg/a.py")
        self.assertEqual(result["deferred_evidence"][0]["target"], "pkg/b.py")
        self.assertEqual(
            self.audit(ranking_dimensions=("source_lines",))["candidates"][0]["target"],
            "pkg/b.py",
        )
        with self.assertRaises(HotspotFocusError):
            self.audit(history_policy="required")

    def test_git_churn_can_prioritize_a_shorter_sample(self):
        (self.root / "pkg").mkdir()
        (self.root / "pkg/b.py").write_text("value = 1\n")
        for args in (
            ("init", "-q"),
            ("add", "pkg"),
            (
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "commit",
                "-qm",
                "fixture",
            ),
        ):
            subprocess.run(["git", *args], cwd=self.root, check=True, timeout=10)
        result = self.audit(history_policy="required")
        first = result["candidates"][0]
        self.assertEqual(first["target"], "pkg/b.py")
        self.assertEqual(first["facts"]["churn_commits"], 1)
        self.assertNotIn("fixture@example.invalid", json.dumps(result))

    def git(self, *args):
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                *args,
            ],
            cwd=self.root,
            check=True,
            timeout=10,
        )

    def test_nested_workspace_history_uses_the_same_path_origin_as_the_sample(self):
        self.git("init", "-q")
        (self.root / "sub/pkg").mkdir(parents=True)
        (self.root / "pkg").mkdir()
        (self.root / "sub/pkg/a.py").write_text("inner = 1\n")
        for value in (1, 2):
            (self.root / "pkg/a.py").write_text(f"outer = {value}\n")
            self.git("add", "pkg", "sub")
            self.git("commit", "-qm", "change")
        result = hotspot_focus_audit(
            repository_root=self.root / "sub",
            source_root=Path("pkg"),
            hashmarks_executable=str(self.provider),
            state_dir=Path("state"),
            history_policy="required",
            history_max_commits=1,
        )
        self.assertEqual(result["evidence"]["history"]["commits_returned"], 1)
        first = result["candidates"][0]
        self.assertEqual(first["target"], "pkg/a.py")
        self.assertEqual(first["facts"]["churn_additions"], 1)
        self.assertEqual(first["facts"]["churn_deletions"], 0)

    def test_git_quoting_and_literal_path_characters_do_not_change_ranking(self):
        self.git("init", "-q")
        (self.root / "pkg").mkdir()
        packet = navigation_packet()
        names = ["pkg/åäö.py", 'pkg/a"b\twith\nnewline.py']
        for target, name in zip(packet["targets"], names, strict=True):
            target["target"] = f"{name}::f"
            (self.root / name).write_text("x = 1\n")
        self.git("add", "pkg")
        self.git("commit", "-qm", "both")
        (self.root / names[1]).write_text("x = 2\n")
        self.git("add", "pkg")
        self.git("commit", "-qm", "second")
        self.provider = provider(self.root, packet)
        for setting in ("true", "false"):
            self.git("config", "core.quotePath", setting)
            with self.subTest(setting=setting):
                report = self.audit(history_policy="required")
                self.assertEqual(
                    [
                        (row["target"], row["facts"]["churn_commits"])
                        for row in report["candidates"]
                    ],
                    [(names[1], 2), (names[0], 1)],
                )

    def test_no_fallback_or_unavailable_dimensions_as_rankers(self):
        with self.assertRaises(HotspotFocusError):
            self.audit(ranking_dimensions=("fan_in",))
        self.provider.unlink()
        with patch(
            f"{__package__}.hotspot_focus._git_history",
            side_effect=AssertionError("fallback"),
        ):
            report = self.audit()
        self.assertEqual(report["evidence"]["status"], "INCOMPLETE")
        self.assertEqual(report["candidates"], [])

    def test_cli_and_retired_options(self):
        args = [
            "hotspot-focus",
            "--repository-root",
            str(self.root),
            "--source-root",
            str(self.root / "pkg"),
            "--hashmarks-executable",
            str(self.provider),
            "--state-dir",
            "state",
            "--history-policy",
            "disabled",
            "--artifact",
            "report.json",
            "--quiet",
        ]
        main(args)
        result = json.loads((self.root / "report.json").read_text())
        self.assertEqual(result["evidence"]["status"], "OBSERVED")
        self.assertEqual(
            json.loads((self.root / "argv.json").read_text())[-2:],
            ["navigation-profile", "--path=pkg"],
        )
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main([*args, "--package-name", "pkg"])


if __name__ == "__main__":
    unittest.main()
