"""Offline collection planning, exposure and locked reviewer evidence controls."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.linguistic_meaning import cohort, editorial
from benchmarks.linguistic_meaning.prior_exposure import Batch
from benchmarks.swedish_language import study_design as study
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture
from benchmarks.tests.test_linguistic_cohort import case, manifest
from benchmarks.tests.test_swedish_editorial import controls, packet, response


KNOWN = "known-root-unseen-word"


def batch(data, materials):
    return Batch(canonical_json(data), digest(data), digest(data["policy"]), materials)


class StudyDesignTests(unittest.TestCase):
    def setUp(self):
        self.fixture = HiddenFixture()
        self.data = self.fixture.cohort
        self.materials = self.fixture.materials
        self.tests = {c["id"]: c for c in self.data["cases"] if c["split"] == "TEST"}

    def assess(self, **options):
        summary = study.assess(batch(self.data, self.materials), **options)
        self.assertFalse(summary["test_admitted"])
        self.assertEqual(summary["campaign_qualification"], "UNQUALIFIED")
        self.assertNotRegex(json.dumps(summary, allow_nan=False), r"PRIVATE|[a-f0-9]{64}")
        return summary

    def reject(self, operation, *args, **kwargs):
        with self.assertRaises(ValueError) as error:
            operation(*args, **kwargs)
        self.assertNotIn("PRIVATE", str(error.exception))

    def test_matrix_has_eleven_case_strata_but_twelve_outcomes(self):
        design = study.design()
        self.assertEqual(design["minimum_families"], 185)
        self.assertEqual(design["policy"]["max_component_cases"], 12)
        self.assertEqual(set(design["by_track"]), cohort.TRACKS)
        self.assertEqual(design["minimum_cases"], 11 * 185)
        self.assertEqual(design["minimum_requests"], (3 + 2 * 8) * 185 * 2)
        self.assertEqual(design["comparisons"], 12)
        self.assertEqual(design["items_per_reviewer"], 14 * 185)
        self.assertEqual(design["decisions_per_reviewer"], 16 * 185)
        self.assertFalse(design["authorization_granted"])
        synonyms = design["by_track"]["synonyms"]
        self.assertEqual(synonyms["minimum_cases"], 185)
        self.assertCountEqual(synonyms["outcomes"], ["equivalent", "grammatical"])
        expanded = study.design(slots=4, replicates=3)
        self.assertEqual(expanded["minimum_cases"], design["minimum_cases"])
        self.assertEqual(expanded["minimum_requests"], design["minimum_requests"] * 6)
        self.assertEqual(expanded["comparisons"], 12 * 6)

    def test_tokenizer_profiles_keep_arms_and_root_cohorts_separate(self):
        for options, cases, presentations, outcomes in (
            ({}, 6, 9, 7), ({"tracks": ("reading",)}, 7, 11, 8),
            ({"root_policy": KNOWN}, 4, 5, 4),
        ):
            design = study.design("tokenizer", **options)
            self.assertEqual(design["minimum_cases"], cases * 185)
            self.assertEqual(design["minimum_requests"], presentations * 185 * 2)
            self.assertEqual(design["comparisons"], outcomes)
            self.assertEqual(design["by_track"]["compounds"]["minimum_cases"], 740)
            cohort._validate_policy(design["policy"], digest(design["policy"]))

    def test_reject_invalid_workloads_and_mixed_scopes(self):
        for options in ({"slots": 1}, {"slots": 13}, {"slots": 2.0}, {"replicates": 0},
                        {"replicates": True}, {"mode": "PRIVATE"}, {"root_policy": KNOWN},
                        {"mode": "tokenizer", "slots": 3},
                        {"mode": "tokenizer", "tracks": ("PRIVATE",)},
                        {"mode": "tokenizer", "root_policy": KNOWN, "tracks": ("reading",)}):
            self.reject(study.design, **options)

    def test_old_weak_policy_cannot_hide_missing_outcomes_or_missing_returns(self):
        report = self.assess()
        self.assertEqual(report["status"], "BLOCKED")
        self.assertFalse(report["cohort_blockers"])
        reviews = report["editorial"]
        self.assertEqual(reviews["cases_with_returns"], 0)
        self.assertIsNone(reviews["agreement"])
        self.assertIsNone(reviews["disagreements"])
        compounds = report["by_track"]["compounds"]
        self.assertEqual(compounds["reviewed_cases"], 2)
        self.assertEqual(compounds["supported_cases"], 2)
        self.assertEqual(compounds["families"], 2)
        for key, n in (("boundary_compound", 1), ("boundary_derivation", 0),
                       ("boundary_stem", 0), ("compound_meaning", 1)):
            cell = compounds["by_outcome"][key]
            self.assertEqual((cell["cases"], cell["families"], cell["missing_families"]),
                             (n, n, 185 - n))

    def test_overlapping_exclusion_counts_and_decision_conflicts(self):
        first, second = self.fixture.ids["boundary"], self.fixture.ids["compound_meaning"]
        self.tests[first]["exposure"] = "viewed"
        self.data["reviews"][first] = []
        self.data["reviews"][second][0]["decision"] = "ambiguous"
        report = self.assess()
        row = report["by_track"]["compounds"]
        self.assertEqual((row["cases"], row["excluded_cases"], row["supported_cases"]), (2, 2, 0))
        self.assertGreaterEqual(sum(row["exclusion_reasons"].values()), 3)
        self.assertEqual(row["decision_conflicts"], 1)
        self.assertEqual(row["by_outcome"]["compound_meaning"]["missing_families"], 185)
        self.assertIsNone(report["editorial"]["disagreements"])

    def test_transitive_train_collision_excludes_multiple_tracks(self):
        first, second = (self.tests[self.fixture.ids[name]] for name in ("syntax", "logic"))
        ref = next(c for c in self.data["cases"] if c["split"] == "DEV")
        ref.update(split="TRAIN", word=first["word"])
        second["document"] = first["document"]
        for decision in self.data["reviews"][second["id"]]:
            decision["task_digest"] = digest(second)
        report = self.assess()
        self.assertEqual(report["cohort_blockers"]["cross_split_component"], 1)
        for track in ("syntax", "logic"):
            self.assertEqual(report["by_track"][track]["excluded_cases"], 1)
            self.assertEqual(report["by_track"][track]["families"], 0)

    def test_known_root_requires_declared_training_observations(self):
        test = self.tests[self.fixture.ids["boundary"]]
        self.materials = {test["id"]: self.materials[test["id"]]}
        train = case("training", "TRAIN")
        self.data = manifest(train, test, root_policy=KNOWN)
        self.assertEqual(self.assess(mode="tokenizer")["by_track"]["compounds"]["supported_cases"], 0)
        self.data["cases"][0]["roots"] = test["roots"]
        self.assertEqual(self.assess(mode="tokenizer")["by_track"]["compounds"]["supported_cases"], 1)

    def test_unverified_source_loses_support_without_erasing_the_inventory(self):
        source, = self.data["sources"].values()
        self.data = manifest(*self.data["cases"], source={**source, "permission_sha256": None})
        report = self.assess()
        self.assertEqual(report["cohort_blockers"]["missing_first_party_permission"], 1)
        self.assertEqual((report["candidate_cases"], report["excluded_cases"]), (9, 9))
        for track in report["by_track"].values():
            self.assertEqual(track["exclusion_reasons"]["source_unverified"], track["cases"])
            self.assertEqual(track["supported_cases"], 0)

    def test_manifest_review_and_material_drift_are_redacted(self):
        candidate = batch(self.data, self.materials)
        for key in ("policy_sha256", "expected_sha256"):
            self.reject(study.assess, replace(candidate, **{key: digest("PRIVATE")}))
        self.reject(study.assess, replace(candidate, materials={}))
        key = self.fixture.ids["reading"]
        self.data["reviews"][key][0]["task_digest"] = digest("PRIVATE")
        self.reject(self.assess)
        self.data["reviews"][key] = []
        self.materials[key]["gold"] = b"PRIVATE"
        self.reject(self.assess)

    def test_locked_returns_bind_the_actual_disagreement_and_exclude_replays(self):
        blank = deepcopy(self.data)
        blank["reviews"] = {k: [] for k in self.tests}
        pending = batch(blank, self.materials)
        reviewers = tuple(digest(s) for s in ("reviewer-one", "reviewer-two"))
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve() / "PRIVATE"
            prepared = editorial.prepare(directory, cohort_raw=pending.cohort_raw,
                                         expected_sha256=pending.expected_sha256,
                                         policy_sha256=pending.policy_sha256,
                                         materials=self.materials, reviewers=reviewers)
            refs = controls(self.fixture)
            paths, pins = [], []
            for slot in (1, 2):
                form = packet(directory / f"granskare-{slot}.html")
                ret = response(form, refs)
                if slot == 2:
                    item, = [item for item in form["items"]
                             if refs[item["text"]][0] == self.fixture.ids["reading"]]
                    answer, = [a for a in ret["answers"] if a["id"] == item["id"]]
                    answer.update(decision="uncertain", reason="PRIVATE reviewer reason")
                path = directory / f"PRIVATE-{slot}.json"
                path.write_bytes(canonical_json(ret))
                paths.append(path)
                pins.append(digest(ret))
            review = study.ReviewBatch(pending, directory, prepared["control_sha256"], tuple(paths),
                                       tuple(pins), reviewers)
            report = self.assess(reviews=(review,))
            result = report["editorial"]
            self.assertEqual((result["cases_with_returns"], result["decisions"]), (9, 14))
            self.assertEqual((result["agreement"], result["disagreements"]), (13, 1))
            self.assertEqual(report["by_track"]["reading"]["decision_conflicts"], 0)
            self.reject(self.assess, reviews=(review, review))
            stale = replace(review, return_sha256=tuple(reversed(pins)))
            self.reject(self.assess, reviews=(stale,))
            key = self.fixture.ids["reading"]
            original = self.data["reviews"][key]
            self.data["reviews"][key] = original[:1]
            self.assertEqual(self.assess(reviews=(review,))["editorial"]["cases_with_returns"], 9)
            foreign = {**original[0], "reviewer": digest("PRIVATE substitute")}
            for wrong in ([foreign], [foreign, original[1]]):
                self.data["reviews"][key] = wrong
                self.reject(self.assess, reviews=(review,))
            # A reassigned contrast changes the task even if the visible text is unchanged.
            self.tests[key]["contrast"] = digest("another")
            self.data["reviews"][key] = []
            self.reject(self.assess, reviews=(review,))

    def test_full_known_root_support_does_not_confer_test_admission(self):
        rows = []
        self.materials = {}
        for stratum in ("compound", "derivation", "stem", "meaning"):
            for i in range(185):
                name = stratum + chr(97 + i // 26) + chr(97 + i % 26)
                train, target = case("train-" + name, "TRAIN"), case(name)
                target["roots"] = train["roots"]
                if stratum == "meaning":
                    items = [{"text": name + " " + suffix, "focus": [name], "probe": "Prov"}
                             for suffix in ("ett", "två")]
                    inputs = {"original": {"items": items}, "swapped": {"items": items[::-1]}}
                    rubric, gold = {"kind": "compound_meaning"}, {"answers": [True, False]}
                else:
                    inputs = {"original": {"word": name}}
                    rubric = {"kind": "boundary", "stratum": stratum}
                    gold = {"references": [[]] if stratum == "stem" else [[[1, 1]]]}
                target.update(inputs={k: digest(v) for k, v in inputs.items()},
                              rubric_sha256=digest(rubric), gold_sha256=digest(gold))
                self.materials[target["id"]] = dict(inputs={k: canonical_json(v) for k, v in inputs.items()},
                                                     rubric=canonical_json(rubric), gold=canonical_json(gold))
                rows.extend((train, target))
        self.data = manifest(*rows, root_policy=KNOWN)
        self.data["policy"] = study.design("tokenizer", root_policy=KNOWN)["policy"]
        report = self.assess(mode="tokenizer")
        self.assertFalse(report["cohort_blockers"])
        self.assertEqual(report["status"], "STRUCTURE_ONLY")
        track = report["by_track"]["compounds"]
        self.assertEqual((track["cases"], track["supported_cases"], track["families"]), (740, 740, 740))
        self.assertEqual(len(track["by_outcome"]), 4)
        for cell in track["by_outcome"].values():
            self.assertEqual((cell["families"], cell["missing_families"]), (185, 0))

        # A weaker historic cap cannot hide an oversized TRAIN-only component.
        self.data["policy"]["max_component_cases"] = 13
        for train in self.data["cases"][:26:2]:
            train["source_family"] = digest("common training source")
        oversized = self.assess(mode="tokenizer")
        self.assertEqual(oversized["largest_component_cases"], 13)
        self.assertFalse(oversized["cohort_blockers"])
        self.assertEqual(oversized["status"], "BLOCKED")
