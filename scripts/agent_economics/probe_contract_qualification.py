"""Model-free provider and portable probe contract controls."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .probe_contract import validate_probe_contract
from .refactor_focus_workflow import refactor_focus_audit


def provider(root: Path, packet: dict, *, extra: str = "") -> Path:
    executable = root / "fixture-provider"
    executable.write_text(
        f"#!{sys.executable}\nimport json, sys\nfrom pathlib import Path\n"
        "Path('argv.json').write_text(json.dumps(sys.argv[1:]))\n"
        + extra
        + "\n"
        + f"print({json.dumps(packet)!r})\n",
        encoding="utf-8",
    )
    executable.chmod(0o755)
    return executable


def navigation_packet(scope: str = "pkg", revision: str = "a") -> dict:
    identity = "sha256:" + revision * 64

    def target(file: str, span: int, length: int, tests: list[str]):
        return {
            "target": f"{scope}/{file}.py::f",
            "source_identity": identity,
            "span_lines": span,
            "file": {"lines": length},
            "lines": [1, span],
            "coverage": {"caller_reference_bound_complete": False},
            "dimensions": {"verifier_file_count": len(tests)},
            "verification_paths": tests,
            "verification_paths_omitted": 0,
        }

    return {
        "schema": "hashmarks.navigation-profile.v1",
        "provider": "hashmarks",
        "execution_effect": "none",
        "negative_evidence_admissible": False,
        "provider_version": "fixture",
        "provider_implementation_identity": identity,
        "repository_identity": identity,
        "measurement_configuration_identity": identity,
        "evidence_identity": identity,
        "bounds": {"max_depth": 1},
        "freshness": {"state": "current", "stale": None, "generation": 2},
        "selection": {
            "basis": "longest-indexed-callables",
            "path": scope,
            "limit": 2,
            "selected_count": 2,
            "eligible_count": 3,
            "omitted_count": 1,
        },
        "targets": [
            target("a", 100, 1000, ["tests/test_a.py"]),
            target("b", 50, 1200, []),
        ],
    }


def navigation_provider(root: Path, **options) -> Path:
    return provider(root, navigation_packet(**options))


class ProbeContractTests(unittest.TestCase):
    def audit(self, root, **kwargs):
        return refactor_focus_audit(
            repository_root=root,
            source_root=Path("pkg"),
            hashmarks_executable=str(navigation_provider(root)),
            state_dir=Path(".state"),
            **kwargs,
        )

    def test_portable_identity_and_scope(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            first = self.audit(Path(a))
            other = self.audit(Path(b))
            limited = self.audit(Path(b), top_n=1)
        self.assertEqual(validate_probe_contract(first), [])
        self.assertEqual(first["repository"], other["repository"])
        self.assertEqual(first["configuration"], other["configuration"])
        self.assertEqual(first["candidates"], other["candidates"])
        self.assertNotEqual(first["configuration"], limited["configuration"])
        self.assertEqual(first["candidates"][:1], limited["candidates"])
        self.assertNotIn(a, json.dumps(first))

    def test_validator_rejects_malformed_reports(self):
        with tempfile.TemporaryDirectory() as raw:
            report = self.audit(Path(raw))
        mutations = [
            lambda row: row["schema"].update(version="unknown"),
            lambda row: row["repository"].update(root="/tmp/not-portable"),
            lambda row: row["repository"].update(identity=None),
            lambda row: row["configuration"]["values"].update(top_n=900),
            lambda row: row["candidates"][0]["facts"].update(risk_score=99),
            lambda row: row.pop("uncertainty"),
        ]
        for change in mutations:
            copy_row = copy.deepcopy(report)
            change(copy_row)
            self.assertTrue(validate_probe_contract(copy_row))

    def test_unknown_identity_only_in_new_revision(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            with patch(
                f"{__package__}.focus_evidence.resolve_executable",
                side_effect=ValueError("unavailable"),
            ):
                report = self.audit(root)
        self.assertEqual(report["evidence"]["status"], "INCOMPLETE")
        self.assertIsNone(report["repository"]["identity"])
        self.assertEqual(validate_probe_contract(report), [])
        report["schema"]["version"] = "1.0"
        self.assertTrue(validate_probe_contract(report))


if __name__ == "__main__":
    unittest.main()
