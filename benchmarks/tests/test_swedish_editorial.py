"""Rehearse private Swedish editing with fictional cases and synthetic returns."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.linguistic_meaning import editorial
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture
from benchmarks.tests.test_linguistic_cohort import publisher
from benchmarks.tests.test_swedish_dev_review import packet, synthetic_return


def controls(fixture):
    """Translate the test-only answers into the public form helper's notation."""
    refs = {}
    for case_id, record in fixture.materials.items():
        original = json.loads(record["inputs"]["original"])
        key = json.loads(record["gold"])
        if "word" in original:
            refs[original["word"]] = (case_id, 1, ["snö|koja", "snö|koj|a"])
        elif "options" in original:
            choice = key["choice_id"]
            answer = original["options"]["ab".index(choice)] if choice else None
            refs[original["text"]] = (case_id, 1, answer)
        else:
            for n, item in enumerate(original["items"]):
                refs[item["text"]] = (case_id, n + 1, key["answers"][n])
    return refs


def response(form, refs):
    ret = synthetic_return(form, refs)
    ret["schema"] = "evalshot.sv-editorial-return.v1"
    for answer in ret["answers"]:
        value = answer["decision"]
        if isinstance(value, dict):
            answer["decision"] = {k: "insufficient" if v == "uncertain" else v for k, v in value.items()}
        elif value == "uncertain":
            answer["decision"] = "insufficient"
    return ret


class PrivateEditorialTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.directory = self.root / "PRIVATE_SESSION"
        self.f = HiddenFixture()
        self.rows = {c["id"]: c for c in self.f.cohort["cases"] if c["split"] == "TEST"}
        self.f.cohort["reviews"] = {key: [] for key in self.rows}
        boundary = self.f.ids["boundary"]
        gold = {"references": [[[3, 4]], [[3, 4], [6, 7]]]}
        self.f.materials[boundary]["gold"] = canonical_json(gold)
        self.rows[boundary]["gold_sha256"] = digest(gold)
        self.reviewers = (digest("editor-1"), digest("editor-2"))
        self.prepared = editorial.prepare(self.directory, **self.options())
        self.paths = tuple(self.directory / f"granskare-{n}.html" for n in (1, 2))
        self.refs = controls(self.f)
        self.forms = [packet(p) for p in self.paths]
        self.returns = [response(form, self.refs) for form in self.forms]
        self.files = tuple(self.root / f"PRIVATE_RETURN_{n}.json" for n in (1, 2))

    def options(self):
        return dict(cohort_raw=canonical_json(self.f.cohort), expected_sha256=digest(self.f.cohort),
                    policy_sha256=digest(self.f.cohort["policy"]), materials=self.f.materials,
                    reviewers=self.reviewers)

    def compare(self, **edits):
        for path, data in zip(self.files, self.returns):
            path.write_bytes(canonical_json(data))
        options = dict(self.options(), returns=self.files, control_sha256=self.prepared["control_sha256"],
                       return_sha256=tuple(digest(data) for data in self.returns))
        return editorial.reconcile(self.directory, **{**options, **edits})

    def reject(self, operation, *args, **kwargs):
        with self.assertRaises(ValueError) as error:
            operation(*args, **kwargs)
        self.assertNotIn("PRIVATE", str(error.exception))

    def answer(self, slot, name, n=1):
        identifier = next(i["id"] for i in self.forms[slot - 1]["items"]
                          if self.refs[i["text"]][:2] == (self.f.ids[name], n))
        return next(a for a in self.returns[slot - 1]["answers"] if a["id"] == identifier)

    def test_self_contained_packets_hide_keys_and_separate_siblings(self):
        self.assertEqual((self.prepared["items"], self.prepared["decisions"]), (12, 14))
        self.assertEqual(self.prepared["campaign_qualification"], "UNQUALIFIED")
        self.assertEqual(self.prepared["public_screen"]["candidate_units"], 12)
        self.assertEqual(self.prepared["audit"]["blocker_counts"], {"missing_reviews": 9})
        self.assertFalse(self.prepared["test_admitted"])
        self.assertFalse(self.directory.stat().st_mode & 0o077)
        by_text = []
        for form, path in zip(self.forms, self.paths):
            self.assertFalse(path.stat().st_mode & 0o077)
            self.assertEqual(form["schema"], "evalshot.sv-editorial-packet.v1")
            html = path.read_text(encoding="utf-8")
            for pin in (*self.rows, *self.reviewers, *self.f.cohort["sources"], digest(self.f.cohort)):
                self.assertNotIn(pin, html)
            groups = []
            for item in form["items"]:
                self.assertLessEqual(item.keys(), {"id", "kind", "text", "options", "focus",
                                                   "occurrence", "probe"})
                group = self.refs[item["text"]][0]
                self.assertNotIn(group, groups[-4:])
                groups.append(group)
            by_text.append({item["text"]: item for item in form["items"]})
            self.assertEqual(by_text[-1].keys(), self.refs.keys())
        first, second = by_text
        self.assertTrue({i["id"] for i in first.values()}.isdisjoint(i["id"] for i in second.values()))
        for text, item in first.items():
            if item["kind"] == "choice":
                self.assertEqual(item["options"], second[text]["options"][::-1])

    def test_passage_is_data_and_retains_exposure_blockers(self):
        key = self.f.ids["logic"]
        row = self.rows[key]
        row["exposure"] = "viewed"
        text = "PRIVATE </script><script>unexpected()</script>"
        for arm, raw in self.f.materials[key]["inputs"].items():
            changed = {**json.loads(raw), "text": text}
            self.f.materials[key]["inputs"][arm] = canonical_json(changed)
            row["inputs"][arm] = digest(changed)
        folder = self.root / "escaped"
        report = editorial.prepare(folder, **self.options())
        self.assertEqual(report["audit"]["blocker_counts"]["prior_or_unknown_exposure"], 1)
        self.assertNotIn("PRIVATE", json.dumps(report))
        page = folder / "granskare-1.html"
        self.assertNotIn(text, page.read_text(encoding="utf-8"))
        self.assertIn(text, {i["text"] for i in packet(page)["items"]})

    def test_batch_requires_feasible_spacing_and_counts_items_instead_of_cases(self):
        folder = self.root / "blocked"
        for row in self.rows.values():
            row["contrast"] = digest("shared contrast")
        self.reject(editorial.prepare, folder, **self.options())
        for row in self.rows.values():
            row["contrast"] = digest([row["id"], "contrast"])
        key = self.f.ids["synonym"]
        # 36 cases and 66 items. Each extra substitution contributes two contexts.
        for n in range(27):
            new = digest(["clone", n])
            self.f.cohort["cases"].append({**self.rows[key], "id": new, "contrast": digest(n)})
            self.f.cohort["reviews"][new] = []
            self.f.materials[new] = self.f.materials[key]
        self.reject(editorial.prepare, folder, **self.options())
        self.assertFalse(folder.exists())

    def test_reversed_choices_boundary_sets_and_explicit_nulls_can_agree(self):
        before = deepcopy(self.options())
        report = self.compare()
        self.assertEqual((report["items"], report["decisions"], report["agreement"]), (12, 14, 14))
        self.assertEqual(report["queue"], [])
        self.assertCountEqual([row["task_digest"] for row in report["bindings"]],
                              [digest(c) for c in self.rows.values()])
        self.assertFalse(report["gold_adjudicated"])
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertEqual(self.options(), before)
        self.answer(1, "boundary")["reason"] = "PRIVATE_NEW_REASON"
        changed = self.compare()
        changed_rows = [a["task_digest"] for a, b in zip(report["bindings"], changed["bindings"])
                        if a["answers_sha256"] != b["answers_sha256"]]
        self.assertEqual(changed_rows, [digest(self.rows[self.f.ids["boundary"]])])
        self.assertNotIn("PRIVATE", json.dumps(changed))

    def test_uncertainty_disagreement_and_provisional_key_drift_need_an_editor(self):
        for slot in (1, 2):
            self.answer(slot, "reference")["decision"] = "uncertain"
            self.answer(slot, "compound_meaning")["decision"] = "no"
        self.answer(1, "boundary")["decision"] = "snö|koja"
        self.answer(1, "synonym", 2)["decision"]["meaning"] = "yes"
        self.answer(2, "logic")["flag"] = True
        report = self.compare()
        self.assertEqual(report["agreement"], 12)
        queue = {entry["case_id"]: entry for entry in report["queue"]}
        self.assertEqual(len(queue), 5)
        self.assertIn("unresolved", queue[self.f.ids["reference"]]["issues"])
        self.assertIn("differs_from_provisional", queue[self.f.ids["compound_meaning"]]["issues"])
        self.assertIn("editorial_flag", queue[self.f.ids["logic"]]["issues"])
        self.assertEqual(queue[self.f.ids["synonym"]]["axis"], "meaning")
        self.assertIn("disagreement", queue[self.f.ids["boundary"]]["issues"])
        self.assertNotIn("PRIVATE", json.dumps(report))

    def test_reject_existing_reviews_publisher_sources_and_nonindependent_slots(self):
        destination = self.root / "PRIVATE_REJECTED"
        row = self.rows[self.f.ids["reading"]]
        for reviewers in (self.reviewers[:1] * 2, (row["author"], self.reviewers[1])):
            self.reject(editorial.prepare, destination, **{**self.options(), "reviewers": reviewers})
        with patch.dict(self.f.cohort["reviews"], {row["id"]: HiddenFixture().cohort["reviews"][row["id"]]}):
            self.reject(editorial.prepare, destination, **self.options())
        source = publisher("swefn-2.0")
        self.f.cohort["sources"][digest(source)] = source
        row["source"] = digest(source)
        self.reject(editorial.prepare, destination, **self.options())
        self.assertFalse(destination.exists())

    def test_no_overwrites_repository_writes_or_symlink_destinations(self):
        original = self.paths[0].read_bytes()
        self.reject(editorial.prepare, self.directory, **self.options())
        self.assertEqual(self.paths[0].read_bytes(), original)
        repo = self.root / "PRIVATE_REPO"
        (repo / ".git").mkdir(parents=True)
        link = self.root / "PRIVATE_ALIAS"
        link.symlink_to(self.directory, target_is_directory=True)
        for folder in (repo, link):
            self.reject(editorial.prepare, folder / "forms", **self.options())
            self.assertFalse((folder / "forms").exists())

    def test_missing_stale_or_altered_inventory_rejected(self):
        for field in ("policy_sha256", "expected_sha256"):
            self.reject(self.compare, **{field: digest("different")})
        partial = self.f.materials.copy()
        del partial[self.f.ids["reading"]]
        self.reject(self.compare, materials=partial)
        for field in ("gold", "rubric", "inputs"):
            with patch.dict(self.f.materials[self.f.ids["syntax"]], {field: b"PRIVATE_ALTERATION"}):
                self.reject(self.compare)
        self.rows[self.f.ids["syntax"]]["exposure"] = "viewed"
        self.reject(self.compare)  # Even a repinned manifest cannot reuse these packets.

    def test_no_replay_with_another_assignment_or_altered_evidence(self):
        self.reject(self.compare, reviewers=self.reviewers[::-1])
        self.reject(self.compare, control_sha256=digest("invalid"))
        pins = tuple(digest(data) for data in self.returns)
        self.reject(self.compare, returns=self.files[::-1], return_sha256=pins[::-1])
        self.answer(1, "reference")["reason"] = "PRIVATE_REPLACEMENT"
        self.reject(self.compare, return_sha256=pins)
        for file in (*self.paths, self.directory / "control.json"):
            raw = file.read_bytes()
            file.write_bytes(raw + b" ")
            self.reject(self.compare)
            file.write_bytes(raw)

    def test_invisible_task_revision_changes_packet_even_with_repeated_nonce(self):
        key = self.f.ids["boundary"]
        rows = self.rows[key]
        with patch.object(editorial.secrets, "token_bytes", return_value=b"x" * 32):
            first = self.root / "one"
            second = self.root / "two"
            editorial.prepare(first, **self.options())
            rule = {"kind": "boundary", "stratum": "derivation"}
            self.f.materials[key]["rubric"] = canonical_json(rule)
            rows["rubric_sha256"] = digest(rule)
            editorial.prepare(second, **self.options())
        for path in self.paths:
            a, b = packet(first / path.name), packet(second / path.name)
            self.assertNotEqual(a["packet_sha256"], b["packet_sha256"])
            self.assertCountEqual([i["text"] for i in a["items"]], [i["text"] for i in b["items"]])

    def test_reject_dev_draft_incomplete_duplicate_and_malformed_returns(self):
        first = self.returns[0]
        answers = first["answers"]
        for edit in ({"schema": "evalshot.sv-review-return.v1"}, {"complete": False},
                     {"answers": answers[:-1]}, {"answers": answers[:-1] + answers[:1]},
                     {"packet_sha256": digest("wrong packet")}, {"PRIVATE_BAD": "PRIVATE_VALUE"}):
            with patch.dict(first, edit):
                self.reject(self.compare)
        for edit in ({"reading": ""}, {"reason": ""}, {"decision": "PRIVATE_VALUE"}):
            with patch.dict(self.answer(1, "syntax"), edit):
                self.reject(self.compare)
        self.answer(1, "boundary")["decision"] = "snö|koja\nPRIVATE"
        self.reject(self.compare)
