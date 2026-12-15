"""Private batch controls using fictional drafts and synthetic reviewer responses."""

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.linguistic_meaning import cohort, dev_review, editorial, review_batches
from benchmarks.linguistic_meaning.prior_exposure import Batch
from benchmarks.swedish_language import study_design
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture
from benchmarks.tests.test_linguistic_cohort import case, publisher
from benchmarks.tests.test_swedish_editorial import packet, response


READERS = (digest(0), digest(1))


def batch(data, materials):
    return Batch(canonical_json(data), digest(data), digest(data["policy"]), materials)


def options(part):
    return dict(cohort_raw=part.cohort_raw, expected_sha256=part.expected_sha256,
                policy_sha256=part.policy_sha256, materials=part.materials, reviewers=READERS)


def sample(*kinds):
    fixture = HiddenFixture()
    ids = {fixture.ids[k] for k in kinds} if kinds else set(fixture.materials)
    data = fixture.cohort
    data["cases"] = [c for c in data["cases"] if c["split"] != "TEST" or c["id"] in ids]
    data["reviews"] = {key: [] for key in ids}
    return batch(data, {k: fixture.materials[k] for k in ids})


def collection(kinds, repeats):
    fixture = HiddenFixture()
    data = fixture.cohort
    source = next(iter(data["sources"]))
    data["cases"] = [r for r in data["cases"] if r["split"] == "DEV"]
    data["cases"].append({**case("train", "TRAIN"), "source": source})
    materials = {}
    for kind in kinds:
        boundary = kind in ("compound", "derivation", "stem")
        fixture_id = fixture.ids["boundary" if boundary else kind]
        original = json.loads(fixture.payloads[fixture_id, "original"])
        for i in range(repeats):
            name = kind + chr(97 + i // 26) + chr(97 + i % 26)
            rule = json.loads(fixture.materials[fixture_id]["rubric"])
            gold = json.loads(fixture.materials[fixture_id]["gold"])
            if boundary:
                rule["stratum"] = kind
                gold["references"] = [[]] if kind == "stem" else [[[1, 1]]]
                inputs = {"original": {"word": name}}
                track = "compounds"
            elif "items" in original:
                items = [{**item, "text": item["text"] + " " + name} for item in original["items"]]
                inputs = {"original": {"items": items}, "swapped": {"items": items[::-1]}}
                track = {"compound_meaning": "compounds", "synonym": "synonyms",
                         "figurative": "figurative"}[kind]
            else:
                choice = {**original, "text": original["text"] + " " + name}
                inputs = {"original": choice, "swapped": {**choice, "options": choice["options"][::-1]}}
                track = kind
            row = case(name, track=track)
            row.update(source=source, gold_sha256=digest(gold), rubric_sha256=digest(rule),
                       inputs={a: digest(v) for a, v in inputs.items()})
            data["cases"].append(row)
            materials[row["id"]] = dict(inputs={a: canonical_json(v) for a, v in inputs.items()},
                                        rubric=canonical_json(rule), gold=canonical_json(gold))
    data["reviews"] = {key: [] for key in materials}
    data["policy"] = study_design.design()["policy"]
    return batch(data, materials)


class ReviewBatchTests(unittest.TestCase):
    def reject(self, candidate):
        with self.assertRaisesRegex(ValueError, "^private editorial partition rejected$") as caught:
            review_batches.partition(candidate)
        self.assertIsNone(caught.exception.__context__)

    def test_preexisting_successful_packets_retain_controls_and_form_hashes(self):
        # Original v1 seeded controls at 748cf68. Each control includes both form hashes.
        public = dev_review._render(bytes(32))[0]
        private = editorial._render(bytes(32), **options(sample()))[0]
        self.assertEqual(sha256(public).hexdigest(),
                         "ebaab4bcabff085b50d9721350626973a087c5c03d78a3c3f6471f8e1b08533b")
        self.assertEqual(sha256(private).hexdigest(),
                         "8fdd5e319a5dc64c3cb43b41397e772af542ee7ad0d52f803c7acf80c0e9edb2")

    def test_feasible_six_question_shuffle_cannot_fail_due_to_nonce(self):
        part = sample("figurative", "syntax", "logic", "reading", "reference")
        # Seed zero used to reject this feasible order. The pair must be first and last.
        with tempfile.TemporaryDirectory() as tmp, patch.object(editorial.secrets, "token_bytes",
                                                               return_value=bytes(32)):
            directory = Path(tmp).resolve() / "PRIVATE"
            report = editorial.prepare(directory, **options(part))
            self.assertEqual(report["items"], 6)
            for slot in (1, 2):
                form = packet(directory / f"granskare-{slot}.html")
                self.assertEqual([i for i, unit in enumerate(form["items"])
                                  if unit["kind"] == "figurative"], [0, 5])
        for seed in range(32):
            _, _, inventory, _, _, _ = editorial._render(seed.to_bytes(32, "big"), **options(part))
            orders = []
            for form, index in inventory.values():
                groups = [index[item["id"]][0][0] for item in form["items"]]
                self.assertEqual(groups[0], groups[-1])
                self.assertEqual(len(set(groups)), 5)
                orders.append({i["text"]: i["options"] for i in form["items"] if i["kind"] == "choice"})
            self.assertEqual(orders[0], {k: v[::-1] for k, v in orders[1].items()})

    def test_full_matrix_balanced_and_order_independent(self):
        candidate = collection(("compound", "derivation", "stem", "compound_meaning", "synonym",
                                "figurative", "syntax", "logic", "reading", "reference", "pragmatics"), 185)
        data = json.loads(candidate.cohort_raw)
        parts = review_batches.partition(candidate)
        self.assertEqual(len(parts), 41)
        sizes, seen = [], set()
        expected = {c["id"]: c for c in data["cases"]}
        references = {k for k, c in expected.items() if c["split"] != "TEST"}
        for part in parts:
            self.assertEqual(sha256(part.cohort_raw).hexdigest(), part.expected_sha256)
            self.assertEqual(part.policy_sha256, candidate.policy_sha256)
            rows = json.loads(part.cohort_raw)
            self.assertEqual(rows["policy"], data["policy"])
            self.assertEqual(set(rows["reviews"]), set(part.materials))
            self.assertFalse(any(rows["reviews"].values()))
            self.assertEqual({c["id"] for c in rows["cases"]}, references | set(part.materials))
            for c in rows["cases"]:
                self.assertEqual(c, expected[c["id"]])
            self.assertFalse(seen.intersection(part.materials))
            seen.update(part.materials)
            self.assertEqual(part.materials, {key: candidate.materials[key] for key in part.materials})
            sizes.append(sum(len(json.loads(m["inputs"]["original"]).get("items", [None]))
                             for m in part.materials.values()))
        self.assertEqual((len(seen), sum(sizes), min(sizes), max(sizes)), (2035, 2590, 63, 64))
        self.assertEqual(seen, set(candidate.materials))
        data["cases"].reverse()
        reverse = batch(data, dict(reversed(candidate.materials.items())))
        self.assertEqual(parts, review_batches.partition(reverse))

    def test_two_batches_reconcile_against_one_unchanged_inventory(self):
        candidate = collection(("reading",), 65)
        before = deepcopy(candidate)
        reviews = []
        with tempfile.TemporaryDirectory() as tmp:
            for i, part in enumerate(review_batches.partition(candidate)):
                folder = Path(tmp).resolve() / f"PRIVATE-{i}"
                report = editorial.prepare(folder, **options(part))
                self.assertIn(report["items"], (32, 33))
                paths, pins = [], []
                refs = {json.loads(v["inputs"]["original"])["text"]: (k, 1, "Ett")
                        for k, v in part.materials.items()}
                for slot in (1, 2):
                    form = packet(folder / f"granskare-{slot}.html")
                    answer = response(form, refs)
                    path = folder / f"PRIVATE-{slot}.json"
                    path.write_bytes(canonical_json(answer))
                    paths.append(path)
                    pins.append(digest(answer))
                reviews.append(study_design.ReviewBatch(part, folder, report["control_sha256"],
                                                         tuple(paths), tuple(pins), READERS))
            self.assertEqual(len(reviews), 2)
            result = study_design.assess(candidate, reviews=tuple(reviews))
            self.assertEqual(result["editorial"]["cases_with_returns"], 65)
            self.assertEqual(result["editorial"]["agreement"], 65)
            self.assertFalse(result["test_admitted"])
            self.assertEqual(before, candidate)

    def test_impossible_spacing_and_invalid_or_stale_inventory(self):
        self.reject(sample("figurative", "syntax", "logic", "reading"))
        self.reject(sample("synonym"))
        part = sample()
        for field in ("policy_sha256", "expected_sha256"):
            self.reject(replace(part, **{field: digest("PRIVATE")}))
        self.reject(replace(part, materials={}))
        self.reject(replace(part, materials={**part.materials, "PRIVATE": {}}))
        data = json.loads(part.cohort_raw)
        data["cases"] = [c for c in data["cases"] if c["split"] != "TEST"]
        data["reviews"] = {}
        self.reject(batch(data, {}))
        f = HiddenFixture()
        self.reject(batch(f.cohort, f.materials))
        key = f.ids["reading"]
        part.materials[key]["inputs"]["swapped"] = b"PRIVATE"
        self.reject(part)

    def test_source_pins_are_exact_and_publisher_test_cases_rejected(self):
        part = collection(("syntax",), 66)
        data = json.loads(part.cohort_raw)
        for row in data["cases"]:
            if row["split"] == "TEST":
                source = dict(kind="first-party", origin_sha256=digest(row["id"]), permission_sha256=None)
                row["source"] = digest(source)
                data["sources"][row["source"]] = source
        for split in review_batches.partition(batch(data, part.materials)):
            sub = json.loads(split.cohort_raw)
            self.assertEqual(set(sub["sources"]), {c["source"] for c in sub["cases"]})
            report, _ = cohort.audit(split.cohort_raw, expected_sha256=split.expected_sha256,
                                      policy_sha256=split.policy_sha256)
            self.assertIn("missing_first_party_permission", report["blockers"])
        del data["sources"][row["source"]]
        record = publisher("swefn-2.0")
        row["source"] = digest(record)
        data["sources"][row["source"]] = record
        self.reject(batch(data, part.materials))
