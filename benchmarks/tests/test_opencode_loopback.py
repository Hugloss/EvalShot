"""Model-free checks for the operator-provided loopback-only launch mode."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.adapters.opencode_native import (
    OpenCodeNativeAgent,
    _loopback_mounts,
    _native_environment,
)
from benchmarks.harness.model import TrialContext
from benchmarks.harness.workspace import isolated_environment


class LoopbackLaunchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        workspace = self.root / "workspace"
        workspace.mkdir()
        control = self.root / "control"
        env = isolated_environment(control)
        env.update(
            BENCHMARK_NATIVE_HOME=str(self.root / "operator"),
            BENCHMARK_NATIVE_XDG_CONFIG_HOME=str(self.root / "operator-config"),
            BENCHMARK_OPENCODE_AGENT="build",
            BENCHMARK_OPENCODE_ISOLATION="loopback-only",
            BENCHMARK_PASSTHROUGH_ENV_KEYS="BENCHMARK_OPENCODE_ISOLATION",
        )
        self.context = TrialContext(workspace, control, env)
        resolver = patch(
            "benchmarks.adapters.opencode_native.resolve_native_executable",
            side_effect=lambda ctx, name: str(self.root / name),
        )
        resolver.start()
        self.addCleanup(resolver.stop)

    def test_isolated_home_and_unknown_modes(self):
        env = _native_environment(self.context)
        self.assertEqual(env["HOME"], self.context.environment["HOME"])
        self.assertEqual(
            env["XDG_CONFIG_HOME"], self.context.environment["XDG_CONFIG_HOME"]
        )
        self.context.environment["BENCHMARK_OPENCODE_ISOLATION"] = "typo"
        with self.assertRaisesRegex(ValueError, "unsupported OpenCode isolation"):
            _native_environment(self.context)

    def test_downgrade_after_preparation_is_rejected_before_launch(self):
        evidence = self.context.control_root / "opencode-native-evidence.json"
        evidence.write_text(json.dumps({"isolation_mode": "loopback-only"}))
        del self.context.environment["BENCHMARK_OPENCODE_ISOLATION"]
        with self.assertRaisesRegex(ValueError, "isolation mode changed"):
            OpenCodeNativeAgent().run(self.context, "unused", None)

    def test_extra_network_interface_blocks_launch(self):
        with (
            patch("socket.if_nameindex", return_value=[(1, "lo"), (2, "eth0")]),
            self.assertRaisesRegex(ValueError, "loopback-only namespace"),
        ):
            _loopback_mounts(self.context, _native_environment(self.context), ())

    @patch("socket.if_nameindex", return_value=[(1, "lo")])
    def test_mounts_exclude_host_root_oracle_and_subject_history(self, interfaces):
        subject = self.root / "subject"
        self.context.environment["HASHMARKS_BENCH_SOURCE"] = str(subject)
        env = _native_environment(self.context)
        exposure = ("--benchmark-exposure-file", "exposure")
        with self.assertRaisesRegex(ValueError, "installation is unavailable"):
            _loopback_mounts(self.context, env, exposure)
        installation = subject / ".venv"
        (installation / "bin").mkdir(parents=True)
        (installation / "bin/hashmarks").touch()
        for assisted in (False, True):
            with self.subTest(assisted=assisted):
                args = ("--prompt-file", "prompt") + (exposure if assisted else ())
                mounts = _loopback_mounts(self.context, env, args)
                sources = {
                    mounts[i + 1]: v
                    for i, v in enumerate(mounts)
                    if v in ("--bind", "--ro-bind")
                }
                self.assertNotIn("/", sources)
                self.assertNotIn(str(subject), sources)
                self.assertNotIn(str(self.context.control_root), sources)
                self.assertEqual(
                    sources.get(str(installation)), "--ro-bind" if assisted else None
                )
                self.assertEqual(sources[str(self.context.workspace)], "--bind")
                self.assertIn("--unshare-all", mounts)
