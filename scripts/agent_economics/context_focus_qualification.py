"""Qualify the context provider handoff without a model or local source scanner."""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import context_focus
from .context_focus import ContextObservationError, observe_hashmarks_context
from .context_focus_cli import build_parser, main
from .doctor import doctor
from .repair_packet import build_repair_packet


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ("git", *args), cwd=root, check=True, capture_output=True, timeout=10,
    )


class ContextProviderTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.root = self.directory / "repo"
        self.root.mkdir()
        (self.root / "module.py").write_text("def answer():\n    return 42\n", encoding="utf-8")
        _git(self.root, "init", "-q")
        _git(self.root, "add", "module.py")
        self.journal = self.directory / "argv.json"
        self.provider = self.directory / "hashmarks-fixture"
        self._provider()

    def _provider(self, extra: str = ""):
        self.provider.write_text(
            "#!" + sys.executable + "\n"
            "import json,sys,time\nfrom pathlib import Path\n"
            "args=sys.argv[1:]\n"
            f"Path({str(self.journal)!r}).write_text(json.dumps(args))\n"
            "task=args[-1]\n"
            "level=args[args.index('--level')+1]\n"
            "budget=int(args[args.index('--budget')+1]) if '--budget' in args else 987\n"
            "packet={'schema':'hashmarks.context-pack.v2','query':task,'budget':budget,"
            "'estimated_tokens':7,'generation':3,'identity_generation':None,"
            "'stale':None,'confidence':'low','abstained':False,'disclosure':level,"
            "'items':[{'path':'module.py','representation':level,"
            "'content':'PROVIDER_SELECTED_CONTENT','estimated_tokens':7}],"
            "'warnings':['provider freshness is unverified'],"
            "'cache':{'result_digest':'provider-owned-digest'}}\n"
            + extra + "\nprint(json.dumps(packet))\n",
            encoding="utf-8",
        )
        self.provider.chmod(0o755)

    def observe(self, **kwargs):
        return observe_hashmarks_context(
            repository_root=self.root, task="answer", hashmarks_executable=str(self.provider),
            state_dir=self.directory / "state", level="outline", **kwargs,
        )

    def args(self, *extra: str) -> list[str]:
        return [
            "--repository-root", str(self.root), "--task", "answer",
            "--hashmarks-executable", str(self.provider),
            "--state-dir", str(self.directory / "state"), "--level", "outline", *extra,
        ]

    def test_native_packet_and_authored_arguments_pass_without_source_analysis(self):
        self._provider("packet['extension']={'ratio':0.125,'records':[1,True,None]}")
        with (
            patch(f"{__package__}.refactor_focus_discovery.discover_repository_roots", side_effect=AssertionError("local discovery")),
            patch("ast.parse", side_effect=AssertionError("local source parser")),
        ):
            observed = self.observe(budget=123, limit=6)
        argv = json.loads(self.journal.read_text())
        self.assertEqual(argv, [
            "--workspace", ".", "--state-dir", str(self.directory / "state"),
            "context", "--level", "outline", "--budget", "123", "--limit", "6", "--", "answer",
        ])
        self.assertEqual(observed["status"], "OBSERVED")
        self.assertEqual(observed["packet"]["budget"], 123)
        self.assertEqual(observed["packet"]["cache"], {"result_digest": "provider-owned-digest"})
        self.assertEqual(observed["packet"]["extension"], {"ratio": 0.125, "records": [1, True, None]})
        self.assertIsNone(observed["packet"]["stale"])
        self.assertEqual(observed["packet"]["warnings"], ["provider freshness is unverified"])
        self.assertEqual(observed["source_observation"]["changed_tracked_paths"], [])
        self.assertEqual(
            observed["source_observation"]["before_identity"],
            observed["source_observation"]["after_identity"],
        )
        self.assertFalse(any(observed["claims"].values()))
        self.assertEqual(observed["process"]["return_code"], 0)
        self.assertEqual(observed["process"]["limits"], {
            "timeout_seconds": 60.0,
            "max_stdout_bytes": 2_000_000,
            "max_stderr_bytes": 100_000,
        })

    def test_unset_budget_and_limit_remain_provider_defaults(self):
        observed = self.observe()
        argv = json.loads(self.journal.read_text())
        self.assertNotIn("--budget", argv)
        self.assertNotIn("--limit", argv)
        self.assertIsNone(observed["request"]["budget"])
        self.assertIsNone(observed["request"]["limit"])
        self.assertEqual(observed["packet"]["budget"], 987)

    def test_query_cannot_be_interpreted_as_provider_options(self):
        observed = observe_hashmarks_context(
            repository_root=self.root, task="--help",
            hashmarks_executable=str(self.provider),
            state_dir=self.directory / "state", level="outline",
        )
        self.assertEqual(observed["status"], "OBSERVED")
        self.assertEqual(observed["request"]["argv"][-2:], ["--", "--help"])
        self.assertEqual(observed["packet"]["query"], "--help")

    def test_missing_provider_does_not_run_a_local_fallback(self):
        with patch.object(context_focus, "run_bounded", side_effect=AssertionError("execution")):
            with self.assertRaisesRegex(ContextObservationError, "executable not found"):
                observe_hashmarks_context(
                    repository_root=self.root, task="answer",
                    hashmarks_executable=str(self.directory / "missing"),
                    state_dir=self.directory / "state", level="outline",
                )

    def test_incomplete_process_outcomes_do_not_create_context_evidence(self):
        for extra, options, expected in (
            ("raise SystemExit(7)", {}, "provider_nonzero_exit"),
            ("time.sleep(2)", {"timeout_seconds": 0.1}, "timeout"),
            ("print('x'*20000); raise SystemExit(0)", {"max_stdout_bytes": 64}, "output_limit_exceeded"),
        ):
            with self.subTest(expected=expected):
                self._provider(extra)
                observed = self.observe(**options)
                self.assertEqual(observed["status"], "INCOMPLETE")
                self.assertEqual(observed["classification"], expected)
                self.assertIsNone(observed["packet"])

    def test_invalid_or_mismatched_packets_are_not_reinterpreted(self):
        for extra in (
            "print('not json'); raise SystemExit(0)",
            "packet['schema']='unrecognized-v1'",
            "packet['query']='different task'",
            "packet['disclosure']='source'",
            "packet['items'][0]['content']=None",
            "packet['stale']='unknown'",
            "packet['items']={}",
            "print('{\"schema\":1,\"schema\":2}'); raise SystemExit(0)",
            "packet['extension']='NUMBER'; print(json.dumps(packet).replace('\"NUMBER\"','1e999')); raise SystemExit(0)",
            "packet['items'][0]['extension']='NUMBER'; print(json.dumps(packet).replace('\"NUMBER\"','-1e999')); raise SystemExit(0)",
        ):
            with self.subTest(extra=extra):
                self._provider(extra)
                observed = self.observe()
                self.assertEqual(observed["status"], "INVALID")
                self.assertIsNone(observed["packet"])

    def test_abstention_and_staleness_remain_provider_qualifications(self):
        self._provider("packet['items']=[]; packet['abstained']=True; packet['stale']=True")
        observed = self.observe()
        self.assertEqual(observed["status"], "OBSERVED")
        self.assertTrue(observed["packet"]["abstained"])
        self.assertTrue(observed["packet"]["stale"])
        self.assertFalse(observed["claims"]["empty_context_proves_absence"])

    def test_tracked_mutation_invalidates_the_observation(self):
        self._provider("Path('module.py').write_text('changed by provider\\n')")
        observed = self.observe()
        self.assertEqual(observed["status"], "INVALID")
        self.assertEqual(observed["classification"], "tracked_workspace_mutation")
        self.assertEqual(observed["source_observation"]["changed_tracked_paths"], ["module.py"])
        self.assertIsNone(observed["packet"])

    def test_unavailable_tracked_identity_is_explicit_and_unqualified(self):
        with patch.object(context_focus, "_tracked_state", return_value=(None, "not a Git repository")):
            observed = self.observe()
        self.assertEqual(observed["status"], "OBSERVED")
        self.assertIsNone(observed["source_observation"]["before_identity"])
        self.assertIsNone(observed["source_observation"]["changed_tracked_paths"])
        self.assertEqual(observed["source_observation"]["after_unavailable"], "not a Git repository")
        self.assertFalse(observed["claims"]["benchmark_qualification"])
        self.assertFalse(observed["claims"]["freshness_independently_established"])

    def test_cli_requires_explicit_provider_state_and_disclosure(self):
        for absent in ("--hashmarks-executable", "--state-dir", "--level"):
            args = self.args()
            index = args.index(absent)
            del args[index:index + 2]
            with self.subTest(absent=absent), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exited:
                    build_parser().parse_args(args)
                self.assertEqual(exited.exception.code, 2)
        parsed = build_parser().parse_args(self.args())
        self.assertIsNone(parsed.budget)
        self.assertIsNone(parsed.limit)
        self.assertIsNone(parsed.artifact)

    def test_legacy_selection_flags_produce_migration_error_without_execution(self):
        for flag in ("--root", "--scan-max-files", "--repository-intelligence-path", "--max-tokens"):
            stderr = io.StringIO()
            with self.subTest(flag=flag), contextlib.redirect_stderr(stderr), patch.object(
                context_focus, "run_bounded", side_effect=AssertionError("execution")
            ):
                with self.assertRaises(SystemExit) as exited:
                    main(["--task", "answer", flag, "legacy"])
                self.assertEqual(exited.exception.code, 2)
                self.assertIn("retired options", stderr.getvalue())
                self.assertIn("no equivalent translation", stderr.getvalue())

    def test_human_output_stays_metadata_only_and_artifact_is_explicit(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            main(self.args())
        human = stdout.getvalue()
        self.assertNotIn("PROVIDER_SELECTED_CONTENT", human)
        self.assertFalse((self.root / ".agent-artifacts").exists())
        target = self.directory / "context.json"
        full_output = io.StringIO()
        with contextlib.redirect_stdout(full_output):
            main(self.args("--artifact-path", str(target), "--format", "json"))
        payload = json.loads(target.read_text())
        self.assertEqual(json.loads(full_output.getvalue()), payload)
        self.assertEqual(payload["schema"], "evalshot-hashmarks-context-observation.v1")
        self.assertEqual(payload["packet"]["items"][0]["content"], "PROVIDER_SELECTED_CONTENT")

    def test_retired_public_api_and_scanner_are_absent(self):
        package = importlib.import_module(__package__)
        self.assertFalse(hasattr(package, "context_focus_audit"))
        self.assertIs(package.observe_hashmarks_context, observe_hashmarks_context)
        for name in ("ContextBudget", "ScanBudget", "load_external_intelligence", "_scan_file", "_symbol_hints"):
            self.assertFalse(hasattr(context_focus, name))

    def test_doctor_requires_provider_selection_and_keeps_other_readiness(self):
        payload = doctor(self.root)
        self.assertEqual(payload["readiness"]["context_focus"], "NEEDS_PROVIDER_CONFIG")
        self.assertEqual(payload["readiness"]["hotspot_focus"], "NEEDS_SOURCE_ROOT")
        self.assertEqual(payload["suggestions"]["context_provider"]["required_options"], [
            "--hashmarks-executable", "--state-dir", "--level",
        ])

    def test_historical_probe_reader_contract_is_unchanged(self):
        artifact = self.root / "historical-context.json"
        for schema in ("agent-economics-context-focus", "context-focus"):
            retained = {
                "schema": {"name": schema, "version": 1},
                "repository": {"identity": "historical-source"},
                "candidates": [{"target": "module.py", "facts": {"line_count": 2}}],
            }
            artifact.write_text(json.dumps(retained), encoding="utf-8")
            packet = build_repair_packet(
                repository_root=self.root, command_result={"classification": "COMMAND_FAILED"},
                probe_artifacts=[artifact],
            )
            self.assertEqual(packet["probe_evidence"][0]["schema"], retained["schema"])
            self.assertEqual(packet["probe_evidence"][0]["repository_identity"], "historical-source")
        artifact.write_text(json.dumps(self.observe()), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unsupported probe artifact schema"):
            build_repair_packet(
                repository_root=self.root, command_result={"classification": "COMMAND_FAILED"},
                probe_artifacts=[artifact],
            )


if __name__ == "__main__":
    unittest.main()
