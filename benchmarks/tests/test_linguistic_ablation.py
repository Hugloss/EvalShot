"""Synthetic LING002DEV001 paired decisions, never a tokenizer experiment."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from hashlib import sha256
import io
import json
import sys
import unittest
from unittest.mock import patch

from benchmarks.linguistic_meaning import ablation, development as dev


def encode(value):
    return json.dumps(value).encode("utf-8")


def submit(arm, rows):
    raw = b"".join(encode(row) + b"\n" for row in rows)
    arm.update(predictions_jsonl=raw.decode(), predictions_sha256=sha256(raw).hexdigest())


class AblationTests(unittest.TestCase):
    def setUp(self):
        self.form = ablation.template()
        self.rows = [{"id": item["id"], "arm": item["arm"], "answers": [None] * len(item["items"])}
                     for item in dev.inputs()]
        for i, name in enumerate(("baseline", "candidate"), 1):
            arm = self.form[name]
            arm.update(subject_commit="a"*40, dirty=False, tokenizer_sha256=str(i)*64,
                       weights_sha256=str(i + 2)*64, controls=dict.fromkeys(arm["controls"], "f"*64))
            arm["tokenization"]["counts"] = [i] * 22
            submit(arm, self.rows)

    def compare(self, form=None):
        raw = encode(self.form if form is None else form)
        return ablation.compare(raw, expected_sha256=sha256(raw).hexdigest())

    def test_control_alignment_never_promotes_or_regrades(self):
        report = self.compare()
        self.assertTrue(report["control_alignment"]["declarations_match"])
        self.assertFalse(report["controls_verified"])
        self.assertFalse(report["model_inference_verified"])
        self.assertFalse(report["causal_tokenizer_effect_established"])
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertIsNone(report["winner"])
        for name in ("baseline", "candidate"):
            raw = self.form[name]["predictions_jsonl"].encode()
            self.assertEqual(report["arms"][name]["score"], dev.score(raw))
        self.assertEqual(len(report["paired"]), 6)
        for name, result in report["paired"].items():
            self.assertEqual(result["gains"], 0)
            self.assertEqual(result["losses"], 0)
            boundary = name.startswith("boundary.")
            self.assertEqual(result["n"], 2 if boundary else 6)
            self.assertEqual(result["both_correct"], 0 if boundary else 1)

    def test_equal_totals_retain_gains_and_losses_in_both_context_orders(self):
        for name, case, answers in (("baseline", "l2-mn83", [True, False]),
                                    ("candidate", "l2-r3w7", [False, True])):
            rows = deepcopy(self.rows)
            for row in rows:
                if row["id"] == case:
                    row["answers"] = answers if row["arm"] == "original" else answers[::-1]
            submit(self.form[name], reversed(rows) if name == "baseline" else rows)
        self.assertEqual(self.compare()["paired"]["compound_meaning"], {
            "n": 6, "both_correct": 1, "gains": 2, "losses": 2, "neither_correct": 1,
            "net_gain": 0,
        })

    def test_alternate_boundary_and_equivalence_do_not_change_other_grades(self):
        for row in self.rows:
            if row["id"] == "l2-48am":
                row["answers"] = [[[7, 8], [11, 12]]]
            if row["id"] == "l2-ag6b":
                i = 0 if row["arm"] == "original" else 1
                row["answers"][i] = {"equivalent": False, "grammatical": False}
        submit(self.form["candidate"], self.rows)
        pairs = self.compare()["paired"]
        self.assertEqual(pairs["boundary.compound"]["gains"], 1)
        self.assertEqual(pairs["synonym.equivalent"]["gains"], 1)
        for name in ("synonym.grammatical", "compound_meaning", "boundary.derivation", "figurative"):
            self.assertEqual(pairs[name]["gains"], 0)

    def test_counts_are_per_source_text_and_unknown_is_null(self):
        report = self.compare()
        self.assertEqual(report["source_statistics"], {
            "items": 22, "whitespace_words": 155, "utf8_bytes": 968, "codepoints": 926,
            "texts_sha256": "0d2c3c0afb54d1f815ae6d6a9443f0b2cd31f5669e7a42b8887258996977f6b4",
        })
        costs = report["declared_tokenization"]
        self.assertEqual(costs["candidate_minus_baseline_tokens"], 22)
        self.assertAlmostEqual(costs["candidate"]["tokens_per_whitespace_word"], 44 / 155)
        self.form["candidate"]["tokenization"] = None
        other = self.compare()
        self.assertIsNone(other["declared_tokenization"]["candidate"])
        self.assertIsNone(other["declared_tokenization"]["candidate_minus_baseline_tokens"])
        self.assertEqual(other["paired"], report["paired"])

    def test_unmatched_and_unknown_controls(self):
        arm = self.form["candidate"]
        arm.update(subject_commit="b"*40, dirty=True)
        arm["controls"].update(training_budget="c"*64, runtime=None)
        result = self.compare()
        self.assertEqual(result["assessment"], "SEMANTIC_PIPELINE_QUALITY_ONLY")
        self.assertEqual(result["control_alignment"], {
            "declarations_match": False,
            "mismatches": ["subject_commit", "dirty_checkout", "training_budget"],
            "unknown": ["runtime"],
        })
        self.form["baseline"]["controls"]["runtime"] = None
        self.assertEqual(self.compare()["control_alignment"]["unknown"], ["runtime"])

    def test_rejects_malformed_or_unbound_costs(self):
        for change in ({"counts": [2]*21}, {"counts": [True]*22}, {"counts": [0]*22},
                       {"counts": [2**31]*22}, {"texts_sha256": "a"*64}, {"extra": "x"}):
            form = deepcopy(self.form)
            form["candidate"]["tokenization"].update(change)
            with self.assertRaises(ValueError):
                self.compare(form)

    def test_rejects_drift_partial_cohort_or_self_grade(self):
        for change in ({"subject_commit": "main"}, {"dirty": 0}, {"input_bytes_sha256": "a"*64},
                       {"tokenizer_sha256": "1"*64}, {"weights_sha256": None}, {"controls": {}},
                       {"score": 1}, {"predictions_sha256": "a"*64}):
            form = deepcopy(self.form)
            form["candidate"].update(change)
            with self.assertRaises(ValueError):
                self.compare(form)
        for rows in (self.rows[:-1], self.rows[1:] + self.rows[1:2]):
            submit(self.form["baseline"], rows)
            with self.assertRaises(ValueError):
                self.compare()

    def test_cli_rejects_invalid_bytes_without_echoing_submissions(self):
        raw = encode(self.form)
        swapped = encode({**self.form, "baseline": self.form["candidate"],
                          "candidate": self.form["baseline"]})
        for payload in (raw, swapped, raw + b" ", b'{"baseline":{},' + raw[1:],
                        b'{"x":"PRIVATE_CANARY"}', b"x" * (ablation.MAX_BYTES + 1), b"\xff"):
            expected = raw if payload in (swapped, raw + b" ") else payload
            out, err = io.StringIO(), io.StringIO()
            with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(payload))), \
                    redirect_stdout(out), redirect_stderr(err):
                code = ablation.run(["compare", "--sha256", sha256(expected).hexdigest()])
            self.assertNotIn("PRIVATE_CANARY", out.getvalue() + err.getvalue())
            self.assertNotIn("predictions_jsonl", out.getvalue())
            if payload == raw:
                self.assertEqual(code, 0)
                self.assertEqual(json.loads(out.getvalue()), self.compare())
            else:
                self.assertEqual(code, 2)
                self.assertEqual(out.getvalue(), "")
