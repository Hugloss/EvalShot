"""One saved attempt must mean the same thing for status, reports and reuse."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from benchmarks.__main__ import _execute_run, main
from benchmarks.harness.bundle_writer import publish_bundle
from benchmarks.harness.campaign import campaign_status
from benchmarks.harness.campaign_authority import (
    CampaignAuthorityError,
    claim_launch,
    launch_state,
    record_interrupted_attempt,
)
from benchmarks.harness.identity import (
    REPLICATE_EVIDENCE_CONTRACT,
    REPLICATE_SCORE_CONTRACT,
    TRIAL_OUTCOME_CONTRACT,
    canonical_json,
    execution_evidence_id,
    score_projection_id,
)
from benchmarks.harness.regrade import RegradeError, project_campaign_receipts
from benchmarks.harness.report import ReportError, build_report
from benchmarks.harness.runner import TrialRunnerError, reuse_completed_trial
from benchmarks.tests.test_authority_epoch_recovery import (
    _authority,
    _campaign,
    _suite,
    _write_campaign,
)


class LaunchLineageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.suite = _suite()
        self.suite.subjects["none"]["adapter"] = "none"
        self.suite.agents["agent"]["adapter"] = "fake"
        self.suite.tasks["task-a"]["oracle"] = {"adapter": "fake"}
        self.definition = self.suite.trial_definitions()[0]["definition_id"]
        self.campaign = _campaign(_authority(), self.definition)
        _write_campaign(self.root, self.campaign)
        self.trial = "1" * 64
        self.selection = dict(
            suite=self.suite,
            results_root=self.root,
            selected_definitions={self.definition},
        )
        self.identity = dict(
            results_root=self.root, definition_id=self.definition, trial_id=self.trial
        )
        self.launch = dict(self.identity, campaign=self.campaign)

    def publish(self, attempt):
        task = self.suite.tasks["task-a"]
        condition = self.suite.expanded_condition(
            self.suite.experiment["conditions"][0]
        )
        campaign_id = self.campaign["campaign_id"]
        grade = {"passed": True, "valid": True}
        raw = b"fixture"
        evidence = execution_evidence_id(
            task=task,
            condition=condition,
            trial=0,
            replicate_id=1,
            subject_identity={},
            agent_identity={},
            harness_identity={},
            environment_identity={},
            mutation_identity=None,
            agent_answer="ok",
            workspace_root=str(self.root),
            location_observation=None,
            agent_trace_sha256=hashlib.sha256(raw).hexdigest(),
            campaign_id=campaign_id,
            admitted_state_sha256="a" * 64,
        )
        projection = score_projection_id(
            execution_evidence=evidence,
            oracle_identity={},
            contract=REPLICATE_SCORE_CONTRACT,
        )
        observations = [
            ("agent.started", {"attempt": attempt}),
            (
                "agent.completed",
                {"payload": {"final_message": "ok"}, "measurements": {}},
            ),
            ("oracle.graded", {"payload": grade}),
            (
                "trial.outcome",
                {
                    "contract": TRIAL_OUTCOME_CONTRACT,
                    "definition_id": self.definition,
                    "projection_identity": projection,
                    "status": "PASS",
                },
            ),
        ]
        if attempt is None:
            observations.pop(0)
        events = b"".join(
            canonical_json(
                dict(sequence=i, trial_id=self.trial, kind=kind, payload=payload)
            )
            for i, (kind, payload) in enumerate(observations)
        )
        seal = dict(
            trial_id=self.trial,
            event_count=len(observations),
            events_sha256=hashlib.sha256(events).hexdigest(),
        )
        publish_bundle(
            results_root=self.root,
            trial_id=self.trial,
            artifacts={
                "events": ("events.jsonl", events),
                "events_seal": ("events-seal.json", canonical_json(seal)),
                "agent_trace": ("trace", raw),
            },
            receipt={
                "definition_id": self.definition,
                "trial_id": self.trial,
                "status": "PASS",
                "task": task,
                "experiment": self.suite.experiment,
                "condition": condition,
                "authority": {
                    "agent": {},
                    "subject": {},
                    "environment": {},
                    "harness": {},
                    "mutation": None,
                    "oracle": {"declared": {}},
                },
                "measurements": {"agent": {}},
                "scoring": {"oracle_grade": grade, "projection_identity": projection},
                "execution": {
                    "trial_index": 0,
                    "replicate_id": 1,
                    "campaign_id": campaign_id,
                    "admitted_state_sha256": "a" * 64,
                    "events": seal,
                    "agent_answer": "ok",
                    "workspace_root": str(self.root),
                    "location_observation": None,
                    "evidence_contract": REPLICATE_EVIDENCE_CONTRACT,
                    "evidence_identity": evidence,
                    "outcome_contract": TRIAL_OUTCOME_CONTRACT,
                },
            },
        )

    def assert_rejected(self):
        with self.subTest(path="status"):
            status = campaign_status(**self.selection)
            self.assertFalse(status["qualified"])
            self.assertEqual(status["health"]["integrity"], "FAIL")
        with (
            self.subTest(path="report"),
            self.assertRaisesRegex(ReportError, "attempt"),
        ):
            build_report(**self.selection)
        with (
            self.subTest(path="regrade"),
            self.assertRaisesRegex(RegradeError, "attempt"),
        ):
            project_campaign_receipts(
                suite=self.suite,
                source_results=self.root,
                selected_definitions={self.definition},
            )
        with self.subTest(path="launch"):
            try:
                state = launch_state(**self.launch)
            except CampaignAuthorityError as exc:
                self.assertIn("attempt", str(exc))
            else:
                self.assertEqual(state, "CORRUPT")
        with (
            self.subTest(path="reuse"),
            self.assertRaisesRegex(TrialRunnerError, "attempt"),
        ):
            reuse_completed_trial(**self.identity)

    def test_existing_trial_with_missing_or_foreign_claim_cannot_relaunch(self):
        self.publish(claim_launch(**self.launch))
        path = self.root / ".campaign/claims" / f"{self.definition}.json"
        claim = json.loads(path.read_bytes())
        path.unlink()
        with self.subTest(claim="missing"):
            self.assertEqual(launch_state(**self.launch), "CORRUPT")
        path.write_bytes(canonical_json({**claim, "trial_id": "2" * 64}))
        with self.subTest(claim="different"):
            self.assertEqual(launch_state(**self.launch), "CORRUPT")

    def test_claim_cannot_skip_interruption_record(self):
        self.publish(claim_launch(**self.launch))
        path = self.root / ".campaign/claims" / f"{self.definition}.json"
        claim = json.loads(path.read_bytes())
        path.write_bytes(canonical_json({**claim, "attempt": 2}))
        self.assert_rejected()

        with (
            patch("benchmarks.__main__.load_suite", return_value=self.suite),
            patch(
                "benchmarks.__main__._resolve_config",
                return_value=SimpleNamespace(runtime_environment=lambda: {}),
            ),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(
                main(["status", "--suite", "fixture", "--results", str(self.root)]), 2
            )
        with (
            patch("benchmarks.__main__.run_campaign_rows") as run,
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            self.assertEqual(
                _execute_run(
                    None,
                    self.suite,
                    self.suite.trial_definitions(),
                    SimpleNamespace(results=self.root),
                    self.campaign,
                    {},
                    None,
                ),
                2,
            )
            self.assertIn("integrity", stderr.getvalue())
            run.assert_not_called()

    def test_current_receipt_cannot_omit_the_launch_attempt(self):
        claim_launch(**self.launch)
        self.publish(None)
        self.assert_rejected()

    def test_even_a_contiguous_claim_must_match_the_sealed_start(self):
        claim_launch(**self.launch)
        record_interrupted_attempt(**self.launch)
        self.assertEqual(claim_launch(**self.launch), 2)
        self.publish(1)
        self.assert_rejected()

    def test_next_attempt_after_preserved_interruption_is_usable(self):
        claim_launch(**self.launch)
        record_interrupted_attempt(**self.launch)
        self.publish(claim_launch(**self.launch))
        self.assertTrue(campaign_status(**self.selection)["qualified"])
        self.assertEqual(
            build_report(**self.selection)["campaign_qualification"]["status"],
            "QUALIFIED",
        )
        self.assertEqual(launch_state(**self.launch), "COMPLETE")
        self.assertTrue(reuse_completed_trial(**self.identity).reused)
