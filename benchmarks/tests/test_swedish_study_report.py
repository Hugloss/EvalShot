"""Reconcile synthetic Swedish campaign projections without model calls."""

from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from benchmarks.harness import campaign_authority
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.swedish_language import (
    hidden_oracle, study_annotations, study_design, study_report, study_tokenizer,
)
from benchmarks.tests import test_hidden_swedish_report as native


class StudyReportTests(unittest.TestCase):
    def setUp(self):
        # Reuse the native authority, synthetic captures and bundle projection.
        self.run_data = native.HiddenReportTests()
        self.addCleanup(self.run_data.doCleanups)
        self.run_data.setUp()
        self.suite = self.run_data.suite
        self.add = self.run_data.add
        self.cohort = canonical_json(self.run_data.fixture.cohort)
        self.campaign = self.run_data.campaign["campaign_id"]
        self.plan = self.freeze()

    def freeze(self, **edits):
        options = dict(mode="matrix", suite=self.suite, cohort_raw=self.cohort,
                       campaign_id=self.campaign, evalshot_commit="4" * 40, evalshot_dirty=False)
        return study_report.plan(**{**options, **edits})

    def compare(self, plan=None, **edits):
        if plan is None:
            plan = self.plan
        options = dict(suite=self.suite, cohort_raw=self.cohort,
                       plan_raw=canonical_json(plan), expected_plan_sha256=digest(plan),
                       results_root=self.run_data.root, captures=self.run_data.captures,
                       keys=self.run_data.fixture.keys)
        result, receipt = study_report.compare(**{**options, **edits})
        self.assertEqual(receipt["plan_sha256"], digest(plan))
        self.assertEqual(receipt["report_sha256"], digest(result))
        self.assertEqual(receipt["campaign_id"], self.campaign)
        self.assertNotRegex(json.dumps(result, allow_nan=False),
                            r"PRIVATE|fictional/|[a-f0-9]{40}|choice_id|normalized_actual")
        self.assertNotRegex(json.dumps(receipt), r"PRIVATE|fictional/|choice_id|normalized_actual")
        self.assertEqual(result["campaign_qualification"], "UNQUALIFIED")
        for field in ("publication_authorized", "preregistration_verified",
                      "model_inference_verified", "causal_tokenizer_effect_established"):
            self.assertIs(result[field], False)
        for field in ("winner", "observed_usage", "latency", "monetary_cost"):
            self.assertIsNone(result[field])
        return result, receipt

    def reject(self, operation, **edits):
        with self.assertRaisesRegex(ValueError, "^SVSTUDY001 (comparison|plan) rejected$") as caught:
            operation(**edits)
        self.assertIsNone(caught.exception.__context__)

    def test_empty_snapshot_keeps_missing_strata_in_the_holm_family(self):
        self.assertEqual(self.plan["planned_requests"], 34)
        self.assertFalse(self.run_data.captures)
        report, _ = self.compare()
        self.assertFalse(report["all_planned_presentations_gradeable"])
        self.assertEqual(report["accounting"]["unlaunched"], 34)
        self.assertEqual(report["collection"]["status"], "BLOCKED")
        self.assertIsNone(report["collection"]["editorial"]["disagreements"])
        self.assertEqual(len(report["by_track"]), 8)
        self.assertEqual(report["multiplicity"], {"method": "HOLM", "planned": 12, "available": 0})
        compounds = report["by_track"]["compounds"]["by_outcome"]
        for axis in ("boundary_derivation", "boundary_stem"):
            cell = compounds[axis]
            self.assertEqual(cell["by_model"][0]["planned"], 0)
            self.assertTrue(cell["by_model"][0]["coverage_warning"])
            family = cell["pairs"][0]["family"]
            self.assertEqual(family["planned_families"], 0)
            self.assertIsNone(family["p_value"])
            self.assertIsNone(family["holm_p_value"])
            self.assertIsNone(family["interval_95"])
        self.assertIsNone(report["tokenizer"])
        self.assertIsNone(report["annotations"])

    def test_interruption_abstention_and_missing_order_keep_their_denominators(self):
        self.add("syntax", retry=True)
        self.add("syntax", arm="swapped", answer="null")
        self.add("syntax", slot="second")
        self.add("reference")
        self.add("reference", arm="swapped")
        self.add("reference", slot="second", answer="PRIVATE_MALFORMED")
        self.add("reference", slot="second", arm="swapped")
        report, _ = self.compare()
        native_counts = self.run_data.compare()
        counts = report["accounting"]
        self.assertEqual(counts, native_counts["accounting"])
        self.assertEqual((counts["launch_attempts"], counts["archived_interruptions"]), (8, 1))
        self.assertEqual((counts["published"], counts["missing"], counts["gradeable"]), (7, 27, 6))
        self.assertEqual(counts["ungradeable_answers"], 1)
        syntax = report["by_track"]["syntax"]["by_outcome"]["choice"]
        first, second = syntax["by_model"]
        self.assertFalse(first["coverage_warning"])
        self.assertEqual(first["by_order"]["swapped"]["abstentions"], 1)
        self.assertEqual(first["selective"]["coverage"], 0)
        self.assertEqual(first["jointly_correct"], 0)
        self.assertTrue(second["coverage_warning"])
        self.assertEqual(second["presentations"]["matched_presentations"], 1)
        self.assertEqual(syntax["pairs"][0]["family"]["missing_families"], 1)
        reference = report["by_track"]["reference"]["by_outcome"]["choice"]
        first, second = reference["by_model"]
        self.assertEqual(first["selective"]["correct_abstentions"], 1)
        self.assertEqual(second["presentations"]["ungradeable_answers"], 1)
        self.assertEqual((second["abstentions"], second["missing"]), (0, 1))

    def test_one_sided_family_gain_is_retained_without_claiming_support(self):
        for slot in ("first", "second"):
            self.add("logic", slot=slot, answer="b" if slot == "first" else "a")
            self.add("logic", slot=slot, arm="swapped")
        report, _ = self.compare()
        pair = report["by_track"]["logic"]["by_outcome"]["choice"]["pairs"][0]
        self.assertEqual((pair["discordant_pairs"], pair["second_only_correct"]), (1, 1))
        family = pair["family"]
        self.assertEqual((family["family_gains"], family["second_minus_first"]), (1, 1))
        self.assertTrue(family["low_support"])
        self.assertIsNone(family["interval_95"])
        self.assertIsNone(family["holm_p_value"])

    def test_complete_replicates_allow_one_test_but_keep_twelve_hypotheses(self):
        # Exercise the aggregation stage independently of the sealed bundle reader.
        n = study_design.MINIMUM
        data = self.run_data.fixture
        record = data.materials[data.ids["logic"]]
        families = {digest(i): i for i in range(n)}
        cases = {k: {"track": "logic", "contrast": k} for k in families}
        axes = {k: ("choice",) for k in families}
        batch = study_report.Batch(b"", "", "", dict.fromkeys(families, record))
        assessment = {"design": study_design.design(replicates=2), "largest_component_cases": 1}
        slots = ["first", "second"]
        units = {("logic", "choice"): {(k, r) for k in families for r in range(2)}}
        observations, grades = {}, {}
        for key, i in families.items():
            for slot in slots:
                for rep in range(2):
                    for arm, answer in (("original", "a"), ("swapped", "b")):
                        if slot == "first" and i < 10 and rep == 0:
                            answer = "null"
                        grade = hidden_oracle.grade("logic", **record, arm=arm, answer=answer)
                        grades[slot, key, rep, arm] = grade
                        outcome = ([grade["passed"]], grade["metrics"]["choice"])
                        observations[slot, (key, rep), arm] = "matched_presentations", {"choice": outcome}

        def summarize():
            tracks, correction = study_report._matrix(
                assessment, families, cases, axes, batch, slots, units, observations, grades)
            return tracks["logic"]["by_outcome"]["choice"]["pairs"][0]["family"], correction

        family, correction = summarize()
        self.assertEqual(family["complete_families"], n)
        self.assertAlmostEqual(family["second_minus_first"], 5 / n)
        self.assertEqual(family["family_gains"], 10)
        self.assertEqual(family["p_value"], 2 / 1024)
        self.assertEqual(family["holm_p_value"], 12 * 2 / 1024)
        self.assertIsNotNone(family["interval_95"])
        self.assertEqual(correction["available"], 1)
        assessment["largest_component_cases"] = 13
        family, correction = summarize()
        self.assertEqual(correction["available"], 0)
        self.assertEqual(family["support"], "COMPONENT_LIMIT")
        for k in ("interval_95", "p_value", "holm_p_value"):
            self.assertIsNone(family[k])

    def test_receipt_is_order_invariant_but_binds_even_rejected_evidence(self):
        key = self.add("syntax", retry=True)
        self.add("reading")
        first = self.compare()
        self.run_data.bundles.reverse()
        self.assertEqual(self.compare(captures=dict(reversed(self.run_data.captures.items()))), first)
        capture = self.run_data.captures[key]
        for n in (1, 2):
            self.run_data.captures[key] = replace(capture, response=f"PRIVATE_{n}".encode())
            result, receipt = self.compare()
            self.assertEqual(result["accounting"]["rejected_captures"], 1)
            if n == 1:
                previous = result, receipt
            else:
                self.assertEqual(previous[0], result)
                self.assertNotEqual(previous[1]["evidence_sha256"], receipt["evidence_sha256"])

    def test_reject_stale_or_rewritten_plan_campaign_and_cohort(self):
        for params in ({"mode": "PRIVATE"}, {"evalshot_commit": "main"},
                       {"evalshot_dirty": True}, {"cohort_raw": self.cohort + b"\n"},
                       {"tokenizer_sha256": digest("foreign")}, {"mode": "tokenizer"}):
            self.reject(self.freeze, **params)
        self.reject(self.compare, expected_plan_sha256=digest("stale"))
        self.reject(self.compare, cohort_raw=self.cohort + b" ")
        self.reject(self.compare, plan_raw=b'{"PRIVATE":1,"PRIVATE":2}')
        for edit in ({"PRIVATE": True}, {"planned_requests": 1}, {"replicate_ids": [99]},
                     {"policy_sha256": digest("other")}, {"campaign_id": digest("other")},
                     {"reviews_sha256": digest("changed returns")}):
            self.reject(self.compare, plan={**self.plan, **edit})
        changed = deepcopy(self.plan)
        changed["design"]["minimum_families"] = 1
        self.reject(self.compare, plan=changed)
        other = self.run_data.fixture.build({
            "url": "file:///PRIVATE", "commit": "3" * 40, "tree": "2" * 40,
        })
        self.reject(self.compare, suite=other)
        self.reject(self.compare, suite=other, plan=self.freeze(suite=other))

    def test_plan_cannot_substitute_a_different_clean_commit_in_either_study(self):
        wrong = "e" * 40
        self.reject(self.compare, plan=self.freeze(evalshot_commit=wrong))
        form = study_tokenizer.template(self.suite)
        form.update(evalshot_commit=wrong, evalshot_dirty=False)
        for arm in ("baseline", "candidate"):
            form[arm].update(subject_commit="c" * 40, dirty=False,
                             tokenizer_sha256=digest(arm), tokenization=None)
        # A declaration and plan can agree with each other while both
        # disagree with the independently sealed campaign.
        plan = self.freeze(mode="tokenizer", tokenizer_sha256=digest(form), evalshot_commit=wrong)
        self.reject(self.compare, plan=plan, tokenizer_raw=canonical_json(form))

    def test_every_admitted_condition_must_share_the_clean_checkout(self):
        for fault in ("dirty", "unknown", "tree", "commit", "missing", "foreign", "empty"):
            with self.subTest(fault=fault):
                manifest = deepcopy(self.run_data.campaign)
                del manifest["campaign_id"]
                conditions = manifest["task_conditions"]
                slots = conditions[next(reversed(conditions))]
                harness = slots["second"]["harness"]
                if fault == "dirty":
                    harness["working_copy_clean"] = False
                elif fault == "unknown":
                    harness["working_copy_clean"] = 1
                elif fault == "tree":
                    harness["tree"] = "6" * 40
                elif fault == "commit":
                    harness["commit"] = "7" * 40
                elif fault == "missing":
                    del slots["second"]
                elif fault == "foreign":
                    slots["extra"] = slots["second"]
                else:
                    conditions.clear()
                root = self.run_data.root.parent / fault
                saved = campaign_authority.publish_campaign_authority(root, manifest)
                plan = self.freeze(campaign_id=saved["campaign_id"])
                self.reject(self.compare, plan=plan, results_root=root)

    def test_receipt_replay_and_substituted_grade_cannot_create_credit(self):
        key = self.add("logic", retry=True)
        self.reject(self.compare, captures={(key[0], 1): self.run_data.captures[key]})
        grade = self.run_data.bundles[0]["scoring"]["oracle_grade"]
        with patch.dict(grade, metrics={"PRIVATE": 42}):
            self.reject(self.compare)
        with patch.dict(self.run_data.fixture.keys, first=b"wrong" * 8):
            self.reject(self.compare)

    def test_tokenizer_and_reviewed_groups_require_their_exact_predeclared_inputs(self):
        form = study_tokenizer.template(self.suite)
        form.update(evalshot_commit=self.plan["evalshot_commit"], evalshot_dirty=False)
        for arm in ("baseline", "candidate"):
            form[arm].update(subject_commit="c" * 40, dirty=False,
                             tokenizer_sha256=digest(arm), tokenization=None)
        notes = study_annotations.template(self.suite)
        notes["cases"][self.run_data.fixture.ids["reading"]]["contexts"] = [["paraphrase"]]
        declarations = canonical_json(form)
        annotations = canonical_json(notes)
        options = dict(mode="tokenizer", tokenizer_sha256=digest(form))
        plan = self.freeze(**options, annotations_sha256=digest(notes))
        self.add("reading")
        self.add("reading", arm="swapped")
        self.add("reading", slot="second")
        report, _ = self.compare(plan, tokenizer_raw=declarations, annotations_raw=annotations)
        self.assertEqual(report["mode"], "tokenizer")
        self.assertEqual(report["tokenizer"]["assessment"], "SEMANTIC_PIPELINE_QUALITY_ONLY")
        self.assertFalse(report["tokenizer"]["control_alignment"]["declarations_match"])
        tags = report["annotations"]["by_track"]["reading"]["choice"]["paraphrase"]
        first, second = tags["by_model"]
        self.assertEqual((first["jointly_correct"], second["missing"]), (1, 1))
        no_tags, _ = self.compare(self.freeze(**options), tokenizer_raw=declarations)
        self.assertIsNone(no_tags["annotations"])
        self.assertEqual(report["by_track"], no_tags["by_track"])
        for costs, tags in ((None, annotations), (declarations, None),
                            (declarations + b" ", annotations), (declarations, annotations + b" ")):
            self.reject(self.compare, plan=plan, tokenizer_raw=costs, annotations_raw=tags)
        self.reject(self.compare, tokenizer_raw=declarations)
        self.reject(self.compare, annotations_raw=annotations)
