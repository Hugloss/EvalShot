"""LINGCMP001: model-free, same-case Swedish LLM comparison controls.

These are explicit *fictional prediction policies* testing the EvalShot
scorer. They never run actual models or claim model accuracy/generalization.
"""

from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest

from benchmarks.linguistic_meaning import compare as cmp
from benchmarks.linguistic_meaning import score as ling


class LINGCMP001Controls(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cases, self.source = ling.read_cases()
        self.ids = tuple(row["id"] for row in self.cases)
        self.input_digest = ling._hash(ling.model_inputs(self.cases))

    def choices(self, kind: str) -> dict[tuple[str, str], str | None]:
        output = {}
        for case in self.cases:
            for arm in ling.ARMS:
                gold = case["gold_choice"]
                if kind == "test_gold":
                    choice = gold if arm == "original" else ling._swapped(gold)
                elif kind == "always_a":
                    choice = "a"
                elif kind == "always_b":
                    choice = "b"
                elif kind == "abstain":
                    choice = None
                else:
                    raise ValueError("invalid test-only fictional policy")
                output[(case["id"], arm)] = choice
        return output

    def write_predictions(self, filename: str, kind: str) -> None:
        rows = self.choices(kind)
        output = self.root / filename
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            "".join(
                json.dumps(
                    {"id": case["id"], "arm": arm, "choice_id": rows[(case["id"], arm)]},
                    ensure_ascii=False, separators=(",", ":"),
                ) + "\n"
                for case in self.cases for arm in ling.ARMS
            ),
            encoding="utf-8",
        )

    def manifest(self, kinds: tuple[str, ...] = ("test_gold", "always_a")) -> dict:
        entries = []
        for index, kind in enumerate(kinds):
            name = "model-" + chr(ord("a") + index)
            filename = name + ".jsonl"
            self.write_predictions(filename, kind)
            entries.append({
                "id": name, "revision": format(index + 1, "x") * 40,
                "predictions_file": filename,
                "model_input_sha256": self.input_digest,
                "prompt_sha256": "c" * 64,
                "decoding_sha256": "d" * 64,
            })
        return {
            "schema": cmp.INPUT_SCHEMA,
            "suite": "LING001",
            "source_sha256": self.source["source_sha256"],
            "models": entries,
        }

    def raw(self, item: dict) -> bytes:
        return (json.dumps(item, ensure_ascii=False,
                           separators=(",", ":")) + "\n").encode("utf-8")

    def compare(self, item: dict) -> dict:
        return cmp.compare(self.raw(item), manifest_directory=self.root)

    def test_gold_copy_vs_always_a_is_exact_same_case_pair(self) -> None:
        report = self.compare(self.manifest())
        self.assertEqual(report["schema"], cmp.SCHEMA)
        self.assertEqual(report["status"], "MODEL_FREE_MODEL_COMPARISON")
        self.assertEqual((report["model_count"], report["paired_comparisons"]), (2, 1))
        self.assertEqual(report["source"]["cases"], 24)
        self.assertEqual(report["test_case_denominator"], 24)
        self.assertEqual(report["prediction_rows_per_model"], 48)
        self.assertEqual([x["model_id"] for x in report["models"]],
                         ["model-a", "model-b"])
        self.assertEqual(report["models"][0]["metrics"]["paired_both_correct"], 24)
        self.assertEqual(report["models"][1]["metrics"]["paired_both_correct"], 0)
        self.assertEqual(report["models"][1]["metrics"]["original_correct"], 9)
        self.assertEqual(report["models"][1]["metrics"]["swapped_correct"], 9)
        p = report["comparisons"][0]
        self.assertEqual(p["first_model"], "model-a")
        self.assertEqual(p["second_model"], "model-b")
        self.assertEqual(p["overall"]["both_correct"], 0)
        self.assertEqual(p["overall"]["first_only_correct"], 24)
        self.assertEqual(p["overall"]["second_only_correct"], 0)
        self.assertEqual(p["overall"]["second_minus_first_correct"], -24)
        self.assertEqual(p["overall"]["both_wrong"], 0)
        self.assertEqual(p["exact_paired_test"]["two_sided_exact_p"], 2 / (2 ** 24))
        self.assertEqual(p["exact_paired_test"]["discordant_pairs"], 24)
        self.assertTrue(p["declared_conditions_match"])
        self.assertEqual(p["declared_conditions_status"],
                         "SAME_DECLARED_SETTINGS_UNATTESTED")
        self.assertFalse(p["model_pair_comparable_as_host_attested"])
        self.assertFalse(report["model_inference_verified"])
        self.assertFalse(report["model_identity_attested"])
        self.assertFalse(report["real_model_score_observed_by_evalshot"])
        self.assertFalse(report["general_swedish_proficiency_established"])
        self.assertFalse(report["causal_tokenizer_effect_established"])
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertIsNone(report["winner"])
        for name in ling.PHENOMENA:
            stats = p["by_phenomenon"][name]
            self.assertEqual(stats["n"], 8)
            self.assertEqual(stats["first_only_correct"], 8)

    def test_multiple_models_all_pairs_are_retained_without_winner(self) -> None:
        report = self.compare(self.manifest(
            ("always_a", "abstain", "test_gold", "always_b")))
        self.assertEqual(report["model_count"], 4)
        self.assertEqual(report["paired_comparisons"], 6)
        self.assertEqual(
            len({(x["first_model"], x["second_model"])
                 for x in report["comparisons"]}), 6,
        )
        self.assertEqual(
            [x["model_id"] for x in report["models"]],
            ["model-a", "model-b", "model-c", "model-d"],
        )
        self.assertEqual(
            [x["metrics"]["paired_both_correct"] for x in report["models"]],
            [0, 6, 24, 0],
        )
        self.assertIsNone(report["winner"])
        self.assertTrue(all(not x["causal_tokenizer_or_model_superiority_claim"]
                            for x in report["comparisons"]))

    def test_one_control_abstains_consistently_but_has_no_clear_coverage(self) -> None:
        report = self.compare(self.manifest(("abstain", "always_a")))
        a, b = [x["metrics"] for x in report["models"]]
        self.assertEqual(a["paired_both_correct"], 6)
        self.assertEqual(a["semantic_consistency"], 24)
        self.assertEqual(a["answerable_both_selected_coverage"], 0)
        self.assertEqual(b["paired_both_correct"], 0)
        comp = report["comparisons"][0]
        self.assertEqual(comp["overall"]["first_only_correct"], 6)
        self.assertEqual(comp["overall"]["second_only_correct"], 0)
        self.assertEqual(comp["exact_paired_test"]["two_sided_exact_p"], .03125)

    def test_identical_decisions_have_no_phantom_advantage(self) -> None:
        report = self.compare(self.manifest(("test_gold", "test_gold")))
        p = report["comparisons"][0]
        self.assertEqual(p["overall"]["both_correct"], 24)
        self.assertEqual(p["overall"]["first_only_correct"], 0)
        self.assertEqual(p["overall"]["second_only_correct"], 0)
        self.assertEqual(p["exact_paired_test"]["two_sided_exact_p"], 1.)
        self.assertEqual(p["exact_paired_test"]["exact_p_numerator"], "1")
        self.assertEqual(p["exact_paired_test"]["exact_p_denominator"], "1")

    def test_differing_declared_prompt_or_sampling_is_not_matched(self) -> None:
        for field in ("prompt_sha256", "decoding_sha256"):
            with self.subTest(field=field):
                manifest = self.manifest()
                manifest["models"][1][field] = "f" * 64
                result = self.compare(manifest)
                paired = result["comparisons"][0]
                self.assertEqual(
                    paired["declared_conditions_status"],
                    "DIFFERENT_DECLARED_SETTINGS",
                )
                self.assertFalse(paired["declared_conditions_match"])
                self.assertFalse(paired["model_pair_comparable_as_host_attested"])
                self.assertEqual(result["campaign_qualification"], "UNQUALIFIED")

    def test_manifest_order_cannot_choose_leader_or_change_pairs(self) -> None:
        rows = self.manifest(("always_a", "test_gold", "abstain"))
        first = self.compare(rows)
        rows["models"].reverse()
        second = self.compare(rows)
        self.assertEqual(first["models"], second["models"])
        self.assertEqual(first["comparisons"], second["comparisons"])
        self.assertNotEqual(first["comparison_manifest_sha256"],
                            second["comparison_manifest_sha256"])

    def test_source_and_input_integrity_pins_are_enforced(self) -> None:
        for key in ("source_sha256", "suite", "schema"):
            data = self.manifest()
            data[key] = "forged"
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    self.compare(data)
        for key in ("model_input_sha256", "prompt_sha256",
                    "decoding_sha256", "revision"):
            data = self.manifest()
            data["models"][1][key] = "not-a-valid-full-hash"
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    self.compare(data)

    def test_missing_extra_forged_gold_and_duplicate_model_files_rejected(self) -> None:
        variants = []
        data = self.manifest()
        data["models"] = data["models"][:1]
        variants.append(data)
        data = self.manifest()
        data["models"][1]["id"] = data["models"][0]["id"]
        variants.append(data)
        data = self.manifest()
        data["models"][1]["predictions_file"] = data["models"][0]["predictions_file"]
        variants.append(data)
        data = self.manifest()
        data["models"][1]["score_override"] = 1.
        variants.append(data)
        data = self.manifest()
        data["source_sha256"] = "0"*64
        variants.append(data)
        data = self.manifest()
        data["models"][1]["id"] = "name\nprivate"
        variants.append(data)
        for wrong in variants:
            with self.subTest(kinds=list(wrong)):
                with self.assertRaises(ValueError):
                    self.compare(wrong)

    def test_wrong_prediction_corpus_fails_entire_comparison(self) -> None:
        manifest = self.manifest()
        path = self.root / manifest["models"][1]["predictions_file"]
        original = path.read_text(encoding="utf-8")
        for changed in (
            original.splitlines(keepends=True)[1:],
            [original.splitlines(keepends=True)[0]] +
            original.splitlines(keepends=True),
        ):
            path.write_text("".join(changed), encoding="utf-8")
            with self.assertRaises(ValueError):
                self.compare(manifest)
        path.write_text(original, encoding="utf-8")
        records = [json.loads(x) for x in original.splitlines()]
        records[0]["gold_choice"] = "a"
        path.write_text("".join(json.dumps(x) + "\n" for x in records),
                        encoding="utf-8")
        with self.assertRaises(ValueError):
            self.compare(manifest)

    def test_paths_must_be_contained_regular_nonsymlinks(self) -> None:
        bad_paths = ("../escape.jsonl", "/tmp/escape.jsonl", "./model-a.jsonl",
                     "a//b.jsonl", "model-a.jsonl/..", "C:\\private.jsonl",
                     "~/.secret.jsonl", ".hidden.jsonl", "bad name.jsonl")
        for filename in bad_paths:
            manifest = self.manifest()
            manifest["models"][1]["predictions_file"] = filename
            with self.subTest(filename=filename):
                with self.assertRaises(ValueError):
                    self.compare(manifest)
        self.manifest()
        path = self.root / "alias.jsonl"
        path.symlink_to(self.root / "model-a.jsonl")
        manifest = self.manifest()
        manifest["models"][1]["predictions_file"] = "alias.jsonl"
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.compare(manifest)

    def test_json_duplicate_key_nan_and_broken_source_rejected(self) -> None:
        self.manifest()
        for raw in (
            b'{"schema":"x","schema":"y"}',
            b'{"source_sha256":NaN}',
            b'\xff',
            b'[]',
            b'{}',
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    cmp.compare(raw, manifest_directory=self.root)
        with self.assertRaises(ValueError):
            cmp.compare(b" " * (cmp.MAX_MANIFEST_BYTES + 1),
                        manifest_directory=self.root)

    def test_maximum_matrix_is_bounded_and_complete(self) -> None:
        kinds = tuple("test_gold" if i % 2 else "always_a"
                      for i in range(cmp.MAX_MODELS))
        report = self.compare(self.manifest(kinds))
        self.assertEqual(report["model_count"], cmp.MAX_MODELS)
        self.assertEqual(report["paired_comparisons"],
                         cmp.MAX_MODELS*(cmp.MAX_MODELS-1)//2)
        invalid = self.manifest(kinds + ("abstain",))
        with self.assertRaises(ValueError):
            self.compare(invalid)

    def test_template_is_model_free_and_has_frozen_source_and_input_hash(self) -> None:
        template = cmp.template()
        self.assertEqual(template["source_sha256"], self.source["source_sha256"])
        self.assertEqual(template["suite"], "LING001")
        self.assertEqual(len(template["models"]), 2)
        self.assertTrue(all(x["model_input_sha256"] == self.input_digest
                            for x in template["models"]))
        self.assertEqual(template["schema"], cmp.INPUT_SCHEMA)

    def test_cli_output_is_create_only_0600_no_partial_on_bad_inputs(self) -> None:
        manifest = self.manifest()
        path = self.root / "models.json"
        path.write_bytes(self.raw(manifest))
        dest = self.root / "comparison.json"
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cmp.run(["compare", "--manifest", str(path),
                                      "--output", str(dest)]), 0)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "")
        result = json.loads(dest.read_text(encoding="utf-8"))
        self.assertIsNone(result["winner"])
        self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o600)
        prior = dest.read_bytes()
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cmp.run(["compare", "--manifest", str(path),
                                      "--output", str(dest)]), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(dest.read_bytes(), prior)
        self.assertIn("LINGCMP001 rejected input", err.getvalue())
        # Bad prediction aborts before any new result is written.
        (self.root / "model-b.jsonl").write_text("{}\n", encoding="utf-8")
        other = self.root / "absent-score.json"
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(cmp.run(["compare", "--manifest", str(path),
                                      "--output", str(other)]), 2)
        self.assertFalse(other.exists())
        self.assertEqual(out.getvalue(), "")

    def test_cli_template_and_relative_paths_never_start_model_execution(self) -> None:
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cmp.run(["template"]), 0)
        data = json.loads(out.getvalue())
        self.assertEqual(data["source_sha256"], self.source["source_sha256"])
        self.assertIn("revision", data["models"][0])
        self.assertNotIn("api_key", str(data))
        self.assertNotIn("endpoint", str(data))
        manifest = self.manifest()
        subdir = self.root / "nested"
        subdir.mkdir()
        (subdir / "model-b.jsonl").write_bytes(
            (self.root / "model-b.jsonl").read_bytes()
        )
        manifest["models"][1]["predictions_file"] = "nested/model-b.jsonl"
        self.assertEqual(self.compare(manifest)["model_count"], 2)

    def test_report_contains_no_publisher_text_raw_choices_or_file_paths(self) -> None:
        manifest = self.manifest(("test_gold", "abstain"))
        report = self.compare(manifest)
        raw = json.dumps(report, ensure_ascii=False)
        self.assertNotIn("Brandväggen i servern", raw)
        self.assertNotIn("rationale", raw)
        self.assertNotIn("gold_choice", raw)
        self.assertNotIn("prediction_file", raw)
        self.assertNotIn(str(self.root), raw)
        self.assertEqual(report["models"][0]["identity_attestation"],
                         "caller_declared_unverified")
        self.assertEqual(report["source"]["blindness"], "PUBLIC_NONBLIND")

    def test_declared_model_revision_cannot_be_floating_latest(self) -> None:
        for value in ("main", "latest", "v1", "HF/model", "A"*40, "", True):
            manifest = self.manifest()
            manifest["models"][0]["revision"] = value
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.compare(manifest)


if __name__ == "__main__":
    unittest.main()
