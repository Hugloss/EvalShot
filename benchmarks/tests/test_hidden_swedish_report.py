"""SVTEST001 aggregation controls. All materials and signatures are fictional."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.adapters.completion import exchange_trace
from benchmarks.harness import campaign_authority as authority, report
from benchmarks.harness.identity import REPLICATE_EVIDENCE_CONTRACT, TRIAL_OUTCOME_CONTRACT, digest
from benchmarks.swedish_language import hidden, hidden_report
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture, signed_fixture


class HiddenReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "PRIVATE-campaign"
        self.fixture = HiddenFixture()
        self.suite = self.fixture.build({
            "url": "file:///PRIVATE", "commit": "1" * 40, "tree": "2" * 40,
        })
        self.rows = self.suite.trial_definitions()
        self.campaign = authority.publish_campaign_authority(self.root, {
            "contract": "benchmark-campaign-authority.v6", "backend": "native",
            "suite_identity": authority.campaign_suite_identity(self.suite),
            "selected_definitions": sorted(row["definition_id"] for row in self.rows),
            "task_conditions": {
                task: {
                    slot: {"harness": {"commit": "4" * 40, "tree": "5" * 40,
                                       "working_copy_clean": True}}
                    for slot in self.suite.agents
                }
                for task in self.suite.tasks
            },
        })
        self.captures, self.bundles = {}, []
        # Isolate report logic using synthetic projections. The exchange
        # integration tests exercise the real native bundle reader separately.
        self.enterContext(patch.object(report, "_receipts", return_value=self.bundles))

    def add(self, kind, slot="first", arm="original", answer=None, *, retry=False):
        case = self.fixture.ids[kind]
        task, = [t for t in self.suite.tasks.values()
                 if t["oracle"]["configuration"]["case_id"] == case
                 and t["oracle"]["configuration"]["arm"] == arm]
        row, = [r for r in self.rows if r["condition_id"] == slot and r["task_id"] == task["id"]]
        condition = self.suite.expanded_condition(next(
            c for c in self.suite.experiment["conditions"] if c["id"] == slot))
        definition, trial_id = row["definition_id"], digest(["trial", row["definition_id"]])
        launch = dict(results_root=self.root, campaign=self.campaign,
                      definition_id=definition, trial_id=trial_id)
        if retry:
            authority.claim_launch(**launch)
            authority.record_interrupted_attempt(**launch)
        attempt = authority.claim_launch(**launch)
        expected, request = hidden.HiddenCompletion.assignment(
            suite=self.suite, task=task, condition=condition, campaign_id=self.campaign["campaign_id"],
            definition_id=definition, trial_id=trial_id, attempt=attempt, replicate_id=0)
        if answer is None:
            answer = self.fixture.answers[case, arm]
        capture = signed_fixture(expected, request, answer, self.fixture.keys[slot])
        self.captures[trial_id, attempt] = capture
        pin = sha256(capture.receipt).hexdigest()
        trace = exchange_trace(expected, capture, pin)
        grade = hidden.grade(self.suite, task, answer)
        self.bundles.append({
            "status": "PASS" if grade["passed"] else "FAIL", "trial_id": trial_id,
            "task": task, "definition_id": definition, "condition": condition,
            "execution": {
                "campaign_id": self.campaign["campaign_id"], "agent_answer": answer,
                "evidence_contract": REPLICATE_EVIDENCE_CONTRACT,
                "outcome_contract": TRIAL_OUTCOME_CONTRACT,
                "agent_terminal": {"type": "turn.completed", "receipt_sha256": pin},
                "artifacts": {"agent_trace": {"sha256": sha256(trace).hexdigest()}},
            },
            "scoring": {"oracle_grade": grade},
        })
        return trial_id, attempt

    def compare(self):
        value = hidden_report.compare(
            suite=self.suite, results_root=self.root, expected_campaign_id=self.campaign["campaign_id"],
            captures=self.captures, keys=self.fixture.keys)
        self.assertEqual(value["campaign_qualification"], "UNQUALIFIED")
        self.assertIs(value["publication_authorized"], False)
        self.assertIs(value["model_inference_verified"], False)
        self.assertIsNone(value["winner"])
        self.assertNotRegex(json.dumps(value), r"PRIVATE|fictional/|[a-f0-9]{64}|choice_id|normalized_actual")
        return value

    def reject(self):
        with self.assertRaisesRegex(ValueError, "^SVTEST001 comparison evidence rejected$") as exc:
            self.compare()
        self.assertIsNone(exc.exception.__context__)

    def test_empty_snapshot_keeps_every_track_and_all_planned_decisions(self):
        value = self.compare()
        self.assertEqual(value["accounting"]["unlaunched"], 34)
        self.assertEqual(len(value["by_track"]), 8)
        outcomes = value["by_track"]["compounds"]["by_outcome"]
        self.assertEqual(outcomes["boundary_compound"]["pairs"][0]["planned"], 1)
        self.assertEqual(outcomes["compound_meaning"]["pairs"][0]["missing"], 2)

    def test_boundary_does_not_require_swapped_or_infer_semantic_success(self):
        self.add("boundary", retry=True)
        self.add("boundary", "second", answer="null")
        value = self.compare()
        self.assertEqual(value["accounting"]["archived_interruptions"], 1)
        self.assertEqual(value["accounting"]["launch_attempts"], 3)
        self.assertEqual(value["accounting"]["planned"], 34)
        outcomes = value["by_track"]["compounds"]["by_outcome"]
        boundary = outcomes["boundary_compound"]
        first, second = boundary["by_model"]
        self.assertEqual(first["original"]["matched_gaps"], 1)
        self.assertEqual(second["original"]["abstentions"], 1)
        self.assertNotIn("swapped", first)
        self.assertEqual(boundary["pairs"][0]["first_only_correct"], 1)
        self.assertEqual(outcomes["compound_meaning"]["pairs"][0]["gradeable"], 0)

    def test_context_alignment_and_distinct_synonym_axes(self):
        for slot in self.fixture.keys:
            self.add("synonym", slot)
            self.add("compound_meaning", slot)
        self.add("synonym", "first", "swapped")
        self.add("compound_meaning", "first", "swapped", '{"answers":[true,true]}')
        self.add("compound_meaning", "second", "swapped")
        changed = json.loads(self.fixture.answers[self.fixture.ids["synonym"], "swapped"])
        changed["answers"][0]["equivalent"] = True
        self.add("synonym", "second", "swapped", json.dumps(changed))
        tracks = self.compare()["by_track"]
        meaning = tracks["compounds"]["by_outcome"]["compound_meaning"]
        self.assertEqual(meaning["pairs"][0]["second_only_correct"], 1)
        self.assertEqual(meaning["by_model"][0]["swapped"]["false_positives"], 1)
        synonyms = tracks["synonyms"]["by_outcome"]
        self.assertEqual(synonyms["grammatical"]["pairs"][0]["both_correct"], 2)
        self.assertEqual(synonyms["equivalent"]["pairs"][0]["first_only_correct"], 1)
        self.assertEqual(synonyms["equivalent"]["by_model"][1]["swapped"]["unsafe_guesses"], 1)

    def test_explicit_abstention_differs_from_malformed_response(self):
        self.add("reference")
        self.add("reference", arm="swapped")
        self.add("reference", "second", answer="PRIVATE_UNKNOWN")
        self.add("reference", "second", "swapped")
        outcome = self.compare()["by_track"]["reference"]["by_outcome"]["choice"]
        first, second = outcome["by_model"]
        self.assertEqual((first["jointly_correct"], first["original"]["abstentions"]), (1, 1))
        self.assertEqual((second["ungradeable_answers"], second["original"]["abstentions"]), (1, 0))
        self.assertEqual(outcome["pairs"][0]["missing"], 1)

    def test_orders_do_not_fill_one_anothers_gaps(self):
        self.add("syntax")
        self.add("syntax", "second", "swapped")
        self.add("syntax", "second", answer="b")
        outcome = self.compare()["by_track"]["syntax"]["by_outcome"]["choice"]
        first, second = outcome["by_model"]
        self.assertEqual((first["original"]["correct"], first["gradeable"]), (1, 0))
        self.assertEqual((second["gradeable"], second["jointly_correct"]), (1, 0))
        self.assertEqual(outcome["pairs"][0]["gradeable"], 0)
        self.add("syntax", "first", "swapped")
        completed = self.compare()["by_track"]["syntax"]["by_outcome"]["choice"]
        self.assertEqual(completed["pairs"][0]["first_only_correct"], 1)

    def test_expiration_allows_prior_observations_but_does_not_relax_key_checks(self):
        self.add("reading")
        self.add("reading", arm="swapped")
        original = self.compare()
        with patch.object(hidden.time, "time", return_value=4_200_000_000):
            with self.assertRaises(ValueError):
                hidden.validate_suite(self.suite)
            self.assertEqual(self.compare(), original)
            with patch.dict(self.fixture.keys, first=b"wrong" * 8):
                self.reject()

    def test_missing_and_replayed_receipts_leave_gaps(self):
        key = self.add("syntax")
        other = self.add("syntax", "second")
        del self.captures[key]
        self.assertEqual(self.compare()["accounting"]["missing_captures"], 1)
        self.captures[key] = self.captures[other]
        self.assertEqual(self.compare()["accounting"]["rejected_captures"], 1)
        self.captures[other] = replace(self.captures[other], response=b"PRIVATE")
        accounting = self.compare()["accounting"]
        self.assertEqual((accounting["gradeable"], accounting["rejected_captures"]), (0, 2))

    def test_contradictory_evidence_and_foreign_claims_reject_without_echo(self):
        key = self.add("syntax", retry=True)
        row = self.bundles[0]
        for target, field in (
            (row["execution"], "agent_answer"),
            (row["execution"]["agent_terminal"], "receipt_sha256"),
            (row["execution"]["artifacts"]["agent_trace"], "sha256"),
            (row["scoring"]["oracle_grade"], "metrics"),
        ):
            with self.subTest(field=field), patch.dict(target, {field: "PRIVATE"}):
                self.reject()
        for foreign in ((key[0], 1), (digest("foreign"), 2)):
            with patch.dict(self.captures, {foreign: self.captures[key]}):
                self.reject()
        self.bundles.append(row)
        self.reject()
