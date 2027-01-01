"""Known leaks, a matched control, and independent source-pair judgments."""

from dataclasses import replace
from hashlib import sha256
import json
import unittest

from benchmarks.decision_replay.cues import Example, Exposure, audit, check_split, pilot_audit
from benchmarks.decision_replay.packets import _oracle
from benchmarks.decision_replay.pilot_pairs import pairs
from benchmarks.decision_replay.shortcuts import caller, predict, RULES
from benchmarks.harness.identity import canonical_json


class CueTests(unittest.TestCase):
    def test_independent_minimum_support_and_actions(self):
        # A separate reader received 48 shuffled visible A/C packets without
        # any intended answer, case name, cell, pair membership or rule.
        lines = []
        for pair in pairs():
            for cell in "AC":
                for i, (case, packet) in enumerate(zip((pair.left, pair.right),
                                                       pair.presentations(cell), strict=True)):
                    answer = _oracle(case, packet)["configuration"]["expected"]
                    lines.append(f"{pair.name} {i} {cell} {answer['decision']} "
                                 f"{' '.join(answer['citations'])}\n")
        self.assertEqual(sha256("".join(sorted(lines)).encode()).hexdigest(),
                         "597b4ad1d364f563d6745f8ba15566959d691fa6f91da67262cf03d91baa2836")

    def test_known_layout_and_exposure_cues(self):
        report = pilot_audit()
        self.assertEqual(report["public_as_confirmation"]["flagged"], 12)
        for group, n in (("original", 24), ("with_variants", 48)):
            audit_result = report[group]
            self.assertEqual(len(audit_result["by_source"]), 2)
            coverage = audit_result["overall"]["coverage"]
            self.assertEqual(coverage["units"], 12)
            self.assertEqual(coverage["features"]["focal_client_rows"]["held_out_correct"], n)
            self.assertEqual(coverage["features"]["majority"]["held_out_correct"], n // 2)
            self.assertEqual(coverage["features"]["ids"]["previously_seen_feature"], 0)
        self.assertEqual(set(report["layout_checks"]), set(RULES))
        for checked in report["layout_checks"].values():
            self.assertEqual(checked, dict.fromkeys(("flat", "order", "source", "aligned"), 96))

    def test_same_file_and_tag_decoy_removes_count_cue(self):
        leaky, balanced = [], []
        for pair in pairs()[:2]:
            for cell in "AC":
                prompt = pair.presentations(cell)[0].prompt
                item = Example(pair.name, "one", prompt, "known" if cell == "C" else "request", cell == "C")
                leaky.append(item)
                if cell == "A":
                    head, *rows = [json.loads(s) for s in prompt.splitlines()]
                    # Replace the catalog line with a non-decisive alias assignment
                    # from the real prefix. Same count and file as a full packet.
                    row = next(r for r in rows if r["path"] == "catalog.py")
                    row.update(path="client.py", line=2, text="slot_0 = " + ("rows" if pair.name == "H3" else "gate"))
                    prompt = b"".join(map(canonical_json, (head, *rows))).decode()
                    self.assertNotEqual(predict(prompt, RULES["paths"], caller)["decision"], "insufficient")
                balanced.append(replace(item, prompt=prompt))
        before, after = [audit(items)["overall"]["coverage"]["features"] for items in (leaky, balanced)]
        self.assertEqual(before["focal_client_rows"]["held_out_correct"], 4)
        self.assertEqual(after["focal_client_rows"]["held_out_correct"], 2)
        self.assertEqual(after["late_client"]["held_out_correct"], 4)

    def test_splits_and_no_training_rows(self):
        r = Exposure("a", "m", "edit", frozenset("abcd"), True)
        fresh = Exposure("b", "n", "change", frozenset("xy"), False)
        result = check_split([r], [fresh, replace(fresh, module="p", unit="c", change="z",
                                                  excerpts=frozenset("abcde"), public=None), fresh])
        self.assertEqual(result["reasons_by_position"], [
            [], ["near_duplicate", "unknown_provenance"], ["near_duplicate", "same_edit", "same_module"]])
        packet = pairs()[0].presentations("C")[0]
        values = audit([Example("one", "s", packet.prompt, "direct", True)])
        self.assertIsNone(values["overall"]["coverage"]["features"]["majority"]["held_out_correct"])
        self.assertNotIn("client.py", json.dumps(values))
