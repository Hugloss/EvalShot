"""Verify changed-path transport, stage selection and absence of local interpretation."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .__main__ import main
from .probe_contract import validate_probe_contract
from .probe_contract_qualification import provider
from .test_focus import GateSpec, test_focus_audit

SOURCE = "pkg/core.py"
GENUINE = "tests/test_import.py"
SHADOW = "tests/test_labels.py"


def sources(root: Path) -> None:
    (root / "pkg").mkdir()
    (root / "tests").mkdir()
    (root / "pkg/__init__.py").write_text("")
    (root / SOURCE).write_text("def answer():\n    return 17\n")
    (root / GENUINE).write_text(
        "from pkg.core import answer\n\ndef test_answer():\n    assert answer() == 17\n"
    )
    (root / SHADOW).write_text(
        "def import_module(name):\n    return name\n\ndef test_labels():\n"
        "    assert import_module('pkg.core') == 'pkg.core'\n"
    )


def impact() -> dict:
    return {
        "schema": "hashmarks.task-change-impact.v1",
        "generation": 1,
        "authority": "advisory",
        "owner": "external",
        "completeness": "not-claimed",
        "bounds": {"depth": 3, "per_surface": 8},
        "changed": [{"path": SOURCE, "state": "indexed", "roles": ["implementation"]}],
        "changed_evidence": {"complete": True, "reported": 1, "accounted_for": 1},
        "surfaces": {
            "verification": [{"path": GENUINE, "via": "reverse-impact", "depth": 1}]
        },
    }


def qualify_live(hashmarks_executable: str) -> None:
    """Optional integration check against a deliberately selected installation."""
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw) / "fixture"
        root.mkdir()
        sources(root)
        for args in (("init", "-q"), ("add", "pkg", "tests")):
            subprocess.run(["git", *args], cwd=root, check=True, timeout=10)
        report = test_focus_audit(
            repository_root=root,
            changed_paths=[SOURCE],
            hashmarks_executable=hashmarks_executable,
            state_dir=Path(raw) / "state",
        )
        paths = {row["path"] for row in report["verification_suggestions"]}
        assert report["evidence"]["status"] == "OBSERVED", report["uncertainty"]
        assert GENUINE in paths and SHADOW not in paths, paths
        print(
            "PASS  Hashmarks selected the imported test and excluded the shadowed call."
        )


class TestFocusTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        sources(self.root)

    def audit(self, packet, *, paths=(SOURCE,), extra="", **options):
        return test_focus_audit(
            repository_root=self.root,
            changed_paths=paths,
            hashmarks_executable=str(provider(self.root, packet, extra=extra)),
            state_dir=Path(".state"),
            **options,
        )

    def test_only_provider_evidence_routed_to_stages(self):
        with patch("ast.parse", side_effect=AssertionError("local parsing")):
            result = self.audit(
                impact(), task="--help", gates=[GateSpec("all", "exit 1")]
            )
        self.assertEqual(validate_probe_contract(result), [])
        self.assertEqual(result["evidence"]["packet"], impact())
        self.assertIsNone(result["repository"]["identity"])
        self.assertNotIn(SHADOW, json.dumps(result))
        direct, gate = result["verification_suggestions"]
        self.assertEqual((direct["stage"], direct["path"]), ("direct", GENUINE))
        self.assertEqual(gate["stage"], "broader_gate")
        self.assertFalse(result["interpretation"]["gates_executed"])
        self.assertEqual(
            json.loads((self.root / "argv.json").read_text()),
            [
                "--workspace",
                ".",
                "--state-dir",
                str(self.root / ".state"),
                "change-impact",
                f"--changed={SOURCE}",
                "--",
                "--help",
            ],
        )

    def test_missing_and_empty_evidence_cannot_recover_test_imports(self):
        for state in ("missing", "excluded", "indexed"):
            packet = impact()
            packet["surfaces"] = {}
            packet["changed"][0]["state"] = state
            report = self.audit(packet)
            self.assertEqual(report["verification_suggestions"], [])
            self.assertFalse(report["interpretation"]["negative_evidence_admissible"])
            self.assertIn(
                "unresolved_verification",
                [row["code"] for row in report["uncertainty"]],
            )

    def test_change_set_bound_and_stage_limits(self):
        packet = impact()
        packet["changed"].append(
            {"path": "tests/test_x.py", "state": "indexed", "roles": ["verification"]}
        )
        packet["changed_evidence"].update(reported=2, accounted_for=2)
        packet["surfaces"]["verification"].append(
            {"path": "tests/test_y.py", "via": "reverse-impact", "depth": 2}
        )
        report = self.audit(
            packet,
            paths=(SOURCE, "tests/test_x.py"),
            max_tests_per_stage=1,
            impact_max_depth=3,
            impact_limit=8,
        )
        self.assertEqual(
            [row["stage"] for row in report["verification_suggestions"]],
            ["direct", "affected"],
        )
        self.assertEqual(report["deferred_evidence"][0]["path"], GENUINE)
        self.assertEqual(report["candidates"][0]["verification_suggestions"], [])
        self.assertEqual(report["interpretation"]["verification_scope"], "change-set")

    def test_invalid_or_incomplete_cannot_activate_a_fallback(self):
        for packet in (
            {"schema": "unknown"},
            {**impact(), "changed": []},
            {**impact(), "bounds": []},
            {**impact(), "surfaces": {"verification": ["unknown"]}},
        ):
            report = self.audit(packet)
            self.assertEqual(report["evidence"]["status"], "INVALID")
            self.assertEqual(report["verification_suggestions"], [])
        for extra in ("raise SystemExit(4)", "print('x'*5000)"):
            report = self.audit(impact(), extra=extra, max_output_bytes=1000)
            self.assertEqual(report["evidence"]["status"], "INCOMPLETE")
            self.assertEqual(report["verification_suggestions"], [])
        self.assertEqual(
            self.audit(impact(), impact_limit=1)["evidence"]["status"], "INVALID"
        )

    def test_cli_and_migration(self):
        (self.root / "changes.txt").write_text(SOURCE + "\n")
        main(
            [
                "test-focus",
                "--repository-root",
                str(self.root),
                "--changed-paths-file",
                "changes.txt",
                "--hashmarks-executable",
                str(provider(self.root, impact())),
                "--state-dir",
                ".state",
                "--artifact-path",
                "report.json",
                "--quiet",
            ]
        )
        result = json.loads((self.root / "report.json").read_text())
        self.assertEqual(result["verification_suggestions"][0]["path"], GENUINE)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            main(["test-focus", "--source-root", "pkg"])
        self.assertIn("scanner was retired", err.getvalue())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--hashmarks-executable")
    args, remaining = parser.parse_known_args()
    if args.hashmarks_executable:
        qualify_live(args.hashmarks_executable)
    unittest.main(argv=[__name__, *remaining])
