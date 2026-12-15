"""Fictional private declarations. No tokenizers, training or model calls."""

from copy import deepcopy
from hashlib import sha256
import json
import unittest

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.swedish_language import hidden, study_tokenizer as tokenizer
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture


REPOSITORY = {"url": "file:///PRIVATE", "commit": "a" * 40, "tree": "b" * 40}
COMMIT = "4" * 40


class StudyTokenizerTests(unittest.TestCase):
    def setUp(self):
        self.fixture = HiddenFixture()
        self.fixture.models["second"]["provider"] = dict(self.fixture.models["first"]["provider"])
        self.suite = self.fixture.build(REPOSITORY)
        self.form = self.filled(self.suite)

    def filled(self, suite):
        form = tokenizer.template(suite)
        form.update(evalshot_commit=COMMIT, evalshot_dirty=False)
        for i, arm in enumerate(("baseline", "candidate"), 1):
            row = form[arm]
            row.update(subject_commit="c" * 40, dirty=False, tokenizer_sha256=digest(arm),
                       controls={field: digest(field) for field in row["controls"]})
            row["tokenization"]["tokenizer_sha256"] = row["tokenizer_sha256"]
            for entry in row["tokenization"]["counts"]:
                entry[1] = 3 - i
        return form

    def compare(self, *, form=None, raw=None, **edits):
        if raw is None:
            raw = canonical_json(self.form if form is None else form)
        params = dict(suite=self.suite, raw=raw, expected_sha256=sha256(raw).hexdigest(),
                      evalshot_commit=COMMIT)
        return tokenizer.compare(**{**params, **edits})

    def reject(self, **edits):
        with self.assertRaisesRegex(ValueError, "^SVSTUDY001 tokenizer declaration rejected$") as caught:
            self.compare(**edits)
        self.assertIsNone(caught.exception.__context__)

    def test_matched_declarations_keep_no_private_references_or_causal_claims(self):
        before = deepcopy(self.form)
        report = self.compare()
        self.assertEqual(self.form, before)
        self.assertEqual(report["control_alignment"], {
            "declarations_match": True, "unknown": [], "mismatches": [],
        })
        self.assertFalse(report["controls_verified"])
        self.assertFalse(report["causal_tokenizer_effect_established"])
        self.assertFalse(report["publication_authorized"])
        self.assertFalse(report["model_inference_verified"])
        self.assertIsNone(report["winner"])
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertEqual(report["assessment"], "SEMANTIC_PIPELINE_QUALITY_ONLY")
        self.assertNotRegex(json.dumps(report), r"PRIVATE|[0-9a-f]{40}|fictional/|tokenizer-engine")
        self.assertNotIn("PRIVATE", json.dumps(self.form))

    def test_original_texts_once_in_frozen_order_and_missing_costs_are_unknown(self):
        # Nine cases with three two-context pairs and seventeen presentations.
        expected = []
        for key in sorted(self.fixture.materials):
            row = json.loads(self.fixture.payloads[key, "original"])
            texts = ([i["text"] for i in row["items"]] if "items" in row
                     else [row.get("text", row.get("word"))])
            expected.extend(digest([key, i, text]) for i, text in enumerate(texts))
        self.assertEqual([x[0] for x in self.form["baseline"]["tokenization"]["counts"]], expected)
        report = self.compare()
        self.assertEqual(report["source_statistics"], {
            "items": 12, "codepoints": 194, "utf8_bytes": 200, "whitespace_words": 34,
        })
        costs = report["declared_tokenization"]
        self.assertEqual(costs["baseline"]["tokens"], 24)
        self.assertAlmostEqual(costs["candidate"]["tokens_per_whitespace_word"], 12 / 34)
        self.assertEqual(costs["candidate_minus_baseline_tokens"], -12)
        self.form["candidate"]["tokenization"] = None
        self.assertEqual(self.compare()["declared_tokenization"], {
            "baseline": costs["baseline"], "candidate": None, "candidate_minus_baseline_tokens": None,
        })
        self.form["baseline"]["tokenization"] = None
        self.assertTrue(all(v is None for v in self.compare()["declared_tokenization"].values()))

    def test_control_limitations_survive_even_when_declared_controls_match(self):
        self.fixture.models["second"]["provider"] = {
            "runtime_sha256": digest("new-runtime"), "host_build_sha256": digest("new-build"),
        }
        changed = self.fixture.build(REPOSITORY)
        self.reject(suite=changed)
        form = self.filled(changed)
        result = self.compare(suite=changed, form=form)
        self.assertEqual(result["control_alignment"], {
            "declarations_match": False, "unknown": [],
            "mismatches": ["host_build_sha256", "runtime_sha256"],
        })
        self.form["candidate"].update(subject_commit="d" * 40, dirty=True)
        self.form["candidate"]["controls"].update(training_budget=digest("larger"), text_exposure=None)
        self.assertEqual(self.compare()["control_alignment"], {
            "declarations_match": False, "unknown": ["text_exposure"],
            "mismatches": ["subject_commit", "dirty_checkout", "training_budget"],
        })

    def test_costs_bound_to_each_occurrence_and_artifact(self):
        counts = self.form["candidate"]["tokenization"]["counts"]
        for invalid in (None, True, 0, -1, 1.5, 2**31, "1"):
            form = deepcopy(self.form)
            form["candidate"]["tokenization"]["counts"][0][1] = invalid
            self.reject(form=form)
        for change in ({"counts": counts[::-1]}, {"counts": counts[1:]}, {"counts": counts + counts[:1]},
                       {"counts": counts[1:] + counts[:1]}, {"counts": [counts[1], *counts[1:]]},
                       {"counts": [[], *counts[1:]]}, {"tokenizer_sha256": digest("baseline")},
                       {"PRIVATE": 1}):
            form = deepcopy(self.form)
            form["candidate"]["tokenization"].update(change)
            self.reject(form=form)
        self.form["candidate"]["tokenization"] = self.form["baseline"]["tokenization"]
        self.reject()

    def test_reject_drift_stale_reordered_or_self_graded_submissions(self):
        self.reject(evalshot_commit="e" * 40)
        self.reject(expected_sha256="c" * 64)
        self.reject(form={**self.form, "baseline": self.form["candidate"], "candidate": self.form["baseline"]})
        for edit in ({"evalshot_dirty": True}, {"evalshot_dirty": 0}, {"evalshot_commit": "main"},
                     {"suite_sha256": digest("other")}, {"subject_repo": "PRIVATE"},
                     {"model_inference_verified": True}):
            self.reject(form={**self.form, **edit})
        for edit in ({"subject_commit": "main"}, {"dirty": 1}, {"slot": False},
                     {"configuration_sha256": digest("wrong")}, {"weights_sha256": digest("wrong")},
                     {"tokenizer_sha256": None}, {"controls": {}}, {"score": 1}):
            self.reject(form={**self.form, "baseline": {**self.form["baseline"], **edit}})
        self.form["baseline"].update(tokenizer_sha256=digest("candidate"), tokenization=None)
        self.reject()

    def test_wrong_arity_unvalidated_suite_and_changed_native_declarations_rejected(self):
        self.fixture.models["third"] = dict(self.fixture.models["first"], model="fictional/third")
        self.fixture.keys["third"] = b"6" * 32
        self.fixture.targets["third"] = dict(self.fixture.targets["first"],
                                             key_sha256=sha256(self.fixture.keys["third"]).hexdigest())
        third = self.fixture.build(REPOSITORY)
        self.suite.agents["second"]["configuration"]["model"] = "PRIVATE"
        for suite in (third, self.suite, None):
            with self.assertRaisesRegex(ValueError, "^SVSTUDY001 tokenizer suite rejected$"):
                tokenizer.template(suite)
            self.reject(suite=suite)

    def test_malformed_bytes_rejected_and_expired_read_only_suite_can_be_checked(self):
        raw = canonical_json(self.form)
        for invalid in (b"\xff", b"[]", b'{"PRIVATE": {}, "PRIVATE":{}}',
                        b'{"candidate":{},' + raw[1:], b'{"PRIVATE":NaN}', b" " * tokenizer.MAX_BYTES + raw):
            self.reject(raw=invalid)
        suite = hidden.build_suite(**self.fixture.options(REPOSITORY, expires_at=1), for_report=True)
        self.assertTrue(self.compare(suite=suite, form=self.filled(suite))["control_alignment"]["declarations_match"])
