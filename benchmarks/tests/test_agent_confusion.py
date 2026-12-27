from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from benchmarks.__main__ import main as benchmark_main
from benchmarks.harness.agent_confusion import (
    ADJUDICATION_SCHEMA,
    AgentConfusionError,
    build_agent_confusion_report,
    load_adjudications,
    validate_adjudications,
)
from benchmarks.harness.bundle_writer import publish_bundle
from benchmarks.harness.identity import canonical_json
from benchmarks.harness.trace_diagnostics import TraceDiagnosticError


def _receipt(trial_id: str, *, gradeable: bool = True) -> dict:
    return {
        "trial_id": trial_id,
        "definition_id": f"definition-{trial_id}",
        "status": "PASS",
        "condition": {
            "id": "hashmarks",
            "subject": "hashmarks",
            "agent_definition": {"adapter": "opencode-native"},
        },
        "task": {
            "id": "task-1",
            "oracle": {"configuration": {"expected": {"path": "pkg/owner.py"}}},
        },
        "execution": {
            "workspace_root": "/trial/workspace",
            "agent_terminal": {"type": "turn.completed"},
            "agent_answer": "done",
            "trial_index": 0,
            "replicate_id": 1,
            "artifacts": {"agent_trace": {"path": "trace.json", "sha256": "abc"}},
        },
        "measurements": {"agent": {}},
        "scoring": {
            "oracle_grade": {
                "valid": True,
                "semantic_gradeable": gradeable,
                "semantic_success": gradeable,
            }
        },
    }


def _read_part(path: str) -> dict:
    return {
        "type": "tool",
        "tool": "read",
        "state": {
            "status": "completed",
            "input": {"filePath": f"/trial/workspace/{path}"},
            "output": "source",
        },
    }


def _subject_part() -> dict:
    packet = {
        "schema": "hashmarks.task-evidence.v3",
        "retrieval": {"results": [{"path": "pkg/candidate.py", "symbol": "pkg.owner"}]},
        "ownership": {"status": "ambiguous"},
    }
    return {
        "type": "tool",
        "tool": "hashmarks_task_evidence",
        "state": {
            "status": "completed",
            "input": {"task": "find owner"},
            "output": json.dumps(packet),
        },
    }


def _make_trial(root, name, trace, *, gradeable=True, status="PASS", raw=False):
    receipt = _receipt(name, gradeable=gradeable)
    receipt["status"] = status
    seal = {"events_sha256": hashlib.sha256(b"").hexdigest(), "event_count": 0}
    receipt["execution"]["events"] = seal
    artifacts = {
        "events": ("events.jsonl", b""),
        "events_seal": ("events-seal.json", canonical_json(seal)),
    }
    if trace is not None:
        if not raw:
            trace = {
                "messages": [
                    {
                        "info": {"role": "assistant"},
                        "parts": trace["messages"][0]["parts"]
                        + [{"type": "text", "text": "done"}],
                    }
                ]
            }
        artifacts["agent_trace"] = ("trace.json", canonical_json(trace))
    return publish_bundle(
        results_root=root, trial_id=name, artifacts=artifacts, receipt=receipt
    )


def _entry(trial: dict, category: str) -> dict:
    return next(item for item in trial["categories"] if item["category"] == category)


def _adjudication(trial_id, category, reviewer, verdict, *, signal=None):
    return {
        "schema": ADJUDICATION_SCHEMA,
        "episode": dict(signal["episode"])
        if signal
        else {
            "trial_id": trial_id,
            "category": category,
            "episode_id": "0" * 64,
            "basis": "tool-call",
            "first_ordinal": 2,
            "last_ordinal": 2,
        },
        "reviewer_id": reviewer,
        "blinded": True,
        "verdict": verdict,
        "evidence_ordinals": [2],
    }


