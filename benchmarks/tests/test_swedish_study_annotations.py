"""Private exploratory tags never change synthetic grades or create evidence."""

from copy import deepcopy
import json
import unittest

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.swedish_language import hidden, study_annotations as annotations
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture


class StudyAnnotationsTests(unittest.TestCase):
    def setUp(self):
        f = self.fixture = HiddenFixture()
        key = f.ids["boundary"]
        # The two complete analyses share one interior span after a multibyte letter.
        gold = {"references": [[[3, 4], [5, 6]], [[1, 1], [3, 4], [5, 6]]]}
        f.materials[key]["gold"] = canonical_json(gold)
        case = next(row for row in f.cohort["cases"] if row["id"] == key)
        case["gold_sha256"] = digest(gold)
        for review in f.cohort["reviews"][key]:
            review["task_digest"] = digest(case)
        self.suite = f.build({"url": "file:///PRIVATE", "commit": "a" * 40, "tree": "b" * 40})
        self.form = annotations.template(self.suite)
        self.grades = {}

    def record(self, name):
        return self.form["cases"][self.fixture.ids[name]]

    def add(self, name, arm="original", answer=None, slot="first"):
        key = self.fixture.ids[name]
        task = self.suite.tasks[digest([hidden.PROFILE, key, arm])]
        if answer is None:
            answer = self.fixture.answers[key, arm]
        self.grades[slot, key, 0, arm] = hidden.grade(self.suite, task, answer)

    def report(self, **edits):
        options = dict(raw=canonical_json(self.form), expected_sha256=digest(self.form), grades=self.grades)
        result = annotations.compare(self.suite, **{**options, **edits})
        self.assertNotRegex(json.dumps(result), r"PRIVATE|[a-f0-9]{64}|fictional/")
        self.assertEqual(result["campaign_qualification"], "UNQUALIFIED")
        self.assertIs(result["publication_authorized"], False)
        return result

    def reject(self, **edits):
        with self.assertRaisesRegex(ValueError, "^SVSTUDY001 annotations rejected$") as caught:
            self.report(**edits)
        self.assertIsNone(caught.exception.__context__)

    def test_unknowns_distinct_from_reviewed_absence(self):
        result = self.report()
        self.assertEqual((result["contexts"], result["unknown_contexts"]), (12, 12))
        self.assertEqual(result["by_track"], {})
        self.assertIsNone(result["linkers"])
        self.record("boundary").update(contexts=[[]], linkers=[])
        result = self.report()
        self.assertEqual(result["unknown_contexts"], 11)
        self.assertEqual(result["linkers"]["reviewed_words"], 1)
        self.assertEqual(result["linkers"]["spans"], 0)
        self.assertIsNone(result["linkers"]["by_model"][0]["recall"])

    def test_joint_results_keep_overlapping_tags_and_missing_reversals(self):
        self.record("reading")["contexts"] = [["long_reading", "paraphrase"]]
        self.record("figurative")["contexts"] = [["negation"], ["literal_decoy"]]
        self.record("compound_meaning")["contexts"] = [["head_relation"], ["head_relation"]]
        for name in ("reading", "compound_meaning", "figurative"):
            self.add(name)
            self.add(name, "swapped")
            self.add(name, slot="second")
        self.add("figurative", "swapped", '{"answers":[true,true]}')
        before = deepcopy(self.grades)
        results = self.report()["by_track"]
        self.assertEqual(before, self.grades)
        choice = results["reading"]["choice"]
        self.assertEqual(choice["long_reading"], choice["paraphrase"])
        a, b = choice["long_reading"]["by_model"]
        self.assertEqual((a["jointly_correct"], b["missing"], b["joint_accuracy"]), (1, 1, None))
        axes = results["figurative"]["figurative"]
        self.assertEqual(axes["literal_decoy"]["by_model"][0]["false_positives"], 1)
        self.assertEqual(axes["negation"]["by_model"][0]["jointly_correct"], 1)
        compound = results["compounds"]["compound_meaning"]["head_relation"]
        self.assertEqual((compound["cases"], compound["contexts"]), (1, 2))

    def test_semantics_and_grammar_mistakes_are_distinct(self):
        self.record("synonym")["contexts"] = [["related", "broader"], ["derivational"]]
        self.add("synonym", answer='{"answers":[{"equivalent":null,"grammatical":true},'
                                   '{"equivalent":null,"grammatical":true}]}')
        self.add("synonym", "swapped")
        result = self.report()["by_track"]["synonyms"]
        meaning = result["equivalent"]["related"]["by_model"][0]
        grammar = result["grammatical"]["related"]["by_model"][0]
        self.assertEqual((meaning["misses"], meaning["false_positives"]), (1, 0))
        self.assertEqual((grammar["misses"], grammar["false_positives"]), (0, 1))
        self.assertEqual(result["equivalent"]["derivational"]["by_model"][0]["joint_accuracy"], 1)

    def test_linkers_require_adjacent_endpoints_and_gradeable_support(self):
        self.record("boundary").update(contexts=[["complex_form"]], linkers=[[[3, 4], [5, 6]]])
        self.add("boundary", answer='{"gaps":[[3,4],[5,6]]}')
        a, b = self.report()["linkers"]["by_model"]
        self.assertEqual((a["planned"], a["observed"], a["recovered"], a["recall"]), (1, 1, 1, 1))
        self.assertIsNone(a["precision"])
        self.assertEqual((b["missing"], b["recall"]), (1, None))
        self.add("boundary", answer='{"gaps":[[3,4],[4,5],[5,6]]}')
        self.add("boundary", answer="null", slot="second")
        for model in self.report()["linkers"]["by_model"]:
            self.assertEqual((model["observed"], model["recovered"], model["recall"]), (1, 0, 0))

    def test_reject_inconsistent_linker_and_context_evidence(self):
        valid = [[3, 4], [5, 6]]
        for value in ([[[3, 3], [5, 6]]], [[[1, 1], [3, 4]]], [[[1, 1], [5, 6]]],
                      [[[True, 1], [3, 4]]], [valid, valid], [valid[::-1]], [1]):
            self.record("boundary")["linkers"] = value
            self.reject()
        self.record("boundary")["linkers"] = None
        for name, changes in (
            ("syntax", {"contexts": [["long_reading"]]}),
            ("figurative", {"contexts": [["literal_decoy"], None]}),
            ("synonym", {"contexts": [["related", "related"], None]}),
            ("reading", {"contexts": [["PRIVATE_UNKNOWN"]]}),
            ("pragmatics", {"contexts": []}),
            ("compound_meaning", {"linkers": []}),
            ("logic", {"task_digest": self.record("reading")["task_digest"]}),
        ):
            original = deepcopy(self.record(name))
            self.record(name).update(changes)
            self.reject()
            self.form["cases"][self.fixture.ids[name]] = original

    def test_reject_changed_cohort_incomplete_cases_and_foreign_grades(self):
        self.reject(expected_sha256=digest("stale"))
        self.reject(raw=b'{"PRIVATE":1,"PRIVATE":2}')
        self.add("logic")
        key, value = next(iter(self.grades.items()))
        self.reject(grades={(*key[:2], 1, "original"): value})
        self.reject(grades={("PRIVATE", *key[1:]): value})
        self.add("logic", answer="malformed")
        self.reject()
        self.grades.clear()
        self.reject(raw=canonical_json({**self.form, "cohort_sha256": digest("foreign")}),
                    expected_sha256=digest({**self.form, "cohort_sha256": digest("foreign")}))
        del self.form["cases"][key[1]]
        self.reject()
