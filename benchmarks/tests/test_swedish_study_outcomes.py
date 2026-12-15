"""Fictional projections of authenticated gradeable Swedish decisions."""

from copy import deepcopy
import json
import unittest

from benchmarks.harness.identity import canonical_json
from benchmarks.swedish_language import hidden_oracle, study_outcomes as outcomes
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture


class StudyOutcomeTests(unittest.TestCase):
    def setUp(self):
        fixture = HiddenFixture()
        self.cases = {case["id"]: case for case in fixture.cohort["cases"] if case["split"] == "TEST"}
        self.fixture = fixture
        self.units, self.grades, self.contrasts = set(), {}, {}
        self.gold = {key: data["gold"] for key, data in fixture.materials.items()}

    def plan(self, name, replicate=0, contrast=None):
        key = self.fixture.ids[name]
        self.units.add((key, replicate))
        self.contrasts[key] = self.cases[key]["contrast"] if contrast is None else contrast
        return key

    def add(self, name, answer=None, *, arm="original", replicate=0, contrast=None):
        key = self.plan(name, replicate, contrast)
        record = self.fixture.materials[key]
        self.grades[key, replicate, arm] = hidden_oracle.grade(
            self.cases[key]["track"], inputs=record["inputs"], gold=self.gold[key],
            rubric=record["rubric"], arm=arm,
            answer=answer if answer is not None else self.fixture.answers[key, arm],
        )
        return key

    def summarize(self, axis):
        result, vectors = outcomes.summary_and_vectors(
            axis=axis, units=self.units, grades=self.grades, gold=self.gold, contrasts=self.contrasts,
        )
        public = json.dumps(result, allow_nan=False)
        self.assertNotRegex(public, r"PRIVATE|[0-9a-f]{64}|choice_id|normalized_actual")
        return result, vectors

    def test_choice_order_consistency_and_replicate_order(self):
        key = self.add("syntax", "b", replicate=9)
        self.add("syntax", "a", replicate=9, arm="swapped")
        self.add("syntax", replicate=1)
        self.add("syntax", arm="swapped", replicate=1)
        summary, vectors = self.summarize("choice")
        self.assertEqual(vectors, {key: (True, False)})
        self.assertEqual((summary["cases"], summary["replicates"], summary["planned"]), (1, 2, 2))
        self.assertEqual((summary["joint_accuracy"], summary["consistency"]), (0.5, 1))
        self.assertEqual(summary["selective"]["covered_errors"], 1)
        self.assertEqual(summary["selective"]["precision"], 0.5)
        self.assertNotIn("confusion", summary["selective"])

    def test_incomplete_arm_preserves_order_counts_and_withholds_group(self):
        key = self.add("logic", contrast="PRIVATE_GROUP")
        self.add("logic", arm="swapped", contrast="PRIVATE_GROUP")
        self.add("reading", contrast="PRIVATE_GROUP")
        summary, vectors = self.summarize("choice")
        self.assertEqual(vectors, {key: (True,)})
        self.assertEqual((summary["planned"], summary["gradeable"], summary["missing"]), (2, 1, 1))
        self.assertEqual(summary["gradeable_coverage"], 0.5)
        self.assertEqual(summary["by_order"]["original"]["correct"], 2)
        self.assertEqual(summary["by_order"]["swapped"]["correct"], 1)
        self.assertEqual(summary["selective"]["planned_coverage"], 0.5)
        self.assertEqual(summary["selective"]["coverage"], 1)
        self.assertEqual(summary["abstentions"], 0)
        self.assertEqual(summary["contrasts"]["missing"], 1)
        self.assertIsNone(summary["contrasts"]["macro_joint_accuracy"])
        self.plan("logic", replicate=1, contrast="PRIVATE_GROUP")
        self.assertEqual(self.summarize("choice")[1], {})

    def test_abstentions_and_unsafe_guesses_use_distinct_denominators(self):
        self.add("reference", "null")
        self.add("reference", "a", arm="swapped")
        self.add("reference", "null", replicate=1)
        self.add("reference", "null", replicate=1, arm="swapped")
        self.add("logic", "null")
        self.add("logic", arm="swapped")
        summary, _ = self.summarize("choice")
        metrics = summary["selective"]
        self.assertEqual((metrics["answerable"], metrics["ambiguous"]), (1, 2))
        self.assertEqual((metrics["unsafe_guesses"], metrics["correct_abstentions"]), (1, 1))
        self.assertEqual(metrics["answerable_abstentions"], 1)
        self.assertIsNone(metrics["precision"])
        self.assertEqual(metrics["coverage"], 0)
        self.assertEqual(summary["jointly_correct"], 1)
        self.assertEqual(summary["consistent"], 1)
        self.assertEqual(summary["by_order"]["original"]["selective"]["unsafe_guesses"], 0)

    def test_binary_confusion_null_is_not_negative(self):
        key = self.add("figurative", '{"answers":[null,false]}')
        self.add("figurative", '{"answers":[true,true]}', arm="swapped")
        summary, vectors = self.summarize("figurative")
        self.assertEqual(vectors[key], (False, False))
        confusion = summary["selective"]["confusion"]
        self.assertEqual((confusion["false_positives"], confusion["misses"]), (1, 1))
        self.assertEqual((confusion["positive_abstentions"], confusion["false_negatives"]), (1, 0))
        self.assertEqual(summary["selective"]["precision"], 0)
        self.assertEqual(summary["by_order"]["original"]["selective"]["precision"], 1)
        self.assertEqual(summary["by_order"]["swapped"]["correct"], 1)

    def test_two_context_alignment_and_distinct_substitution_axes(self):
        key = self.add("synonym")
        self.add("synonym", '{"answers":[{"equivalent":null,"grammatical":false},'
                 '{"equivalent":true,"grammatical":false}]}', arm="swapped")
        meaning, correct = self.summarize("equivalent")
        grammar, other = self.summarize("grammatical")
        self.assertEqual((correct[key], other[key]), ((True, True), (True, False)))
        self.assertEqual((meaning["consistency"], grammar["consistency"]), (1, 0.5))
        self.assertEqual(meaning["selective"]["correct_abstentions"], 1)
        self.assertEqual(grammar["selective"]["confusion"]["false_negatives"], 1)
        self.assertEqual(grammar["selective"]["coverage"], 1)

    def test_macro_contrasts_weight_groups_equally(self):
        for arm in ("original", "swapped"):
            for name in ("syntax", "logic"):
                self.add(name, arm=arm, contrast="PRIVATE_LARGE")
            self.add("reading", "null", arm=arm)
        summary, _ = self.summarize("choice")
        self.assertAlmostEqual(summary["joint_accuracy"], 2 / 3)
        self.assertEqual(summary["contrasts"], {
            "planned": 2, "complete": 2, "missing": 0, "all_correct": 1,
            "macro_joint_accuracy": 0.5,
        })

    def test_multibyte_alternatives_and_gap_totals_use_one_whole_reference(self):
        key = self.fixture.ids["boundary"]
        self.gold[key] = canonical_json({"references": [[[3, 4]], [[2, 2], [4, 5]]]})
        self.add("boundary", '{"gaps":[[2,2],[4,5]]}')
        self.add("boundary", '{"gaps":[[2,2],[3,4]]}', replicate=1)
        self.add("boundary", "null", replicate=2)
        summary, vectors = self.summarize("boundary_compound")
        self.assertEqual(vectors[key], (True, False, False))
        self.assertEqual(set(summary["by_order"]), {"original"})
        self.assertEqual(summary["abstentions"], 1)
        self.assertIsNone(summary["consistency"])
        metrics = summary["boundary"]
        self.assertEqual((metrics["multiple_references"], metrics["exact_nonfirst"]), (3, 1))
        self.assertEqual(metrics["exact_words"], 1)
        for coordinates in ("codepoints", "utf8_bytes"):
            gaps = metrics[coordinates]
            self.assertEqual((gaps["matched_gaps"], gaps["predicted_gaps"], gaps["reference_gaps"]),
                             (3, 4, 4))
            self.assertEqual((gaps["precision"], gaps["recall"], gaps["f1"]), (0.75, 0.75, 0.75))

    def test_unsplit_stems_and_undefined_gap_denominators(self):
        key = self.fixture.ids["boundary"]
        self.gold[key] = canonical_json({"references": [[]]})
        self.fixture.materials[key]["rubric"] = canonical_json({"kind": "boundary", "stratum": "stem"})
        self.add("boundary", '{"gaps":[]}')
        self.add("boundary", "null", replicate=1)
        summary, _ = self.summarize("boundary_stem")
        self.assertEqual((summary["jointly_correct"], summary["abstentions"]), (1, 1))
        for rate in ("precision", "recall", "f1"):
            self.assertIsNone(summary["boundary"]["utf8_bytes"][rate])

    def test_absent_outcome_and_unavailable_grade_are_not_zero_accuracy(self):
        for axis in ("boundary_derivation", "equivalent", "choice"):
            summary, vectors = self.summarize(axis)
            self.assertEqual(vectors, {})
            self.assertIsNone(summary["gradeable_coverage"])
            self.assertIsNone(summary["joint_accuracy"])
        self.plan("compound_meaning")
        summary, _ = self.summarize("compound_meaning")
        self.assertIsNone(summary["joint_accuracy"])
        self.assertEqual(summary["missing"], 2)
        self.assertIsNone(summary["selective"]["coverage"])
        self.assertEqual(summary["selective"]["planned_coverage"], 0)

    def test_reject_foreign_ungradeable_and_malformed_inputs_without_echo(self):
        self.add("logic", "PRIVATE")
        self.reject("choice")
        self.add("logic")
        self.reject("PRIVATE")
        self.reject("figurative")
        backup = deepcopy(self.units)
        self.units.clear()
        self.reject("choice")
        self.units = backup
        self.gold[self.fixture.ids["logic"]] = b"PRIVATE"
        self.reject("choice")

    def reject(self, axis):
        with self.assertRaisesRegex(ValueError, "^Swedish outcome evidence rejected$") as caught:
            self.summarize(axis)
        self.assertIsNone(caught.exception.__context__)
