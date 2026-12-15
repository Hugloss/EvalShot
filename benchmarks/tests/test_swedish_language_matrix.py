"""Model-free SWLANGMATRIX001 dual-suite and original-score controls."""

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
from benchmarks.linguistic_meaning import score as original_score
from benchmarks.swedish_language import compare as broad_cmp
from benchmarks.swedish_language import score as broad_score
from benchmarks.swedish_language import matrix


class CrossSuiteSwedishControls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.left=self.root/"ling001"
        self.right=self.root/"swdev"
        self.left.mkdir()
        self.right.mkdir()
        self.a_cases,self.a_source=original_score.read_cases()
        self.b_cases,self.b_source=broad_score.read_cases()
        self.a_input=original_score._hash(original_score.model_inputs(self.a_cases))
        self.b_input=original_score._hash(broad_score.model_inputs(self.b_cases))

    @staticmethod
    def _prediction(case,arm,kind):
        if kind=="test_oracle":
            return (case["gold_choice"] if arm=="original"
                    else original_score._swapped(case["gold_choice"]))
        return {"always_a":"a","always_b":"b","abstain":None}[kind]

    def _manifest(self,cases,source,directory,suite,input_digest,kinds):
        models=[]
        for i,kind in enumerate(kinds):
            ident=f"model-{i:02d}"
            filename=ident+".jsonl"
            (directory/filename).write_text(
                "".join(json.dumps({
                    "id":case["id"],"arm":arm,
                    "choice_id":self._prediction(case,arm,kind),
                },ensure_ascii=False,separators=(",",":"))+"\n"
                for case in cases for arm in original_score.ARMS),
                encoding="utf-8",
            )
            models.append({
                "id":ident,"revision":format(i+1,"x")*40,
                "predictions_file":filename,
                "model_input_sha256":input_digest,
                "prompt_sha256":"a"*64,
                "decoding_sha256":"b"*64,
            })
        return {
            "schema":original_cmp.INPUT_SCHEMA,
            "suite":suite,
            "source_sha256":source["source_sha256"],
            "models":models,
        }

    def inputs(self,kinds=("always_a","test_oracle")):
        a=self._manifest(self.a_cases,self.a_source,self.left,
                         original_cmp.SUITE,self.a_input,kinds)
        b=self._manifest(self.b_cases,self.b_source,self.right,
                         broad_cmp.SUITE,self.b_input,kinds)
        return a,b

    @staticmethod
    def raw(value):
        return (json.dumps(value,ensure_ascii=False,
                           separators=(",",":"))+"\n").encode("utf-8")

    def both(self,a,b):
        return matrix.compare(self.raw(a),self.raw(b),
                              ling001_directory=self.left,
                              broad_directory=self.right)

    def test_exact_24_plus_40_without_pooled_proficiency_winner(self):
        a,b=self.inputs()
        report=self.both(a,b)
        self.assertEqual(report["schema"],matrix.SCHEMA)
        self.assertEqual(report["status"],
                         "TWO_SUITE_SOURCE_REGRADED_DIAGNOSTIC")
        self.assertEqual(report["model_count"],2)
        self.assertEqual(report["paired_comparisons"],1)
        self.assertEqual(report["suites"]["LING001"]["cases"],24)
        self.assertEqual(report["suites"]["SWLANGDEV001"]["cases"],40)
        self.assertEqual(report["suites"]["LING001"]["presentations_per_model"],48)
        self.assertEqual(report["suites"]["SWLANGDEV001"]["presentations_per_model"],80)
        self.assertEqual(report["total_distinct_public_development_cases"],64)
        self.assertEqual(report["total_external_model_input_presentations"],128)
        self.assertEqual(report["distinct_dimensions"],8)
        self.assertIsNone(report["combined_64_case_accuracy"])
        self.assertIsNone(report["universal_swedish_proficiency_score"])
        self.assertIsNone(report["winner"])
        self.assertEqual(report["campaign_qualification"],"UNQUALIFIED")
        self.assertFalse(report["model_inference_verified"])
        self.assertFalse(report["model_identity_attested"])
        self.assertFalse(report["general_swedish_proficiency_established"])
        self.assertEqual(set(report["suites"]),
                         {"LING001","SWLANGDEV001"})

    def test_identical_model_id_revisions_and_independent_pair_scoring(self):
        a,b=self.inputs()
        r=self.both(a,b)
        first,second=r["models"]
        self.assertEqual(first["model_id"],"model-00")
        self.assertEqual(second["model_id"],"model-01")
        self.assertEqual(first["revision"],"1"*40)
        self.assertTrue(first["declared_conditions_match_across_suites"])
        self.assertEqual(first["cross_suite_conditions"],
                         "SAME_DECLARED_SETTINGS_UNATTESTED")
        self.assertFalse(first["declared_model_revision_attested_from_host"])
        for suite,dim_count in (("LING001",3),("SWLANGDEV001",5)):
            self.assertEqual(len(first["dimensions"][suite]),dim_count)
            self.assertEqual(len(second["dimensions"][suite]),dim_count)
            for dimension,stats in second["dimensions"][suite].items():
                self.assertEqual(stats["n"],8)
                self.assertEqual(stats["paired_both_correct"],8)
                self.assertEqual(stats["answerable_n"],6)
                self.assertEqual(stats["ambiguous_n"],2)
        pair=r["pairs"][0]
        self.assertEqual(pair["by_suite"]["LING001"]["overall"]
                         ["second_minus_first_correct"],24)
        self.assertEqual(pair["by_suite"]["SWLANGDEV001"]["overall"]
                         ["second_minus_first_correct"],40)
        self.assertEqual(pair["by_suite"]["LING001"]["exact_paired_test"]
                         ["two_sided_exact_p"],2/(2**24))
        self.assertEqual(pair["by_suite"]["SWLANGDEV001"]["exact_paired_test"]
                         ["two_sided_exact_p"],2/(2**40))
        self.assertIsNone(pair["joined_accuracy_or_p_value"])
        self.assertTrue(pair["both_suites_complete"])
        self.assertIsNone(pair["winner"])

    def test_12_model_matrix_matches_all_original_pair_ids(self):
        kinds=tuple(("always_a","abstain","test_oracle","always_b")[i%4]
                    for i in range(12))
        a,b=self.inputs(kinds)
        result=self.both(a,b)
        self.assertEqual(result["model_count"],12)
        self.assertEqual(result["paired_comparisons"],66)
        self.assertEqual(len(result["pairs"]),66)
        self.assertEqual(len({
            (x["first_model"],x["second_model"]) for x in result["pairs"]
        }),66)
        self.assertIsNone(result["winner"])
        self.assertTrue(all(x["joined_accuracy_or_p_value"] is None
                            for x in result["pairs"]))

    def test_abstain_remains_diagnostic_in_both_source_denominators(self):
        a,b=self.inputs(("abstain","always_a"))
        r=self.both(a,b)
        abstained=r["models"][0]["by_suite"]
        self.assertEqual(abstained["LING001"]["metrics"]["paired_both_correct"],6)
        self.assertEqual(abstained["SWLANGDEV001"]["metrics"]["paired_both_correct"],10)
        self.assertEqual(abstained["LING001"]["metrics"]
                         ["answerable_both_selected_coverage"],0)
        self.assertEqual(abstained["SWLANGDEV001"]["metrics"]
                         ["answerable_both_selected_coverage"],0)

    def test_identical_original_answers_do_not_create_cross_suite_gains(self):
        a,b=self.inputs(("test_oracle","test_oracle"))
        r=self.both(a,b)
        p=r["pairs"][0]["by_suite"]
        for suite,n in (("LING001",24),("SWLANGDEV001",40)):
            self.assertEqual(p[suite]["overall"]["both_correct"],n)
            self.assertEqual(p[suite]["overall"]["first_only_correct"],0)
            self.assertEqual(p[suite]["overall"]["second_only_correct"],0)
            self.assertEqual(p[suite]["exact_paired_test"]["two_sided_exact_p"],1)

    def test_prompt_or_decoding_drift_marked_but_not_silently_matched(self):
        for changed in ("prompt_sha256","decoding_sha256"):
            a,b=self.inputs()
            b["models"][0][changed]="f"*64
            r=self.both(a,b)
            first=r["models"][0]
            self.assertFalse(first["declared_conditions_match_across_suites"])
            self.assertEqual(first["cross_suite_conditions"],
                             "DIFFERENT_DECLARED_SETTINGS")
            self.assertFalse(r["model_identity_attested"])

    def test_wrong_model_revision_or_ids_fail_closed_across_suites(self):
        a,b=self.inputs()
        b["models"][1]["revision"]="f"*40
        with self.assertRaisesRegex(ValueError,"revision mismatch"):
            self.both(a,b)
        a,b=self.inputs()
        b["models"][1]["id"]="model-unknown"
        with self.assertRaisesRegex(ValueError,"different model IDs"):
            self.both(a,b)
        a,b=self.inputs()
        del b["models"][1]
        with self.assertRaises(ValueError):
            self.both(a,b)

    def test_original_source_forgery_or_incorrect_suite_rejected(self):
        for which in ("a","b"):
            a,b=self.inputs()
            item=a if which=="a" else b
            item["source_sha256"]="0"*64
            with self.assertRaises(ValueError):
                self.both(a,b)
        a,b=self.inputs()
        a["suite"]="SWLANGDEV001"
        with self.assertRaises(ValueError):
            self.both(a,b)

    def test_missing_48_or_80_responses_reject_without_partial_results(self):
        for directory in (self.left,self.right):
            a,b=self.inputs()
            filename=directory/"model-00.jsonl"
            lines=filename.read_text(encoding="utf-8").splitlines(keepends=True)
            filename.write_text("".join(lines[:-1]),encoding="utf-8")
            with self.assertRaises(ValueError):
                self.both(a,b)

    def test_forged_gold_choices_in_any_model_data_are_rejected(self):
        for directory in (self.left,self.right):
            a,b=self.inputs()
            filename=directory/"model-00.jsonl"
            text=filename.read_text(encoding="utf-8")
            text=text.replace('"choice_id":"a"',
                              '"choice_id":"a","gold_choice":"a"',1)
            filename.write_text(text,encoding="utf-8")
            with self.assertRaises(ValueError):
                self.both(a,b)

    def test_manifest_order_is_not_subject_selection(self):
        a,b=self.inputs(("always_a","test_oracle","abstain"))
        before=self.both(a,b)
        a["models"].reverse()
        b["models"].reverse()
        after=self.both(a,b)
        self.assertEqual(before["models"],after["models"])
        self.assertEqual(before["pairs"],after["pairs"])

    def test_output_is_create_only_and_never_partially_commits(self):
        a,b=self.inputs()
        aa=self.left/"models.json"
        bb=self.right/"models.json"
        aa.write_bytes(self.raw(a))
        bb.write_bytes(self.raw(b))
        out=self.root/"swedish-matrix.json"
        args=["--ling001-manifest",str(aa),
              "--swdev-manifest",str(bb),"--output",str(out)]
        with redirect_stdout(io.StringIO()) as stdout,redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(matrix.run(args),0)
        self.assertEqual(stdout.getvalue(),"")
        self.assertEqual(stderr.getvalue(),"")
        result=json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(result["model_count"],2)
        self.assertIsNone(result["winner"])
        self.assertEqual(stat.S_IMODE(out.stat().st_mode),0o600)
        prior=out.read_bytes()
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            self.assertEqual(matrix.run(args),2)
        self.assertEqual(out.read_bytes(),prior)
        (self.right/"model-00.jsonl").write_text("{}\n",encoding="utf-8")
        missing=self.root/"not-created.json"
        other=[*args]
        other[-1]=str(missing)
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            self.assertEqual(matrix.run(other),2)
        self.assertFalse(missing.exists())

    def test_no_model_or_publisher_text_and_no_aggregate_score_output(self):
        a,b=self.inputs()
        r=self.both(a,b)
        encoded=json.dumps(r,ensure_ascii=False)
        self.assertNotIn("Brandväggen i servern",encoded)
        self.assertNotIn("Några, men inte alla",encoded)
        self.assertNotIn("gold_choice",encoded)
        self.assertNotIn("rationale",encoded)
        self.assertNotIn(str(self.root),encoded)
        self.assertEqual(r["suites"]["LING001"]["cases"],24)
        self.assertEqual(r["suites"]["SWLANGDEV001"]["cases"],40)
        self.assertFalse(r["causal_tokenizer_or_model_superiority_claim"])
        self.assertFalse(r["independent_gold_review_completed"])


if __name__=="__main__":
    unittest.main()
