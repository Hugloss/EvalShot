"""Verify the frozen public side of Swedish exposure screening."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unicodedata
import unittest
from unittest.mock import patch

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.linguistic_meaning import cohort, development, public_exposure as exposure, score
from benchmarks.swedish_language import development as broad, score as swedish


def audit(extra=()):
    policy = {
        "root_policy": "unseen-root", "max_component_cases": 12,
        "tracks": {t: {"min_test_cases": 1, "min_test_families": 1} for t in cohort.TRACKS},
    }
    manifest = {
        "schema": "evalshot.ling002-cohort.v1", "policy": policy, "sources": exposure.sources(),
        "cases": exposure.reference_rows() + list(extra), "reviews": {c["id"]: [] for c in extra},
    }
    return cohort.audit(canonical_json(manifest), expected_sha256=digest(manifest),
                        policy_sha256=digest(policy))


class PublicExposureTests(unittest.TestCase):
    def test_exact_frozen_inventory_and_source_binding(self):
        rows, sources = exposure.reference_rows(), exposure.sources()
        self.assertEqual(digest(rows), "b51de737a17b2c4ef363ebf8284f465aa9fbbcf6b40ff1b59dfa150d16d23cda")
        self.assertEqual(len({r["id"] for r in rows}), 107)
        self.assertEqual(sum(len(r["inputs"]) for r in rows), 210)
        self.assertEqual({r["track"] for r in rows}, cohort.TRACKS)
        self.assertEqual({r["split"] for r in rows}, {"DEV"})
        self.assertEqual({r["exposure"] for r in rows}, {"viewed"})
        self.assertTrue(all(r["gold_sha256"] is None and r["rubric_sha256"] is None for r in rows))
        origins = Counter(sources[r["source"]]["origin_sha256"] for r in rows)
        expected = {sha256(owner.SOURCE.read_bytes()).hexdigest(): n for owner, n in (
            (score, 24), (development, 13), (swedish, 40), (broad, 30),
        )}
        self.assertEqual(origins, expected)
        self.assertTrue(all(pin == digest(source) and source["permission_sha256"] is None
                            for pin, source in sources.items()))
        rows[0]["inputs"].clear()
        self.assertTrue(exposure.reference_rows()[0]["inputs"])

    def test_public_references_cannot_admit_a_cohort(self):
        report, inputs = audit()
        self.assertEqual((report["status"], inputs), ("BLOCKED", []))
        self.assertEqual(report["cases_by_split"], {"DEV": 107})
        self.assertEqual(report["blocker_counts"], {
            "insufficient_test_cases": 8, "insufficient_test_families": 8,
            "missing_first_party_permission": 4,
        })

    def test_arm_hashes_exclude_transport_ids_and_follow_svtest_order(self):
        rows = exposure.reference_rows()
        choice = score.read_cases()[0][0]
        data = {field: choice[field] for field in ("text", "focus", "occurrence")}
        options = [item["meaning"] for item in choice["options"]]
        self.assertEqual(rows[0]["inputs"], {
            "original": digest({**data, "options": options}),
            "swapped": digest({**data, "options": options[::-1]}),
        })
        for case, row in zip(development._cases(), rows[24:37], strict=True):
            items = case["items"]
            if case["task"] == "boundary":
                self.assertEqual(row["inputs"], {"original": digest({"word": items[0]["text"]})})
            else:
                self.assertEqual(row["inputs"], {
                    "original": digest({"items": items}), "swapped": digest({"items": items[::-1]}),
                })

    def test_normalization_and_axis_separation(self):
        key = exposure.match_key
        self.assertEqual(key("lemmas", "\tBÅT \n HUS "), key("lemmas", "ba\u030at hus"))
        keys = {key(axis, "båt") for axis in ("lemmas", "word", "expressions", "roots")}
        self.assertEqual(len(keys), 4)
        self.assertNotEqual(key("word", "båt"), key("word", "bat"))
        with self.assertRaises(ValueError):
            key("unknown", "båt")

    def test_shared_idiom_lemma_and_root_detected_even_in_new_payloads(self):
        for axis, value in (("expressions", "TAPPA tråden"), ("lemmas", "bila"),
                            ("roots", "båt"), ("lemmas", "storkök")):
            row = {field: digest(["candidate", field]) for field in
                   (*cohort.SINGLE_KEYS, "author", "gold_sha256", "rubric_sha256", "id")}
            row.update(split="TEST", track="compounds", source=next(iter(exposure.sources())),
                       exposure="unknown", inputs={"original": digest("new payload")},
                       roots=[digest("novel root")], lemmas=[digest("novel lemma")], expressions=[])
            row[axis] = [exposure.match_key(axis, value)]
            with self.subTest(axis=axis, value=value):
                report, inputs = audit([row])
                self.assertIn("cross_split_component", report["blockers"])
                self.assertEqual(inputs, [])

    def test_all_individual_contexts_and_duplicates_count_without_disclosure(self):
        lexical = [item["text"] for c in development._cases() for item in c["items"]]
        other = [r["text"] for group in (score.read_cases()[0], swedish.read_cases()[0], broad._cases())
                 for r in group]
        candidates = [unicodedata.normalize("NFD", t.upper().replace(" ", " \t ")) for t in lexical + other]
        report = exposure.screen(iter(candidates + [candidates[0], "PRIVATE_SENTINEL"]))
        self.assertEqual((report["public_cases"], report["public_units"]), (107, 116))
        self.assertEqual((report["candidate_units"], report["matching_units"]), (118, 117))
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(report))
        self.assertNotIn(lexical[0], json.dumps(report, ensure_ascii=False))

    def test_zero_matches_has_no_authority(self):
        result = exposure.screen(["PRIVATE_SENTINEL"])
        self.assertEqual(result["matching_units"], 0)
        self.assertFalse(result["test_admitted"])
        self.assertEqual(result["campaign_qualification"], "UNQUALIFIED")
        self.assertTrue({"TRAIN", "WSD006", "WSD014"}.issubset(result["pending"]))

    def test_bad_candidates_are_rejected_without_echo(self):
        for arg in ([], "", "single", 1, {}, [None], [" "], ["PRIVATE_SENTINEL\x00"],
                    ["x" * 24_001], ["x"] * 10_001):
            with self.assertRaises(ValueError) as error:
                exposure.screen(arg)
            self.assertNotIn("PRIVATE_SENTINEL", str(error.exception))

    def test_no_fallback_after_source_drift(self):
        with TemporaryDirectory() as root:
            other = Path(root) / "changed.jsonl"
            for owner in (score, development, swedish, broad):
                other.write_bytes(owner.SOURCE.read_bytes() + b"\n")
                with patch.object(owner, "SOURCE", other):
                    for call in (exposure.reference_rows, exposure.sources, lambda: exposure.screen(["x"])):
                        with self.assertRaises(ValueError):
                            call()
