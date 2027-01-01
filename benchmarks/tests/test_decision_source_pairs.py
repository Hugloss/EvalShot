"""Public offline tests. No sampled model, tool or host evidence."""

from dataclasses import replace
from hashlib import sha256
import json
import unittest

from benchmarks.decision_replay.manifest import resolve_case
from benchmarks.decision_replay.pilot_pairs import pairs
from benchmarks.decision_replay.shortcuts import caller, pilot_report, predict, project, RULES
from benchmarks.decision_replay.source_pairs import SourcePair, compare, comparison
from benchmarks.harness.identity import digest
from benchmarks.tests.test_decision_manifest import inventory_case


def response(prompt):
    """A small independent scripted reader for these public one-line examples only."""
    header, *facts = map(json.loads, prompt.splitlines())
    paths = ["client.py"]
    if "replaced" in header["actions"]:
        paths.append("prior.py")
    rows = [r for r in facts if r["target"] == header["target"] and r["path"] in paths]
    bodies = {r["path"]: r["text"] for r in rows if r["text"].startswith("def ")}
    actions = [r["text"] for r in rows if not r["text"].startswith("def ")]
    current = bodies.get("client.py", "")
    if len(bodies) != len(paths) or len(actions) != len(paths):
        decision = "insufficient"
    elif "registry." in current:
        decision = "registration"
    elif "prior.py" in bodies and bodies["prior.py"].split("(")[0] != current.split("(")[0]:
        decision = "replaced"
    elif current.startswith(("def scan(coords,", "def detect(", "def plot(")):
        decision = "absent"
    elif current.endswith(("return repair", "return proof, spare")):
        decision = "reference"
    else:
        decision = "direct"
    return dict(target=header["target"], decision=decision, citations=sorted(r["id"] for r in rows))


class ShortcutTests(unittest.TestCase):
    def test_strict_control_denominators(self):
        results = pilot_report()
        self.assertEqual(results["model_calls"], 0)
        for key, passes in (("paths", 68), ("paths_and_lines", 76)):
            result = results["controls"][key]
            self.assertEqual(result["total"], dict(assignments=96, strict=passes,
                                                   citations=96, sufficiency=96))
            self.assertEqual(result["distinct"], dict(assignments=48, strict=passes // 2,
                                                      citations=48, sufficiency=48))
            for wrong in ("absent", "reference"):
                self.assertEqual(result["groups"]["expected"][wrong]["strict"], 0)
            self.assertEqual(result["groups"]["coverage"]["withheld"]["strict"], 48)

    def test_fields_and_opaque_ids(self):
        packet = pairs()[0].presentations("C")[0]
        for field in ("text", "question", "expected", "cell", "id"):
            with self.assertRaises(ValueError):
                project(packet.prompt, (field,))
        view, ids = project(packet.prompt, ("path",))
        self.assertEqual(set(view), {"rows", "actions", "target"})
        self.assertTrue(all(set(r) == {"path"} for r in view["rows"]))
        self.assertEqual(ids, packet.visible)
        with self.assertRaises(ValueError):
            predict(packet.prompt, (), lambda v: ("direct", [-1]))


class SourcePairTests(unittest.TestCase):
    def test_frozen_edits_and_citation_sets(self):
        checks = pairs()
        self.assertEqual((len(checks), sum(p.change for p in checks)), (12, 6))
        for cell in "ABCD":
            result = compare(checks, cell, response)
            self.assertEqual(result["outcomes"], {"both_correct": 12})
            for pair in checks:
                a, b = pair.presentations(cell)
                for fields in RULES.values():
                    self.assertEqual(project(a.prompt, fields), project(b.prompt, fields))
                    self.assertEqual(predict(a.prompt, fields, caller), predict(b.prompt, fields, caller))
        rows = compare(checks, "C", lambda prompt: predict(prompt, RULES["paths_and_lines"], caller))["rows"]
        self.assertEqual([r["strict"] for r in rows[:4]], [[True, False]] * 4)
        self.assertEqual(sum(r["inappropriate_invariance"] for r in rows), 6)

    def test_blind_switch_and_repetition_fail_different_controls(self):
        for pair in pairs():
            left, right = [response(p.prompt) for p in pair.presentations("C")]
            repeat = comparison(pair, "C", [left, left])
            switch = comparison(pair, "C", [left, right if pair.change else
                                            {**left, "decision": "insufficient"}])
            self.assertEqual(repeat["inappropriate_invariance"], pair.change)
            self.assertEqual(switch["false_switch"], not pair.change)
            if not pair.change:
                self.assertEqual(switch["errors"][1], "unnecessary_uncertainty")
            self.assertEqual(repeat["outcome"] == "both_correct", not pair.change)
            self.assertEqual(switch["outcome"] == "both_correct", pair.change)
            self.assertEqual(comparison(pair, "C", [left, None])["outcome"], "unknown")
            bad = {**left, "decision": "insufficient"}
            self.assertEqual(comparison(pair, "C", [bad, bad])["outcome"], "stable_wrong")
            unsupported = comparison(pair, "C", [left, {**right, "citations": []}])
            self.assertEqual(unsupported["strict"], [True, False])
            self.assertEqual(unsupported["errors"][-1], "unsupported_or_malformed")

    def test_unmatched_changes(self):
        pair = pairs()[0]
        for changed in (dict(question="Another question"), dict(target="other"),
                        dict(facts=pair.right.facts[::-1]), dict(answer=pair.left.answer),
                        dict(support=()), dict(revision=pair.left.revision)):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                replace(pair, right=replace(pair.right, **changed))
        with self.assertRaises(ValueError):
            replace(pair, changed_ids=())
        with self.assertRaises(ValueError):
            compare([pair, pair], "C", response)

    def test_inventory_pair_and_distinct_projection(self):
        m, sources = inventory_case()
        left = resolve_case(m, sources, expected_digest=digest(m))
        sources["ledger"] = sources["ledger"].replace(b"sealed empty", b"sealed stocked")
        m["sources"]["ledger"] = sha256(sources["ledger"]).hexdigest()
        m.update(answer="stocked", revision="count-v2")
        right = resolve_case(m, sources, expected_digest=digest(m))
        pair = SourcePair("inventory", left, right, (left.decisive,), True, False)
        def rule(view):
            return "empty", [i for i, row in enumerate(view["rows"]) if row["path"] == "ledger"]
        read = lambda p: predict(p, ("path",), rule)
        result = compare([pair], "C", read)
        self.assertEqual(result["outcomes"], {"correct_to_wrong": 1})
        self.assertTrue(result["rows"][0]["inappropriate_invariance"])
