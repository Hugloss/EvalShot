"""Synthetic comparison controls over private receipt projections and signed bytes."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.adapters import swedish
from benchmarks.harness import campaign_authority as authority, report
from benchmarks.harness.identity import REPLICATE_EVIDENCE_CONTRACT, TRIAL_OUTCOME_CONTRACT, digest
from benchmarks.swedish_language import choice_oracle, trials, verified_pairs
from benchmarks.tests.test_swedish_exchange import signed_fixture


class VerifiedPairsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "PRIVATE-campaign"
        self.keys = {"PRIVATE-first": b"A" * 32, "PRIVATE-second": b"B" * 32}
        self.captures, self.bundles = {}, []

    def freeze(self, replicates=(7,), override=None):
        self.suite = trials.build_suite(
            repository={"url": "file:///PRIVATE", "commit": "1" * 40, "tree": "2" * 40},
            models={slot: {
                "model": slot, "weights_sha256": digest(slot), "temperature": 0, "max_tokens": 6,
                "provider": {"host_build_sha256": digest("host"), "runtime_sha256": digest(slot)},
            } for slot in self.keys},
            case_ids=("sw01-d71d9a", "sw01-d9d12e"), replicate_ids=replicates,
        )
        rows = self.suite.trial_definitions()
        campaign = authority.publish_campaign_authority(self.root, {
            "contract": "benchmark-campaign-authority.v6", "backend": "native",
            "suite_identity": authority.campaign_suite_identity(self.suite),
            "selected_definitions": sorted(row["definition_id"] for row in rows),
        })
        self.campaign_id = campaign["campaign_id"]
        conditions = {c["id"]: self.suite.expanded_condition(c)
                      for c in self.suite.experiment["conditions"]}
        for row in rows:
            definition = row["definition_id"]
            trial = digest(["trial", definition])
            task = self.suite.tasks[row["task_id"]]
            slot = row["condition_id"]
            attempt = authority.claim_launch(results_root=self.root, campaign=campaign,
                                             definition_id=definition, trial_id=trial)
            expected, request = swedish.assignment(
                task=task, condition=conditions[slot], campaign_id=self.campaign_id,
                definition_id=definition, trial_id=trial, attempt=attempt,
                replicate_id=row["replicate_id"],
            )
            # The first slot returns the authored key, the second is position-biased.
            answer = "a"
            if slot == "PRIVATE-first":
                if override is not None:
                    answer = override
                elif expected.case_id == digest("sw01-d9d12e"):
                    answer = "null"
                elif expected.arm == "swapped":
                    answer = "b"
            capture = signed_fixture(expected, request, answer, self.keys[slot])
            self.captures[trial, attempt] = capture
            receipt_hash = sha256(capture.receipt).hexdigest()
            trace_hash = sha256(swedish.exchange_trace(expected, capture, receipt_hash)).hexdigest()
            grade = choice_oracle.decision(expected.case_id, expected.arm, answer)
            del grade["schema"]
            self.bundles.append({
                "status": "PASS" if grade["passed"] else "FAIL", "trial_id": trial,
                "task": task, "definition_id": definition, "condition": conditions[slot],
                "execution": {
                    "campaign_id": self.campaign_id, "evidence_contract": REPLICATE_EVIDENCE_CONTRACT,
                    "outcome_contract": TRIAL_OUTCOME_CONTRACT, "agent_answer": answer,
                    "agent_terminal": {"type": "turn.completed", "receipt_sha256": receipt_hash},
                    "artifacts": {"agent_trace": {"sha256": trace_hash}},
                },
                "scoring": {"oracle_grade": {**grade, "valid": True}},
            })

    def compare(self):
        # Isolate the consumer with synthetic bundle projections. The native
        # exchange integration separately exercises the sealed bundle reader.
        with patch.object(report, "_receipts", return_value=self.bundles):
            output = verified_pairs.compare(
                suite=self.suite, results_root=self.root, expected_campaign_id=self.campaign_id,
                captures=self.captures, keys=self.keys)
        self.assertNotIn("PRIVATE", json.dumps(output))
        self.assertNotRegex(json.dumps(output), r"[a-f0-9]{64}|sw01-|choice_id")
        self.assertEqual(output["campaign_qualification"], "UNQUALIFIED")
        self.assertFalse(output["model_inference_verified"])
        self.assertIsNone(output["winner"])
        return output["by_track"]["syntax"]

    def reject(self):
        with self.assertRaisesRegex(ValueError, "^SWLANG001 comparison evidence rejected$"):
            self.compare()

    def test_orders_replicates_and_discordance(self):
        self.freeze((7, 9))
        track = self.compare()
        self.assertEqual((track["cases"], track["contrast_groups"], track["replicates"]), (2, 1, 2))
        first, second = track["by_model"]
        self.assertEqual((first["planned"], first["gradeable"], first["both_correct"]), (4, 4, 4))
        self.assertEqual((first["ambiguous_abstentions"], first["unsafe_cases"]), (4, 0))
        self.assertEqual((first["coverage"], first["selected_precision"]), (1, 1))
        self.assertEqual((second["original_correct"], second["swapped_correct"]), (2, 0))
        self.assertEqual((second["both_correct"], second["unsafe_cases"]), (0, 2))
        pair, = track["pairs"]
        self.assertEqual((pair["discordant_pairs"], pair["second_minus_first_correct"]), (4, -4))
        self.bundles.reverse()
        self.assertEqual(self.compare(), track)

    def test_absent_rejected_and_replayed_exchanges_have_no_credit(self):
        self.freeze()
        key, other = list(self.captures)[0:3:2]
        original = self.captures.pop(key)
        track = self.compare()
        first = track["by_model"][0]
        self.assertEqual((first["matched_presentations"], first["missing_captures"]), (3, 1))
        self.assertEqual((track["pairs"][0]["planned"], track["pairs"][0]["gradeable"]), (2, 1))
        for capture in (self.captures[other], replace(original, request=original.request + b" "),
                        replace(original, response=original.response + b" ")):
            self.captures[key] = capture
            first = self.compare()["by_model"][0]
            self.assertEqual((first["rejected_captures"], first["gradeable"]), (1, 1))

    def test_signed_answer_contradicts_sealed_text_terminal_or_oracle(self):
        self.freeze()
        row = self.bundles[0]
        for data, field, changed in (
            (row["execution"], "agent_answer", row["execution"]["agent_answer"] + " "),
            (row["execution"]["agent_terminal"], "receipt_sha256", digest("forged")),
            (row["execution"]["artifacts"]["agent_trace"], "sha256", digest("wrong-trace")),
            (row["scoring"]["oracle_grade"], "normalized_actual", {"choice_id": "b"}
             if row["execution"]["agent_answer"] != "b" else {"choice_id": "a"}),
        ):
            with self.subTest(field=field), patch.dict(data, {field: changed}):
                self.reject()

    def test_no_capture_and_invalid_output_never_become_abstentions(self):
        self.freeze(override="invalid")
        first = self.compare()["by_model"][0]
        self.assertEqual((first["ungradeable_answers"], first["gradeable"]), (4, 0))
        self.assertEqual((first["ambiguous_abstentions"], first["clear_abstentions"]), (0, 0))
        self.captures.clear()
        track = self.compare()
        self.assertEqual(track["pairs"][0]["missing"], 2)
        self.assertIsNone(track["by_model"][0]["selected_precision"])
        self.assertEqual(track["by_model"][0]["missing_captures"], 4)

    def test_explicit_abstentions_and_wrong_verification_key(self):
        self.freeze(override="null")
        first = self.compare()["by_model"][0]
        self.assertEqual((first["clear_abstentions"], first["ambiguous_abstentions"]), (2, 2))
        self.assertEqual((first["both_correct"], first["coverage"]), (1, 0))
        self.keys["PRIVATE-first"] = b"X" * 32
        first = self.compare()["by_model"][0]
        self.assertEqual((first["rejected_captures"], first["gradeable"]), (4, 0))

    def test_foreign_stale_and_duplicate_inputs_reject_entire_report(self):
        self.freeze()
        (trial, attempt), capture = next(iter(self.captures.items()))
        for key in ((digest("foreign"), attempt), (trial, attempt + 1), (trial, True)):
            original = self.captures.pop((trial, attempt))
            self.captures[key] = capture
            self.reject()
            del self.captures[key]
            self.captures[trial, attempt] = original
        self.bundles.append(self.bundles[0])
        self.reject()
