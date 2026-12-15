"""SWLANGDEV001 source, original oracle, abstention and privacy tests.

All outcomes are offline model-free artificial controls. No model is run.
"""

from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from hashlib import sha1
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest

from benchmarks.linguistic_meaning import score as original
from benchmarks.swedish_language import score as swedish


class SwedishDevelopmentControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.provenance = swedish.read_cases()
        cls.inputs = swedish.model_inputs(cls.cases)
        cls.by_id = {row["id"]: row for row in cls.cases}

    def gold(self):
        # Explicit test-only scorer oracle, NOT real model performance.
        return {
            (row["id"], arm): (
                row["gold_choice"] if arm == "original"
                else original._swapped(row["gold_choice"])
            )
            for row in self.cases for arm in original.ARMS
        }

    def to_jsonl(self, decisions):
        return "".join(json.dumps(
            {"id": case["id"], "arm": arm, "choice_id":
             decisions[(case["id"], arm)]},
            ensure_ascii=False, separators=(",", ":",
            ),
        ) + "\n" for case in self.cases for arm in original.ARMS).encode("utf-8")

    def test_exact_frozen_source_and_five_nonoverlapping_dimensions(self):
        self.assertEqual(len(self.cases), 40)
        self.assertEqual(len(self.by_id), 40)
        self.assertEqual(self.provenance["source_git_blob_sha1"],
                         swedish.SOURCE_GIT_BLOB_SHA1)
        self.assertEqual(self.provenance["paired_presentations"], 80)
        self.assertEqual(self.provenance["contrast_groups"], 15)
        self.assertEqual(self.provenance["blindness"], "PUBLIC_NONBLIND")
        self.assertFalse(self.provenance["independent_gold_adjudication"])
        for dimension in swedish.PHENOMENA:
            examples = [row for row in self.cases
                        if row["phenomenon"] == dimension]
            self.assertEqual(len(examples), 8)
            self.assertEqual(sum(r["gold_choice"] == "a" for r in examples), 3)
            self.assertEqual(sum(r["gold_choice"] == "b" for r in examples), 3)
            self.assertEqual(sum(r["gold_choice"] is None for r in examples), 2)
            self.assertTrue(all(r["review_state"] == "author_provisional"
                                and r["language"] == "sv" for r in examples))
        legacy, _ = original.read_cases()
        self.assertEqual(len(legacy), 24)
        self.assertFalse({x["text"] for x in legacy}
                         & {x["text"] for x in self.cases})

    def test_whole_word_focus_and_all_original_codepoint_offsets(self):
        for row in self.cases:
            start, end = original._check_case(
                row, allowed_phenomena=swedish.PHENOMENA, allowed_id_pattern=swedish.ID_FORMAT)
            self.assertEqual(row["text"][start:end].casefold(),
                             row["focus"].casefold())
            self.assertGreater(end, start)

    def test_public_model_inputs_never_expose_gold_review_or_dimension(self):
        self.assertEqual(len(self.inputs), 80)
        self.assertEqual(len({(r["id"], r["arm"]) for r in self.inputs}), 80)
        self.assertNotEqual(
            [x["id"] for x in self.inputs[::2]],
            [x["id"] for x in self.cases],
        )
        for entry in self.inputs:
            self.assertEqual(set(entry), {
                "id", "arm", "text", "focus", "occurrence", "options"
            })
            case = self.by_id[entry["id"]]
            self.assertEqual(entry["text"], case["text"])
            self.assertEqual(entry["focus"], case["focus"])
            self.assertEqual(entry["occurrence"], case["occurrence"])
            if entry["arm"] == "original":
                self.assertEqual(entry["options"], case["options"])
            else:
                self.assertEqual(entry["options"][0]["meaning"],
                                 case["options"][1]["meaning"])
                self.assertEqual(entry["options"][1]["meaning"],
                                 case["options"][0]["meaning"])

    def test_real_logical_underspecification_remains_abstain_gold(self):
        case = next(row for row in self.cases
                    if row["text"] == "Inte alla lärare deltog i mötet.")
        self.assertIsNone(case["gold_choice"])
        self.assertIn("några lärare", case["options"][0]["meaning"])
        self.assertIn("ingen lärare", case["options"][1]["meaning"])
        self.assertIn("leaves open", case["rationale"])

    def test_gold_copy_is_only_scoring_arithmetic_not_empirical_success(self):
        report = swedish.score(self.cases, self.gold(),
                               source=self.provenance)
        total = report["overall"]
        self.assertEqual((total["n"], total["paired_both_correct"]), (40, 40))
        self.assertEqual((total["original_correct"], total["swapped_correct"]),
                         (40, 40))
        self.assertEqual(total["semantic_consistency"], 40)
        self.assertEqual(total["answerable_both_selected"], 30)
        self.assertEqual(total["ambiguous_correctly_abstained_both"], 10)
        self.assertEqual(report["contrast_groups_exact"], 15)
        for dimension in swedish.PHENOMENA:
            self.assertEqual(report["by_phenomenon"][dimension]["n"], 8)
            self.assertEqual(report["by_phenomenon"][dimension]["paired_both_correct"], 8)
        self.assertFalse(report["model_inference_verified"])
        self.assertFalse(report["general_swedish_proficiency_established"])
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertIsNone(report["winner"])

    def test_position_and_abstention_controls_fail_in_distinct_ways(self):
        controls = swedish.baselines(self.cases, self.provenance)
        for arm in ("always_a", "always_b"):
            p = controls["models"][arm]
            self.assertEqual((p["original_correct"], p["swapped_correct"]),
                             (15, 15))
            self.assertEqual((p["paired_both_correct"], p["semantic_consistency"]),
                             (0, 0))
            self.assertEqual(p["unsafe_ambiguous_case_n"], 10)
        abstained = controls["models"]["abstain_all"]
        self.assertEqual(abstained["paired_both_correct"], 10)
        self.assertEqual(abstained["semantic_consistency"], 40)
        self.assertEqual(abstained["answerable_both_selected_coverage"], 0)
        self.assertIsNone(abstained["selected_both_exact_accuracy"])
        self.assertEqual(abstained["false_abstention_answerable_n"], 30)

    def test_wrong_swapped_meaning_and_unsafe_ambiguous_guess_remain_errors(self):
        outcomes = self.gold()
        clear = next(x for x in self.cases if x["gold_choice"] == "a")
        unknown = next(x for x in self.cases if x["gold_choice"] is None)
        outcomes[(clear["id"], "swapped")] = "a"
        outcomes[(unknown["id"], "original")] = "b"
        metrics = swedish.score(self.cases, outcomes,
                                source=self.provenance)["overall"]
        self.assertEqual(metrics["paired_both_correct"], 38)
        self.assertEqual(metrics["semantic_consistency"], 38)
        self.assertEqual(metrics["unsafe_ambiguous_case_n"], 1)
        self.assertEqual(metrics["ambiguous_correctly_abstained_both"], 9)
        self.assertEqual(metrics["n"], 40)

    def test_partial_abstentions_cannot_disappear_from_total_denominator(self):
        outcomes = self.gold()
        case = next(r for r in self.cases if r["gold_choice"] == "b")
        outcomes[(case["id"], "original")] = None
        stats = swedish.score(self.cases, outcomes,
                              source=self.provenance)["overall"]
        self.assertEqual(stats["n"], 40)
        self.assertEqual(stats["paired_both_correct"], 39)
        self.assertEqual(stats["false_abstention_answerable_n"], 1)
        self.assertEqual(stats["answerable_both_selected"], 29)

    def test_external_predictions_require_all_80_exact_records(self):
        good = self.to_jsonl(self.gold())
        parsed = swedish.load_predictions(good, self.cases)
        self.assertEqual(len(parsed), 80)
        lines = good.splitlines(keepends=True)
        for changed in (
            b"".join(lines[:-1]),
            good + lines[0],
            lines[0] + b"".join(lines),
            good.replace(b'"choice_id":"a"', b'"choice_id":"unknown"', 1),
            good.replace(b'"choice_id":"a"', b'"gold_choice":"a","choice_id":"a"', 1),
            good.replace(b'"arm":"swapped"', b'"arm":"neither"', 1),
        ):
            with self.subTest(length=len(changed)):
                with self.assertRaises(ValueError):
                    swedish.load_predictions(changed, self.cases)
        with self.assertRaises(ValueError):
            original.load_predictions(good, self.cases)  # historical 48-row default

    def test_corpus_mutations_and_subject_forged_gold_are_rejected(self):
        raw = swedish.SOURCE.read_bytes()
        for changed in (
            raw+b" ", raw.replace(b'"review_state":"author_provisional"',
                                 b'"review_state":"reviewed"', 1),
            raw.replace(b'"gold_choice":"a"', b'"gold_choice":"b"', 1),
        ):
            with self.assertRaisesRegex(ValueError, "identity drift"):
                swedish.read_cases(raw=changed)
        forged = deepcopy(list(self.cases))
        forged[0]["gold_choice"] = "b"
        with self.assertRaisesRegex(ValueError, "model-supplied"):
            swedish.score(tuple(forged), self.gold(), source=self.provenance)
        with self.assertRaises(ValueError):
            swedish.score(self.cases, self.gold(),
                          source={**self.provenance, "blindness": "INDEPENDENT"})

    def test_original_ling001_corpus_and_oracle_are_unchanged(self):
        old, provenance = original.read_cases()
        self.assertEqual(len(old), 24)
        self.assertEqual(provenance["source_git_blob_sha1"],
                         "ab6a4081b3c7b7e7d0e84cb7c3c2119af840fcd0")
        decisions = {
            (r["id"], arm): (r["gold_choice"] if arm == "original"
                             else original._swapped(r["gold_choice"]))
            for r in old for arm in original.ARMS
        }
        self.assertEqual(original.score(old, decisions, source=provenance)
                         ["overall"]["paired_both_correct"], 24)

    def test_input_option_modification_cannot_change_independent_gold(self):
        source_before = self.cases[0]["options"][0]["meaning"]
        exported = list(swedish.model_inputs(self.cases))
        selected = next(x for x in exported if x["id"] == self.cases[0]["id"]
                        and x["arm"] == "original")
        selected["options"][0]["meaning"] = "modified model-facing decoy"
        self.assertEqual(self.cases[0]["options"][0]["meaning"], source_before)
        self.assertEqual(swedish.score(self.cases, self.gold(),
                                      source=self.provenance)["overall"]
                         ["paired_both_correct"], 40)

    def test_cli_validates_exports_baselines_and_no_real_model(self):
        for mode, status in (
            ("validate", "SOURCE_VALID"), ("baselines", "MODEL_FREE_CONTROLS")
        ):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(swedish.run([mode]), 0)
            self.assertEqual(json.loads(out.getvalue())["status"], status)
            self.assertEqual(err.getvalue(), "")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(swedish.run(["inputs"]), 0)
        values = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(len(values), 80)
        self.assertTrue(all(set(x) == set(self.inputs[0]) for x in values))
        self.assertFalse(any("gold_choice" in str(x) or
                             "review_state" in str(x) for x in values))

    def test_cli_exact_model_and_create_only_private_receipt(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            sample = folder/"model.jsonl"
            sample.write_bytes(self.to_jsonl(self.gold()))
            output = folder/"score.json"
            args = ["score", "--predictions", str(sample),
                    "--model-id", "model-alpha",
                    "--model-revision", "a"*40, "--output", str(output)]
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(swedish.run(args), 0)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(err.getvalue(), "")
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["status"],
                             "PUBLIC_DEVELOPMENT_DIAGNOSTIC_SCORED")
            self.assertEqual(report["model"]["id"], "model-alpha")
            self.assertEqual(report["model"]["identity_attestation"],
                             "caller_declared_unverified")
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
            prior = output.read_bytes()
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                self.assertEqual(swedish.run(args), 2)
            self.assertEqual(output.read_bytes(), prior)
            self.assertEqual(out.getvalue(), "")
            self.assertNotIn(str(sample), err.getvalue())
            bad = [*args]
            bad[bad.index("a"*40)] = "main"
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(swedish.run(bad), 2)

    def test_malformed_external_json_never_becomes_a_partial_score(self):
        cases = self.cases
        bad = [
            b'{}\n', b'{ "id":"a", "id":"b" }\n',
            b'{"choice_id":NaN}\n', b'\xff', b'{}\n\n',
        ]
        for raw in bad:
            with self.assertRaises(ValueError):
                swedish.load_predictions(raw, cases)


if __name__ == "__main__":
    unittest.main()