class AgentConfusionTests(unittest.TestCase):
    def _build(self, root: Path, adjudications=None) -> dict:
        return build_agent_confusion_report(root, adjudications)

    def test_repeated_read_is_signal_not_confirmed_confusion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = {
                "messages": [
                    {"parts": [_read_part("pkg/a.py"), _read_part("pkg/a.py")]}
                ]
            }
            _make_trial(root, "a" * 64, trace)
            report = self._build(root)
            trial = report["trials"][0]
            self.assertTrue(trial["observable"])
            entry = _entry(trial, "redundant_exploration")
            self.assertEqual(entry["status"], "signal_observed")
            self.assertEqual(entry["signal_count"], 1)
            # Nothing is confirmed without two blinded reviewers.
            self.assertEqual(
                report["categories"]["redundant_exploration"]["confirmed_trials"], 0
            )
            self.assertEqual(
                report["categories"]["redundant_exploration"]["signal_observed_trials"],
                1,
            )
            self.assertEqual(report["scope"]["composite_score"], None)
            # Answer/patch-dependent categories stay not adjudicated.
            self.assertEqual(_entry(trial, "wrong_owner")["status"], "not_adjudicated")
            self.assertEqual(
                _entry(trial, "redundant_or_duplicate_implementation")["status"],
                "not_adjudicated",
            )

    def test_single_read_is_no_signal_and_subject_candidate_without_followup(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_trial(
                root, "a" * 64, {"messages": [{"parts": [_read_part("pkg/a.py")]}]}
            )
            _make_trial(root, "b" * 64, {"messages": [{"parts": [_subject_part()]}]})
            report = self._build(root)
            by_id = {trial["trial_id"]: trial for trial in report["trials"]}
            self.assertEqual(
                _entry(by_id["a" * 64], "redundant_exploration")["status"],
                "no_signal_observed",
            )
            self.assertEqual(
                _entry(by_id["a" * 64], "missed_dependencies")["status"],
                "unknown",
            )
            missed = _entry(by_id["b" * 64], "missed_dependencies")
            self.assertEqual(missed["status"], "signal_observed")
            self.assertEqual(missed["signal_count"], 1)
            self.assertFalse(missed["evidence"]["oracle_relative"])

    def test_missing_trace_is_unknown_not_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_trial(root, "a" * 64, None)
            report = self._build(root)
            trial = report["trials"][0]
            self.assertEqual(trial["trace_state"], "missing")
            self.assertEqual(
                _entry(trial, "redundant_exploration")["status"], "unknown"
            )
            self.assertEqual(_entry(trial, "missed_dependencies")["status"], "unknown")
            self.assertEqual(
                report["categories"]["redundant_exploration"]["unknown_trials"], 1
            )
            self.assertEqual(
                report["categories"]["redundant_exploration"]["observable_denominator"],
                0,
            )

    def test_ungradeable_pass_is_unknown_correctness_not_unsupported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_trial(
                root,
                "a" * 64,
                {"messages": [{"parts": [_read_part("pkg/a.py")]}]},
                gradeable=False,
            )
            report = self._build(root)
            trial = report["trials"][0]
            self.assertIsNone(trial["semantic_success"])
            entry = _entry(trial, "unsupported_completion")
            self.assertEqual(entry["status"], "unknown")

    def test_two_blinded_reviewers_confirm_a_signal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = {
                "messages": [
                    {"parts": [_read_part("pkg/a.py"), _read_part("pkg/a.py")]}
                ]
            }
            _make_trial(root, "a" * 64, trace)
            signals = {
                t["trial_id"]: _entry(t, "redundant_exploration")
                for t in self._build(root)["trials"]
            }
            adjudications = [
                _adjudication(
                    "a" * 64,
                    "redundant_exploration",
                    "rev-1",
                    "confusion",
                    signal=signals["a" * 64],
                ),
                _adjudication(
                    "a" * 64,
                    "redundant_exploration",
                    "rev-2",
                    "confusion",
                    signal=signals["a" * 64],
                ),
            ]
            report = self._build(root, adjudications)
            entry = _entry(report["trials"][0], "redundant_exploration")
            self.assertEqual(entry["status"], "confirmed")
            self.assertEqual(
                report["categories"]["redundant_exploration"]["confirmed_trials"], 1
            )

    def test_single_reviewer_and_disagreement_are_not_confirmed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace = {
                "messages": [
                    {"parts": [_read_part("pkg/a.py"), _read_part("pkg/a.py")]}
                ]
            }
            _make_trial(root, "a" * 64, trace)
            _make_trial(
                root,
                "b" * 64,
                {
                    "messages": [
                        {"parts": [_read_part("pkg/b.py"), _read_part("pkg/b.py")]}
                    ]
                },
            )
            signals = {
                t["trial_id"]: _entry(t, "redundant_exploration")
                for t in self._build(root)["trials"]
            }
            adjudications = [
                _adjudication(
                    "a" * 64,
                    "redundant_exploration",
                    "rev-1",
                    "confusion",
                    signal=signals["a" * 64],
                ),
                _adjudication(
                    "b" * 64,
                    "redundant_exploration",
                    "rev-1",
                    "confusion",
                    signal=signals["b" * 64],
                ),
                _adjudication(
                    "b" * 64,
                    "redundant_exploration",
                    "rev-2",
                    "not_confusion",
                    signal=signals["b" * 64],
                ),
            ]
            report = self._build(root, adjudications)
            by_id = {trial["trial_id"]: trial for trial in report["trials"]}
            self.assertEqual(
                _entry(by_id["a" * 64], "redundant_exploration")["status"],
                "single_reviewer",
            )
            self.assertEqual(
                _entry(by_id["b" * 64], "redundant_exploration")["status"], "disputed"
            )
            self.assertEqual(
                report["categories"]["redundant_exploration"]["confirmed_trials"], 0
            )

    def test_adjudication_of_not_adjudicated_category_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_trial(
                root, "a" * 64, {"messages": [{"parts": [_read_part("pkg/a.py")]}]}
            )
            adjudications = [
                _adjudication("a" * 64, "wrong_owner", "rev-1", "confusion")
            ]
            with self.assertRaises(AgentConfusionError):
                self._build(root, adjudications)

    def test_adjudication_validation_is_strict(self) -> None:
        record = _adjudication("a" * 64, "redundant_exploration", "rev-1", "confusion")
        self.assertEqual(len(validate_adjudications([record])), 1)
        with self.assertRaises(AgentConfusionError):
            validate_adjudications([record, dict(record)])  # duplicate reviewer
        with self.assertRaises(AgentConfusionError):
            validate_adjudications([{**record, "blinded": False}])
        with self.assertRaises(AgentConfusionError):
            validate_adjudications([{**record, "verdict": "yes"}])
        with self.assertRaises(AgentConfusionError):
            validate_adjudications(
                [{**record, "evidence_ordinals": [3]}]  # beyond last_ordinal
            )

    def test_load_adjudications_rejects_duplicate_json_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "adj.json"
            path.write_text('[{"schema": "x", "schema": "y"}]', encoding="utf-8")
            with self.assertRaises(AgentConfusionError):
                load_adjudications(path)

    def test_malformed_incomplete_and_opaque_traces_cannot_prove_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i, trace in enumerate(
                (
                    {"messages": []},
                    {"messages": [{"type": "assistant", "content": [_read_part("a")]}]},
                    {"messages": [None]},
                )
            ):
                _make_trial(root, str(i) * 64, trace, raw=True)
            _make_trial(
                root, "d" * 64, {"messages": [{"parts": []}]}, status="INCOMPLETE"
            )
            for name, tool in (("e", "execute"), ("f", "read")):
                call = {"type": "tool", "tool": tool, "state": {"status": "completed"}}
                _make_trial(root, name * 64, {"messages": [{"parts": [call, call]}]})
            category = self._build(root)["categories"]["redundant_exploration"]
            self.assertEqual(category["unknown_trials"], 6)
            self.assertEqual(category["observable_denominator"], 0)

    def test_v2_export_repeated_signals_and_receipt_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            calls = [_subject_part(), _read_part("a"), _subject_part(), _subject_part()]
            for call in calls:
                call["name"] = call.pop("tool")
                state = call["state"]
                state["content"] = [{"type": "text", "text": state.pop("output")}]
            calls.append({"type": "text", "text": "done"})
            path = _make_trial(
                root,
                "a" * 64,
                {
                    "messages": [
                        {"type": "user", "text": "task"},
                        {"type": "assistant", "content": calls},
                        {"type": "idle"},
                    ]
                },
                raw=True,
            )
            trial = self._build(root)["trials"][0]
            self.assertEqual(
                trial["receipt_sha256"],
                hashlib.sha256((path / "result.json").read_bytes()).hexdigest(),
            )
            entry = _entry(trial, "missed_dependencies")
            self.assertEqual(entry["evidence_ordinals"], [3, 4])
            self.assertEqual(entry["signal_count"], 2)
            (path / "trace.json").write_text("{}")
            with self.assertRaises(TraceDiagnosticError):
                self._build(root)

    def test_cli_is_model_free(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_trial(
                root, "a" * 64, {"messages": [{"parts": [_read_part("pkg/a.py")]}]}
            )
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = benchmark_main(["agent-confusion", "--results", str(root)])
            self.assertEqual(code, 0)
            report = json.loads(stdout.getvalue())
            self.assertEqual(report["schema"], "evalshot.agent-confusion.v3")
            self.assertEqual(report["rubric_version"], "confusion-rubric-v3")
            self.assertEqual(report["summary"]["trials"], 1)


if __name__ == "__main__":
    unittest.main()
