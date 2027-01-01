"""Model-free controller checks. A scripted host observes real fixture reads."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from benchmarks.adapters.oracles import ExpectedJsonOracle
from benchmarks.harness.caller_transition import (
    CallerTransition,
    ToolEvidence,
    TurnEvidence,
    _install,
    run_caller_single,
    run_caller_transition,
)
from benchmarks.harness.model import TrialContext
from benchmarks.harness.runner import _agent_failure


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def hashes(files):
    return {path: sha(text) for path, text in files.items()}


BEFORE = {"api.py": "def f(): pass\n", "old.py": "from api import f\nf()\n"}
AFTER = {"api.py": BEFORE["api.py"], "new.py": "from api import f\nprint(f())\n"}


class FixtureSession:
    def __init__(self, workspace):
        self.workspace = workspace
        self.messages = []
        self.views = []
        self.change = lambda i, turn: turn

    def turn(self, text):
        i = len(self.messages)
        self.messages.append(text)
        files = {path.name: path.read_text() for path in self.workspace.iterdir()}
        self.views.append(files)
        name = "new.py" if i else "old.py"
        read = ToolEvidence(
            request_id=f"read-{i}", channel="repository", kind="read", name="read",
            duration_ms=2, path=name, line=2, text=files[name].splitlines()[1],
        )
        failed = ToolEvidence(
            request_id="missing", channel="repository", kind="read", name="read",
            duration_ms=1, error="file-not-found",
        )
        return self.change(i, TurnEvidence(
            attempt_id="trial-1", session_id="worker-1", state_id="index-1",
            request_id=f"turn-{i}", prompt_sha256=sha(text), complete=True,
            tools=(read,) if i else (failed, read), includes_tool_definitions=True,
            input_tokens=23 + i, output_tokens=7, duration_ms=40,
            final_message='{"delta":0}' if i else "I saw old.py:2 f()",
        ))


class CallerTransitionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.workspace = root / "trial"
        self.workspace.mkdir()
        for name, content in BEFORE.items():
            (self.workspace / name).write_text(content)
        self.context = TrialContext(workspace=self.workspace, control_root=root / "ctrl",
                                    environment={})
        self.state = self.context.control_root / "hashmarks-state"
        self.state.mkdir(parents=True)
        self.session = FixtureSession(self.workspace)
        self.plan = CallerTransition(
            prompt="Read the call, then wait.", transition="Compare the supplied change.",
            before_sha256=hashes(BEFORE), after_sha256=hashes(AFTER),
            after=AFTER.copy(), witness_path="old.py", witness_line=2,
        )

    def observe(self, **overrides):
        kwargs = dict(session=self.session, attempt_id="trial-1", plan=self.plan,
                      expected_sha256=self.plan.digest, setup_ms=6)
        return run_caller_transition(self.context, **{**kwargs, **overrides})

    def incomplete(self, turns=1, **overrides):
        result = self.observe(**overrides)
        self.assertIsNotNone(_agent_failure(result))
        self.assertFalse(result.payload["terminal_complete"])
        self.assertFalse(result.payload["caller_transition"]["verified"])
        self.assertIsNone(result.payload["final_message"])
        self.assertNotIn("input_tokens", result.measurements)
        self.assertEqual(len(self.session.messages), turns)
        return result

    def test_equal_counts_replace_a_real_file_only_between_turns(self):
        observation = self.observe()
        self.assertIsNone(_agent_failure(observation))
        self.assertEqual(self.session.messages, [self.plan.prompt, self.plan.transition])
        self.assertEqual(self.session.views, [BEFORE, AFTER])
        receipt = observation.payload["caller_transition"]
        self.assertTrue(receipt["edit_verified"])
        self.assertEqual(receipt["trace_sha256"], sha(observation.raw))
        self.assertEqual(receipt["witness_request_id"], "read-0")
        self.assertNotEqual(receipt["before_sha256"], receipt["after_sha256"])
        self.assertEqual(observation.measurements, {
            "input_tokens": 47, "output_tokens": 14, "duration_ms": 80,
            "tool_calls": 3, "tool_errors": 1, "followups": 2, "setup_ms": 6,
            "edit_ms": observation.measurements["edit_ms"],
        })
        records = [json.loads(row) for row in observation.raw.splitlines()]
        self.assertEqual(records[0]["tools"][0]["error"], "file-not-found")
        self.assertEqual(records[0]["final_message"], "I saw old.py:2 f()")
        self.assertEqual(records[1]["final_message"], observation.payload["final_message"])
        oracle = ExpectedJsonOracle("delta", "1", {"delta": 0}, strict=True)
        self.assertTrue(oracle.grade(self.context, observation).payload["passed"])

    def test_an_answer_or_bad_read_cannot_open_the_barrier(self):
        for delta in (None, {"text": "stale"}, {"path": "api.py"}, {"line": 1},
                      {"error": "failed"}, {"duration_ms": True}, {"name": "list"}):
            with self.subTest(delta=delta):
                self.session = FixtureSession(self.workspace)
                self.session.change = lambda i, t: replace(
                    t, tools=() if delta is None else (replace(t.tools[-1], **delta),),
                )
                self.incomplete()
                self.assertFalse((self.workspace / "new.py").exists())

    def test_rejects_replaced_pins_invalid_images_and_unsafe_paths_before_worker(self):
        self.incomplete(0, expected_sha256="0" * 64)
        self.incomplete(0, attempt_id="")
        self.incomplete(0, plan=replace(self.plan, transition="altered"))
        self.incomplete(0, plan=replace(self.plan, after={**AFTER, "new.py": "stale"}))
        for name in ("../outside", "/absolute", "sub/file", ".git"):
            with self.subTest(name=name):
                image = {name: "data"}
                plan = replace(self.plan, after=image, after_sha256=hashes(image))
                self.incomplete(0, plan=plan, expected_sha256=plan.digest)
        extra = self.workspace / ".git"
        extra.mkdir()
        self.incomplete(0)

    def test_symlink_cannot_substitute_a_file_even_with_matching_bytes(self):
        victim = self.workspace / "old.py"
        target = self.workspace.parent / "other"
        victim.rename(target)
        victim.symlink_to(target)
        self.incomplete(0)
        self.assertEqual(target.read_text(), BEFORE["old.py"])

    def test_premature_edit_and_state_reset_stop_before_installation(self):
        def early(i, turn):
            (self.workspace / "new.py").write_text(AFTER["new.py"])
            return turn

        self.session.change = early
        self.incomplete()
        (self.workspace / "new.py").unlink()

        def reset(i, turn):
            self.state.rename(self.state.with_name("old-state"))
            self.state.mkdir()
            return turn

        self.session = FixtureSession(self.workspace)
        self.session.change = reset
        self.incomplete()
        self.assertTrue((self.workspace / "old.py").exists())

    def test_partial_or_stale_installation_stops_before_transition(self):
        def partial(*_):
            (self.workspace / "new.py").write_text("wrong")

        with patch("benchmarks.harness.caller_transition._install", partial):
            self.incomplete()

    def test_edit_cannot_rewrite_an_unchanged_files_permissions(self):
        def changed_mode(*args):
            _install(*args)
            unchanged = self.workspace / "api.py"
            unchanged.chmod(unchanged.stat().st_mode ^ 0o100)

        with patch("benchmarks.harness.caller_transition._install", changed_mode):
            failure = self.incomplete()
        self.assertFalse(failure.payload["caller_transition"]["edit_verified"])

    def test_a_tool_request_cannot_be_counted_in_both_turns(self):
        def duplicate(i, turn):
            if i:
                return replace(turn, tools=(replace(turn.tools[0], request_id="read-0"),))
            return turn

        self.session.change = duplicate
        self.incomplete(2)

    def test_never_grade_wrong_or_incomplete_second_turn(self):
        for change in (
            {"attempt_id": "other"}, {"session_id": "other"}, {"state_id": "other"},
            {"request_id": "turn-0"}, {"prompt_sha256": sha(self.plan.prompt)},
            {"final_message": None}, {"final_message": " "}, {"input_tokens": None},
            {"output_tokens": True}, {"duration_ms": -1}, {"complete": False},
            {"includes_tool_definitions": False}, {"error": "host stopped"},
        ):
            with self.subTest(change=change):
                self.session = FixtureSession(self.workspace)
                self.session.change = lambda i, t: replace(t, **change) if i else t
                observed = self.incomplete(2)
                self.assertTrue(observed.payload["caller_transition"]["edit_verified"])
                self.assertEqual(len(observed.raw.splitlines()), 2)
                (self.workspace / "new.py").unlink()
                (self.workspace / "old.py").write_text(BEFORE["old.py"])

    def test_second_turn_cannot_change_unrelated_files(self):
        def unrelated(i, turn):
            if i:
                (self.workspace / "api.py").write_text("changed")
            return turn

        self.session.change = unrelated
        self.incomplete(2)

    def test_single_turn_requires_no_subject_and_has_no_edit(self):
        self.session.change = lambda i, t: replace(t, tools=())
        observation = run_caller_single(
            self.context, session=self.session, attempt_id="trial-1",
            prompt="No edit", expected_sha256=sha("No edit"), setup_ms=0,
        )
        self.assertIsNone(_agent_failure(observation))
        self.assertEqual(self.session.messages, ["No edit"])
        self.assertFalse(observation.payload["caller_transition"]["edit_verified"])
        self.assertEqual(observation.measurements["tool_calls"], 0)
        self.assertEqual(observation.measurements["followups"], 0)
        self.assertEqual(self.session.views, [BEFORE])
