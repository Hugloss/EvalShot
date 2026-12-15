"""LING001: model-free independent semantic correctness and source safety."""

from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest

from benchmarks.linguistic_meaning import score as ling


SUBJECT = {"repository": "Hugloss/tokenizer-engine", "commit": "a" * 40}


class LING001EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cases, cls.provenance = ling.read_cases()
        cls.inputs = ling.model_inputs(cls.cases)
        cls.by_id = {row["id"]: row for row in cls.cases}

    @classmethod
    def gold_oracle(cls) -> dict[tuple[str, str], str | None]:
        # Scorer contract oracle only: NEVER submit as empirical model output.
        return {
            (row["id"], arm): (
                row["gold_choice"] if arm == "original"
                else ling._swapped(row["gold_choice"])
            )
            for row in cls.cases for arm in ling.ARMS
        }

    def test_exact_source_identity_and_phenomenon_balance(self) -> None:
        self.assertEqual(len(self.cases), 24)
        self.assertEqual(len(self.by_id), 24)
        self.assertEqual(self.provenance["source_git_blob_sha1"],
                         ling.SOURCE_GIT_BLOB_SHA1)
        self.assertEqual(len(self.provenance["source_sha256"]), 64)
        self.assertEqual(self.provenance["blindness"], "PUBLIC_NONBLIND")
        self.assertFalse(self.provenance["model_inference_performed"])
        for name in ling.PHENOMENA:
            examples = [row for row in self.cases if row["phenomenon"] == name]
            self.assertEqual(len(examples), 8)
            self.assertEqual(sum(row["gold_choice"] == "a" for row in examples), 3)
            self.assertEqual(sum(row["gold_choice"] == "b" for row in examples), 3)
            self.assertEqual(sum(row["gold_choice"] is None for row in examples), 2)
            self.assertTrue(all(row["review_state"] == "author_provisional"
                                for row in examples))
        self.assertEqual(self.provenance["contrast_groups"], 9)

    def test_same_sentence_distinct_original_focus_occurrences(self) -> None:
        group = [row for row in self.cases if row["group"] == "brandvagg"]
        a, b = [row for row in group if row["gold_choice"] is not None]
        self.assertEqual(a["text"], b["text"])
        self.assertEqual(a["focus"], b["focus"])
        self.assertEqual((a["occurrence"], b["occurrence"]), (0, 1))
        self.assertEqual((a["gold_choice"], b["gold_choice"]), ("a", "b"))
        self.assertNotEqual(ling._check_case(a), ling._check_case(b))
        self.assertEqual(a["text"][slice(*ling._check_case(a))].casefold(),
                         a["focus"].casefold())

    def test_model_facing_inputs_strip_every_gold_and_editorial_field(self) -> None:
        self.assertEqual(len(self.inputs), 48)
        self.assertEqual(len({(x["id"], x["arm"]) for x in self.inputs}), 48)
        for record in self.inputs:
            self.assertEqual(set(record),
                             {"id", "arm", "text", "focus", "occurrence", "options"})
            self.assertEqual([opt["id"] for opt in record["options"]], ["a", "b"])
            self.assertEqual(set(record["options"][0]), {"id", "meaning"})
            source = self.by_id[record["id"]]
            self.assertEqual(record["text"], source["text"])
            self.assertEqual(record["focus"], source["focus"])
            self.assertEqual(record["occurrence"], source["occurrence"])
            if record["arm"] == "original":
                self.assertEqual(record["options"], source["options"])
            else:
                self.assertEqual(record["options"][0]["meaning"],
                                 source["options"][1]["meaning"])
                self.assertEqual(record["options"][1]["meaning"],
                                 source["options"][0]["meaning"])
        self.assertNotEqual(
            [x["id"] for x in self.inputs[::2]],
            [x["id"] for x in self.cases],
        )
        self.assertEqual(set(x["arm"] for x in self.inputs), set(ling.ARMS))

    def test_scorer_rejects_forged_gold_even_with_complete_predictions(self) -> None:
        forged = deepcopy(list(self.cases))
        forged[0]["gold_choice"] = "b"
        with self.assertRaisesRegex(ValueError, "externally supplied"):
            ling.score(tuple(forged), self.gold_oracle(), source=self.provenance)
        with self.assertRaisesRegex(ValueError, "source provenance"):
            ling.score(self.cases, self.gold_oracle(),
                       source={**self.provenance, "blindness": "BLINDED"})
        with self.assertRaisesRegex(ValueError, "externally supplied"):
            ling.model_inputs(tuple(forged))

    def test_model_input_mutation_cannot_change_independent_gold(self) -> None:
        original_meaning = self.cases[0]["options"][0]["meaning"]
        exported = list(ling.model_inputs(self.cases))
        one = next(x for x in exported if x["id"] == self.cases[0]["id"]
                   and x["arm"] == "original")
        one["options"][0]["meaning"] = "injected source editing attempt"
        self.assertEqual(self.cases[0]["options"][0]["meaning"], original_meaning)
        self.assertEqual(ling.score(self.cases, self.gold_oracle(),
                                    source=self.provenance)["overall"]["paired_both_correct"], 24)

    def test_scorer_gold_copy_is_only_arithmetic_oracle(self) -> None:
        report = ling.score(self.cases, self.gold_oracle(),
                            source=self.provenance, subject=SUBJECT)
        overall = report["overall"]
        self.assertEqual(overall["paired_both_correct"], 24)
        self.assertEqual(overall["original_correct"], 24)
        self.assertEqual(overall["swapped_correct"], 24)
        self.assertEqual(overall["semantic_consistency"], 24)
        self.assertEqual(overall["answerable_both_selected"], 18)
        self.assertEqual(overall["ambiguous_correctly_abstained_both"], 6)
        self.assertEqual(report["contrast_groups"], 9)
        self.assertEqual(report["contrast_groups_exact"], 9)
        self.assertFalse(report["model_inference_verified"])
        self.assertFalse(report["generalization_claim"])
        self.assertFalse(report["semantic_rewrite_authorized"])
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertEqual(report["subject"]["identity_attestation"],
                         "caller_declared_unverified")
        self.assertEqual(report["subject"]["commit"], SUBJECT["commit"])

    def test_always_a_both_swaps_look_ok_separately_but_fail_pair(self) -> None:
        data = ling._baselines(self.cases, self.provenance)
        for arm in ("always_a", "always_b"):
            score = data["models"][arm]
            self.assertEqual((score["original_correct"], score["swapped_correct"]),
                             (9, 9))
            self.assertEqual(score["paired_both_correct"], 0)
            self.assertEqual(score["semantic_consistency"], 0)
            self.assertEqual(score["unsafe_ambiguous_case_n"], 6)
            self.assertEqual(score["answerable_both_selected_coverage"], 1.)
            self.assertEqual(score["selected_both_exact_accuracy"], 0)
        abstain = data["models"]["abstain_all"]
        self.assertEqual(abstain["paired_both_correct"], 6)
        self.assertEqual(abstain["semantic_consistency"], 24)
        self.assertEqual(abstain["answerable_both_selected_coverage"], 0)
        self.assertIsNone(abstain["selected_both_exact_accuracy"])
        self.assertEqual(abstain["ambiguous_correctly_abstained_both"], 6)
        self.assertFalse(data["model_inference_verified"])

    def test_one_wrong_arm_and_one_ambiguous_guess_not_hidden(self) -> None:
        predictions = self.gold_oracle()
        clear = next(x for x in self.cases if x["gold_choice"] == "a")
        unknown = next(x for x in self.cases if x["gold_choice"] is None)
        predictions[(clear["id"], "swapped")] = "a"  # wrong swapped meaning
        predictions[(unknown["id"], "original")] = "b"  # unsafe forced guess
        report = ling.score(self.cases, predictions, source=self.provenance)
        metrics = report["overall"]
        self.assertEqual(metrics["paired_both_correct"], 22)
        self.assertEqual(metrics["semantic_consistency"], 22)
        self.assertEqual(metrics["unsafe_ambiguous_case_n"], 1)
        self.assertEqual(metrics["ambiguous_correctly_abstained_both"], 5)
        self.assertEqual(metrics["answerable_both_selected"], 18)
        self.assertLess(metrics["selected_both_exact_accuracy"], 1)

    def test_partial_model_abstention_lowers_coverage_not_denominator(self) -> None:
        predictions = self.gold_oracle()
        clear = next(x for x in self.cases if x["gold_choice"] == "b")
        predictions[(clear["id"], "original")] = None
        report = ling.score(self.cases, predictions, source=self.provenance)
        metrics = report["overall"]
        self.assertEqual(metrics["n"], 24)
        self.assertEqual(metrics["answerable_both_selected"], 17)
        self.assertEqual(metrics["false_abstention_answerable_n"], 1)
        self.assertEqual(metrics["paired_both_correct"], 23)
        self.assertLess(metrics["semantic_consistency"], 24)

    def test_prediction_loader_requires_all_exact_pairs_no_extras(self) -> None:
        rows = [
            {"id": row["id"], "arm": arm, "choice_id": "a"}
            for row in self.cases for arm in ling.ARMS
        ]
        def encoded(records):
            return ("".join(json.dumps(x) + "\n" for x in records)).encode()
        parsed = ling.load_predictions(encoded(rows), self.cases)
        self.assertEqual(len(parsed), 48)
        for bad in (
            rows[:-1],
            rows + [rows[0]],
            [*rows[:-1], {**rows[-1], "id": "ling001-unknown"}],
            [*rows[:-1], {**rows[-1], "choice_id": "c"}],
            [*rows[:-1], {**rows[-1], "choice_id": False}],
            [*rows[:-1], {**rows[-1], "gold_choice": "a"}],
        ):
            with self.subTest(case=bad[-1]):
                with self.assertRaises(ValueError):
                    ling.load_predictions(encoded(bad), self.cases)

    def test_duplicate_keys_nonfinite_invalid_utf8_and_control_rejected(self) -> None:
        first = self.cases[0]["id"]
        invalid = (
            f'{{"id":"{first}","id":"{first}","arm":"original","choice_id":"a"}}\n'.encode(),
            f'{{"id":"{first}","arm":"original","choice_id":NaN}}\n'.encode(),
            b'\xff\n',
            b'{}\n\n',
            b'{"a":1}',  # no newline
        )
        for raw in invalid:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    ling.load_predictions(raw, self.cases)

    def test_unapproved_cases_and_gold_revisions_fail_frozen_source_hash(self):
        raw = ling.SOURCE.read_bytes()
        for changed in (
            raw + b" ",
            raw.replace(b'"review_state":"author_provisional"',
                        b'"review_state":"reviewed"', 1),
            raw.replace(b'"gold_choice":"a"', b'"gold_choice":"b"', 1),
        ):
            with self.subTest(length=len(changed)):
                with self.assertRaisesRegex(ValueError, "source identity drift"):
                    ling.read_cases(raw=changed)

    def test_unapproved_focus_pos_options_review_rejected(self) -> None:
        original = self.cases[0]
        for patch in (
            {"text": "Brandväggen är \ud800 här."},
            {"text": "hello"},
            {"focus": "never_here"},
            {"occurrence": 99},
            {"occurrence": True},
            {"review_state": "independent_approved"},
            {"gold_choice": "z"},
            {"phenomenon": "unknown"},
            {"options": [{"id": "b", "meaning": "one"}, {"id": "a", "meaning": "two"}]},
            {"options": [{"id": "a", "meaning": "same"}, {"id": "b", "meaning": "same"}]},
        ):
            with self.subTest(patch=str(patch)[:90]):
                with self.assertRaises(ValueError):
                    ling._check_case({**original, **patch})

    def test_source_reference_is_caller_claim_not_runtime_attestation(self) -> None:
        fake = self.gold_oracle()
        for subject in (
            {"repository": "not-a-repo", "commit": "a" * 40},
            {"repository": "Hugloss/tokenizer-engine", "commit": "main"},
            {"repository": "Hugloss/tokenizer-engine", "commit": "G" * 40},
            {"repository": "Hugloss/tokenizer-engine", "commit": True},
        ):
            with self.subTest(subject=subject):
                with self.assertRaises(ValueError):
                    ling.score(self.cases, fake, source=self.provenance,
                               subject=subject)

    def test_cli_source_input_export_and_model_free_controls(self) -> None:
        for mode, expected_status in (
            ("validate", "SOURCE_VALID"), ("baselines", "MODEL_FREE_CONTROLS"),
        ):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(ling.run([mode]), 0)
            self.assertEqual(err.getvalue(), "")
            self.assertEqual(json.loads(out.getvalue())["status"], expected_status)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(ling.run(["inputs"]), 0)
        records = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(len(records), 48)
        for row in records:
            self.assertEqual(set(row), set(self.inputs[0]))
            for protected in ("gold_choice", "rationale", "group",
                              "phenomenon", "review_state"):
                self.assertNotIn(protected, row)
        self.assertEqual(err.getvalue(), "")

    def test_cli_offline_graded_receipt_exclusive_and_unverified(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            predictions_path = folder / "predictions.jsonl"
            receipt_path = folder / "result.json"
            original = self.gold_oracle()
            predictions_path.write_text(
                "".join(json.dumps(
                    {"id": row["id"], "arm": arm, "choice_id":
                     original[(row["id"], arm)]},
                ) + "\n" for row in self.cases for arm in ling.ARMS),
                encoding="utf-8",
            )
            args = ["score", "--predictions", str(predictions_path),
                    "--subject-repo", "Hugloss/tokenizer-engine",
                    "--subject-commit", "a" * 40,
                    "--output", str(receipt_path)]
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(ling.run(args), 0)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue(), "")
            saved = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"], "DIAGNOSTIC_SCORED")
            self.assertEqual(saved["complete_prediction_count"], 48)
            self.assertEqual(saved["overall"]["paired_both_correct"], 24)
            self.assertEqual(saved["campaign_qualification"], "UNQUALIFIED")
            self.assertFalse(saved["model_inference_verified"])
            self.assertEqual(stat.S_IMODE(receipt_path.stat().st_mode), 0o600)
            prior = receipt_path.read_bytes()
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(ling.run(args), 2)
            self.assertEqual(out.getvalue(), "")
            self.assertIn("LING001 rejected input", err.getvalue())
            self.assertEqual(receipt_path.read_bytes(), prior)

    def test_cli_invalid_predictions_never_emit_partial_score_or_secret(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "incomplete_private_prediction.jsonl"
            path.write_text('{"id":"ling001-axp4","arm":"original","choice_id":"a"}\n')
            args = ["score", "--predictions", str(path),
                    "--subject-repo", "Hugloss/tokenizer-engine",
                    "--subject-commit", "a" * 40]
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                result = ling.run(args)
            self.assertEqual(result, 2)
            self.assertEqual(out.getvalue(), "")
            self.assertNotIn(str(path), err.getvalue())
            self.assertNotIn("ling001-axp4", err.getvalue())
            self.assertNotIn("gold_choice", err.getvalue())


if __name__ == "__main__":
    unittest.main()
