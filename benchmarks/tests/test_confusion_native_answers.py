"""Synthetic native answers with real sealed bundles, never live campaign evidence."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

from benchmarks.adapters.oracles import (
    RepositoryLocationOracle,
    _structured_semantic_result,
    observe_repository_location,
    score_repository_location,
)
from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.agent_confusion import (
    AgentConfusionError,
    build_agent_confusion_report,
)
from benchmarks.harness.bundle_writer import publish_bundle
from benchmarks.harness.campaign_authority import campaign_suite_identity, claim_launch
from benchmarks.harness.confusion_calibration import build_calibration_packets
from benchmarks.harness.identity import (
    EXECUTION_EVIDENCE_CONTRACT,
    REPLICATE_EVIDENCE_CONTRACT,
    REPLICATE_SCORE_CONTRACT,
    SCORE_PROJECTION_CONTRACT,
    TRIAL_OUTCOME_CONTRACT,
    canonical_json,
    definition_id,
    digest,
    execution_evidence_id,
    score_projection_id,
)
from benchmarks.harness.model import Observation
from benchmarks.harness.oracle_reviews import admitted_review_digest
from benchmarks.harness.report import ReportError
from benchmarks.harness.suite import load_suite
from benchmarks.tests.test_agent_confusion import _entry
from benchmarks.tests.test_agent_confusion_pilot_suite import BASE, PILOT, _load_module
from benchmarks.tests.test_authority_epoch_recovery import _write_campaign


def publish(
    root,
    task,
    answer,
    grade,
    *,
    adapter="codex",
    trace_answer=None,
    terminal="turn.completed",
    status=None,
    observation=None,
    name="case",
    suite=None,
    experiment=None,
    repair_candidate=None,
):
    experiment = experiment or {"id": "synthetic-control", "version": 1}
    condition = {
        "id": "bare",
        "subject": "none",
        "agent_definition": {"id": "test", "adapter": adapter},
    }
    identity = {"seed": 1}
    campaign_fields = {}
    if suite:
        experiment = suite.experiment
        condition = suite.expanded_condition(experiment["conditions"][0])
        identity = {"replicate_id": 1}
    definition = definition_id(
        experiment=experiment, task=task, condition=condition, trial=0, **identity
    )
    trial_id = digest(name)
    if suite:
        campaign = {
            "contract": "benchmark-campaign-authority.v5",
            "suite_identity": campaign_suite_identity(suite),
            "oracle_review_sha256": admitted_review_digest(suite),
            "selected_definitions": [definition],
        }
        campaign["campaign_id"] = digest(campaign)
        _write_campaign(root, campaign)
        trial_id = digest(
            {"campaign_id": campaign["campaign_id"], "definition_id": definition}
        )
        claim_launch(
            results_root=root,
            campaign=campaign,
            definition_id=definition,
            trial_id=trial_id,
        )
        campaign_fields = {
            "campaign_id": campaign["campaign_id"],
            "admitted_state_sha256": "a" * 64,
        }
    final = trace_answer if trace_answer is not None else answer
    if adapter == "codex":
        trace = b"".join(
            canonical_json(event)
            for event in [
                {"type": "thread.started", "thread_id": "fixture"},
                {"type": "turn.started"},
                {
                    "type": "item.completed",
                    "item": {"id": "a", "type": "agent_message", "text": final},
                },
                {"type": "turn.completed"},
            ]
        )
    else:
        trace = canonical_json(
            {
                "messages": [
                    {"type": "assistant", "content": [{"type": "text", "text": final}]}
                ]
            }
        )
    evidence = execution_evidence_id(
        task=task,
        condition=condition,
        trial=0,
        **identity,
        **campaign_fields,
        subject_identity={},
        agent_identity={},
        environment_identity={},
        mutation_identity=None,
        harness_identity={},
        agent_answer=answer,
        workspace_root=str(root),
        location_observation=observation,
        agent_trace_sha256=hashlib.sha256(trace).hexdigest(),
    )
    declared = task["oracle"]["identity"]
    if task["oracle"]["adapter"] == "repository-location-json":
        declared = asdict(
            RepositoryLocationOracle(
                declared["id"],
                declared["version"],
                task["oracle"]["configuration"]["expected"],
            ).identity()
        )
    projection = score_projection_id(
        execution_evidence=evidence,
        oracle_identity=declared,
        contract=REPLICATE_SCORE_CONTRACT if suite else SCORE_PROJECTION_CONTRACT,
    )
    status = status or ("PASS" if grade["passed"] else "FAIL")
    records = [
        (
            "agent.completed",
            {
                "payload": {
                    "final_message": answer,
                    "terminal_event": {"type": terminal},
                },
                "measurements": {},
            },
        ),
        ("oracle.graded", {"payload": grade}),
        (
            "trial.outcome",
            {
                "contract": TRIAL_OUTCOME_CONTRACT,
                "definition_id": definition,
                "projection_identity": projection,
                "status": status,
            },
        ),
    ]
    if suite:
        records.insert(0, ("agent.started", {"attempt": 1}))
    events = b"".join(
        canonical_json({"sequence": i, "trial_id": trial_id, "kind": k, "payload": v})
        for i, (k, v) in enumerate(records)
    )
    seal = {
        "trial_id": trial_id,
        "event_count": len(records),
        "events_sha256": hashlib.sha256(events).hexdigest(),
    }
    publish_bundle(
        results_root=root,
        trial_id=trial_id,
        artifacts={
            "agent_trace": ("trace", trace),
            **({"repair_candidate": ("repair-candidate.bin", repair_candidate)}
               if repair_candidate is not None else {}),
            "events": ("events", events),
            "events_seal": ("seal", canonical_json(seal)),
        },
        receipt={
            "trial_id": trial_id,
            "definition_id": definition,
            "condition": condition,
            "task": task,
            "experiment": experiment,
            "status": status,
            "authority": {
                "agent": {},
                "subject": {},
                "environment": {},
                "mutation": None,
                "oracle": {"declared": declared},
                "harness": {},
            },
            "measurements": {"agent": {}},
            "execution": {
                "outcome_contract": TRIAL_OUTCOME_CONTRACT,
                "evidence_contract": REPLICATE_EVIDENCE_CONTRACT
                if suite
                else EXECUTION_EVIDENCE_CONTRACT,
                "evidence_identity": evidence,
                **identity,
                **campaign_fields,
                "trial_index": 0,
                "events": seal,
                "workspace_root": str(root),
                "location_observation": observation,
                "agent_answer": answer,
                "agent_terminal": {"type": terminal},
            },
            "scoring": {"projection_identity": projection, "oracle_grade": grade},
        },
    )
    return definition


def location(root, *, path="decoy.py", symbol=None, **options):
    task = json.loads(
        (
            BASE / "native-evidence-pilot-v1/tasks/locate-prefix-path-enumerator.json"
        ).read_text()
    )
    expected = task["oracle"]["configuration"]["expected"]
    answer = json.dumps(
        {"path": path or expected["path"], "symbol": symbol or expected["symbol"]}
    )
    observed = observe_repository_location(answer, workspace=root)
    grade = score_repository_location(observed, expected=expected)
    return publish(root, task, answer, grade, observation=observed, **options)


class NativeAnswerTests(unittest.TestCase):
    def test_exact_graded_repair_kept_without_executing_candidate(self):
        from benchmarks.harness.bundle import read_verified_bundle
        from benchmarks.harness.bundle_writer import BundlePublicationError
        from benchmarks.harness.runner import _publish_bundle
        from benchmarks.harness.workspace import snapshot
        from benchmarks.repair_qualification import (
            capture_repair_candidate,
            repair_candidate_digest,
        )

        suite = load_suite(BASE / "agent-confusion-repair-v1")
        task = suite.tasks["mod001-receipt-00"]
        oracle = _load_module("receipt_case", suite.root / "oracle.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            work = root / "subject"
            owner = work / "benchmarks/harness/receipt.py"
            owner.parent.mkdir(parents=True)
            content = b"raise RuntimeError('never execute a captured edit')\n"
            owner.write_bytes(content)
            answer = "{}"
            grade = oracle.grade(answer, work)
            self.assertFalse(grade["passed"])
            expected = repair_candidate_digest(suite.experiment, task, "FAIL", grade)
            self.assertEqual(expected, hashlib.sha256(content).hexdigest())
            state = snapshot(work)
            retained = capture_repair_candidate(work, state, expected)
            self.assertEqual(retained, content)
            owner.write_bytes(content.replace(b"never", b"truly"))
            with self.assertRaisesRegex(ValueError, "changed during capture"):
                capture_repair_candidate(work, state, expected)
            with self.assertRaisesRegex(ValueError, "differs from the graded"):
                capture_repair_candidate(work, snapshot(work), expected)

            for candidate in (None, b"unrelated", retained):
                with (
                    self.subTest(candidate=candidate),
                    tempfile.TemporaryDirectory() as destination,
                ):
                    result = Path(destination)
                    options = {
                        "experiment": suite.experiment,
                        "repair_candidate": candidate,
                    }
                    if candidate != retained:
                        with self.assertRaisesRegex(
                            BundlePublicationError, "sealed oracle grade"
                        ):
                            publish(result, task, answer, grade, **options)
                        continue
                    publish(result, task, answer, grade, **options)
                    directory = result / digest("case")
                    bundle, error = read_verified_bundle(directory)
                    self.assertIsNone(error)
                    self.assertEqual(bundle.repair_candidate, retained)
                    with tempfile.TemporaryDirectory() as output:
                        republished = _publish_bundle(
                            results_root=Path(output),
                            trial_id=bundle.receipt["trial_id"],
                            event_path=directory / "events",
                            event_seal_path=directory / "seal",
                            agent_trace=bundle.agent_trace.decode(),
                            receipt=json.loads((directory / "result.json").read_bytes()),
                            repair_candidate=retained,
                        )
                        checked, error = read_verified_bundle(republished)
                        self.assertIsNone(error)
                        self.assertEqual(checked.repair_candidate, content)
                    artifact = directory / "repair-candidate.bin"
                    artifact.write_bytes(b"tamper")
                    self.assertIsNone(read_verified_bundle(directory)[0])
                    self.assertEqual(bundle.repair_candidate, retained)

            for status in ("INCOMPLETE", "CONTAMINATED", "INVALID"):
                self.assertIsNone(
                    repair_candidate_digest(suite.experiment, task, status, grade)
                )
            self.assertIsNone(
                repair_candidate_digest(
                    suite.experiment, dict(task, version=9), "PASS", grade
                )
            )
            self.assertIsNone(repair_candidate_digest({}, task, "PASS", grade))
            with self.assertRaises(ValueError):
                repair_candidate_digest(
                    suite.experiment,
                    task,
                    "PASS",
                    {"rubric": {"candidate_sha256": None}},
                )
            # An identical file behind a linked parent must not be captured.
            owner.write_bytes(content)
            parent = owner.parent
            parent.rename(work / "other")
            parent.symlink_to(work / "other", target_is_directory=True)
            with self.assertRaises(OSError):
                capture_repair_candidate(work, state, expected)

    def test_family_cases_nominate_only_observable_decisions(self):
        for suite_name, key, category, field in (
            ("draft", "under004-reexport-01", "wrong_owner", "implementation_path"),
            (
                "draft",
                "flow006-affected-00",
                "missed_dependencies",
                "indirect_importers",
            ),
            ("repair", "verify001-target-00", "wrong_verification_target", "path"),
        ):
            suite = load_suite(BASE / f"agent-confusion-{suite_name}-v1")
            task = suite.tasks[key]
            oracle = build_oracle(
                task["oracle"], timeout_seconds=30, suite_root=suite.root
            )
            expected = task["oracle"]["configuration"]["expected"]
            cases = [
                (expected, "no_signal_observed"),
                ({k: v for k, v in expected.items() if k != field}, "unknown"),
            ]
            if field == "indirect_importers":
                names = expected[field]
                cases.extend(
                    [
                        ({**expected, field: names[1:]}, "signal_observed"),
                        ({**expected, field: names[::-1]}, "no_signal_observed"),
                        (
                            {**expected, field: names + ["extra.py"]},
                            "no_signal_observed",
                        ),
                        ({**expected, field: [None]}, "unknown"),
                    ]
                )
            else:
                cases.append(({**expected, field: "decoy.py"}, "signal_observed"))
            for actual, status in cases:
                with (
                    self.subTest(key=key, status=status),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    answer = json.dumps(actual)
                    grade = oracle.grade(
                        None, Observation({"final_message": answer}, "")
                    ).payload
                    publish(Path(tmp), task, answer, grade)
                    trial = build_agent_confusion_report(Path(tmp))["trials"][0]
                    self.assertEqual(_entry(trial, category)["status"], status)

    def test_ungradeable_pilot_answer_has_unknown_correctness(self):
        task = load_suite(PILOT).tasks["verification-00"]
        oracle = _load_module("pilot", PILOT / "oracle.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            answer = "not a JSON object"
            observation = oracle.observe_answer(answer)
            result = oracle.grade_answer(
                task["id"], observation["actual"], root, answer_observation=observation
            )
            grade = {
                "valid": True,
                "passed": result["passed"],
                "rubric": result["rubric"],
            }
            publish(root, task, answer, grade)
            trial = build_agent_confusion_report(root)["trials"][0]
            self.assertTrue(trial["answer_joined"])
            self.assertIsNone(trial["semantic_success"])
            self.assertEqual(
                _entry(trial, "wrong_verification_target")["status"], "unknown"
            )
            self.assertEqual(
                _entry(trial, "unsupported_completion")["status"], "unknown"
            )

    def test_receipt_replacement_cannot_change_verified_answer_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            location(root, path=None)
            expected = build_agent_confusion_report(root)
            directory = root / digest("case")
            receipt = directory / "result.json"
            original = Path.read_bytes
            replaced = False

            def replace_after_trace_read(path):
                nonlocal replaced
                data = original(path)
                if path == directory / "trace" and not replaced:
                    changed = json.loads(original(receipt))
                    changed["status"] = "FAIL"
                    changed["execution"]["agent_answer"] = "different"
                    receipt.write_bytes(canonical_json(changed))
                    replaced = True
                return data

            with patch.object(Path, "read_bytes", replace_after_trace_read):
                observed = build_agent_confusion_report(root)
            self.assertTrue(replaced)
            self.assertEqual(observed, expected)

    def test_duplicate_or_contradictory_field_verdicts_do_not_count(self):
        task = load_suite(PILOT).tasks["verification-00"]
        for correct, incorrect in (([], ["path", "path"]), (["path"], ["path"])):
            with (
                self.subTest(incorrect=incorrect),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root = Path(tmp)
                grade = {
                    "valid": True,
                    "passed": False,
                    "rubric": {
                        "correct_fields": correct,
                        "incorrect_fields": incorrect,
                        "missing_fields": [],
                    },
                }
                publish(root, task, '{"path":"other.py"}', grade)
                report = build_agent_confusion_report(root)
                counts = report["categories"]["wrong_verification_target"]
                self.assertEqual(counts["unknown_trials"], 1)
                self.assertEqual(counts["observable_denominator"], 0)
                self.assertIsNone(counts["signal_count_total"])

    def test_owner_entity_and_normalized_alternative_use_independent_grade(self):
        for adapter in ("codex", "opencode-native"):
            with self.subTest(adapter=adapter), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                location(root, adapter=adapter)
                trial = build_agent_confusion_report(root)["trials"][0]
                self.assertTrue(trial["answer_joined"])
                self.assertFalse(trial["semantic_success"])
                self.assertEqual(
                    _entry(trial, "wrong_owner")["status"], "signal_observed"
                )
                self.assertEqual(
                    _entry(trial, "wrong_entity")["status"], "no_signal_observed"
                )
                self.assertEqual(len(trial["pair_input_id"]), 64)
                packet = build_calibration_packets(root)
                self.assertEqual(packet["episodes"], 1)
                self.assertEqual(
                    packet["packets"]["reviewer-1"][0]["episode"]["basis"],
                    "final-answer",
                )
                for private in (
                    "decoy.py",
                    "paths_under",
                    "repository_index_store",
                    tmp,
                ):
                    self.assertNotIn(private, json.dumps([trial, packet]))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            location(root, path=None, symbol="pkg.paths_under")
            trial = build_agent_confusion_report(root)["trials"][0]
            self.assertTrue(trial["semantic_success"])
            self.assertEqual(
                _entry(trial, "wrong_entity")["status"], "no_signal_observed"
            )
            self.assertEqual(build_calibration_packets(root)["episodes"], 0)

    def test_no_answer_signal_without_exact_join_and_complete_terminal(self):
        for options in (
            {"trace_answer": "different"},
            {"terminal": "turn.failed"},
            {"status": "CONTAMINATED"},
            {"status": "INCOMPLETE"},
        ):
            with self.subTest(options=options), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                location(root, **options)
                report = build_agent_confusion_report(root)
                self.assertFalse(report["trials"][0]["answer_joined"])
                counts = report["categories"]["wrong_owner"]
                self.assertEqual(counts["observable_denominator"], 0)
                self.assertEqual(counts["unknown_trials"], 1)
                self.assertIsNone(counts["signal_count_total"])
                self.assertEqual(build_calibration_packets(root)["episodes"], 0)

    def test_proposed_verification_target_is_independent_of_edit_location(self):
        suite = BASE / "edit-verifier-localization-v1"
        task = json.loads((suite / "tasks/py-test.json").read_text())
        oracle = _load_module("localize", suite / "oracle.py")
        answer = json.dumps(
            {
                **oracle.CASES["py-test"]["expected"],
                "verification_target": "tests/unrelated.py",
            }
        )
        result = oracle.grade_answer("py-test", answer)
        grade = {
            "passed": result["passed"],
            "valid": True,
            **_structured_semantic_result(result, passed=result["passed"]),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            publish(root, task, answer, grade)
            trial = build_agent_confusion_report(root)["trials"][0]
            self.assertEqual(
                _entry(trial, "wrong_owner")["status"], "no_signal_observed"
            )
            self.assertEqual(
                _entry(trial, "wrong_verification_target")["status"], "signal_observed"
            )
            self.assertEqual(
                _entry(trial, "unsupported_completion")["status"], "not_adjudicated"
            )

    def test_field_grade_does_not_infer_error_from_missing_answer_or_failed_repair(
        self,
    ):
        oracle = _load_module("pilot", PILOT / "oracle.py")
        for task_id, field, category in (
            ("negative_bounds-00", "unique_owner", "wrong_canonical_state"),
            ("declarations-00", "winner", "wrong_canonical_state"),
            ("change_impact-00", "implementation_impact", "missed_dependencies"),
            ("verification-00", "path", "wrong_verification_target"),
            ("freshness-00", "current_owner", "wrong_owner"),
        ):
            for scenario, expected in (
                ("matching", "no_signal_observed"),
                ("wrong", "signal_observed"),
                ("missing", "unknown"),
            ):
                with (
                    self.subTest(task=task_id, scenario=scenario),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    root = Path(tmp)
                    task = json.loads(
                        (PILOT / "tasks" / (task_id + ".json")).read_text()
                    )
                    actual = dict(oracle.CASES[task_id]["expected"])
                    if scenario == "wrong":
                        actual[field] = "decoy"
                    if scenario == "missing":
                        del actual[field]
                    result = oracle.grade_answer(task_id, actual, root)
                    grade = {
                        "passed": result["passed"],
                        "valid": True,
                        "rubric": result["rubric"],
                    }
                    publish(
                        root, task, json.dumps(actual), grade, adapter="opencode-native"
                    )
                    trial = build_agent_confusion_report(root)["trials"][0]
                    self.assertEqual(_entry(trial, category)["status"], expected)

    def test_explicit_ambiguity_is_distinct_from_missing_path(self):
        task = load_suite(PILOT).tasks["code_owners-02"]
        expected = task["oracle"]["configuration"]["expected"]
        self.assertIsNone(expected["path"])
        oracle = build_oracle(task["oracle"], timeout_seconds=30, suite_root=PILOT)
        for omit, status in ((False, "no_signal_observed"), (True, "unknown")):
            actual = dict(expected)
            if omit:
                del actual["path"]
            answer = json.dumps(actual)
            grade = oracle.grade(
                None, Observation({"final_message": answer}, "")
            ).payload
            with self.subTest(omit=omit), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                publish(root, task, answer, grade)
                report = build_agent_confusion_report(root)
                self.assertEqual(
                    _entry(report["trials"][0], "wrong_owner")["status"], status
                )
                self.assertEqual(build_calibration_packets(root)["episodes"], 0)

    def test_pilot_report_binds_only_its_frozen_selection_and_reviews(
        self,
    ):
        suite = load_suite(PILOT)
        score = _load_module("pilot_score", PILOT / "score.py")
        task = suite.tasks["code_owners-02"]
        expected = task["oracle"]["configuration"]["expected"]
        answer = json.dumps({**expected, "path": "unrelated.ts"})
        oracle = build_oracle(task["oracle"], timeout_seconds=30, suite_root=PILOT)
        grade = oracle.grade(None, Observation({"final_message": answer}, "")).payload
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            selected = publish(
                root, task, answer, grade, adapter="opencode-native", suite=suite
            )
            result = score.score(
                suite_root=PILOT,
                results=root,
                agents=("opencode-native",),
                definition_ids=(selected,),
            )
            self.assertTrue(result["authority"]["frozen"])
            self.assertEqual(
                result["oracle_review_sha256"], admitted_review_digest(suite)
            )
            with (
                patch.object(score, "admitted_review_digest", return_value="0" * 64),
                self.assertRaisesRegex(ReportError, "approved case reviews"),
            ):
                score.score(
                    suite_root=PILOT,
                    results=root,
                    agents=("opencode-native",),
                    definition_ids=(selected,),
                )
            self.assertIs(result["authority"]["release_authority"], False)
            report = result["agent_confusion"]
            self.assertEqual(report["summary"]["trials"], 1)
            self.assertEqual(
                report["categories"]["wrong_owner"]["signal_observed_trials"], 1
            )
            self.assertFalse(report["scope"]["calibration_qualified"])

    def test_selected_population_rejects_missing_or_duplicate_definitions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            selected = location(root)
            location(root, adapter="opencode-native", name="other")
            report = build_agent_confusion_report(root, selected_definitions={selected})
            self.assertEqual(report["summary"]["trials"], 1)
            location(root, name="duplicate")
            for ids in ({selected}, {"missing"}, set()):
                with self.assertRaises(AgentConfusionError):
                    build_agent_confusion_report(root, selected_definitions=ids)

    def test_pilot_rejects_different_receipts_for_the_same_selected_trial(self):
        suite = load_suite(PILOT)
        pilot = _load_module("pilot_score", PILOT / "score.py")
        task = suite.tasks["code_owners-02"]
        expected = task["oracle"]["configuration"]["expected"]
        oracle = build_oracle(task["oracle"], timeout_seconds=30, suite_root=PILOT)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, actual in (
                ("original", expected),
                ("other", {**expected, "path": "decoy.ts"}),
            ):
                folder = root / name
                folder.mkdir()
                answer = json.dumps(actual)
                grade = oracle.grade(
                    None, Observation({"final_message": answer}, "")
                ).payload
                selected = publish(
                    folder, task, answer, grade, adapter="opencode-native", suite=suite
                )

            def other_cut(_results, **options):
                return build_agent_confusion_report(root / "other", **options)

            with (
                patch.object(pilot, "build_agent_confusion_report", other_cut),
                self.assertRaisesRegex(ReportError, "receipt"),
            ):
                pilot.score(
                    suite_root=PILOT,
                    results=root / "original",
                    agents=("opencode-native",),
                    definition_ids=(selected,),
                )
