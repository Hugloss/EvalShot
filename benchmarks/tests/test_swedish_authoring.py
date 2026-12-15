"""Private author intake controls using synthetic drafts and invented identities."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.linguistic_meaning import authoring, cohort, editorial, public_exposure
from benchmarks.linguistic_meaning.prior_exposure import Batch
from benchmarks.swedish_language import hidden
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture
from benchmarks.tests.test_linguistic_cohort import case, manifest
from benchmarks.tests.test_swedish_dev_review import packet


def submission(rows, **evidence):
    raw = canonical_json({"schema": "evalshot.sv-author.v1", "cases": rows})
    return authoring.Submission(raw, sha256(raw).hexdigest(), digest("author"), **evidence)


class SwedishAuthoringTests(unittest.TestCase):
    def setUp(self):
        fixture = HiddenFixture()
        self.policy = fixture.cohort["policy"]
        self.rows = {}
        for record in fixture.cohort["cases"]:
            if record["split"] != "TEST":
                continue
            material = fixture.materials[record["id"]]
            rule = json.loads(material["rubric"])
            kind = rule["kind"]
            name = record["track"] if kind == "choice" else kind
            gold = json.loads(material["gold"])
            if kind == "boundary":
                gold = {"analyses": ["snö|koja", "snö|koj|a"]}
            self.rows[name] = dict(
                reference="PRIVATE-" + name, revision=1, track=record["track"],
                source_family=name, document=name, contrast=name, exposure="unknown",
                lemmas=["Övning", "exempel"], roots=["rot"] if record["track"] == "compounds" else [],
                expressions=["uttryck"] if kind == "figurative" else [],
                reason="PRIVATE_SECRET skäl", rubric=rule,
                original=json.loads(material["inputs"]["original"]), provisional=gold,
            )

    def compile(self, *files, **options):
        inputs = dict(policy_raw=canonical_json(self.policy), policy_sha256=digest(self.policy))
        return authoring.compile_batch(files or (submission(list(self.rows.values())),),
                                       **{**inputs, **options})

    def check(self, raw):
        return authoring.check(raw, expected_sha256=sha256(raw).hexdigest())

    def reject(self, operation, *args, **options):
        with self.assertRaises(ValueError) as caught:
            operation(*args, **options)
        self.assertNotIn("PRIVATE", str(caught.exception))
        self.assertIsNone(caught.exception.__context__)

    def test_check_cli_only_emits_counts_and_rejects_stale_or_invalid_input(self):
        file = submission(list(self.rows.values()))
        invalid = b'{"PRIVATE":1}'
        for raw, pin, code in ((file.raw, file.expected_sha256, 0),
                               (file.raw + b" ", file.expected_sha256, 2),
                               (invalid, sha256(invalid).hexdigest(), 2)):
            out, err = io.StringIO(), io.StringIO()
            with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw))), \
                    redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(authoring.run(["check", "--sha256", pin]), code)
            self.assertNotIn("PRIVATE", out.getvalue() + err.getvalue())
            if code:
                self.assertEqual(out.getvalue(), "")
                self.assertTrue(err.getvalue())
            else:
                self.assertEqual(json.loads(out.getvalue()), self.check(raw))
                self.assertEqual(err.getvalue(), "")

    def test_all_tracks_convert_once_and_stay_blocked_without_human_evidence(self):
        file = submission(list(self.rows.values()))
        counts = self.check(file.raw)
        self.assertEqual((counts["cases"], counts["items"], counts["decisions"]), (9, 12, 14))
        self.assertEqual(set(counts["by_track"]), cohort.TRACKS)
        self.assertFalse(counts["test_admitted"])
        self.assertEqual(counts["campaign_qualification"], "UNQUALIFIED")
        self.assertNotRegex(json.dumps(counts), "PRIVATE|[a-f0-9]{64}")
        batch = self.compile(file)
        self.assertIsInstance(batch, Batch)
        self.assertNotIn(b"PRIVATE", batch.cohort_raw)
        data = json.loads(batch.cohort_raw)
        self.assertEqual(len(data["cases"]), 9)
        self.assertEqual(data["reviews"], {k: [] for k in batch.materials})
        for row in data["cases"]:
            self.assertEqual((row["split"], row["exposure"]), ("TEST", "unknown"))
            self.assertEqual(row["author"], digest("author"))
            self.assertEqual(data["sources"][row["source"]], {
                "kind": "first-party", "origin_sha256": sha256(file.raw).hexdigest(),
                "permission_sha256": None,
            })
            material = batch.materials[row["id"]]
            kind = hidden._material(row, material)
            original = json.loads(material["inputs"]["original"])
            name = row["track"] if kind == "choice" else kind
            self.assertEqual(original, self.rows[name]["original"])
            self.assertEqual(material["rubric"], canonical_json(self.rows[name]["rubric"]))
            if kind == "boundary":
                self.assertEqual(set(material["inputs"]), {"original"})
                self.assertEqual(json.loads(material["gold"]), {
                    "references": [[[3, 4]], [[3, 4], [6, 7]]],
                })
            else:
                field = "options" if kind == "choice" else "items"
                reversed_row = {**original, field: original[field][::-1]}
                self.assertEqual(material["inputs"]["swapped"], canonical_json(reversed_row))
                self.assertEqual(material["gold"], canonical_json(self.rows[name]["provisional"]))
        audit, index = cohort.audit(batch.cohort_raw, expected_sha256=batch.expected_sha256,
                                    policy_sha256=batch.policy_sha256)
        self.assertEqual(index, [])
        self.assertEqual(audit["blocker_counts"]["missing_reviews"], 9)
        self.assertEqual(audit["blocker_counts"]["prior_or_unknown_exposure"], 9)
        self.assertIn("missing_first_party_permission", audit["blockers"])

    def test_private_controls_never_reach_the_two_reviewer_packets(self):
        batch = self.compile()
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve() / "review"
            prepared = editorial.prepare(
                directory, cohort_raw=batch.cohort_raw, expected_sha256=batch.expected_sha256,
                policy_sha256=batch.policy_sha256, materials=batch.materials,
                reviewers=(digest("reader-a"), digest("reader-b")),
            )
            self.assertEqual((prepared["items"], prepared["decisions"]), (12, 14))
            for n in (1, 2):
                path = directory / f"granskare-{n}.html"
                form = packet(path)
                self.assertEqual(len(form["items"]), 12)
                for sentinel in ("PRIVATE_SECRET", "PRIVATE-syntax", "snö|koja", digest("author")):
                    self.assertNotIn(sentinel, path.read_text(encoding="utf-8"))
                for item in form["items"]:
                    self.assertFalse({"provisional", "rubric", "reason", "exposure"} & item.keys())

    def test_pins_bound_to_raw_bytes_and_policy(self):
        file = submission([self.rows["logic"]])
        self.reject(authoring.check, file.raw, expected_sha256=digest("stale"))
        self.reject(self.compile, replace(file, raw=file.raw + b" "))
        self.reject(self.compile, replace(file, author_sha256="PRIVATE"))
        self.reject(self.compile, replace(file, permission_sha256="PRIVATE"))
        self.reject(self.compile, file, policy_sha256=digest("changed"))
        self.reject(self.compile, file, policy_raw=b'{"PRIVATE":true}')
        self.reject(authoring.compile_batch, (), policy_raw=canonical_json(self.policy),
                    policy_sha256=digest(self.policy))

    def test_references_require_full_paired_pins_and_train_or_dev_only(self):
        file = submission([self.rows["logic"]])
        prior = manifest(case("earlier", "DEV"), case("training", "TRAIN"))
        prior["policy"] = self.policy
        raw, pin = canonical_json(prior), digest(prior)
        self.reject(self.compile, file, reference_raw=raw)
        self.reject(self.compile, file, reference_sha256=pin)
        self.reject(self.compile, file, reference_raw=raw + b" ", reference_sha256=pin)
        batch = self.compile(file, reference_raw=raw, reference_sha256=pin)
        data = json.loads(batch.cohort_raw)
        for row in prior["cases"]:
            self.assertIn(row, data["cases"])
        self.assertEqual(len(data["cases"]), 3)
        different = deepcopy(prior)
        different["policy"]["max_component_cases"] += 1
        foreign = manifest(case("test"))
        foreign["policy"] = self.policy
        for invalid in (different, foreign):
            self.reject(self.compile, file, reference_raw=canonical_json(invalid),
                        reference_sha256=digest(invalid))

    def test_author_cannot_supply_clearance_or_erase_prior_exposure(self):
        row = self.rows["reading"]
        for field in ("permission_sha256", "verified_unseen", "author_sha256", "reviews"):
            self.reject(self.check, submission([{**row, field: digest("PRIVATE")}]).raw)
        self.reject(self.check, submission([{**row, "exposure": "unseen"}]).raw)
        evidence = {row["reference"]: digest("independent decision")}
        file = submission([row], permission_sha256=digest("separate permission"), verified_unseen=evidence)
        batch = self.compile(file)
        data = json.loads(batch.cohort_raw)
        only, = data["cases"]
        self.assertEqual(only["exposure"], "unseen")
        self.assertEqual(data["sources"][only["source"]]["permission_sha256"], file.permission_sha256)
        self.assertEqual(data["reviews"][only["id"]], [])
        changed = replace(file, verified_unseen={row["reference"]: digest("new exposure evidence")})
        self.assertNotEqual(batch.expected_sha256, self.compile(changed).expected_sha256)
        self.reject(self.compile, replace(file, verified_unseen={"PRIVATE-other": digest("foreign")}))
        self.reject(self.compile, replace(file, verified_unseen={row["reference"]: "PRIVATE"}))
        viewed = {**row, "exposure": "viewed"}
        self.assertEqual(json.loads(self.compile(submission([viewed])).cohort_raw)["cases"][0]["exposure"],
                         "viewed")
        self.reject(self.compile, submission([viewed], verified_unseen=evidence,
                                             permission_sha256=digest("permission")))

    def test_casefolded_grouping_and_stable_focal_keys_across_authors(self):
        pair = self.rows["synonym"]
        other = self.rows["reading"]
        for field in ("source_family", "document", "contrast"):
            pair[field], other[field] = "Group-7", "GROUP-7"
        batch = self.compile(submission([pair]), replace(submission([other]), author_sha256=digest("other")))
        rows = {r["track"]: r for r in json.loads(batch.cohort_raw)["cases"]}
        a, b = rows["synonyms"], rows["reading"]
        for field in ("source_family", "document", "contrast"):
            self.assertEqual(a[field], b[field])
        self.assertEqual(len({a[k] for k in ("source_family", "document", "contrast")}), 3)
        key = public_exposure.match_key
        self.assertEqual(a["word"], key("word", "exempel"))
        self.assertIn(key("lemmas", "prov"), a["lemmas"])
        self.assertIn(key("lemmas", "övning"), a["lemmas"])
        self.assertEqual(b["word"], key("word", other["original"]["text"]))

    def test_reference_versions_conflict_even_across_files(self):
        first = self.rows["logic"]
        second = {**self.rows["syntax"], "reference": first["reference"].upper(), "revision": 2}
        self.reject(self.check, submission([first, second]).raw)
        self.reject(self.compile, submission([first]), submission([second]))

        def ident(row):
            return json.loads(self.compile(submission([row])).cohort_raw)["cases"][0]["id"]

        self.assertEqual(ident(first), ident({**first, "reference": first["reference"].lower()}))
        self.assertNotEqual(ident(first), ident({**first, "revision": 2}))

    def test_invalid_export_shape_limits_and_identity_fields(self):
        row = self.rows["logic"]
        raw = submission([row]).raw
        for data in (b"", b"{}", raw + b" " * (4 * 1024 * 1024),
                     raw.replace(b'"revision":1', b'"revision":1,"revision":1'),
                     raw.replace(b"PRIVATE_SECRET", b"\xff"), submission([]).raw,
                     submission([{**row, "reference": str(i)} for i in range(65)]).raw):
            self.reject(self.check, data)
        for field, value in (("revision", True), ("revision", 0), ("revision", 1_000_001),
                             ("source_family", "a" * 65), ("document", "-case"), ("reference", "Ö"),
                             ("contrast", "two groups"), ("lemmas", []), ("lemmas", ["A", "a"]),
                             ("lemmas", ["a b", "A  B"]), ("lemmas", ["x" * 129]),
                             ("lemmas", [str(i) for i in range(33)]), ("reason", " "),
                             ("reason", "PRIVATE\ntext"), ("reason", "a" * 1001),
                             ("reason", "O\u0308"), ("track", "PRIVATE")):
            with self.subTest(field=field):
                self.reject(self.check, submission([{**row, field: value}]).raw)
        for name, field in (("boundary", "roots"), ("figurative", "expressions")):
            self.reject(self.check, submission([{**self.rows[name], field: []}]).raw)

    def test_segmentation_preserves_letter_sequence_and_utf16_limit(self):
        word = self.rows["boundary"]
        for analyses in ([], ["snö|koja", "snö|koja"], ["snökoja"], ["snö|kaja"],
                         ["snö||koja"], ["|snökoja"], ["snökoja|"], [None]):
            self.reject(self.check, submission([{**word, "provisional": {"analyses": analyses}}]).raw)

        def stem(text):
            return {**word, "original": {"word": text}, "rubric": {"kind": "boundary", "stratum": "stem"},
                    "provisional": {"analyses": [text]}}

        self.assertEqual(self.check(submission([stem("𐐀" * 250)]).raw)["cases"], 1)
        self.reject(self.check, submission([stem("𐐀" * 251)]).raw)

    def test_forged_payload_or_partial_answers_are_rejected(self):
        choice = self.rows["syntax"]
        pair = self.rows["synonym"]
        item = pair["original"]["items"][0]
        for invalid in (
            {**choice, "original": {**choice["original"], "focus": "övning", "occurrence": 0}},
            {**choice, "original": {**choice["original"], "gold": "a"}},
            {**choice, "original": {**choice["original"], "options": ["En katt", "en  KATT"]}},
            {**choice, "provisional": {"choice_id": ""}},
            {**choice, "provisional": {}},
            {**pair, "provisional": {"answers": [True, False]}},
            {**pair, "original": {"items": [item, {**item, "text": "PRIVATE utan markering"}]}},
            {**pair, "provisional": {"answers": [{"grammatical": True}] * 2}},
        ):
            self.reject(self.check, submission([invalid]).raw)
