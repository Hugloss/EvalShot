"""Model-free LING002DEV001 DEV controls. No model or publisher access."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.linguistic_meaning import development as dev


def encode(rows):
    return b"".join((json.dumps(row) + "\n").encode() for row in rows)


class LinguisticDevelopmentTests(unittest.TestCase):
    def setUp(self):
        # Synthetic oracle control. The scorer itself never accepts supplied gold.
        self.rows = []
        for line in dev.SOURCE.read_text(encoding="utf-8").splitlines():
            case = json.loads(line)
            if case["task"] == "boundary":
                self.rows.append({"id": case["id"], "arm": "original", "answers": [case["gold"][0]]})
            else:
                for arm in ("original", "swapped"):
                    answers = deepcopy(case["gold"])
                    if arm == "swapped":
                        answers.reverse()
                    self.rows.append({"id": case["id"], "arm": arm, "answers": answers})

    def row(self, identifier, arm="original"):
        return next(r for r in self.rows if r["id"] == identifier and r["arm"] == arm)

    def test_inventory_and_model_input_projection(self):
        meta = dev.validate()
        self.assertEqual(meta["task_counts"], {
            "boundary": 4, "compound_meaning": 6, "figurative": 6, "synonym": 6})
        self.assertEqual(meta["model_input_manifest_sha256"],
                         "9a9b2b2a5dab4b680f02c55e8c6d0aaf46d7b0e2b890b43e367e9203642e186b")
        rows = {(r["id"], r["arm"]): r for r in dev.inputs()}
        self.assertEqual(len(rows), 22)
        for (identifier, arm), row in rows.items():
            self.assertEqual(set(row), {"id", "task", "arm", "items"})
            for item in row["items"]:
                self.assertLessEqual(set(item), {"text", "focus", "probe"})
            if arm == "swapped":
                self.assertEqual(row["items"], rows[identifier, "original"]["items"][::-1])

    def test_full_control_remains_unqualified(self):
        raw = encode(self.rows)
        report = dev.score(raw)
        self.assertEqual(report["prediction_sha256"], sha256(raw).hexdigest())
        self.assertFalse(report["model_inference_verified"])
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertEqual(report["blindness"], "PUBLIC_NONBLIND")
        self.assertNotIn("overall", report)
        tasks = report["by_task"]
        self.assertEqual(tasks, dev.score(encode(reversed(self.rows)))["by_task"])
        for metrics in tasks["boundary"].values():
            self.assertEqual(metrics["exact_words"], 2)
            self.assertEqual(metrics["f1"], 1)
        for metrics in (tasks["compound_meaning"], tasks["figurative"], *tasks["synonym"].values()):
            self.assertEqual(metrics["jointly_correct"], 6)
            self.assertEqual(metrics["exact_pairs"], 3)
            self.assertEqual(metrics["coverage"], 1)
            self.assertEqual(metrics["unsafe_guesses"], 0)

    def test_exact_input_bytes_match_the_report(self):
        with patch("sys.stdout", io.TextIOWrapper(io.BytesIO())) as output:
            self.assertEqual(dev.run(["inputs"]), 0)
            raw = output.buffer.getvalue()
        self.assertEqual(sha256(raw).hexdigest(), dev.validate()["input_bytes_sha256"])
        self.assertEqual([json.loads(line) for line in raw.splitlines()], list(dev.inputs()))

    def test_alternative_analysis_and_partial_overlap(self):
        self.row("l2-48am")["answers"] = [[[7, 8], [11, 12]]]
        compound = dev.score(encode(self.rows))["by_task"]["boundary"]["compound"]
        self.assertEqual((compound["reference_gaps"], compound["exact_words"]), (3, 2))
        self.row("l2-48am")["answers"] = [[[7, 8], [8, 9]]]
        compound = dev.score(encode(self.rows))["by_task"]["boundary"]["compound"]
        self.assertEqual(compound["matched_gaps"], 2)
        self.assertAlmostEqual(compound["f1"], 2 / 3)
        self.assertEqual(compound["exact_words"], 1)

    def test_utf8_wrong_coordinates_and_invalid_gaps(self):
        for gaps in ([[3, 3]], [[0, 0]], [[6, 7]], [[3, 4], [3, 4]],
                     [[3, 4], [1, 1]], [[True, 1]], [[3.0, 4]], "3"):
            with self.subTest(gaps=gaps), self.assertRaises(ValueError):
                self.row("l2-j7cp")["answers"] = [gaps]
                dev.score(encode(self.rows))

    def test_correct_split_cannot_repair_wrong_meaning(self):
        self.row("l2-mn83", "swapped")["answers"] = [True, False]
        tasks = dev.score(encode(self.rows))["by_task"]
        self.assertEqual(tasks["boundary"]["compound"]["f1"], 1)
        meaning = tasks["compound_meaning"]
        self.assertEqual((meaning["original_correct"], meaning["swapped_correct"]), (6, 4))
        self.assertEqual((meaning["jointly_correct"], meaning["exact_pairs"]), (4, 2))

    def test_literal_decoy_and_missed_idiom(self):
        self.row("l2-q8rd")["answers"] = [False, True]
        result = dev.score(encode(self.rows))["by_task"]["figurative"]
        self.assertEqual(result["miss_rate"], 1 / 2)
        self.assertEqual(result["false_positive_rate"], 1 / 3)

    def test_grammatical_but_broader_replacement_is_a_false_positive(self):
        self.row("l2-ag6b", "swapped")["answers"][1]["equivalent"] = True
        metrics = dev.score(encode(self.rows))["by_task"]["synonym"]
        self.assertEqual(metrics["equivalent"]["false_positives"], 1)
        self.assertEqual(metrics["equivalent"]["jointly_correct"], 5)
        self.assertEqual(metrics["grammatical"]["jointly_correct"], 6)

    def test_unsafe_guess_and_abstention_denominators(self):
        self.row("l2-yh93", "swapped")["answers"][0] = False
        self.assertEqual(dev.score(encode(self.rows))["by_task"]["figurative"]["unsafe_guesses"], 1)
        for row in self.rows:
            row["answers"] = [None] * len(row["answers"])
        self.row("l2-j7cp")["answers"] = [[]]
        tasks = dev.score(encode(self.rows))["by_task"]
        self.assertEqual(tasks["boundary"]["compound"]["abstentions"], 1)
        self.assertIsNone(tasks["boundary"]["compound"]["precision"])
        self.assertEqual(tasks["boundary"]["compound"]["f1"], 0)
        self.assertEqual(tasks["figurative"]["miss_rate"], 1)
        self.assertEqual(tasks["figurative"]["jointly_correct"], 1)
        self.assertEqual(tasks["figurative"]["coverage"], 0)

    def test_admission_rejects_malformed_and_partial_cohorts(self):
        raw = encode(self.rows)
        for malformed in (raw[:-1], raw + raw, raw.replace(b'{"id":', b'{"id":0,"id":', 1),
                          encode(self.rows[:-1]), encode([self.rows[1], *self.rows[1:]]),
                          raw.replace(b"true", b"1", 1), raw.replace(b"false", b"NaN", 1),
                          raw.replace(b'"grammatical"', b'"gold"', 1), b"x" * 100001):
            with self.assertRaises(ValueError):
                dev.score(malformed)

    def test_changed_source_fails_before_export(self):
        with tempfile.TemporaryDirectory() as directory:
            altered = Path(directory) / "drift.jsonl"
            altered.write_bytes(dev.SOURCE.read_bytes() + b"\n")
            with patch.object(dev, "SOURCE", altered), self.assertRaises(ValueError):
                dev.inputs()

    def test_cli_rejects_input_without_echo(self):
        output, error = io.StringIO(), io.StringIO()
        with patch("sys.stdin", io.TextIOWrapper(io.BytesIO(b'{"gold":"CANARY"}\n'))), \
                redirect_stdout(output), redirect_stderr(error):
            self.assertEqual(dev.run(["score"]), 2)
        self.assertEqual(output.getvalue(), "")
        self.assertNotIn("CANARY", error.getvalue())
