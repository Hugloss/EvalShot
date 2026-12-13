"""Real command grades and sealed synthetic receipts through canonical reports."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.bundle import verify_bundle
from benchmarks.harness.identity import (
    REPLICATE_EVIDENCE_CONTRACT,
    REPLICATE_SCORE_CONTRACT,
    canonical_json,
    digest,
    execution_evidence_id,
    score_projection_id,
)
from benchmarks.harness.model import Observation
from benchmarks.harness.receipt import write_receipt
import benchmarks.tests.test_edit_verifier_localization as fixture


class EditVerifierPublishedReportTests(unittest.TestCase):
    def report(self, answers: list[str]) -> dict:
        cases = fixture.EditVerifierLocalizationTests()
        cases.setUp()
        suite = cases.suite
        rows = [
            row for row in suite.trial_definitions()
            if row["task_id"] == "py-service"
            and row["condition_id"] == "none-codex-native"
        ]
        self.assertEqual(len(rows), len(answers))
        task = suite.tasks["py-service"]
        adapter = build_oracle(task["oracle"], timeout_seconds=5, suite_root=fixture.SUITE)
        declared_oracle = dataclasses.asdict(adapter.identity())
        condition = suite.expanded_condition(next(
            item for item in suite.experiment["conditions"]
            if item["id"] == "none-codex-native"
        ))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            context = cases._workspace(root, "py-service")
            results = root / "results"
            claims = results / ".campaign/claims"
            claims.mkdir(parents=True)
            campaign = {
                "contract": "benchmark-campaign-authority.v1",
                "selected_definitions": [row["definition_id"] for row in rows],
            }
            campaign_id = digest(campaign)
            campaign["campaign_id"] = campaign_id
            (claims.parent / "authority.json").write_bytes(canonical_json(campaign))
            for index, (row, answer) in enumerate(zip(rows, answers)):
                grade = adapter.grade(context, Observation({"final_message": answer}, ""))
                self.assertTrue(grade.payload["valid"])
                trial_id = f"{index + 1:064x}"
                (claims / f"{row['definition_id']}.json").write_bytes(canonical_json({
                    "campaign_id": campaign_id,
                    "definition_id": row["definition_id"],
                    "trial_id": trial_id,
                    "attempt": 1,
                }))
                bundle = results / trial_id
                bundle.mkdir()
                seal = {
                    "trial_id": trial_id,
                    "event_count": 0,
                    "events_sha256": hashlib.sha256(b"").hexdigest(),
                }
                artifacts = {}
                for name, filename, content in (
                    ("events", "events.jsonl", b""),
                    ("events_seal", "events.jsonl.seal.json", canonical_json(seal)),
                    ("agent_trace", "agent-trace.jsonl", canonical_json({"synthetic": True, "answer": answer})),
                ):
                    (bundle / filename).write_bytes(content)
                    artifacts[name] = {"path": filename, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
                authority = {
                    "subject": {"available": False},
                    "agent": {},
                    "harness": {"model_free_fixture": True},
                    "environment": {},
                    "mutation": None,
                    "oracle": {"declared": declared_oracle},
                }
                execution_inputs = {
                    "task": task,
                    "condition": condition,
                    "trial": row["trial"],
                    "replicate_id": row["replicate_id"],
                    "campaign_id": campaign_id,
                    "admitted_state_sha256": "a" * 64,
                    "subject_identity": authority["subject"],
                    "agent_identity": authority["agent"],
                    "harness_identity": authority["harness"],
                    "environment_identity": authority["environment"],
                    "mutation_identity": None,
                    "agent_answer": answer,
                    "workspace_root": str(context.workspace),
                    "location_observation": None,
                    "agent_trace_sha256": artifacts["agent_trace"]["sha256"],
                }
                evidence_id = execution_evidence_id(**execution_inputs)
                write_receipt(bundle, {
                    "definition_id": row["definition_id"],
                    "trial_id": trial_id,
                    "experiment": suite.experiment,
                    "task": task,
                    "condition": condition,
                    "status": "PASS" if grade.payload["passed"] else "FAIL",
                    "authority": authority,
                    "execution": {
                        "trial_index": row["trial"],
                        "replicate_id": row["replicate_id"],
                        "campaign_id": campaign_id,
                        "admitted_state_sha256": "a" * 64,
                        "events": seal,
                        "artifacts": artifacts,
                        "agent_answer": answer,
                        "workspace_root": str(context.workspace),
                        "location_observation": None,
                        "evidence_contract": REPLICATE_EVIDENCE_CONTRACT,
                        "evidence_identity": evidence_id,
                    },
                    "scoring": {
                        "projection_identity": score_projection_id(
                            execution_evidence=evidence_id,
                            oracle_identity=declared_oracle,
                            contract=REPLICATE_SCORE_CONTRACT,
                        ),
                        "oracle_grade": grade.payload,
                    },
                    "measurements": {"agent": {}},
                    "reason": grade.payload["reason"],
                })
                self.assertEqual(verify_bundle(bundle), (True, None))
            # Use canonical bundle/claim verification; no projected-receipt or
            # mocked report bypass. The agent traces remain synthetic fixtures.
            return fixture.scorer.score(
                suite_root=fixture.SUITE,
                results=results,
                agents=("codex-native",),
                definition_ids=tuple(row["definition_id"] for row in rows),
            )

    def test_ungradeable_outputs_do_not_become_stable_wrong_locations(self):
        report = self.report(["this is not JSON", "{}", "[]"])
        row = report["stability"][0]
        self.assertEqual(row["valid_outcomes"], 3)
        self.assertEqual(row["gradeable_outcomes"], 0)
        self.assertEqual(row["semantic_incorrect"], 0)
        self.assertEqual(row["state"], "not-gradeable")
        self.assertEqual(row["answer_distribution"], {})
        aggregate = report["conditions"]["none-codex-native"]
        self.assertEqual(aggregate["semantic_success_denominator"], 0)
        self.assertIsNone(aggregate["semantic_success_rate"])
        self.assertEqual(aggregate["semantic_gradeable_denominator"], 3)
        self.assertEqual(aggregate["semantic_gradeable_rate"], 0)

    def test_distinct_wrong_locations_retain_answer_variation(self):
        expected = fixture.oracle.CASES["py-service"]["expected"]
        answers = [
            {**expected, "first_edit_target": f"benchmark_case/python-orders/src/orders/{name}.py"}
            for name in ("storage", "validation", "storage")
        ]
        report = self.report([json.dumps(answer) for answer in answers])
        row = report["stability"][0]
        self.assertEqual(row["gradeable_outcomes"], 3)
        self.assertEqual(row["semantic_incorrect"], 3)
        self.assertEqual(row["state"], "unstable")
        self.assertEqual(len(row["answer_distribution"]), 2)
        self.assertNotIn("null", row["answer_distribution"])
        self.assertAlmostEqual(row["normalized_answer_flip_rate"], 2 / 3)

    def test_correct_fenced_answers_keep_format_separate_in_reports(self):
        answer = json.dumps(fixture.oracle.CASES["py-service"]["expected"])
        report = self.report([answer, "```json\n" + answer + "\n```", answer])
        row = report["stability"][0]
        self.assertEqual(row["state"], "stable-correct")
        self.assertEqual(row["semantic_correct"], 3)
        self.assertEqual(row["format_compliant"], 2)
        self.assertEqual(len(row["answer_distribution"]), 1)
        aggregate = report["conditions"]["none-codex-native"]
        self.assertEqual(aggregate["semantic_success_denominator"], 3)
        self.assertEqual(aggregate["semantic_success_rate"], 1)
        self.assertEqual(aggregate["format_compliance_denominator"], 3)
        self.assertAlmostEqual(aggregate["format_compliance_rate"], 2 / 3)


if __name__ == "__main__":
    unittest.main()
