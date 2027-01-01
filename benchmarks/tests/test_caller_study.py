"""Check sealed-turn projection. Run as a module for the full scripted control matrix."""
from __future__ import annotations

import itertools
import tempfile
import unittest
from unittest.mock import patch
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from benchmarks.adapters.caller_review import ADAPTER_V2, SCHEMA_V2, caller_profile
from benchmarks.harness.caller_pairs import (CallerDiagnostics, CallerSlot, TargetLocationEvidence,
                                               arm_order, paired_arm_order)
from benchmarks.harness.caller_readback import CallerReadbackError, read_caller_campaign
from benchmarks.harness.caller_study import CallerReview, _observe, build_caller_study
from benchmarks.harness.caller_transition import ToolEvidence
from benchmarks.harness.admission import TrialAdmissionError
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


class GenericCallerStudyTests(unittest.TestCase):
    def fixture(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        f = CallerFixture(root, replacement=True)
        suite = f.suite
        agent = suite.agents["reader"]
        agent["adapter"] = ADAPTER_V2
        config = agent["configuration"]["caller_review"]
        config.update(schema=SCHEMA_V2, split="validation", transitions={"renamed-invoice": f.plan.digest})
        cases = ["renamed-invoice", "static-invoice"]
        repeats = [11, 19, 23, 71]
        config["design"] = dict(namespace="invoice-review-v1", splits=["validation"],
                                interfaces=["CLI"], caches=["cold"], efforts=["low"],
                                comparators=["bare"], replicate_ids=repeats, candidate_arm="candidate",
                                bare_arm="bare", cases_by_split={"validation": cases})
        task = suite.tasks.pop("replacement")
        suite.tasks.update({case: dict(task, id=case) for case in cases})
        suite.experiment["tasks"] = cases
        for cond in suite.experiment["conditions"]:
            cond.update(trials=len(repeats), replicate_ids=repeats)
        from benchmarks.adapters.caller_review import parse_caller_profile
        design = parse_caller_profile(agent).design
        suite.experiment["execution_order"] = [
            dict(task_id=case, condition_id=arm, replicate_id=rep)
            for case in cases for rep in repeats
            for arm in paired_arm_order(design, case, "CLI", "cold", "low", "bare", rep)
        ]
        return f

    def test_generic_design_admission_rejects_drift(self):
        f = self.fixture()
        original = deepcopy(f.suite)
        for mutate in (
            lambda s, c: c.update(schema="evalshot.caller-review.v1"),
            lambda s, c: c["design"].update(interfaces=["other"]),
            lambda s, c: c["design"].update(replicate_ids=[11, 19, 23]),
            lambda s, c: c["design"]["cases_by_split"].update(validation=["static-invoice", "renamed-invoice"]),
            lambda s, c: c["transitions"].update(other="a"*64),
            lambda s, c: s.experiment["execution_order"].reverse(),
            lambda s, c: s.tasks["static-invoice"]["contamination"].update(allowed_change_globs=["*"]),
        ):
            with self.subTest(mutation=mutate):
                suite = deepcopy(original)
                mutate(suite, suite.agents["reader"]["configuration"]["caller_review"])
                with self.assertRaises(ValueError):
                    caller_profile(suite)
        f.kwargs.update(suite=original)
        with self.assertRaisesRegex(TrialAdmissionError, "monitor"):
            from benchmarks.harness.campaign_authority import admit_campaign
            admit_campaign(**f.kwargs, rows=original.trial_definitions())
        self.assertEqual(f.host.prompts, [])

    def test_custom_cases_repeats_and_sealed_negative_evidence(self):
        f = self.fixture()
        plan = f.plan
        f.admit()
        for row in f.suite.trial_definitions():
            f.plan = plan if row["task_id"] == "renamed-invoice" else None
            result = f.run(row)
            self.assertEqual(result.status, "PASS" if f.plan else "FAIL")
        reviews = []
        for record in read_caller_campaign(suite=f.suite, results_root=f.results_root):
            for reviewer in ("one", "two"):
                evidence = TargetLocationEvidence(
                    expected=(("invoice", "a.py", 2, "direct"),),
                    observed=(("unrelated", "a.py", 2, "direct"),),
                )
                reviews.append(CallerReview(record.bundle.receipt_sha256, reviewer,
                                            CallerDiagnostics(exact=evidence)))
        report = build_caller_study([(f.suite, f.results_root)], reviews=reviews)
        self.assertEqual((report["evidence_scope"], report["scheduled"], report["receipts"]),
                         ("control", 16, 16))
        self.assertEqual(report["design"]["replicate_ids"], [11, 19, 23, 71])
        group = report["strata"][0]
        repeats = group["repeats"]
        self.assertEqual([r["candidate_status"] for r in repeats], ["PASS"]*4 + ["FAIL"]*4)
        self.assertEqual(report["schema"], "evalshot.paired-review.v2")
        self.assertEqual(group["paired"]["gradeable"], 8)
        self.assertEqual(group["paired"]["tokens"]["measured_pairs"], 8)
        self.assertEqual(group["paired"]["tokens"]["qualified_pairs"], 4)
        self.assertIsNone(group["paired"]["tokens"]["saved_percent"])
        self.assertEqual(group["paired"]["accuracy_difference"], 0)
        for arm in ("candidate", "bare"):
            evidence = group["arms"][arm]["diagnostics"]["exact"]
            self.assertEqual((evidence["true"], evidence["missed"], evidence["spurious"]), (0, 8, 8))
        with self.assertRaisesRegex(CallerReadbackError, "mixed caller study designs"):
            changed = deepcopy(f.suite)
            changed.agents["reader"]["configuration"]["caller_review"]["design"]["namespace"] = "other"
            # Recompute the altered schedule to make this a well-formed independent design.
            from benchmarks.adapters.caller_review import parse_caller_profile
            d = parse_caller_profile(changed.agents["reader"]).design
            changed.experiment["execution_order"] = [
                dict(task_id=case, condition_id=arm, replicate_id=rep)
                for case in changed.experiment["tasks"] for rep in d.replicate_ids
                for arm in paired_arm_order(d, case, "CLI", "cold", "low", "bare", rep)
            ]
            build_caller_study([(f.suite, f.results_root), (changed, f.results_root)], reviews=reviews)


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
