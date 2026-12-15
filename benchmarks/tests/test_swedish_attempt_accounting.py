"""Model-free SWLANG001 accounting against synthetic sealed native bundles."""

from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.harness import campaign_authority as authority
from benchmarks.harness.bundle import verify_bundle
from benchmarks.harness.bundle_writer import publish_bundle
from benchmarks.harness.events import append_event, seal_events
from benchmarks.harness.identity import (
    REPLICATE_EVIDENCE_CONTRACT, REPLICATE_SCORE_CONTRACT, TRIAL_OUTCOME_CONTRACT,
    canonical_json, digest, execution_evidence_id, score_projection_id,
)
from benchmarks.harness.suite import SuiteDefinition
from benchmarks.swedish_language.accounting import audit


def synthetic_suite(root, slots=2, replicates=(7,)):
    tasks = {}
    for case in range(2):
        for arm in ("original", "swapped"):
            name = f"PRIVATE-task-{case}-{arm}"
            tasks[name] = {
                "id": name, "family": "swlang001-choice", "prompt": "PRIVATE prompt",
                "oracle": {"adapter": "command", "configuration": {
                    "result_format": "structured-semantic-v1",
                    "swlang001": {"case_id": digest(case), "arm": arm, "track": "syntax"},
                }},
            }
    agents = {f"PRIVATE-model-{i}": {"id": f"PRIVATE-model-{i}", "adapter": "fake",
                                     "capabilities": [], "configuration": {"model": f"PRIVATE-{i}"}}
              for i in range(slots)}
    conditions = [{"id": name, "agent": name, "subject": "none",
                   "trials": len(replicates), "replicate_ids": list(replicates)}
                  for name in agents]
    experiment = {"id": "PRIVATE-study", "tasks": list(tasks), "conditions": conditions}
    return SuiteDefinition(root, experiment, tasks, {"none": {"id": "none"}}, agents)


class SwedishAttemptAccountingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "PRIVATE-campaign"

    def freeze(self, suite=None):
        self.suite = suite or synthetic_suite(self.root.parent)
        self.rows = self.suite.trial_definitions()
        self.campaign = authority.publish_campaign_authority(self.root, {
            "contract": "benchmark-campaign-authority.v6", "backend": "native",
            "suite_identity": authority.campaign_suite_identity(self.suite),
            "selected_definitions": sorted(row["definition_id"] for row in self.rows),
        })

    def launch(self, index):
        definition = self.rows[index]["definition_id"]
        return dict(results_root=self.root, campaign=self.campaign,
                    definition_id=definition, trial_id=digest(["trial", definition]))

    def publish(self, index, status="PASS", *, timed_out=False, choice="a",
                unscorable=False, grade_override=None):
        row = self.rows[index]
        launch = self.launch(index)
        trial = launch["trial_id"]
        attempt = authority.claim_launch(**launch)
        task = self.suite.tasks[row["task_id"]]
        condition = self.suite.expanded_condition(next(
            c for c in self.suite.experiment["conditions"] if c["id"] == row["condition_id"]))
        passed = status == "PASS"
        graded = status in ("PASS", "FAIL")
        grade = {
            "valid": True, "passed": passed, "semantic_gradeable": not unscorable,
            "semantic_success": None if unscorable else passed,
            "semantic_status": "UNSCORABLE" if unscorable else ("CORRECT" if passed else "INCORRECT"),
            "normalized_actual": None if unscorable else {"choice_id": choice},
            "reason": "PRIVATE oracle",
        } if graded else {}
        grade.update(grade_override or {})
        trace = b"PRIVATE trace"
        answer = "PRIVATE answer" if graded else None
        context = dict(campaign_id=self.campaign["campaign_id"], replicate_id=row["replicate_id"],
                       admitted_state_sha256=digest("state"), workspace_root=str(self.root),
                       location_observation=None, agent_answer=answer)
        evidence = execution_evidence_id(
            task=task, condition=condition, trial=row["trial"], subject_identity={},
            agent_identity={}, environment_identity={}, harness_identity={}, mutation_identity=None,
            agent_trace_sha256=sha256(trace).hexdigest(), **context,
        )
        projection = score_projection_id(execution_evidence=evidence, oracle_identity={},
                                         contract=REPLICATE_SCORE_CONTRACT)
        events = [
            ("agent.started", {"attempt": attempt}),
            ("agent.completed", {"measurements": {}, "payload": {
                "final_message": answer, "process": {"timed_out": timed_out},
            }}),
        ]
        if graded:
            events.append(("oracle.graded", {"payload": grade}))
        events.append(("trial.outcome", {
            "contract": TRIAL_OUTCOME_CONTRACT, "definition_id": row["definition_id"],
            "projection_identity": projection, "status": status,
        }))
        log = self.root.parent / f"{trial}.jsonl"
        for sequence, (kind, payload) in enumerate(events):
            append_event(log, trial_id=trial, sequence=sequence, kind=kind, payload=payload)
        seal = seal_events(log, trial_id=trial)
        directory = publish_bundle(
            results_root=self.root, trial_id=trial,
            artifacts={"events": ("events.jsonl", log.read_bytes()),
                       "events_seal": ("events-seal.json", canonical_json(seal)),
                       "agent_trace": ("trace", trace)},
            receipt={
                "definition_id": row["definition_id"], "trial_id": trial, "status": status,
                "task": task, "experiment": self.suite.experiment, "condition": condition,
                "authority": {"agent": {}, "subject": {}, "environment": {}, "harness": {},
                              "mutation": None, "oracle": {"declared": {}}},
                "measurements": {"agent": {}},
                "diagnostic": {"detail": "PRIVATE timeout", "reason_code": "timeout"},
                "scoring": {"oracle_grade": grade, "projection_identity": projection},
                "execution": {
                    **context, "trial_index": row["trial"], "launch_attempt": attempt, "events": seal,
                    "evidence_contract": REPLICATE_EVIDENCE_CONTRACT, "evidence_identity": evidence,
                    "outcome_contract": TRIAL_OUTCOME_CONTRACT,
                },
            },
        )
        claims, _ = authority.read_launch_lineage(self.root, self.campaign)
        self.assertEqual(verify_bundle(directory, launch_claims=claims), (True, None))
        return directory

    def report(self, pin=None):
        result = audit(suite=self.suite, results_root=self.root,
                       expected_campaign_id=pin or self.campaign["campaign_id"])
        self.assertEqual(result["campaign_qualification"], "UNQUALIFIED")
        self.assertIs(result["model_inference_verified"], False)
        text = json.dumps(result)
        self.assertNotIn("PRIVATE", text)
        self.assertNotIn("choice_id", text)
        self.assertNotRegex(text, r"[a-f0-9]{64}")
        return result

    def reject(self, pin=None):
        with self.assertRaisesRegex(ValueError, "^SWLANG001 campaign evidence rejected$"):
            self.report(pin)

    def test_one_timeout_keeps_all_assignments_and_breaks_one_comparison(self):
        self.freeze()
        for index in range(7):
            self.publish(index)
        self.publish(7, "INCOMPLETE", timed_out=True)
        result = self.report()
        self.assertEqual((result["planned"], result["published"], result["gradeable"]), (8, 8, 7))
        self.assertEqual(result["agent_timeouts"], 1)
        self.assertEqual(result["explicit_abstentions"], 0)
        self.assertEqual(result["by_track"]["syntax"], {"planned_pairs": 2, "gradeable_pairs": 1})
        self.assertEqual(self.report(), result)

    def test_current_and_retired_claims_do_not_inflate_planned_totals(self):
        self.freeze()
        self.assertEqual(self.report()["unlaunched"], 8)
        for index in range(3):
            authority.claim_launch(**self.launch(index))
        for index in (1, 2):
            authority.record_interrupted_attempt(**self.launch(index))
        self.publish(2)
        result = self.report()
        self.assertEqual((result["planned"], result["published"], result["missing"]), (8, 1, 7))
        self.assertEqual((result["unlaunched"], result["interrupted"]), (5, 2))
        self.assertEqual(result["archived_interruptions"], 2)
        self.assertEqual(result["launch_attempts"], 4)
        self.assertEqual(result["by_track"]["syntax"]["gradeable_pairs"], 0)

    def test_wrong_unscorable_and_abstained_answers_remain_distinct(self):
        self.freeze()
        self.publish(0, "FAIL", choice="b")
        self.publish(1, "FAIL", unscorable=True)
        self.publish(2, "FAIL", choice=None)
        self.publish(3, "PASS", choice=None)
        self.publish(4, "INVALID")
        self.publish(5, "CONTAMINATED")
        self.publish(6, "INCOMPLETE")
        result = self.report()
        self.assertEqual(result["outcomes"], {"PASS": 1, "FAIL": 3, "INVALID": 1,
                                             "CONTAMINATED": 1, "INCOMPLETE": 1})
        self.assertEqual(result["gradeable"], 3)
        self.assertEqual(result["ungradeable_published"], 4)
        self.assertEqual(result["explicit_abstentions"], 2)
        self.assertEqual(result["agent_timeouts"], 0)  # diagnostic text alone is insufficient

    def test_unordered_pairs_share_case_and_replicate(self):
        self.freeze(synthetic_suite(self.root.parent, slots=3, replicates=(7, 9)))
        for index, row in enumerate(self.rows):
            if row["replicate_id"] == 7 and "task-0-" in row["task_id"]:
                self.publish(index)
        self.assertEqual(self.report()["by_track"]["syntax"],
                         {"planned_pairs": 12, "gradeable_pairs": 3})

    def test_campaign_pin_and_corrupt_events(self):
        self.freeze()
        directory = self.publish(0)
        self.reject(pin=digest("another campaign"))
        with (directory / "events.jsonl").open("ab") as stream:
            stream.write(b"PRIVATE corruption")
        self.reject()

    def test_sealed_but_inconsistent_grade(self):
        self.freeze()
        self.publish(0, "FAIL", grade_override={"semantic_status": "CORRECT"})
        self.reject()

    def test_incomplete_arm_inventory(self):
        suite = synthetic_suite(self.root.parent)
        suite.experiment["tasks"].pop()
        self.freeze(suite)
        self.reject()

    def test_duplicate_task_assignment(self):
        suite = synthetic_suite(self.root.parent)
        suite.experiment["tasks"].append(suite.experiment["tasks"][0])
        self.freeze(suite)
        self.reject()

    def test_replicate_drift_between_conditions(self):
        suite = synthetic_suite(self.root.parent)
        suite.experiment["conditions"][1]["replicate_ids"] = [42]
        self.freeze(suite)
        self.reject()

    def test_extra_agent_capability(self):
        suite = synthetic_suite(self.root.parent)
        suite.agents["PRIVATE-model-1"]["capabilities"].append("search")
        self.freeze(suite)
        self.reject()
