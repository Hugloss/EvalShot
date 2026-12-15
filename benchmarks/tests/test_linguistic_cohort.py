"""Offline LING002 cohort controls. All references are synthetic."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import sys
import unittest
from unittest.mock import patch

from benchmarks.harness.identity import digest
from benchmarks.linguistic_meaning import cohort, readiness


def case(name, split="TEST", track="compounds"):
    def ref(key):
        return digest([name, key])

    row = {key: ref(key) for key in ("id", "source_family", "document", "word", "contrast", "author")}
    row.update(
        split=split, track=track, lemmas=[ref("lemma")],
        roots=[ref("root")] if track == "compounds" else [],
        expressions=[ref("expression")] if track == "figurative" else [],
        exposure="unseen" if split == "TEST" else "viewed",
        inputs={"original": ref("original"), "swapped": ref("swapped")},
        gold_sha256=ref("gold") if split == "TEST" else None,
        rubric_sha256=ref("rubric") if split == "TEST" else None,
    )
    return row


def manifest(*rows, source=None, root_policy="unseen-root"):
    if source is None:
        source = {"kind": "first-party", "origin_sha256": digest("origin"),
                  "permission_sha256": digest("permission")}
    cases = [dict(row, source=digest(source)) for row in rows]
    tracks = {row["track"]: {"min_test_cases": 1, "min_test_families": 1} for row in cases}
    reviews = {
        row["id"]: [
            {"reviewer": digest(person), "task_digest": digest(row), "decision": "unique",
             "reason": digest(["reason", person]), "alternatives_sha256": digest("alternatives")}
            for person in ("reviewer-one", "reviewer-two")
        ] for row in cases if row["split"] == "TEST"
    }
    return {
        "schema": "evalshot.ling002-cohort.v1",
        "policy": {"root_policy": root_policy, "max_component_cases": 10, "tracks": tracks},
        "sources": {digest(source): source}, "cases": cases, "reviews": reviews,
    }


def publisher(edition, use="evaluation"):
    provider = digest("provider") if use == "provider-disclosure" else None
    form = readiness.template(edition, use, provider)
    selection = digest(edition)
    form["index"].update(commit="a" * 40, selection_sha256=selection)
    form["rights"].update(selection_sha256=selection, decision="approved",
                          decision_sha256=digest("permission"))
    form["acquisition"].update(selection_sha256=selection, receipt_sha256=digest("receipt"),
                               verification_sha256=digest("verification"))
    for name in form["acquisition"]["files"]:
        form["acquisition"]["files"][name] = digest(name)
    return {"kind": edition, "form": form}


class CohortTests(unittest.TestCase):
    def invoke(self, data, mode, expected, *, raw=None, pin=None, policy_pin=None):
        if raw is None:
            raw = json.dumps(data).encode()
        args = [mode, "--sha256", pin or sha256(raw).hexdigest(),
                "--policy-sha256", policy_pin or digest(data["policy"])]
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw))), \
                redirect_stdout(out), redirect_stderr(err):
            code = cohort.run(args)
        self.assertEqual(code, expected, err.getvalue())
        output = out.getvalue()
        self.assertNotIn("PRIVATE_CANARY", output + err.getvalue())
        self.assertNotIn(digest("alternatives"), output + err.getvalue())
        if expected == 2 or (expected == 1 and mode == "inputs"):
            self.assertEqual(output, "")
        return output

    def audit(self, data, expected=0):
        raw = self.invoke(data, "audit", expected)
        report = json.loads(raw)
        self.assertEqual(report["status"], "BLOCKED" if expected else "CHECKED_UNVERIFIED")
        self.assertEqual(report["manifest_sha256"], sha256(json.dumps(data).encode()).hexdigest())
        self.assertEqual(report["policy_sha256"], digest(data["policy"]))
        self.assertIs(report["reviewer_identity_verified"], False)
        self.assertEqual(report["training_exposure"], "unknown")
        self.assertIs(report["source_admitted"], False)
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertIsInstance(report["blockers"], list)
        self.assertEqual(bool(report["blockers"]), bool(expected))
        for row in data["cases"]:
            for key in ("id", "author", "document", "gold_sha256"):
                if row[key] is not None:
                    self.assertNotIn(row[key], raw)
        if expected:
            self.assertIsNone(report["input_index_sha256"])
            self.invoke(data, "inputs", expected)
        return report

    def reject(self, data, **kwargs):
        for mode in ("audit", "inputs"):
            self.invoke(data, mode, 2, **kwargs)

    def test_test_only_index_is_deterministic_and_contains_exactly_allowed_fields(self):
        boundary = case("boundary")
        del boundary["inputs"]["swapped"]
        data = manifest(case("prior", "DEV"), case("pair"), boundary)
        report = self.audit(data)
        self.assertEqual(report["components"], 3)
        self.assertEqual(report["largest_component_cases"], 1)
        self.assertEqual(report["by_track"]["compounds"]["test_cases"], 2)
        self.assertEqual(report["by_track"]["compounds"]["test_families"], 2)
        raw = self.invoke(data, "inputs", 0)
        self.assertEqual(report["input_index_sha256"], sha256(raw.encode()).hexdigest())
        self.assertEqual(raw, self.invoke(data, "inputs", 0))
        data["cases"].reverse()
        self.assertEqual(raw, self.invoke(data, "inputs", 0))
        self.assertCountEqual([json.loads(line) for line in raw.splitlines()], [
            {"id": row["id"], "arm": arm, "input_sha256": payload}
            for row in data["cases"] if row["split"] == "TEST"
            for arm, payload in row["inputs"].items()
        ])

    def test_manifest_and_policy_pins_are_independent(self):
        data = manifest(case("train", "TRAIN"), case("test"))
        raw = json.dumps(data).encode()
        self.reject(data, raw=raw + b"\n", pin=sha256(raw).hexdigest())
        old = digest(data["policy"])
        data["policy"]["max_component_cases"] -= 1
        self.reject(data, policy_pin=old)

    def test_strict_redacted_input(self):
        data = manifest(case("train", "TRAIN"), case("test"))
        raw = json.dumps(data).encode()
        for bad in (b'{"reviews":{},' + raw[1:], b'{"a":NaN}', b"\xff", b"[" * 1500,
                    raw + b" " * (16 * 1024 * 1024 + 1 - len(raw))):
            self.reject(data, raw=bad)
        data["cases"][0]["private"] = "PRIVATE_CANARY"
        self.reject(data)

    def test_noncanonical_references_and_counts(self):
        for key, value in (("roots", []), ("lemmas", [digest("x")] * 2),
                           ("lemmas", [digest(i) for i in range(65)]), ("word", "PRIVATE_CANARY"),
                           ("inputs", {"original": digest("a"), "swapped": digest("a")})):
            with self.subTest(field=key):
                row = case("test")
                row[key] = value
                self.reject(manifest(case("dev", "DEV"), row))
        for count in (False, 0, 5001):
            data = manifest(case("dev", "DEV"), case("test"))
            data["policy"]["max_component_cases"] = count
            self.reject(data)

    def test_inventory_identity_and_required_fields(self):
        dev, test = case("dev", "DEV"), case("test")
        self.reject(manifest(dev, test, dict(test)))
        self.reject(manifest(dev, dict(test, gold_sha256=None)))
        self.reject(manifest(dev, dict(test, rubric_sha256=None)))
        self.reject(manifest(dev, dict(test, track="figurative", expressions=[])))
        reading = case("passage", track="reading")
        del reading["inputs"]["swapped"]
        self.reject(manifest(case("dev", "DEV", "reading"), reading))

    def test_incomplete_or_disputed_review_blocks_even_if_two_outvote_it(self):
        for decision in ("missing", "one", "ambiguous", "invalid"):
            data = manifest(case("dev", "DEV"), case("test"))
            reviews = next(iter(data["reviews"].values()))
            if decision == "missing":
                reviews.clear()
            elif decision == "one":
                reviews.pop()
            else:
                reviews.append(dict(reviews[0], reviewer=digest("third"), decision=decision))
            self.audit(data, 1)

    def test_stale_duplicate_and_nonindependent_reviews_are_invalid(self):
        for change in ("gold_sha256", "rubric_sha256", "document", "duplicate", "author"):
            with self.subTest(change=change):
                data = manifest(case("dev", "DEV"), case("test"))
                row = data["cases"][1]
                reviews = data["reviews"][row["id"]]
                if change == "duplicate":
                    reviews[1]["reviewer"] = reviews[0]["reviewer"]
                elif change == "author":
                    reviews[1]["reviewer"] = row["author"]
                else:
                    row[change] = digest("revised")
                self.reject(data)

    def test_exposure_and_permissions(self):
        for exposure in ("viewed", "unknown"):
            row = case("test")
            row["exposure"] = exposure
            self.audit(manifest(case("prior", "DEV"), row), 1)
        source = {"kind": "first-party", "origin_sha256": digest("origin"), "permission_sha256": None}
        self.audit(manifest(case("prior", "DEV"), case("test"), source=source), 1)

    def test_publisher_readiness_scope_and_binding(self):
        rows = (case("prior", "DEV"), case("test"))
        for edition in ("swefn-2.0", "coderoomor-v.01"):
            source = publisher(edition)
            self.audit(manifest(*rows, source=source))
            source["form"]["acquisition"]["receipt_sha256"] = None
            self.audit(manifest(*rows, source=source), 1)
            source = publisher(edition)
            data = manifest(*rows, source=source)
            source["form"]["rights"]["decision_sha256"] = digest("changed")
            self.reject(data)
            self.reject(manifest(*rows, source=publisher(edition, "training")))
            self.reject(manifest(*rows, source=publisher(edition, "provider-disclosure")))

    def test_publisher_maps_must_match_only_declared_sources(self):
        source = publisher("swefn-2.0")
        rows = (case("prior", "DEV"), case("test"))
        data = manifest(*rows, source=source)
        for invalid in ([], {}, {digest(source): None}, {digest("another"): source},
                        {**data["sources"], digest("extra"): source}):
            self.reject(dict(data, sources=invalid))
        for change in ({"form": []}, {"kind": "coderoomor-v.01"},
                       {"kind": {}}, {"form": {**source["form"], "provider_sha256": {}}}):
            self.reject(manifest(*rows, source={**source, **change}))

    def test_each_cross_split_matching_axis_blocks_export(self):
        for key in ("source_family", "document", "word", "contrast", "lemmas",
                    "roots", "expressions", "inputs"):
            with self.subTest(axis=key):
                track = "figurative" if key == "expressions" else "compounds"
                prior, test = case("prior", "DEV", track), case("test", track=track)
                if key == "inputs":
                    test[key]["original"] = prior[key]["swapped"]
                else:
                    test[key] = prior[key]
                self.audit(manifest(prior, test), 1)

    def test_transitive_family_membership_across_tracks(self):
        dev, reference = case("dev", "DEV"), case("prior", "TRAIN", "logic")
        a, b, c = case("a"), case("b", track="logic"), case("c")
        b["lemmas"].append(a["lemmas"][0])
        c["document"] = b["document"]
        data = manifest(dev, reference, a, b, c)
        report = self.audit(data)
        self.assertEqual((report["components"], report["largest_component_cases"]), (3, 3))
        self.assertEqual(report["by_track"]["compounds"]["test_families"], 1)
        self.assertEqual(report["by_track"]["logic"]["test_families"], 1)
        dev["contrast"] = c["contrast"]
        self.assertEqual(self.audit(manifest(dev, reference, a, b, c), 1)["largest_component_cases"], 4)

    def test_component_limit_and_case_and_family_support(self):
        a, b = case("a"), case("b")
        b["roots"] = a["roots"]
        for key, value in (("max_component_cases", 1), ("min_test_cases", 3), ("min_test_families", 2)):
            data = manifest(case("prior", "DEV"), a, b)
            policy = data["policy"]
            if key == "max_component_cases":
                policy[key] = value
            else:
                policy["tracks"]["compounds"][key] = value
            self.audit(data, 1)
        self.audit(manifest(a, b), 1)
        self.audit(manifest(case("prior", "TRAIN")), 1)

    def test_each_track_needs_both_reference_and_test_cases(self):
        compounds = (case("prior", "DEV"), case("test"))
        prior = case("prior-logic", "TRAIN", "logic")
        test = case("test-logic", "TEST", "logic")
        self.audit(manifest(*compounds, prior, test))
        self.audit(manifest(*compounds, prior), 1)
        self.audit(manifest(*compounds, test), 1)

    def test_known_root_allows_only_train_root_overlap(self):
        train, dev, a, b = case("train", "TRAIN"), case("dev", "DEV"), case("a"), case("b")
        a["roots"] = b["roots"] = train["roots"]
        policy = "known-root-unseen-word"
        report = self.audit(manifest(train, dev, a, b, root_policy=policy))
        self.assertEqual(report["by_track"]["compounds"]["test_families"], 1)
        self.assertEqual(report["components"], 3)
        a["roots"] = train["roots"] + dev["roots"]
        self.audit(manifest(train, dev, a, b, root_policy=policy), 1)
        a["roots"] = train["roots"]
        a["word"] = train["word"]
        self.audit(manifest(train, dev, a, b, root_policy=policy), 1)
        self.reject(manifest(train, case("logic", track="logic"), root_policy=policy))
