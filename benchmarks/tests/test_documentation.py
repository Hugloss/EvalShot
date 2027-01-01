"""Offline qualification for independent cross-document decisions."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import unittest
from unittest.mock import patch

from benchmarks.documentation import (
    INSTRUCTION, SCHEMA, grade, prompt, question_key, screen, verify,
)
from benchmarks.harness.identity import digest
from benchmarks.harness.native_observation_economics import strict_json


def sample():
    cases = {}
    for split, line in (("dev", 2), ("holdout", 4)):
        claims = []
        for path, text, label in (("a.md", "Shops are open.", "yes"),
                                  ("b.md", "Trains run.", "unknown")):
            anchor = {"path": path, "start": line, "end": line,
                      "sha256": sha256(b"open" if path == "a.md" else b"unspecified").hexdigest()}
            claims.append({"text": text, "answer": label, "support": [anchor]})
        cases[split] = [{"id": split, "family": "availability", "question": f"Day {line}?",
                         "claims": claims}]
    return cases


def definition(splits):
    return {"schema": SCHEMA, "subject": "example", "commit": "a" * 40, "tree": "b" * 40,
            "instruction_sha256": digest(INSTRUCTION),
            "splits": {k: {"digest": digest(v), "families": {"availability": 1}}
                       for k, v in splits.items()}}


def git(root, args):
    if "-t" in args:
        return b"commit\n"
    if "rev-parse" in args:
        return b"b" * 40 + b"\n"
    if args[-1].endswith("a.md"):
        return b"# One\nopen\n# Two\nopen\n"
    return b"# One\nunspecified\n# Two\nunspecified\n"


class DocumentationTests(unittest.TestCase):
    def setUp(self):
        self.data = sample()
        self.freeze = definition(self.data)
        self.case = self.data["dev"][0]
        self.key = question_key(self.case, digest(self.freeze), "dev")
        self.response = [{"answer": c["answer"], **{k: a[k] for k in ("path", "start", "end")}}
                         for c in self.case["claims"] for a in c["support"]]

    def check(self, source=git):
        with patch("benchmarks.documentation._run_git", side_effect=source):
            return verify(self.freeze, self.data, Path("."), expected_digest=digest(self.freeze))

    def result(self, missing=False):
        result = grade([self.case], {} if missing else {self.key: self.response},
                       {"a.md": 4, "b.md": 4}, freeze=digest(self.freeze), split="dev")
        self.assertEqual(result["scheduled"], 1)
        return result["results"][0]

    def test_generic_source_and_no_key_in_prompt(self):
        summary, lengths = self.check()
        self.assertEqual(lengths, {"a.md": 4, "b.md": 4})
        self.assertEqual(summary["documents"], 2)
        self.assertEqual(prompt(self.case), {"question": "Day 2?", "instruction": INSTRUCTION,
                         "claims": ["Shops are open.", "Trains run."]})
        self.assertEqual(self.result()["status"], "PASS")
        self.response[0]["start"] = 1
        self.assertEqual(self.result()["status"], "PASS")

    def test_wrong_judgment_with_correct_support_is_separate(self):
        self.response[1]["answer"] = "no"
        result = self.result()
        self.assertEqual(result["status"], "FAIL")
        row = result["claims"][1]
        self.assertTrue(row["support_cited"] and row["wrong_despite_citation"])
        self.assertTrue(row["false_certainty"])
        self.assertFalse(row["decision_correct"])

    def test_citation_limits_and_missing_slots(self):
        self.assertEqual(self.result(missing=True)["status"], "INCOMPLETE")
        self.assertIsNone(self.result(missing=True)["claims"][0]["decision_correct"])
        for bad, status in (({"start": True}, "INVALID"), ({"end": 14}, "INVALID"),
                            ({"end": 5}, "FAIL"), ({"path": "b.md"}, "FAIL"),
                            ({"extra": 1}, "INVALID"), ({"path": "../a.md"}, "INVALID")):
            saved = deepcopy(self.response)
            self.response[0].update(bad)
            result = self.result()
            self.assertEqual(result["status"], status)
            self.assertTrue(result["claims"][0]["decision_correct"])
            self.response = saved
        self.response.pop()
        self.assertEqual(self.result()["status"], "INVALID")

    def test_alternate_support_and_split_leakage(self):
        first = self.case["claims"][0]
        first["support"].append(dict(first["support"][0], start=4, end=4))
        self.freeze = definition(self.data)
        with self.assertRaisesRegex(ValueError, "share a source section"):
            self.check()
        self.data.pop("holdout")
        self.key = question_key(self.case, digest(self.freeze), "dev")
        self.check()
        self.response[0].update(start=4, end=4)
        self.assertEqual(self.result()["status"], "PASS")

    def test_stale_question_binding_and_duplicate_json(self):
        for bad in (question_key(self.case, "old", "dev"),
                    question_key(self.case, digest(self.freeze), "holdout")):
            with self.assertRaisesRegex(ValueError, "binding"):
                grade([self.case], {bad: self.response}, {}, freeze=digest(self.freeze), split="dev")
        with self.assertRaises(ValueError):
            strict_json('{"same":[],"same":[]}')

    def test_reject_drift_and_single_document_shortcut(self):
        self.case["claims"][0]["answer"] = "no"
        with self.assertRaisesRegex(ValueError, "answer key"):
            self.check()
        self.case["claims"][1]["support"] = self.case["claims"][0]["support"]
        self.freeze = definition(self.data)
        with self.assertRaisesRegex(ValueError, "one document"):
            self.check()

    def test_verify_commit_tree_blob_and_family(self):
        for change in (lambda x: b"tree" if x == b"commit\n" else x,
                       lambda x: x.replace(b"b" * 40, b"c" * 40),
                       lambda x: x.replace(b"open", b"closed")):
            with self.assertRaises(ValueError):
                self.check(lambda *args: change(git(*args)))
        self.freeze["splits"]["dev"]["families"]["availability"] = 2
        with self.assertRaisesRegex(ValueError, "family counts"):
            self.check()

    def test_screen_detects_a_third_document_repeating_support(self):
        def read(root, args):
            if "ls-tree" in args:
                return b"a.md\0b.md\0summary.md\0code.py\0"
            if args[-1].endswith("summary.md"):
                return b"# Open\nUnsPeCiFiEd\nTrains   run.\n"
            return git(root, args)
        with patch("benchmarks.documentation._run_git", side_effect=read):
            self.assertEqual(screen([self.case], Path("."), self.freeze["commit"]), {
                "markdown_files": 3, "cases": 1, "claims": 2, "single_document_cases": 1,
                "claims_copied_verbatim": 1, "claims_with_support_in_heading": 1})

    def test_public_hashmarks_freeze(self):
        root = Path(__file__).parents[1] / "suites/documentation/hashmarks-v1"
        manifest = strict_json((root / "freeze.json").read_bytes())
        self.assertEqual(digest(manifest), "52a33143f78ac789092241eb02ca301d72c08d12415d63c7db531a4d426c4a25")
        dev = strict_json((root / "dev.json").read_bytes())
        self.assertEqual(digest(dev), manifest["splits"]["dev"]["digest"])
        self.assertEqual(len(dev), 6)
        self.assertEqual(sum(manifest["splits"]["holdout"]["families"].values()), 12)
        self.assertFalse((root / "holdout.json").exists())
