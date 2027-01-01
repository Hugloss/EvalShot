"""Model-free campaign controls. The simulated host cannot authorize a live study."""
from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from benchmarks.adapters.caller_review import (
    ADAPTER, READS, SCHEMA, TRANSITION, HostObservation,
)
from benchmarks.harness.caller_pairs import arm_order
from benchmarks.harness.caller_transition import CallerTransition, ToolEvidence, TurnEvidence
from benchmarks.harness.campaign_authority import admit_campaign
from benchmarks.harness.runner import run_trial
from benchmarks.harness.suite import SuiteDefinition
from benchmarks.harness.workspace import _run_git
from benchmarks.tests.test_hashmarks_source_binding import KEYS, installation


def _sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


class Session:
    def __init__(self, observed, host):
        self.observed = observed
        self.host = host
        self.turn_count = 0

    def observe(self):
        return replace(self.observed, **self.host.overrides)

    def bind(self, attempt_id):
        self.attempt_id = attempt_id

    def turn(self, text):
        self.turn_count += 1
        self.host.prompts.append(text)
        tool = self.host.tool
        if self.turn_count == 1 and (self.observed.workspace / "a.py").exists():
            tool = ToolEvidence(request_id="read", channel="repository", kind="read", name="read",
                                duration_ms=1, path="a.py", line=2, text="    return price(x)")
        return TurnEvidence(
            attempt_id=self.attempt_id, session_id=self.observed.session_id,
            state_id=self.observed.state_id, request_id=f"turn-{self.turn_count}",
            prompt_sha256=_sha(text), tools=(tool,) if tool else (),
            input_tokens=12, output_tokens=5, duration_ms=18,
            includes_tool_definitions=self.host.accounted, complete=True,
            final_message='{"ok":false}' if tool and tool.path else '{"ok":true}',
        )


class ControlHost:
    def __init__(self):
        self.overrides = {}
        self.opened = []
        self.prompts = []
        self.prewarm = False
        self.tool = None
        self.accounted = True

    @contextmanager
    def open(self, access):
        self.opened.append(access)
        tools = {"CLI": ("hashmarks",), "bare": (), "MCP": ("hashmarks_structural_locality",)}
        if self.prewarm and access.state is not None:
            (access.state / "stale").write_bytes(b"indexed")
        launcher = hashlib.sha256(Path(access.argv[0]).read_bytes()).hexdigest() if access.argv else None
        yield Session(HostObservation(
            scope="control", host="fixture", host_sha256="b" * 64, model="fixture",
            effort=self.effort, session_id=str(access.home), state_id=str(access.workspace),
            workspace=access.workspace, home=access.home, state=access.state,
            channel=access.channel, launcher_sha256=launcher, tools=READS + tools[access.channel],
            catalog_sha256="c" * 64 if access.channel == "MCP" else None,
            permissions=("workspace-read",), fresh_session=True,
            guidance_sha256=None, cpu_affinity=(0, 1),
        ), self)


