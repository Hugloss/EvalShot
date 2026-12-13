from __future__ import annotations

import contextlib
import importlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .__main__ import main as package_main
from .capabilities import capabilities
from .change_impact_cli import main as retired_main
from .repair_packet import build_repair_packet


class ChangeImpactRetirementTests(unittest.TestCase):
    def invoke_without_repository_work(
        self, main, args: list[str], expected_code: int
    ) -> tuple[str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
            contextlib.ExitStack() as stack,
        ):
            for operation in (
                "ast.parse",
                "builtins.open",
                "pathlib.Path.open",
                "pathlib.Path.read_bytes",
                "pathlib.Path.read_text",
                "pathlib.Path.write_bytes",
                "pathlib.Path.write_text",
                "pathlib.Path.mkdir",
                "os.scandir",
                "subprocess.Popen",
                "os.system",
            ):
                stack.enter_context(
                    patch(operation, side_effect=AssertionError(operation))
                )
            with self.assertRaises(SystemExit) as exited:
                main(args)
        self.assertEqual(exited.exception.code, expected_code)
        return stdout.getvalue(), stderr.getvalue()

    def test_old_invocations_fail_with_migration_without_repository_work(self):
        legacy = [
            "--repository-root", "/unavailable-repository",
            "--source-root", "src/pkg",
            "--changed-path", "src/pkg/foo.py",
            "--artifact-path", "/unwritable-artifact/change-impact.json",
            "--discovery-mode", "filesystem",
            "--impact-max-depth", "3",
            "--impact-max-sources", "100",
        ]
        for main, args in (
            (retired_main, legacy),
            (package_main, ["change-impact", *legacy]),
        ):
            with self.subTest(entrypoint=main.__module__):
                stdout, stderr = self.invoke_without_repository_work(main, args, 2)
                self.assertEqual(stdout, "")
                self.assertIn("has been retired", stderr)
                self.assertIn("hashmarks --workspace /repo", stderr)
                self.assertIn("--changed src/pkg/foo.py", stderr)
                self.assertIn("does not reproduce", stderr)

    def test_no_arguments_still_fail_as_retired(self):
        for main, args in (
            (retired_main, []),
            (package_main, ["change-impact"]),
        ):
            with self.subTest(entrypoint=main.__module__):
                _, stderr = self.invoke_without_repository_work(main, args, 2)
                self.assertIn("has been retired", stderr)

    def test_help_succeeds_without_repository_work(self):
        for main, args in (
            (retired_main, ["--help"]),
            (retired_main, ["-h"]),
            (package_main, ["change-impact", "--help"]),
            (package_main, ["help", "change-impact"]),
        ):
            with self.subTest(entrypoint=main.__module__, args=args):
                stdout, stderr = self.invoke_without_repository_work(main, args, 0)
                self.assertEqual(stderr, "")
                self.assertIn("Retired P8 change-impact", stdout)
                self.assertIn("--impact-limit 100", stdout)

    def test_removed_source_module_and_lazy_api_are_unavailable(self):
        package = importlib.import_module(__package__)
        self.assertFalse(hasattr(package, "change_impact_audit"))
        with self.assertRaises(ModuleNotFoundError) as missing:
            importlib.import_module(f"{__package__}.change_impact")
        self.assertEqual(missing.exception.name, f"{__package__}.change_impact")

    def test_capabilities_no_longer_offer_the_retired_probe(self):
        with tempfile.TemporaryDirectory() as raw:
            payload = capabilities(repository_root=Path(raw) / "absent")
        self.assertNotIn(
            "change-impact", payload["capabilities"]["probes"]["available"]
        )
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            package_main(["--help"])
        self.assertIn("RETIRED COMMANDS", stdout.getvalue())
        self.assertIn("show Hashmarks migration guidance", stdout.getvalue())

    def test_historical_repair_packet_input_is_preserved(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            artifact = root / "retained-impact.json"
            facts = {"impact_depth": 1, "module_chain": ["pkg.a", "pkg.b"]}
            for schema_name in ("agent-economics-change-impact", "change-impact"):
                with self.subTest(schema=schema_name):
                    retained = {
                        "schema": {"name": schema_name, "version": 1},
                        "repository": {"identity": "retained-source-identity"},
                        "candidates": [{"target": "src/pkg/b.py", "facts": facts}],
                    }
                    artifact.write_text(json.dumps(retained), encoding="utf-8")
                    packet = build_repair_packet(
                        repository_root=root,
                        command_result={"classification": "COMMAND_FAILED"},
                        probe_artifacts=[artifact],
                    )
                    observed = packet["probe_evidence"][0]
                    self.assertEqual(observed["schema"], retained["schema"])
                    self.assertEqual(
                        observed["repository_identity"], "retained-source-identity"
                    )
                    self.assertEqual(observed["candidates"][0]["facts"], facts)


if __name__ == "__main__":
    unittest.main()
