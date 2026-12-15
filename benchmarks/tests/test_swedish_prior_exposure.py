"""Private exclusion controls with fictional projections, no original SweWiC data."""

from hashlib import sha256
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.linguistic_meaning import prior_controls, prior_exposure as prior, public_exposure
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture
from benchmarks.tests.test_linguistic_cohort import case, manifest


_COUNTS = {"train": 4486, "dev": 500, "test": 1000}
_MEMBERS = {name: digest(["fictional", name]) for name in _COUNTS}
_RECEIPT = canonical_json({"observed": {"rows": _COUNTS, "member_sha256": _MEMBERS}})


def focus(text, surface):
    start = text.index(surface)
    mention = SimpleNamespace(surface=surface, start=start, end=start + len(surface))
    return SimpleNamespace(document=SimpleNamespace(text=text), mention=mention)


def projected_source():
    """Construct an independent full-length projection and expected stream digest."""
    result = {}
    pin = sha256()
    for name, count in _COUNTS.items():
        pairs = []
        for n in range(1, count + 1):
            ident = f"{name}:{n}"
            a, b = focus("PRIVATE första " + ident, "första"), focus("PRIVATE andra " + ident, "andra")
            if ident == "train:4486":
                a = focus("PRIVATE slutord", "slutord")
            if ident == "test:455":
                repeated = result["dev"].cases[3]
                a, b = repeated.second, repeated.first
            if ident == "test:1000":
                b = focus("PRIVATE övning 4.", "övning")
            pairs.append(SimpleNamespace(case_id=ident, first=a, second=b))
            # The owner's symmetric hash omits the newline. The enclosing stream keeps it.
            key = sorted((f.document.text, f.mention.start, f.mention.end) for f in (a, b))
            raw = json.dumps(key, ensure_ascii=False, separators=(",", ":")).encode()
            pin.update(canonical_json([name, n, sha256(raw).hexdigest()]))
        result[name] = SimpleNamespace(name=name, source_sha256=_MEMBERS[name], cases=tuple(pairs))
    return result, pin.hexdigest()


def batch(fixture):
    data = fixture.cohort
    return prior.Batch(canonical_json(data), digest(data), digest(data["policy"]), fixture.materials)


class PriorExposureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.splits, cls.pin = projected_source()

    def setUp(self):
        self.fixture = HiddenFixture()
        self.rows = {c["id"]: c for c in self.fixture.cohort["cases"] if c["split"] == "TEST"}
        self.fixture.cohort["reviews"] = {key: [] for key in self.rows}
        self.projection = self.enterContext(patch.object(
            prior_controls, "project", return_value=[(("PRIVATE annan kontroll",), ("annan",))],
        ))
        self.enterContext(patch.object(prior, "RECEIPT_SHA256", sha256(_RECEIPT).hexdigest()))

    def row(self, name):
        return self.rows[self.fixture.ids[name]]

    def screen(self, **edits):
        options = dict(candidate=batch(self.fixture), controls={}, receipt=_RECEIPT)
        report = prior.screen(**{**options, **edits})
        self.assertEqual(report["status"], "BLOCKED")
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertIs(report["test_admitted"], False)
        self.assertNotRegex(json.dumps(report), r"PRIVATE|[a-f0-9]{64}|train:|test:|dev:")
        return report

    def reject(self, operation, *args, **kwargs):
        with self.assertRaises(ValueError) as error:
            operation(*args, **kwargs)
        self.assertNotRegex(str(error.exception), r"PRIVATE|[a-f0-9]{64}|train:|test:|dev:")

    def test_missing_projection_is_unknown_even_with_pinned_receipt(self):
        report = self.screen()
        self.assertEqual((report["candidate_cases"], report["candidate_units"]), (9, 12))
        self.assertEqual(report["by_source"]["evalshot"]["rows"], 107)
        missing = report["by_source"]["swewic"]
        self.assertEqual(missing["status"], "MISSING")
        for field in ("text_hits", "form_hits", "direct_cases"):
            self.assertIsNone(missing[field])
        self.reject(self.screen, receipt=_RECEIPT + b"PRIVATE")
        self.reject(self.screen, swewic_sha256=self.pin)
        self.reject(self.screen, swewic=self.splits)

    def test_full_source_includes_last_occurrences_and_reversed_duplicate(self):
        self.row("logic")["lemmas"] = [public_exposure.match_key("lemmas", "SLUTORD")]
        self.assertEqual(prior.swewic_pin(_RECEIPT, self.splits), self.pin)
        report = self.screen(swewic=self.splits, swewic_sha256=self.pin)
        observed = report["by_source"]["swewic"]
        self.assertEqual((observed["status"], observed["rows"]), ("CHECKED", 5986))
        self.assertEqual((observed["text_hits"], observed["form_hits"], observed["direct_cases"]),
                         (1, 1, 2))
        self.assertEqual(report["candidate_cases"], 9)
        self.reject(self.screen, swewic=self.splits, swewic_sha256=digest("stale"))

    def test_reject_incomplete_reordered_or_misattributed_projections(self):
        train = self.splits["train"]
        self.reject(prior.swewic_pin, _RECEIPT, {"train": train})
        self.reject(prior.swewic_pin, _RECEIPT + b"PRIVATE", self.splits)
        for edit in ({"name": "dev"}, {"source_sha256": digest("changed")},
                     {"cases": train.cases[:-1]}, {"cases": train.cases[::-1]}):
            changed = SimpleNamespace(**{**vars(train), **edit})
            self.reject(prior.swewic_pin, _RECEIPT, {**self.splits, "train": changed})

    def test_reject_bad_spans_and_missing_or_extra_pair_collisions(self):
        invalid = focus("PRIVATE text", "text")
        invalid.mention.start = True
        mismatch = focus("PRIVATE text", "text")
        mismatch.mention.surface = "PRIVATE"
        first, second = self.splits["train"].cases[:2]
        for name, i, edits in (
            ("train", 0, {"first": invalid}),
            ("train", 0, {"first": mismatch}),
            ("train", 0, {"first": focus("PRIVATE A\u030a", "A\u030a")}),
            ("train", 1, {"first": first.second, "second": first.first}),
            ("test", 454, {"first": second.first}),
        ):
            split = self.splits[name]
            cases = list(split.cases)
            cases[i] = SimpleNamespace(**{**vars(cases[i]), **edits})
            changed = SimpleNamespace(**{**vars(split), "cases": tuple(cases)})
            self.reject(prior.swewic_pin, _RECEIPT, {**self.splits, name: changed})

    def test_one_context_can_expose_a_whole_transitive_family(self):
        self.row("logic")["contrast"] = self.row("syntax")["contrast"]
        self.row("reference")["document"] = self.row("logic")["document"]
        alias = (("private  O\u0308VNING 0.", "PRIVATE annan"), ("annan",))
        self.projection.return_value = [alias, alias]
        report = self.screen()
        hits = report["by_source"]["tokenizer"]
        self.assertEqual((hits["rows"], hits["text_hits"], hits["direct_cases"]), (2, 1, 1))
        self.assertEqual((report["direct_cases"], report["connected_cases"]), (1, 3))

    def test_reused_context_in_a_pair_and_repeated_source_hits_count_once(self):
        self.projection.return_value = [(("PRIVATE prov 1.2.",), ("annan",))]
        self.row("compound_meaning")["lemmas"].append(public_exposure.match_key("lemmas", "bila"))
        report = self.screen()
        self.assertEqual(report["by_source"]["tokenizer"]["text_hits"], 1)
        self.assertEqual(report["by_source"]["evalshot"]["direct_cases"], 1)
        self.assertEqual(report["direct_cases"], 1)

    def test_only_declared_known_roots_may_cross_into_training_references(self):
        test = self.row("boundary")
        data = self.fixture.cohort
        train = next(c for c in data["cases"] if c["track"] == "compounds" and c["split"] == "DEV")
        train.update(split="TRAIN", roots=test["roots"])
        data.update(cases=[train, test], reviews={test["id"]: []})
        policy = data["policy"]
        policy["tracks"] = {"compounds": policy["tracks"]["compounds"]}
        self.fixture.materials = {test["id"]: self.fixture.materials[test["id"]]}
        self.assertEqual(self.screen()["by_source"]["reference"]["direct_cases"], 1)
        policy["root_policy"] = "known-root-unseen-word"
        self.assertEqual(self.screen()["connected_cases"], 0)
        train["document"] = test["document"]
        self.assertEqual(self.screen()["connected_cases"], 1)

    def test_archives_must_be_viewed_and_source_bound(self):
        old = HiddenFixture()
        old.cohort["reviews"] = {k: [] for k in old.materials}
        self.reject(self.screen, archived=(batch(old),))
        for row in old.cohort["cases"]:
            if row["split"] == "TEST":
                row["exposure"] = "viewed"
        archive = batch(old)
        report = self.screen(archived=(archive,))
        self.assertEqual(report["by_source"]["archived"]["text_hits"], 9)
        self.assertEqual(report["direct_cases"], 9)
        old.materials[old.ids["logic"]]["gold"] = b"PRIVATE"
        self.reject(self.screen, archived=(archive,))

    def test_candidate_policy_governs_rehearsal_root_overlap_in_both_directions(self):
        test = self.row("boundary")
        old = case("archived")
        train = case("archived-train", "TRAIN")
        old["roots"] = train["roots"] = test["roots"]
        record = self.fixture.materials[test["id"]]
        payload = {"word": "snövall"}
        old.update(exposure="viewed", inputs={"original": digest(payload)},
                   gold_sha256=test["gold_sha256"], rubric_sha256=test["rubric_sha256"])
        current_train = case("candidate-train", "TRAIN")
        current_train["roots"] = test["roots"]
        for current, previous, hits in (("unseen-root", "known-root-unseen-word", 1),
                                        ("known-root-unseen-word", "unseen-root", 0)):
            self.fixture.cohort = manifest(current_train, test, root_policy=current)
            self.fixture.materials = {test["id"]: record}
            data = manifest(train, old, root_policy=previous)
            data["reviews"][old["id"]] = []
            material = {**record, "inputs": {"original": canonical_json(payload)}}
            archive = prior.Batch(canonical_json(data), digest(data), digest(data["policy"]),
                                  {old["id"]: material})
            report = self.screen(archived=(archive,))
            self.assertEqual(report["by_source"]["archived"]["direct_cases"], hits)

    def test_candidate_pins_and_every_presentation_are_required(self):
        f = self.fixture
        raw = canonical_json(f.cohort)
        for manifest, policy in ((digest("wrong"), digest(f.cohort["policy"])),
                                 (digest(f.cohort), digest("wrong"))):
            self.reject(self.screen, candidate=prior.Batch(raw, manifest, policy, f.materials))
        record = f.materials[f.ids["syntax"]]
        for field in ("gold", "rubric"):
            with patch.dict(record, {field: b"PRIVATE"}):
                self.reject(self.screen)
        del record["inputs"]["swapped"]
        self.reject(self.screen)
