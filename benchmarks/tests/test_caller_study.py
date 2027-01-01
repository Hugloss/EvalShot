"""Check sealed-turn projection. Run as a module for the full scripted control matrix."""
from __future__ import annotations

import itertools
import tempfile
import unittest
from unittest.mock import patch
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from benchmarks.adapters.caller_review import caller_profile
from benchmarks.harness.caller_pairs import CallerDiagnostics, CallerSlot, arm_order
from benchmarks.harness.caller_readback import CallerReadbackError, read_caller_campaign
from benchmarks.harness.caller_study import CallerReview, _observe, build_caller_study
from benchmarks.harness.caller_transition import ToolEvidence
from benchmarks.tests.test_caller_review import CallerFixture, ControlHost


class CallerStudyTests(unittest.TestCase):
    def test_monitor_failure_is_incomplete_and_keeps_exception_details_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = CallerFixture(Path(tmp))
            f.admit()
            with patch("benchmarks.tests.test_caller_review.Session.bind",
                       side_effect=ValueError("private controller diagnostic")):
                result = f.run(f.suite.trial_definitions()[0])
            self.assertEqual(result.status, "INCOMPLETE")
            record = read_caller_campaign(suite=f.suite, results_root=f.results_root)[0]
            self.assertNotIn("private controller diagnostic", str(record.bundle))
            row = _observe(None, record, caller_profile(f.suite), {}, set())
            self.assertEqual((row.status, row.use, row.tokens), ("INCOMPLETE", "unknown", None))

    def test_only_final_answer_and_both_turn_costs_survive_readback(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = CallerFixture(Path(tmp), comparator="baseline", channel="MCP",
                              cache="warm", replacement=True)
            f.admit()
            result = f.run(f.suite.trial_definitions()[0])
            self.assertEqual(result.status, "PASS")
            profile = caller_profile(f.suite)
            record = read_caller_campaign(suite=f.suite, results_root=f.results_root)[0]
            slot = CallerSlot("public", "replacement", "MCP", "warm", "low", "baseline",
                              record.replicate_id, record.subject_id, record.definition_id)
            seen = set()
            row = _observe(slot, record, profile, {}, seen)
            self.assertEqual((row.input_tokens, row.output_tokens, row.worker_requests), (24, 10, 1))
            self.assertEqual(row.use, "non_use")
            self.assertIsNone(row.diagnostics)
            with self.assertRaisesRegex(CallerReadbackError, "reused"):
                _observe(slot, record, profile, {}, seen)
            sha = record.bundle.receipt_sha256
            review = CallerReview(sha, "one", CallerDiagnostics(false_confirmations=0))
            with self.assertRaisesRegex(CallerReadbackError, "adjudication"):
                _observe(slot, record, profile, {sha: [review, replace(review, reviewer_id=" one ")]}, set())
            altered = deepcopy(record)
            altered.bundle.receipt["measurements"]["agent"]["input_tokens"] = 12
            with self.assertRaisesRegex(CallerReadbackError, "totals"):
                _observe(slot, altered, profile, {}, set())
            altered.bundle.receipt["status"] = "INVALID"
            prior = set()
            _observe(slot, altered, profile, {}, prior)
            with self.assertRaisesRegex(CallerReadbackError, "reused"):
                _observe(slot, record, profile, {}, prior)
            with self.assertRaisesRegex(ValueError, "incomplete caller schedule"):
                build_caller_study([(f.suite, f.results_root)])


def control_matrix(root: Path) -> dict:
    """Optional integration check with temporary Git checkouts and real sealed bundles."""
    fixture = CallerFixture(root, comparator="baseline", replacement=True)
    master = fixture.suite
    campaigns, reviews = [], []
    axes = itertools.product(("CLI", "MCP"), ("cold", "warm"), ("low", "high"), ("bare", "baseline"))
    for channel, cache, effort, comparator in axes:
        suite = deepcopy(master)
        cfg = suite.agents["reader"]["configuration"]["caller_review"]
        cfg.update(channel=channel, cache=cache, effort=effort, comparator=comparator)
        if comparator == "bare":
            suite.subjects.pop("baseline")
            suite.subjects["bare"] = {"id": "bare", "kind": "control", "adapter": "none"}
            suite.experiment["conditions"][0].update(id="bare", subject="bare")
        suite.experiment["execution_order"] = [
            dict(task_id="replacement", condition_id=arm, replicate_id=rep)
            for rep in [85101, 85102]
            for arm in arm_order("replacement", channel, cache, effort, comparator, rep)
        ]
        fixture.host = ControlHost()
        fixture.host.effort = effort
        fixture.results_root = root / "-".join((channel, cache, effort, comparator))
        fixture.kwargs.update(suite=suite, results_root=fixture.results_root)
        fixture.suite = suite
        fixture.admit()
        campaigns.append((suite, fixture.results_root))
        for row in suite.trial_definitions():
            fixture.host.tool = None
            if row["condition_id"] != "bare" and row["replicate_id"] == 85101:
                fixture.host.tool = ToolEvidence(
                    request_id="assisted", channel=channel, kind="command", duration_ms=4,
                    name="hashmarks" if channel == "CLI" else "hashmarks_structural_locality",
                    error="failure" if row["condition_id"] == "baseline" else None,
                )
            fixture.run(row)
        for record in read_caller_campaign(suite=suite, results_root=fixture.results_root):
            for reviewer in ("control-a", "control-b"):
                reviews.append(CallerReview(record.bundle.receipt_sha256, reviewer,
                                            CallerDiagnostics(false_confirmations=0)))
    return build_caller_study(campaigns, reviews=reviews)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        report = control_matrix(Path(temp))
    if (report["evidence_scope"] != "control" or report["scheduled"] != 64
            or report["receipts"] != 64 or len(report["strata"]) != 16):
        raise SystemExit("incomplete scripted matrix")
    for group in report["strata"]:
        candidate = group["arms"]["candidate"]
        bare = group["comparator"] == "bare"
        if (group["paired"]["gradeable"] != 2 or candidate["use"]["non_use"] != 1
                or candidate["use"]["used"] != 1
                or candidate["diagnostics"]["false_confirmations"]["observed"] != 2
                or not bare and group["arms"]["baseline"]["use"]["failed"] != 1
                or group["paired"]["followups"]["savings"] != (None if bare else 0)):
            raise SystemExit("invalid scripted comparison")
    print("Verified 64 scripted controls in 16 strata. No empirical result.")
