"""Model-free launch checks for the non-native Codex participant."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.adapters.codex import CodexAgent
from benchmarks.harness.model import TrialContext
from benchmarks.harness.workspace import isolated_environment


class GenericCodexQualificationTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        workspace = Path(root.name) / "workspace"
        workspace.mkdir()
        control = Path(root.name) / "control"
        self.command = Path(root.name) / "codex"
        self.command.write_text(
            """#!/bin/sh
echo "$*" >> "$CODEX_HOME/startups"
case "$*" in
    --version) echo "codex-cli fixture" ;;
    "exec --help") printf '%s\\n' "$OPTIONS"; echo "private diagnostic" >&2 ;;
    *) exit 2 ;;
esac
""",
            encoding="utf-8",
        )
        self.command.chmod(0o755)
        env = isolated_environment(control, source={"PATH": str(self.command.parent)})
        self.context = TrialContext(workspace, control, env)

    def test_generic_launch_checks_the_selected_flags_without_starting_a_turn(self):
        self.context.environment["OPTIONS"] = "      --json\n      --full-auto"
        self.assertTrue(CodexAgent().prepare(self.context, None).payload["available"])
        agent = CodexAgent(model="fixture-model", reasoning_effort="high")
        denied = agent.prepare(self.context, None)
        self.assertFalse(denied.payload["available"])
        self.assertIn("--model", denied.payload["reason"])
        self.assertNotIn("fixture-model", denied.payload["reason"])
        self.context.environment["OPTIONS"] += "\n  -m, --model <MODEL>"
        self.assertTrue(agent.prepare(self.context, None).payload["available"])
        self.assertEqual(
            agent._exec_argv(self.context, "task"),
            (str(self.command.resolve()), "exec", "--json", "--full-auto",
             "--model", "fixture-model", "task"),
        )
        calls = Path(self.context.environment["CODEX_HOME"]) / "startups"
        self.assertEqual(calls.read_text().splitlines(), ["--version", "exec --help"] * 3)

    def test_generic_missing_flag_never_changes_approval_mode(self):
        for missing, options in (
            ("--full-auto", "--json\n  --approve-for-me\n  --full-auto-alt"),
            ("--json", "--json-schema\n  --full-auto"),
        ):
            with self.subTest(missing=missing):
                self.context.environment["OPTIONS"] = (
                    f"  {options}\n      Replaces {missing} for private diagnostic"
                )
                denied = CodexAgent().prepare(self.context, None)
                self.assertFalse(denied.payload["available"])
                self.assertIn(missing, denied.payload["reason"])
                self.assertNotIn("private diagnostic", str(denied))

    def test_incomplete_help_is_unavailable_even_if_the_flags_appear(self):
        for field in ("timed_out", "executable_missing", "stdout_truncated",
                      "stderr_truncated", "return_code"):
            with self.subTest(field=field), patch("benchmarks.adapters.codex.run_bounded") as run:
                result = run.return_value
                result.stdout = b"--json\n--full-auto\n"
                result.return_code = 0
                result.timed_out = result.executable_missing = False
                result.stdout_truncated = result.stderr_truncated = False
                setattr(result, field, 2 if field == "return_code" else True)
                denied = CodexAgent(timeout_seconds=4).prepare(self.context, None)
                self.assertFalse(denied.payload["available"])
                self.assertIn("exec --help", denied.payload["reason"])
                self.assertFalse(run.call_args.kwargs["inherit_environment"])
                self.assertEqual(run.call_args.kwargs["limits"].timeout_seconds, 4)
