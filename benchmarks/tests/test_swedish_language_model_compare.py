"""Model-free SWLANGDEV001 comparison controls for 2–12 external LLMs."""

from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest

from benchmarks.linguistic_meaning import compare as original_cmp
from benchmarks.linguistic_meaning import score as original
from benchmarks.swedish_language import compare as swcmp
from benchmarks.swedish_language import score as swedish


class SwedishMultiModelControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cases, self.source = swedish.read_cases()
        self.input_hash = original._hash(swedish.model_inputs(self.cases))

    def choices(self, kind):
        if kind not in {"test_oracle", "always_a", "always_b", "abstain"}:
            raise ValueError("unapproved test-only behavior")
        return {
            (row["id"], arm): (
                row["gold_choice"] if arm == "original"
                else original._swapped(row["gold_choice"])
            ) if kind == "test_oracle" else
            ({"always_a": "a", "always_b": "b", "abstain": None}[kind])
            for row in self.cases for arm in original.ARMS
        }

    def write_model(self, filename, kind):
        decisions = self.choices(kind)
        output = self.root/filename
        output.parent.mkdir(exist_ok=True, parents=True)
        output.write_text(
            "".join(json.dumps({
                "id": row["id"], "arm": arm,
                "choice_id": decisions[(row["id"], arm)],
            }, ensure_ascii=False, separators=(",", ":")) + "\n"
            for row in self.cases for arm in original.ARMS),
            encoding="utf-8",
        )

    def manifest(self, kinds=("test_oracle", "always_a")):
        models = []
        for i, kind in enumerate(kinds):
            name = f"model-{i:02d}"
            filename = name+".jsonl"
            self.write_model(filename, kind)
            models.append({
                "id": name, "revision": format(i+1, "x")*40,
                "predictions_file": filename,
                "model_input_sha256": self.input_hash,
                "prompt_sha256": "c"*64,
                "decoding_sha256": "d"*64,
            })
        return {
            "schema": swcmp.INPUT_SCHEMA,
            "suite": swcmp.SUITE,
            "source_sha256": self.source["source_sha256"],
            "models": models,
        }

    @staticmethod
    def encoded(obj):
        return (json.dumps(obj, ensure_ascii=False,
                           separators=(",", ":"))+"\n").encode("utf-8")

    def compare(self, manifest):
        return swcmp.compare(self.encoded(manifest),
                             manifest_directory=self.root)

    def test_new_suite_does_not_mutate_historical_lingcmp001_source(self):
        legacy = original_cmp.template()
        ours = swcmp.template()
        self.assertEqual(legacy["suite"], "LING001")
        self.assertEqual(ours["suite"], "SWLANGDEV001")
        self.assertNotEqual(legacy["source_sha256"], ours["source_sha256"])
        self.assertEqual(ours["source_sha256"], self.source["source_sha256"])
        self.assertEqual(ours["models"][0]["model_input_sha256"],
                         self.input_hash)

    def test_exact_oracle_versus_position_bias_across_all_five_groups(self):
        report = self.compare(self.manifest())
        self.assertEqual(report["status"], "MODEL_FREE_MODEL_COMPARISON")
        self.assertEqual((report["model_count"], report["paired_comparisons"]),
                         (2,1))
        self.assertEqual(report["test_case_denominator"],40)
        self.assertEqual(report["prediction_rows_per_model"],80)
        self.assertEqual(report["models"][0]["metrics"]["paired_both_correct"],40)
        self.assertEqual(report["models"][1]["metrics"]["paired_both_correct"],0)
        pair = report["comparisons"][0]
        self.assertEqual(pair["overall"]["both_correct"],0)
        self.assertEqual(pair["overall"]["first_only_correct"],40)
        self.assertEqual(pair["overall"]["second_only_correct"],0)
        self.assertEqual(pair["overall"]["both_wrong"],0)
        self.assertEqual(pair["overall"]["second_minus_first_correct"],-40)
        self.assertEqual(pair["exact_paired_test"]["two_sided_exact_p"],2/(2**40))
        self.assertEqual(len(pair["by_phenomenon"]),5)
        for group in swedish.PHENOMENA:
            row = pair["by_phenomenon"][group]
            self.assertEqual(row["n"],8)
            self.assertEqual(row["first_only_correct"],8)
        self.assertFalse(pair["model_pair_comparable_as_host_attested"])
        self.assertEqual(pair["declared_conditions_status"],
                         "SAME_DECLARED_SETTINGS_UNATTESTED")
        self.assertFalse(report["model_inference_verified"])
        self.assertFalse(report["model_identity_attested"])
        self.assertFalse(report["general_swedish_proficiency_established"])
        self.assertFalse(report["source_leakage_or_pretraining_excluded"])
        self.assertEqual(report["campaign_qualification"],"UNQUALIFIED")
        self.assertIsNone(report["winner"])

    def test_all_twelve_models_every_pair_and_no_implicit_winner(self):
        kinds = tuple(("always_a","abstain","test_oracle","always_b")[i%4]
                      for i in range(12))
        report = self.compare(self.manifest(kinds))
        self.assertEqual((report["model_count"],report["paired_comparisons"]),
                         (12,66))
        self.assertEqual(
            len({(x["first_model"],x["second_model"])
                 for x in report["comparisons"]}),66)
        self.assertEqual(
            [x["metrics"]["paired_both_correct"] for x in report["models"]],
            [0,10,40,0]*3)
        self.assertIsNone(report["winner"])
        bad=self.manifest(kinds+("abstain",))
        with self.assertRaises(ValueError):
            self.compare(bad)

    def test_identical_models_have_zero_phantom_gain(self):
        r=self.compare(self.manifest(("test_oracle","test_oracle")))
        pair=r["comparisons"][0]
        self.assertEqual((pair["overall"]["both_correct"],
                          pair["overall"]["both_wrong"],
                          pair["overall"]["first_only_correct"],
                          pair["overall"]["second_only_correct"]),(40,0,0,0))
        self.assertEqual(pair["exact_paired_test"]["two_sided_exact_p"],1.)
        self.assertEqual(pair["exact_paired_test"]["exact_p_numerator"],"1")

    def test_abstain_has_positive_apparent_correctness_but_zero_coverage(self):
        r=self.compare(self.manifest(("abstain","always_a")))
        a,b=[x["metrics"] for x in r["models"]]
        self.assertEqual(a["paired_both_correct"],10)
        self.assertEqual(a["semantic_consistency"],40)
        self.assertEqual(a["answerable_both_selected_coverage"],0)
        self.assertEqual(b["paired_both_correct"],0)
        self.assertEqual(r["comparisons"][0]["overall"]["first_only_correct"],10)

    def test_manifest_order_cannot_choose_leader_or_alter_pairs(self):
        x=self.manifest(("abstain","test_oracle","always_a"))
        before=self.compare(x)
        x["models"].reverse()
        after=self.compare(x)
        self.assertEqual(before["models"],after["models"])
        self.assertEqual(before["comparisons"],after["comparisons"])
        self.assertNotEqual(before["comparison_manifest_sha256"],
                            after["comparison_manifest_sha256"])

    def test_prompt_or_decoding_variations_declared_not_comparable(self):
        for key in ("prompt_sha256","decoding_sha256"):
            x=self.manifest()
            x["models"][1][key]="f"*64
            pair=self.compare(x)["comparisons"][0]
            self.assertFalse(pair["declared_conditions_match"])
            self.assertEqual(pair["declared_conditions_status"],
                             "DIFFERENT_DECLARED_SETTINGS")
            self.assertFalse(pair["model_pair_comparable_as_host_attested"])

    def test_forged_source_manifest_gold_and_extra_inputs_rejected(self):
        invalid=[]
        x=self.manifest()
        x["source_sha256"]="0"*64
        invalid.append(x)
        x=self.manifest()
        x["suite"]="LING001"
        invalid.append(x)
        x=self.manifest()
        x["models"][0]["revision"]="main"
        invalid.append(x)
        x=self.manifest()
        x["models"][1]["model_input_sha256"]="0"*64
        invalid.append(x)
        x=self.manifest()
        x["models"][0]["id"]=x["models"][1]["id"]
        invalid.append(x)
        x=self.manifest()
        x["models"][1]["predictions_file"]=x["models"][0]["predictions_file"]
        invalid.append(x)
        x=self.manifest()
        x["models"][0]["gold_answers"]={"fake":True}
        invalid.append(x)
        for item in invalid:
            with self.assertRaises(ValueError):
                self.compare(item)

    def test_missing_duplicate_and_forged_prediction_abort_all_models(self):
        manifest=self.manifest()
        path=self.root/manifest["models"][1]["predictions_file"]
        raw=path.read_text(encoding="utf-8")
        records=raw.splitlines(keepends=True)
        for changed in (
            "".join(records[1:]),
            "".join(records)+records[0],
            '{"id":"bad","arm":"original","choice_id":"a"}\n'+
                "".join(records[1:]),
            raw.replace('"choice_id":"a"','"choice_id":"c"',1),
            raw.replace('"choice_id":"a"',
                        '"choice_id":"a","gold_choice":"a"',1),
        ):
            path.write_text(changed,encoding="utf-8")
            with self.assertRaises(ValueError):
                self.compare(manifest)
        path.write_text(raw,encoding="utf-8")
        self.assertEqual(self.compare(manifest)["model_count"],2)

    def test_source_file_paths_are_relative_safe_and_regular(self):
        for name in ("../private.jsonl","/tmp/private.jsonl",
                     "./model-01.jsonl","C:\\private.jsonl",
                     "sub//model-01.jsonl",".private.jsonl",
                     "white space.jsonl"):
            x=self.manifest()
            x["models"][1]["predictions_file"]=name
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.compare(x)
        self.manifest()
        alias=self.root/"alias.jsonl"
        alias.symlink_to(self.root/"model-00.jsonl")
        x=self.manifest()
        x["models"][1]["predictions_file"]="alias.jsonl"
        with self.assertRaisesRegex(ValueError,"symlink"):
            self.compare(x)

    def test_strict_json_manifest_source_and_id_types(self):
        self.manifest()
        for raw in (
            b'{"schema":"x","schema":"y"}',
            b'{"source_sha256":NaN}',
            b'\xff',b'[]',b'{}',b" "*(original_cmp.MAX_MANIFEST_BYTES+1),
        ):
            with self.assertRaises(ValueError):
                swcmp.compare(raw,manifest_directory=self.root)

    def test_bounded_cli_create_once_and_reject_without_partial_report(self):
        m=self.manifest()
        file=self.root/"models.json"
        file.write_bytes(self.encoded(m))
        result=self.root/"result.json"
        args=["compare","--manifest",str(file),"--output",str(result)]
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err):
            self.assertEqual(swcmp.run(args),0)
        self.assertEqual(out.getvalue(),"")
        self.assertEqual(err.getvalue(),"")
        saved=json.loads(result.read_text(encoding="utf-8"))
        self.assertEqual(saved["model_count"],2)
        self.assertIsNone(saved["winner"])
        self.assertEqual(stat.S_IMODE(result.stat().st_mode),0o600)
        prior=result.read_bytes()
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            self.assertEqual(swcmp.run(args),2)
        self.assertEqual(prior,result.read_bytes())
        (self.root/"model-01.jsonl").write_text("{}\n",encoding="utf-8")
        other=self.root/"no_partial.json"
        with redirect_stdout(io.StringIO()) as out,redirect_stderr(io.StringIO()):
            self.assertEqual(swcmp.run(
                ["compare","--manifest",str(file),"--output",str(other)]),2)
        self.assertFalse(other.exists())
        self.assertEqual(out.getvalue(),"")

    def test_templates_and_reports_exclude_gold_text_and_input_paths(self):
        out=io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(swcmp.run(["template"]),0)
        template=json.loads(out.getvalue())
        self.assertEqual(template["suite"],"SWLANGDEV001")
        self.assertEqual(template["source_sha256"],self.source["source_sha256"])
        report=self.compare(self.manifest())
        literal=json.dumps(report,ensure_ascii=False)
        self.assertNotIn("Några, men inte alla",literal)
        self.assertNotIn("gold_choice",literal)
        self.assertNotIn("rationale",literal)
        self.assertNotIn(str(self.root),literal)
        self.assertNotIn("predictions_file",literal)
        self.assertEqual(report["source"]["blindness"],"PUBLIC_NONBLIND")

    def test_default_lingcmp001_comparison_still_uses_only_original_suite(self):
        l=original_cmp.template()
        self.assertEqual(l["suite"],"LING001")
        self.assertNotEqual(l["source_sha256"],self.source["source_sha256"])
        source,extra=swedish.read_cases()
        self.assertEqual(extra["cases"],40)
        self.assertEqual(len(source),40)


if __name__=="__main__":
    unittest.main()