class CallerFixture:
    def __init__(self, root: Path, *, comparator="bare", channel="CLI", cache="cold",
                 effort="low", replacement=False):
        root = root.resolve()
        root.mkdir(parents=True, exist_ok=True)
        self.host = ControlHost()
        self.host.effort = effort
        self.results_root = root / "results"
        self.source = {"PATH": os.defpath}
        subjects = {}
        for role in (comparator, "candidate"):
            if role == "bare":
                subjects[role] = {"id": "bare", "adapter": "none", "kind": "control"}
                continue
            path = root / role
            self.source[KEYS[role]] = str(path)
            subject = installation(path, role)
            launcher = path / ".venv/bin/hashmarks"
            launcher.write_text(
                f'#!/bin/sh\n# {role}\n[ "$*" = version ] && {{ echo fixture; exit 0; }}\n'
                'while [ "$#" -gt 0 ]; do\n'
                '  if [ "$1" = --state-dir ]; then state="$2"; fi\n'
                '  if [ "$1" = map ] && [ "$2" = sync ]; then echo sync >> "$state/index"; echo \'{"indexed":1,"skipped":0,"build_state":"COMPLETE"}\'; exit 0; fi\n'
                '  shift\ndone\nexit 2\n'
            )
            subject["configuration"]["source_binding"]["executable_sha256"] = _sha(launcher.read_text())
            subjects[role] = subject
        case = "replacement" if replacement else "mixed"
        prompt = "Compare the callers." if replacement else "Check the callers."
        repo = root / "source"
        repo.mkdir()
        _run_git(repo, ("git", "init", "-q", "--object-format=sha1"))
        before = {"core.py": "def price(x): return x\n"}
        self.plan = None
        if replacement:
            after = {**before, "b.py": "def new(x):\n    return price(x)\n"}
            before["a.py"] = "def old(x):\n    return price(x)\n"
            self.plan = CallerTransition(
                prompt=prompt, transition=TRANSITION, witness_path="a.py", witness_line=2,
                before_sha256={k: _sha(v) for k, v in before.items()},
                after_sha256={k: _sha(v) for k, v in after.items()}, after=after,
            )
        for name, value in before.items():
            (repo / name).write_text(value)
        _run_git(repo, ("git", "add", "."))
        _run_git(repo, ("git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "source"))
        commit, tree = _run_git(repo, ("git", "rev-parse", "HEAD", "HEAD^{tree}")).decode().split()
        cfg = dict(schema=SCHEMA, host="fixture", host_sha256="b"*64, model="fixture",
                   scope="control", split="public", comparator=comparator, channel=channel,
                   effort=effort, cache=cache, transitions={case: self.plan.digest} if self.plan else {})
        agents = {"reader": {"id": "reader", "adapter": ADAPTER, "configuration": {"caller_review": cfg}}}
        conditions = [dict(id=arm, subject=arm, agent="reader", trials=2,
                           replicate_ids=[85101, 85102]) for arm in subjects]
        order = [dict(task_id=case, condition_id=arm, replicate_id=rep)
                 for rep in [85101, 85102]
                 for arm in arm_order(case, channel, cache, effort, comparator, rep)]
        exp = dict(id="caller-control", version=1, suite="caller-control", tasks=[case],
                   conditions=conditions, execution_order=order)
        task = dict(id=case, version=1, mode="read_only", mutation=None, prompt=prompt,
                    repository=dict(url="urn:fixture", history="commit-only", commit=commit, tree=tree),
                    contamination=dict(allowed_change_globs=[], allowed_generated_globs=[]),
                    budgets=dict(timeout_seconds=600, max_tool_calls=100, max_output_bytes=50_000_000),
                    oracle=dict(adapter="expected-json-v2", identity=dict(id="fixture", version="1"),
                                configuration=dict(expected={"ok": True})))
        self.suite = SuiteDefinition(root, exp, {case: task}, subjects, agents)
        self.kwargs = dict(suite=self.suite, harness_root=repo, local_source=repo,
                           cache_root=root/"cache", results_root=self.results_root,
                           work_root=root/"work", source=self.source)

    @contextmanager
    def controlled(self):
        with patch("os.sched_getaffinity", return_value={0, 1}, create=True), patch(
            "benchmarks.adapters.caller_review._catalog",
            return_value={"tool_names": ["structural_locality"], "catalog_sha256": "c" * 64},
        ):
            yield

    def admit(self):
        with self.controlled():
            self.campaign = admit_campaign(**self.kwargs, caller_host=self.host,
                                           rows=self.suite.trial_definitions())
        return self.campaign

    def run(self, row):
        with self.controlled():
            return run_trial(**self.kwargs, caller_host=self.host, caller_transition=self.plan,
                             task_id=row["task_id"], condition_id=row["condition_id"],
                             trial_index=row["trial"], campaign=self.campaign)


class CallerReviewTests(unittest.TestCase):
    def fixture(self, **options):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        return CallerFixture(root, **options)

    def test_selected_isolated_surface_and_warm_setup(self):
        for comparator, channel, cache in (("bare", "MCP", "warm"), ("baseline", "CLI", "cold")):
            f = self.fixture(comparator=comparator, channel=channel, cache=cache)
            manifest = f.admit()
            self.assertEqual(f.host.prompts, [])
            self.assertEqual(len({a.workspace for a in f.host.opened}), 2)
            self.assertEqual(len({a.home for a in f.host.opened}), 2)
            for role, authority in manifest["task_conditions"]["mixed"].items():
                config = authority["agent"]["native_config_observation"]
                self.assertEqual(config["channel"], "bare" if role == "bare" else channel)
                self.assertEqual(config["controller_syncs"], int(role != "bare" and cache == "warm"))
                self.assertEqual(config["indexed"], config["controller_syncs"])
                self.assertEqual(set(config["tools"]), set(READS) | (
                    set() if role == "bare" else
                    {"hashmarks"} if channel == "CLI" else {"hashmarks_structural_locality"}
                ))

    def test_monitor_required_and_controls_do_not_admit_drift(self):
        from benchmarks.harness.admission import TrialAdmissionError
        f = self.fixture()
        with self.assertRaisesRegex(TrialAdmissionError, "monitor"):
            admit_campaign(**f.kwargs, rows=f.suite.trial_definitions())
        for invalid in (
            dict(permissions=("workspace-read", "network")), dict(effort=None), dict(effort="high"),
            dict(model="another"), dict(channel="MCP"), dict(tools=READS + ("shell",)),
            dict(fresh_session=False), dict(cpu_affinity=(0,)), dict(scope="observed"),
        ):
            with self.subTest(invalid=invalid):
                f.host.overrides = invalid
                with self.assertRaisesRegex(ValueError, "differs from"):
                    f.admit()
        f.host.overrides = {}
        f.host.prewarm = True
        with self.assertRaisesRegex(ValueError, "state changed"):
            f.admit()
        self.assertFalse((f.results_root / ".campaign/authority.json").exists())
        self.assertEqual(f.host.prompts, [])

    def test_frozen_order_and_missing_transition_stop_before_claim(self):
        from benchmarks.harness.runner import TrialRunnerError
        f = self.fixture(replacement=True)
        f.admit()
        rows = f.suite.trial_definitions()
        with self.assertRaisesRegex(TrialRunnerError, "launch order"):
            f.run(rows[1])
        f.plan = None
        with self.assertRaisesRegex(ValueError, "frozen transition"):
            f.run(rows[0])
        self.assertEqual(f.host.prompts, [])
        self.assertFalse((f.results_root / ".campaign/claims").exists())

    def test_after_image_is_authorized_but_unoffered_second_tool_is_incomplete(self):
        from benchmarks.harness.caller_readback import read_caller_campaign
        f = self.fixture(replacement=True)
        f.admit()
        f.host.tool = ToolEvidence(request_id="bad", channel="MCP", name="shell",
                                   kind="command", duration_ms=2)
        result = f.run(f.suite.trial_definitions()[0])
        self.assertEqual(result.status, "INCOMPLETE")
        self.assertEqual(f.host.prompts, [f.plan.prompt, TRANSITION])
        bundle = read_caller_campaign(suite=f.suite, results_root=f.results_root)[0].bundle
        self.assertIsNone(bundle.receipt["execution"]["agent_answer"])
        self.assertIn(b'"request_id":"bad"', bundle.agent_trace)

    def test_incomplete_telemetry_never_establishes_voluntary_nonuse(self):
        f = self.fixture()
        f.admit()
        f.host.accounted = False
        self.assertEqual(f.run(f.suite.trial_definitions()[0]).status, "INCOMPLETE")
