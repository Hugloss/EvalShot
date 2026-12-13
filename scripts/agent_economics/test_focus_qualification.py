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
        (root / "pkg/a.py").write_text("def low(): return 17\n")
        (root / "pkg/b.py").write_text(
            "from pkg.a import low\ndef high(): return low()+1\n"
        )
        (root / "pkg/c.py").write_text(
            "from pkg.a import low\ndef other(): return low()+2\n"
        )
        (root / "tests/test_b.py").write_text(
            "from pkg.b import high\ndef test_high(): assert high()==18\n"
        )
        (root / "tests/test_a.py").write_text(
            "from pkg.c import other\ndef test_other(): assert other()==19\n"
        )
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

        for changed in (["pkg/a.py", "pkg/b.py"], ["pkg/b.py", "pkg/a.py"]):
            observed = test_focus_audit(
                repository_root=root,
                changed_paths=changed,
                hashmarks_executable=hashmarks_executable,
                state_dir=Path(raw) / "state",
                max_tests_per_stage=1,
            )
            assert observed["evidence"]["status"] == "OBSERVED", observed["uncertainty"]
            assert [
                (item["path"], item["stage"])
                for item in observed["verification_suggestions"]
            ] == [("tests/test_b.py", "direct"), ("tests/test_a.py", "affected")], (
                observed["evidence"]["packet"]
            )
        print(
            "PASS  Multi-file impact preserved the direct suggestion under the stage limit."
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

    def test_task_owner_and_reverse_depths_survive_staging(self):
        for owner_depth, reverse_depth, stage in [
            (2, 1, "direct"),
            (1, 2, "affected"),
            (1, None, "affected"),
        ]:
            packet = impact()
            route = packet["surfaces"]["verification"][0]
            route.update(via="task-owner-path", relation="imports", depth=owner_depth)
            if reverse_depth is not None:
                route["reverse_depth"] = reverse_depth
            with self.subTest(route=route):
                report = self.audit(packet)
                self.assertEqual(report["evidence"]["packet"], packet)
                (item,) = report["verification_suggestions"]
                self.assertEqual(item["stage"], stage)
                self.assertEqual(item["impact_depth"], owner_depth)
                self.assertEqual(item.get("reverse_depth"), reverse_depth)
                self.assertEqual(item["reason"], "task-owner-path")

    def test_invalid_coexisting_routes_are_not_direct_evidence(self):
        for via, depth in (
            ("task-owner-path", -1),
            ("task-owner-path", 0),
            ("task-owner-path", True),
            ("task-owner-path", None),
            ("reverse-impact", 2),
            ("task-selected-verification", 1),
        ):
            packet = impact()
            packet["surfaces"]["verification"][0].update(via=via, reverse_depth=depth)
            with self.subTest(via=via, reverse_depth=depth):
                report = self.audit(packet)
                self.assertEqual(report["evidence"]["status"], "INVALID")
                self.assertEqual(report["verification_suggestions"], [])

    def test_literal_change_file_matches_repeatable_options(self):
        paths = [
            "#case/tests/test_extra.py",
            " source.py ",
            "pkg/åäö.py",
            "pkg/has\u2028separator.py",
        ]
        (self.root / "changes.txt").write_bytes(
            ("\r\n".join(paths) + "\r\n\r\n").encode()
        )
        packet = impact()
        packet["changed"] = [
            {"path": item, "state": "indexed", "roles": ["verification"]}
            for item in paths
        ]
        packet["changed_evidence"].update(reported=len(paths), accounted_for=len(paths))
        packet["surfaces"] = {}
        args = [
            "test-focus",
            "--repository-root",
            str(self.root),
            "--hashmarks-executable",
            str(provider(self.root, packet)),
            "--state-dir",
            "state",
            "--artifact",
            "result.json",
            "--quiet",
        ]
        for options in (
            ["--changed-paths-file", "changes.txt"],
            [f"--changed-path={path}" for path in paths],
        ):
            with self.subTest(options=options):
                main([*args, *options])
                report = json.loads((self.root / "result.json").read_text())
                self.assertEqual(
                    report["configuration"]["values"]["changed_paths"], sorted(paths)
                )
                self.assertEqual(
                    [row["path"] for row in report["verification_suggestions"]], paths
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
