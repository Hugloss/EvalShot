"""Offline review CLI controls with synthetic returns, never human endorsements."""

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.harness.identity import digest
from benchmarks.linguistic_meaning import dev_review, development as lexical
from benchmarks.swedish_language import development as broad


class PacketReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.payloads = []
        self.active = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script":
            self.active = attrs.get("id") == "packet" and attrs.get("type") == "application/json"
        if tag in ("script", "iframe", "img", "link") and ("src" in attrs or "href" in attrs):
            raise AssertionError("external dependency in reviewer file")

    def handle_data(self, data):
        if self.active:
            self.payloads.append(json.loads(data))

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False


def packet(path):
    reader = PacketReader()
    reader.feed(path.read_text(encoding="utf-8"))
    reader.close()
    result, = reader.payloads
    return result


def controls():
    """Convert the frozen public key into test-only choices indexed by text."""
    refs = {}
    for row in broad._cases():
        selected = next((o["meaning"] for o in row["options"] if o["id"] == row["gold_choice"]), None)
        refs[row["text"]] = (row["id"], 1, selected)
    for row in lexical._cases():
        for index, item in enumerate(row["items"]):
            if row["task"] == "boundary":
                analyses = []
                for gaps in row["gold"]:
                    text = item["text"]
                    for codepoint, byte in reversed(gaps):
                        if len(text[:codepoint].encode("utf-8")) != byte:
                            raise AssertionError("inconsistent authored coordinates")
                        text = text[:codepoint] + "|" + text[codepoint:]
                    analyses.append(text)
                selected = analyses
            else:
                selected = row["gold"][index]
            refs[item["text"]] = (row["id"], index + 1, selected)
    return refs


def synthetic_return(form, refs):
    def choice(value):
        return "uncertain" if value is None else ("yes" if value else "no")

    answers = []
    for item in reversed(form["items"]):
        _, _, value = refs[item["text"]]
        kind = item["kind"]
        if kind == "choice":
            decision = "uncertain" if value is None else "ab"[item["options"].index(value)]
        elif kind == "boundary":
            decision = "\n".join(value if form["slot"] == 1 else reversed(value))
        elif kind == "synonym":
            decision = {"meaning": choice(value["equivalent"] if value else None),
                        "grammar": choice(value["grammatical"] if value else None)}
        else:
            decision = choice(value)
        answers.append({"id": item["id"], "reading": "PRIVATE_READING" if kind == "choice" else "",
                        "decision": decision, "reason": "PRIVATE_REASON", "flag": False})
    return {"schema": "evalshot.sv-review-return.v1", "slot": form["slot"],
            "packet_sha256": form["packet_sha256"], "complete": True, "answers": answers}


class SwedishDevelopmentReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "PRIVATE_SESSION"
        self.control = self.folder / "control.json"
        self.pin = self.prepare(self.folder)
        self.refs = controls()
        self.files = [self.folder / f"granskare-{i}.html" for i in (1, 2)]
        self.forms = [packet(path) for path in self.files]
        self.returns = [synthetic_return(form, self.refs) for form in self.forms]
        self.paths = [self.root / f"PRIVATE_RETURN_{i}.json" for i in (1, 2)]

    def invoke(self, args, expected):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = dev_review.run([str(x) for x in args])
        self.assertNotIn("PRIVATE_", out.getvalue() + err.getvalue())
        self.assertEqual(code, expected, err.getvalue())
        if expected == 2:
            self.assertEqual(out.getvalue(), "")
            return None
        return json.loads(out.getvalue())

    def prepare(self, folder):
        result = self.invoke(["prepare", "--directory", folder], 0)
        self.assertEqual(result["items"], 52)
        self.assertEqual(result["control_sha256"],
                         sha256((folder / "control.json").read_bytes()).hexdigest())
        self.assertEqual(result["reviews_received"], 0)
        return result["control_sha256"]

    def compare(self, expected=1, *, first_raw=None, **changes):
        for path, obj in zip(self.paths, self.returns):
            path.write_bytes(json.dumps(obj, ensure_ascii=False).encode())
        if first_raw is not None:
            self.paths[0].write_bytes(first_raw)
        flags = {"directory": self.folder, "control_sha256": self.pin,
                 "first": self.paths[0], "second": self.paths[1],
                 "first_reviewer": "a" * 64, "second_reviewer": "b" * 64, **changes}
        args = ["compare"]
        for name, value in flags.items():
            args.extend(["--" + name.replace("_", "-"), value])
        return self.invoke(args, expected)

    def answer(self, slot, case_id, index=1):
        item = next(i for i in self.forms[slot - 1]["items"]
                    if self.refs[i["text"]][:2] == (case_id, index))
        return next(a for a in self.returns[slot - 1]["answers"] if a["id"] == item["id"])

    def test_self_contained_distinct_packets_without_source_keys(self):
        self.assertEqual(set(self.folder.iterdir()), {self.control, *self.files})
        control = json.loads(self.control.read_bytes())
        self.assertEqual(control["forms_sha256"], [sha256(f.read_bytes()).hexdigest() for f in self.files])
        self.assertEqual(self.folder.stat().st_mode & 0o077, 0)
        for path in (self.control, *self.files):
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        by_text = []
        for slot, (form, path) in enumerate(zip(self.forms, self.files), 1):
            self.assertEqual(set(form), {"schema", "slot", "packet_sha256", "items"})
            self.assertEqual((form["schema"], form["slot"]), ("evalshot.sv-review-packet.v1", slot))
            self.assertEqual(form["packet_sha256"],
                             digest({k: v for k, v in form.items() if k != "packet_sha256"}))
            self.assertEqual(Counter(i["kind"] for i in form["items"]), {
                "boundary": 4, "compound_meaning": 6, "figurative": 6, "synonym": 6, "choice": 30})
            self.assertEqual(len({i["id"] for i in form["items"]}), 52)
            for item in form["items"]:
                self.assertLessEqual(set(item), {"id", "kind", "text", "focus",
                                                 "occurrence", "probe", "options"})
            html = path.read_text(encoding="utf-8")
            self.assertNotIn(control["nonce"], html)
            for row in (*broad._cases(), *lexical._cases()):
                self.assertNotIn(row["id"], html)
                self.assertNotIn(row["rationale"], html)
            by_text.append({i["text"]: i for i in form["items"]})
            self.assertEqual(set(by_text[-1]), set(self.refs))
        first, second = by_text
        self.assertTrue({item["id"] for item in first.values()}.isdisjoint(
            item["id"] for item in second.values()))
        self.assertNotEqual(list(first), list(second))
        for text, item in first.items():
            if item["kind"] == "choice":
                self.assertEqual(item["options"], second[text]["options"][::-1])

    def test_reversed_options_and_alternative_boundaries_agree(self):
        result = self.compare()
        self.assertEqual((result["items"], result["decisions"], result["agreement"]), (52, 58, 58))
        self.assertEqual(result["campaign_qualification"], "UNQUALIFIED")
        self.assertFalse(result["reviewer_identity_verified"])
        self.assertFalse(result["gold_adjudicated"])
        self.assertEqual(result["blindness"], "PUBLIC_NONBLIND")
        self.assertEqual(len({entry["track"] for entry in result["by_decision"]}), 8)
        self.assertEqual(result["return_sha256"], [sha256(f.read_bytes()).hexdigest() for f in self.paths])
        reassigned = self.compare(second_reviewer="c" * 64)
        self.assertNotEqual(result["review_assignment_sha256"], reassigned["review_assignment_sha256"])
        self.assertEqual(len(result["queue"]), 14)
        self.assertTrue(all("provisional_abstention" in entry["issues"] for entry in result["queue"]))
        for row in result["queue"]:
            for form, position in zip(self.forms, row["questions_by_slot"], strict=True):
                text = form["items"][position - 1]["text"]
                self.assertEqual(self.refs[text][:2], (row["case_id"], row["item"]))
        self.assertEqual(Counter(row["axis"] for row in result["queue"]),
                         {"choice": 10, "figurative": 1, "compound_meaning": 1,
                          "meaning": 1, "grammar": 1})
        for slot in (1, 2):
            self.answer(slot, "sw01-d9d12e")["decision"] = "a"
        self.assertEqual(self.compare()["agreement"], 57)

    def test_sibling_contexts_are_spaced_in_each_review(self):
        groups = {c["text"]: (c["phenomenon"], c["group"]) for c in broad._cases()}
        groups.update({i["text"]: c["id"] for c in lexical._cases() for i in c["items"]})
        for seed in range(10):
            for slot in (1, 2):
                form, _ = dev_review._packet(bytes([seed]) * 32, slot)
                order = [groups[item["text"]] for item in form["items"]]
                for i, group in enumerate(order):
                    self.assertNotIn(group, order[i + 1:i + 5])

    def test_grammar_and_meaning_have_independent_denominators(self):
        target = self.answer(2, "l2-97tw")
        for axis in ("grammar", "meaning"):
            with self.subTest(axis=axis), patch.dict(target["decision"], {axis: "no"}):
                result = self.compare()
                self.assertEqual(result["agreement"], 57)
                rows = [r for r in result["queue"] if r["case_id"] == "l2-97tw"]
                self.assertEqual([(r["item"], r["axis"]) for r in rows], [(1, axis)])

    def test_flags_ambiguity_and_unanimous_departures_reach_editor(self):
        self.answer(1, "l2-j7cp")["flag"] = True
        for slot in (1, 2):
            self.answer(slot, "l2-mn83")["decision"] = "no"
            self.answer(slot, "sw01-d71d9a")["decision"] = "both"
            self.answer(slot, "sw01-8e3840")["decision"] = "neither"
            self.answer(slot, "l2-q8rd")["decision"] = "invalid"
        result = self.compare()
        self.assertEqual(result["agreement"], 58)
        queued = {r["case_id"] for r in result["queue"]}
        self.assertTrue({"l2-j7cp", "l2-mn83", "sw01-d71d9a", "sw01-8e3840", "l2-q8rd"} <= queued)

    def test_malformed_boundaries_cannot_change_original_word(self):
        for value in ("|båthus", "båt|hus|", "båt||hus", "båt|hus\nbåt|hus", "ba\u030at|hus",
                      "bå|thus\nPRIVATE_BAD", "båt|hus\n\nbo|hus", "båt|huset", ""):
            with self.subTest(value=value), patch.dict(self.answer(1, "l2-j7cp"), decision=value):
                self.compare(2)

    def test_strict_answer_shape_choice_reading_and_independent_reasons(self):
        for key, value in (("reading", " "), ("reason", ""), ("decision", "yes"), ("flag", 1),
                           ("gold_choice", "PRIVATE_BAD"), ("id", "PRIVATE_UNKNOWN")):
            with self.subTest(key=key), patch.dict(self.answer(1, "sw01-d71d9a"), {key: value}):
                self.compare(2)
        for value in ({"meaning": "yes"}, {"grammar": True, "meaning": "no"}, "yes"):
            with patch.dict(self.answer(1, "l2-97tw"), decision=value):
                self.compare(2)

    def test_reviewer_sequence_must_bind_exactly_two_distinct_slots(self):
        baseline = self.compare()
        a, b = "a" * 64, "b" * 64
        for reviewers in ((a, a, b), (a, b, b), (a,), {a, b}, (a, None), iter([a, b])):
            with self.subTest(reviewers=reviewers), self.assertRaises(ValueError):
                dev_review.reconcile(self.folder, self.pin, self.paths, reviewers)
        self.assertEqual(
            dev_review.reconcile(self.folder, self.pin, self.paths, [a, b]), baseline
        )

    def test_complete_locked_inventory_and_slot_binding(self):
        original = self.returns[0]
        answers = original["answers"]
        for key, value in (("schema", "draft"), ("complete", False), ("complete", 1), ("slot", True),
                           ("answers", answers[:-1]), ("answers", answers + answers[:1]),
                           ("answers", answers[:-1] + answers[:1]), ("private", "PRIVATE_BAD"),
                           ("packet_sha256", "0" * 64)):
            with self.subTest(key=key), patch.dict(original, {key: value}):
                self.compare(2)
        self.compare(2, first=self.paths[1], second=self.paths[0])
        self.compare(2, second_reviewer="a" * 64)
        self.compare(2, first_reviewer="PRIVATE_BAD")
        self.compare(2, control_sha256="0" * 64)

    def test_bad_json_duplicate_keys_and_oversize_are_redacted(self):
        raw = json.dumps(self.returns[0]).encode()
        for invalid in (b"\xff", b'{"PRIVATE_BAD":', b'{"complete":false,' + raw[1:],
                        raw.replace(b'"flag":', b'"flag":true,"flag":', 1),
                        raw.ljust(1024 * 1024 + 1), b"[" * 1500):
            self.compare(2, first_raw=invalid)

    def test_session_and_source_drift(self):
        other = self.root / "another"
        pin = self.prepare(other)
        self.assertNotEqual(pin, self.pin)
        self.compare(2, directory=other, control_sha256=pin)
        for owner in (broad, lexical):
            with patch.object(owner, "SOURCE_SHA256", "0" * 64):
                self.compare(2)

    def test_control_and_html_integrity(self):
        edited = self.root / "template.html"
        edited.write_bytes(dev_review.TEMPLATE.read_bytes() + b"\n")
        with patch.object(dev_review, "TEMPLATE", edited):
            self.compare(2)
        for path in (self.control, *self.files):
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            self.compare(2)
            path.write_bytes(original)
        tampered = b'{"PRIVATE_BAD":false,' + self.control.read_bytes()[1:]
        self.control.write_bytes(tampered)
        self.compare(2, control_sha256=sha256(tampered).hexdigest())

    def test_paths_reject_existing_directory_and_symlink_components(self):
        repo = self.root / "repo"
        (repo / ".git").mkdir(parents=True)
        self.invoke(["prepare", "--directory", repo / "review"], 2)
        self.assertFalse((repo / "review").exists())
        original = self.control.read_bytes()
        self.invoke(["prepare", "--directory", self.folder], 2)
        self.assertEqual(self.control.read_bytes(), original)
        link = self.root / "alias"
        link.symlink_to(self.folder, target_is_directory=True)
        self.compare(2, directory=link)
        self.invoke(["prepare", "--directory", link / "blocked"], 2)
        self.assertFalse((link / "blocked").exists())
        link.unlink()
        link.symlink_to(self.paths[0])
        self.compare(2, first=link)
        original = self.files[0].rename(self.root / "moved")
        self.files[0].symlink_to(original)
        self.compare(2)
