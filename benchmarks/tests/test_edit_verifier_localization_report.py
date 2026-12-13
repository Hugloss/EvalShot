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
from benchmarks.harness.live_console import LiveTaskMatrix
from benchmarks.harness.model import Observation
from benchmarks.harness.receipt import write_receipt
import benchmarks.tests.test_edit_verifier_localization as fixture


class EditVerifierPublishedReportTests(unittest.TestCase):
    def report(
        self, answers: list[str], assisted: list[str] | None = None,
        *, assisted_status: str | None = None,
    ) -> dict:
        cases = fixture.EditVerifierLocalizationTests()
        cases.setUp()
        suite = cases.suite
        by_condition = {"none-codex-native": answers}
        if assisted is not None:
            by_condition["hashmarks-codex-native"] = assisted
        rows = [
            row for row in suite.trial_definitions()
            if row["task_id"] == "py-service"
            and row["condition_id"] in by_condition
        ]
        matrix = LiveTaskMatrix(suite, rows)
        self.assertEqual(len(rows), sum(map(len, by_condition.values())))
        task = suite.tasks["py-service"]
        adapter = build_oracle(task["oracle"], timeout_seconds=5, suite_root=fixture.SUITE)
        declared_oracle = dataclasses.asdict(adapter.identity())
        conditions = {
            item["id"]: suite.expanded_condition(item)
            for item in suite.experiment["conditions"]
        }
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
            for index, row in enumerate(rows):
                condition = conditions[row["condition_id"]]
                is_assisted = condition["subject"] == "hashmarks"
                answer = by_condition[row["condition_id"]][row["trial"]]
                if is_assisted and assisted_status == "CONTAMINATED":
                    before = fixture.snapshot(context.workspace)
                    notes = context.workspace / "notes.txt"
                    notes.write_text("outside the frozen case")
                grade = adapter.grade(context, Observation({"final_message": answer}, ""))
                self.assertTrue(grade.payload["valid"])
                status = "PASS" if grade.payload["passed"] else "FAIL"
                if is_assisted and assisted_status:
                    if assisted_status == "CONTAMINATED":
                        evidence = fixture.classify_contamination(
                            before=before, after=fixture.snapshot(context.workspace),
                            allowed_change_globs=(), allowed_generated_globs=(),
                        )
                        self.assertTrue(evidence["contaminated"])
                        notes.unlink()
                    status = assisted_status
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
                    "subject": {"available": is_assisted},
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
                    "status": status,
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
                    "measurements": {"agent": {
                        "subject_tool_configured": is_assisted,
                        "subject_tool_invoked": is_assisted,
                        "subject_tool_names": ["task_evidence"] if is_assisted else [],
                        "subject_tool_result_evidence": [{
                            "operation": "task_evidence",
                            "outcome": "successful-result-observed",
                        }] if is_assisted else [],
                    }},
                    "reason": grade.payload["reason"],
                })
                self.assertEqual(verify_bundle(bundle), (True, None))
                self.live = matrix.record(row, json.loads((bundle / "result.json").read_text()))
            # Use canonical bundle/claim verification; no projected-receipt or
            # mocked report bypass. The agent traces remain synthetic fixtures.
            return fixture.scorer.score(
                suite_root=fixture.SUITE,
                results=results,
                agents=("codex-native",),
                definition_ids=tuple(row["definition_id"] for row in rows),
            )

    def test_baseline_errors_survive_ungradeable_assistance(self):
        expected = fixture.oracle.CASES["py-service"]["expected"]
        wrong = json.dumps({**expected, "first_edit_target": "wrong.py"})
        report = self.report([wrong] * 3, ["{}"] * 3)
        self.assertEqual(
            report["localization_claim"]["schema"],
            "evalshot-edit-verifier-localization-report.v3",
        )
        task = report["task_assistance_evidence"][0]
        self.assertEqual(task["bare_semantic"], {"failures": 3, "successes": 0})
        self.assertEqual(task["assisted_semantic"], {"failures": 0, "successes": 0})
        self.assertEqual(task["comparable_pairs"], 3)
        self.assertEqual(task["gradeable_pairs"], 0)
        self.assertEqual(sum(task["transitions"].values()), 0)
        self.assertIn("bare-headroom-observed", task["evidence_signals"])
        self.assertNotIn("invoked-no-gain-observed", task["evidence_signals"])
        self.assertNotIn("contracted-treatment-no-gain-observed", task["evidence_signals"])
        for key in ("paired_assistance_usage_summary", "paired_assistance_treatment_summary"):
            self.assertEqual(report[key][0]["total_pairs"], 3)
            self.assertEqual(report[key][0]["gradeable_pairs"], 0)
        headroom = report["decision_summary"]["headroom"]
        self.assertEqual(headroom["headroom_task_ids"], ["py-service"])
        self.assertIsNone(headroom["generic_subject_use"]["gain_task_fraction"])
        self.assertIsNone(headroom["contracted_treatment"]["gain_task_fraction"])

    def test_no_gradeable_baseline_leaves_headroom_unobserved(self):
        report = self.report(["{}"] * 3, ["{}"] * 3)
        task = report["task_assistance_evidence"][0]
        headroom = report["decision_summary"]["headroom"]
        self.assertEqual(headroom["unobserved_headroom_task_ids"], ["py-service"])
        self.assertEqual(headroom["headroom_observable_tasks"], 0)
        self.assertNotIn("bare-no-headroom-observed", task["evidence_signals"])
        self.assertEqual(task["gradeable_pairs"], 0)

    def test_only_jointly_gradeable_pairs_contribute_transitions(self):
        expected = fixture.oracle.CASES["py-service"]["expected"]
        correct = json.dumps(expected)
        wrong = json.dumps({**expected, "first_edit_target": "wrong.py"})
        report = self.report([wrong, "{}", correct], [correct, wrong, "{}"])
        task = report["task_assistance_evidence"][0]
        self.assertEqual(task["bare_semantic"], {"failures": 1, "successes": 1})
        self.assertEqual(task["assisted_semantic"], {"failures": 1, "successes": 1})
        self.assertEqual(task["gradeable_pairs"], 1)
        self.assertEqual(task["transitions"]["gain"], 1)
        self.assertEqual(sum(task["transitions"].values()), 1)
        self.assertEqual(report["paired_assistance_summary"][0]["total_pairs"], 1)
        headroom = report["decision_summary"]["headroom"]
        for key in ("generic_subject_use", "contracted_treatment"):
            self.assertEqual(headroom[key]["gradeable_tasks"], 1)
            self.assertEqual(headroom[key]["gain_task_fraction"], 1.0)

    def test_terminal_status_overrides_provisional_grades(self):
        expected = fixture.oracle.CASES["py-service"]["expected"]
        correct = json.dumps(expected)
        wrong = json.dumps({**expected, "first_edit_target": "wrong.py"})
        for status in ("CONTAMINATED", "INCOMPLETE"):
            with self.subTest(status=status):
                report = self.report(
                    [wrong] * 3, [correct, wrong, "{}"], assisted_status=status
                )
                self.assertEqual(self.live.count(status), 3)
                self.assertNotIn("PASS", self.live)
                self.assertNotIn("UNGRADABLE", self.live)
                adoption = report["subject_adoption"][0]
                self.assertEqual(adoption["invoked_trials"], 3)
                self.assertEqual(adoption["status_counts"], {status: 3})
                self.assertEqual(adoption["semantic_incorrect_trials"], 0)
                self.assertEqual(adoption["format_noncompliant_trials"], 0)
                self.assertEqual(adoption["output_contract_failures"], 0)
                task = report["task_assistance_evidence"][0]
                self.assertEqual(task["gradeable_pairs"], 0)
                self.assertEqual(task["assisted_semantic"], {"failures": 0, "successes": 0})
                self.assertEqual(task["bare_semantic"]["failures"], 3)
                for row in report["localization_outcomes"]:
                    if row["condition_id"] == "hashmarks-codex-native":
                        self.assertIsNone(row["oracle_rubric"])

    def test_gradeable_pairs_can_establish_no_gain(self):
        correct = json.dumps(fixture.oracle.CASES["py-service"]["expected"])
        report = self.report([correct] * 3, [correct] * 3)
        task = report["task_assistance_evidence"][0]
        self.assertEqual(task["gradeable_pairs"], 3)
        self.assertEqual(task["transitions"]["preserved"], 3)
        self.assertIn("invoked-no-gain-observed", task["evidence_signals"])
        self.assertIn("contracted-treatment-no-gain-observed", task["evidence_signals"])
        headroom = report["decision_summary"]["headroom"]
        self.assertEqual(headroom["no_headroom_task_ids"], ["py-service"])
        self.assertEqual(headroom["contracted_treatment"]["gain_task_fraction"], 0)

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
        self.assertEqual(
            report["decision_summary"]["headroom"]["headroom_task_ids"],
            ["py-service"],
        )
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
