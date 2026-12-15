"""Model-free SWLANG001DEV001 controls. No model predictions or hidden cases."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.swedish_language import development as dev


INPUT_SHA = "65c42376afde6a4775eca94203404b56374d4945d20ef5f6700e48aa7c1f05ca"
DECLARATION = {"model_id": "fictional", "model_revision": "a" * 40, "input_sha256": INPUT_SHA}


def encoded(rows):
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


class BroadDevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.source = [json.loads(line) for line in dev.SOURCE.read_bytes().splitlines()]
        reverse = {"a": "b", "b": "a", None: None}
        self.synthetic = [
            {"id": row["id"], "arm": arm, "choice_id": answer}
            for row in self.source
            for arm, answer in (("original", row["gold_choice"]),
                                ("swapped", reverse[row["gold_choice"]]))
        ]

    def test_inventory_and_track_ownership(self):
        report = dev.validate()
        self.assertEqual((report["cases"], report["presentations"]), (30, 60))
        self.assertEqual(report["track_versions"], {
            "compounds": "LING002DEV001", "synonyms": "LING002DEV001",
            "figurative": "LING002DEV001", "syntax": "SWLANG001DEV001",
            "reference": "SWLANG001DEV001", "logic": "SWLANG001DEV001",
            "pragmatics": "SWLANG001DEV001", "reading": "SWLANG001DEV001",
        })
        self.assertEqual(report["model_input_manifest_sha256"], INPUT_SHA)
        self.assertEqual(report["instruction_sha256"],
                         "d1b985b815c5f0f857801d7f3382c0d037b1cdfc1fca17ed02fed39d2a4521ef")
        for row in self.source:
            if row["phenomenon"] == "reading":
                self.assertGreaterEqual(len(row["text"]), 250)

    def test_export_digest_and_swapped_inputs_do_not_leak_labels(self):
        with patch.object(sys, "stdout", io.TextIOWrapper(io.BytesIO())) as output:
            self.assertEqual(dev.run(["inputs"]), 0)
            raw = output.buffer.getvalue()
        self.assertEqual(sha256(raw).hexdigest(), INPUT_SHA)
        observed = [json.loads(line) for line in raw.splitlines()]
        self.assertEqual(observed, list(dev.inputs()))
        paired = {(r["id"], r["arm"]): r for r in observed}
        self.assertEqual(len(paired), 60)
        for row in self.source:
            for arm in ("original", "swapped"):
                item = paired[row["id"], arm]
                self.assertEqual(set(item), {"id", "arm", "text", "focus", "occurrence", "options"})
                for key in ("text", "focus", "occurrence"):
                    self.assertEqual(item[key], row[key])
                direction = 1 if arm == "original" else -1
                self.assertEqual(item["options"], [
                    {"id": letter, "meaning": opt["meaning"]}
                    for letter, opt in zip("ab", row["options"][::direction])])

    def test_synthetic_key_has_no_aggregate_or_qualification(self):
        raw = encoded(reversed(self.synthetic))
        report = dev.score(raw, **DECLARATION)
        self.assertEqual(report["prediction_bytes_sha256"], sha256(raw).hexdigest())
        self.assertEqual(set(report["by_track"]), set(dev.TRACKS))
        for result in report["by_track"].values():
            self.assertEqual((result["n"], result["paired_both_correct"]), (6, 6))
            self.assertEqual((result["contrast_groups"], result["contrast_groups_exact"]), (2, 2))
        self.assertNotIn("overall", report)
        self.assertIsNone(report["winner"])
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertEqual(report["blindness"], "PUBLIC_NONBLIND")
        self.assertFalse(report["model_identity_attested"])
        self.assertFalse(report["model_inference_verified"])

    def test_one_swapped_error_loses_a_pair_and_a_group(self):
        self.synthetic[1]["choice_id"] = self.synthetic[0]["choice_id"]
        report = dev.score(encoded(self.synthetic), **DECLARATION)
        result = report["by_track"]["syntax"]
        self.assertEqual((result["original_correct"], result["swapped_correct"]), (6, 5))
        self.assertEqual(result["paired_both_correct"], 5)
        self.assertEqual(result["contrast_groups_exact"], 1)

    def test_position_and_abstention_controls(self):
        for fixed in ("a", "b", None):
            rows = [{**entry, "choice_id": fixed} for entry in self.synthetic]
            report = dev.score(encoded(rows), **DECLARATION)
            for r in report["by_track"].values():
                self.assertEqual((r["answerable_n"], r["ambiguous_n"]), (4, 2))
                self.assertEqual(r["contrast_groups_exact"], 0)
                self.assertEqual(r["paired_both_correct"], 2 if fixed is None else 0)
                self.assertEqual(r["unsafe_ambiguous_case_n"], 0 if fixed is None else 2)
                self.assertEqual(r["answerable_both_selected"], 0 if fixed is None else 4)
                if fixed is None:
                    self.assertIsNone(r["selected_both_exact_accuracy"])

    def test_missing_extra_forged_and_malformed_decisions(self):
        rows = self.synthetic
        raw = encoded(rows)
        for bad in (encoded(rows[1:]), encoded(rows + rows[:1]), encoded(rows[1:] + rows[1:2]),
                    encoded([{**rows[0], "choice_id": True}] + rows[1:]),
                    encoded([{**rows[0], "gold_choice": "a"}] + rows[1:]),
                    b'{"choice_id":"a",' + raw[1:], b"\xff", raw[:-1], b"x" * 100_001):
            with self.assertRaises(ValueError):
                dev.score(bad, **DECLARATION)

    def test_model_and_input_identity_checks(self):
        for key, bad in (("model_revision", "main"), ("model_id", "x/y"), ("input_sha256", "0" * 64)):
            with self.assertRaises(ValueError):
                dev.score(encoded(self.synthetic), **{**DECLARATION, key: bad})

    def test_corpus_change_blocks_all_modes(self):
        with tempfile.TemporaryDirectory() as path:
            changed = Path(path) / "changed.jsonl"
            changed.write_bytes(dev.SOURCE.read_bytes().replace(b'"gold_choice":"a"',
                                                              b'"gold_choice":"b"', 1))
            with patch.object(dev, "SOURCE", changed):
                for fn in (dev.validate, dev.inputs, lambda: dev.score(encoded(self.synthetic), **DECLARATION)):
                    with self.assertRaises(ValueError):
                        fn()

    def test_score_cli_never_echoes_submissions_or_emits_partial_results(self):
        for data, status in ((encoded(self.synthetic), 0), (b'{"private":"CANARY"}\n', 2)):
            out, err = io.StringIO(), io.StringIO()
            with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(data))), \
                    redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(dev.run(["score", "--input-sha256", INPUT_SHA, "--model-id",
                                          "fictional", "--model-revision", "a" * 64]), status)
            if status:
                self.assertEqual(out.getvalue(), "")
                self.assertNotIn("CANARY", err.getvalue())
            else:
                self.assertEqual(json.loads(out.getvalue())["suite"], "SWLANG001DEV001")
