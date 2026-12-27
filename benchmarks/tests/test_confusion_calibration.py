from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path

from benchmarks.__main__ import main as benchmark_main
from benchmarks.harness.agent_confusion import (
    ADJUDICATION_SCHEMA,
    AgentConfusionError,
    build_agent_confusion_report,
)
from benchmarks.harness.confusion_calibration import (
    build_calibration,
    build_calibration_packets,
    score_calibration,
)
from benchmarks.tests.test_agent_confusion import _make_trial, _read_part, _subject_part


def _adjudication(item, reviewer, verdict):
    return {
        "schema": ADJUDICATION_SCHEMA,
        **deepcopy(item),
        "reviewer_id": reviewer,
        "blinded": True,
        "verdict": verdict,
    }


class ConfusionCalibrationTests(unittest.TestCase):
    def _root_with_signals(self, tmp: str) -> Path:
        root = Path(tmp)
        _make_trial(
            root,
            "a" * 64,
            {"messages": [{"parts": [_read_part("pkg/a.py"), _read_part("pkg/a.py")]}]},
        )
        _make_trial(root, "b" * 64, {"messages": [{"parts": [_subject_part()]}]})
        _make_trial(
            root, "c" * 64, {"messages": [{"parts": [_read_part("pkg/c.py")]}]}
        )  # no signal
        return root

    def test_packets_are_blinded_and_order_reversed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            packets = build_calibration_packets(self._root_with_signals(tmp))
        self.assertEqual(packets["episodes"], 2)
        first = packets["packets"]["reviewer-1"]
        second = packets["packets"]["reviewer-2"]
        self.assertEqual(
            [(e["episode"]["trial_id"], e["episode"]["category"]) for e in first],
            [
                (e["episode"]["trial_id"], e["episode"]["category"])
                for e in reversed(second)
            ],
        )
        for episode in first + second:
            for hidden in (
                "condition_id",
                "subject_id",
                "agent_id",
                "semantic_success",
                "trace_sha256",
            ):
                self.assertNotIn(hidden, json.dumps(episode))
            self.assertNotIn("subject", json.dumps(episode))
            self.assertTrue(episode["evidence_ordinals"])
            self.assertLessEqual(
                episode["episode"]["first_ordinal"], episode["episode"]["last_ordinal"]
            )
        self.assertEqual(
            {e["episode"]["category"] for e in first},
            {"redundant_exploration", "missed_dependencies"},
        )

    def test_max_episodes_caps_deterministically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            packets = build_calibration_packets(
                self._root_with_signals(tmp), max_episodes=1
            )
        self.assertEqual(packets["episodes"], 1)
        # Round-robin starts at the first signal category in rubric order.
        self.assertEqual(
            packets["packets"]["reviewer-1"][0]["episode"]["category"],
            "missed_dependencies",
        )

    def test_requires_exactly_two_reviewers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root_with_signals(tmp)
            with self.assertRaises(AgentConfusionError):
                build_calibration_packets(root, reviewers=("only-one",))

    def test_agreement_scoring(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            packets = build_calibration_packets(self._root_with_signals(tmp))
        episodes = {
            e["episode"]["category"]: e for e in packets["packets"]["reviewer-1"]
        }
        adjudications = []
        for reviewer in ("reviewer-1", "reviewer-2"):
            ep = episodes["missed_dependencies"]
            adjudications.append(_adjudication(ep, reviewer, "confusion"))
            ep = episodes["redundant_exploration"]
            adjudications.append(
                _adjudication(
                    ep,
                    reviewer,
                    "confusion" if reviewer == "reviewer-1" else "not_confusion",
                )
            )
        scored = score_calibration(packets, adjudications)
        self.assertTrue(scored["complete"])
        self.assertEqual(scored["overall"]["agree_confusion"], 1)
        self.assertEqual(scored["overall"]["disagree"], 1)

    def test_missing_verdict_is_incomplete_not_agreement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            packets = build_calibration_packets(self._root_with_signals(tmp))
        ep = packets["packets"]["reviewer-1"][0]
        scored = score_calibration(
            packets,
            [_adjudication(ep, "reviewer-1", "confusion")],
        )
        self.assertFalse(scored["complete"])
        self.assertEqual(scored["overall"]["incomplete"], 2)

    def test_adjudications_outside_packets_or_third_reviewer_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            packets = build_calibration_packets(self._root_with_signals(tmp))
        ep = packets["packets"]["reviewer-1"][0]
        with self.assertRaises(AgentConfusionError):
            score_calibration(
                packets,
                [_adjudication(ep, "reviewer-3", "confusion")],
            )
        with self.assertRaises(AgentConfusionError):
            score_calibration(
                packets,
                [
                    _adjudication(
                        {**ep, "episode": {**ep["episode"], "trial_id": "d" * 64}},
                        "reviewer-1",
                        "confusion",
                    )
                ],
            )

    def test_empty_or_mismatched_review_samples_do_not_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = build_calibration(Path(tmp), [])
            self.assertFalse(empty["agreement"]["complete"])
            packets = build_calibration_packets(self._root_with_signals(tmp))
            packets["packets"]["reviewer-2"].pop()
            with self.assertRaises(AgentConfusionError):
                score_calibration(packets, [])

    def test_both_consumers_reject_wrong_episode_or_unobserved_ordinal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reads = [_read_part(name) for name in ("a", "a", "b", "b")]
            _make_trial(root, "a" * 64, {"messages": [{"parts": reads}]})
            packets = build_calibration_packets(root)
            item = packets["packets"]["reviewer-1"][0]
            self.assertEqual(item["evidence_ordinals"], [2, 4])
            reviews = [
                _adjudication(item, r, "confusion") for r in packets["reviewers"]
            ]
            self.assertTrue(score_calibration(packets, reviews)["complete"])
            split = deepcopy(reviews)
            split[0]["evidence_ordinals"] = [2]
            split[1]["evidence_ordinals"] = [4]
            with self.assertRaises(AgentConfusionError):
                score_calibration(packets, split)
            with self.assertRaises(AgentConfusionError):
                build_agent_confusion_report(root, split)
            for edit in (
                {"first_ordinal": 1},
                {"last_ordinal": 99},
                {"episode_id": "0" * 64},
                {},
            ):
                bad = deepcopy(reviews)
                bad[1]["episode"].update(edit)
                if not edit:
                    bad[1]["evidence_ordinals"] = [3]
                with self.assertRaises(AgentConfusionError):
                    score_calibration(packets, bad)
                with self.assertRaises(AgentConfusionError):
                    build_agent_confusion_report(root, bad)

    def test_ambiguity_is_neither_a_negative_nor_a_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root_with_signals(tmp)
            packets = build_calibration_packets(root)
            item = packets["packets"]["reviewer-1"][0]
            category = item["episode"]["category"]
            for other in ("ambiguous", "confusion", "not_confusion"):
                reviews = [
                    _adjudication(item, "reviewer-1", "ambiguous"),
                    _adjudication(item, "reviewer-2", other),
                ]
                overall = score_calibration(packets, reviews)["overall"]
                self.assertEqual(overall["ambiguous_involved"], 1)
                counts = build_agent_confusion_report(root, reviews)["categories"][
                    category
                ]
                self.assertEqual(counts["ambiguous_trials"], 1)
                self.assertEqual(counts["rejected_trials"], 0)
                self.assertEqual(counts["confirmed_trials"], 0)

    def test_cli_builds_packets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root_with_signals(tmp)
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = benchmark_main(
                    ["agent-confusion-calibration", "--results", str(root)]
                )
            self.assertEqual(code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(
                payload["schema"], "evalshot.agent-confusion-calibration.v3"
            )
            self.assertEqual(payload["episodes"], 2)

    def test_build_calibration_with_adjudications(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root_with_signals(tmp)
            packets = build_calibration_packets(root)
            adjudications = []
            for ep in packets["packets"]["reviewer-1"]:
                for reviewer in ("reviewer-1", "reviewer-2"):
                    adjudications.append(_adjudication(ep, reviewer, "not_confusion"))
            payload = build_calibration(root, adjudications)
            self.assertEqual(payload["agreement"]["overall"]["agree_not_confusion"], 2)


if __name__ == "__main__":
    unittest.main()
