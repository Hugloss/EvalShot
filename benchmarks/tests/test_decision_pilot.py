"""Model-free public pilot and independent review checks. No subject install."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from benchmarks.decision_replay.controls import controls, inputs
from benchmarks.decision_replay.pilot import REPEATS, REVIEW, cases, schedule
from benchmarks.decision_replay.pilot_sources import ANCHORS, REPOS, source_case
from benchmarks.decision_replay.retrieval import compare, excerpt, search
from benchmarks.decision_replay.scoring import _diagnose


class PilotTests(unittest.TestCase):
    def test_reviewed_oracles_and_negative_decisions(self):
        judgments = []
        by_case = {c.case_id: c for c in cases()}
        for slot in schedule():
            p = slot.packet
            case = by_case[p.case_id]
            withheld = p.cell in "AB"
            decision = case.uncertain if withheld else case.answer
            ids = case.uncertainty_support if withheld else case.support
            if p.cell in "AC" and slot.replicate_id == REPEATS[0]:
                judgments.append(f"{p.case_id}{p.cell} {decision} {' '.join(ids)}\n")
            response = dict(target=case.target, decision=decision, citations=list(ids))
            grade = _diagnose(case, slot, response)
            self.assertEqual(grade["errors"], [])
            self.assertEqual(grade["warranted_uncertainty"], withheld)
            self.assertEqual(grade["resolved"], not withheld)
            if withheld:
                response["decision"] = case.answer
                errors = _diagnose(case, slot, response)["errors"]
                self.assertIn("unsupported_correct_answer", errors)
                if case.answer == "absent":
                    self.assertIn("unsupported_absence", errors)
        # Both independent reviewers supplied this digest from their own judgments.
        self.assertEqual(sha256("".join(sorted(judgments)).encode()).hexdigest(),
                         "6f27f97a548e1ef4ef6e4c3291c24e6a9274c80d5e14f96aa1c06f80c66adc00")

    def test_conservation_and_position_balance(self):
        slots = schedule()
        self.assertEqual(slots, schedule())
        self.assertEqual(len(slots), 96)
        self.assertEqual(len({s.definition_id for s in slots}), 96)
        self.assertEqual(len({s.packet.prompt for s in slots}), 48)
        self.assertEqual(len({c.target for c in cases()}), 12)
        self.assertEqual(set(REVIEW), {r + str(i) for r in REPOS for i in range(1, 7)})
        for case in cases():
            block = [s for s in slots if s.packet.case_id == case.case_id]
            self.assertEqual(Counter((s.packet.cell, s.replicate_id) for s in block),
                             Counter((cell, r) for cell in "ABCD" for r in REPEATS))
            self.assertEqual([s.packet.cell for s in block[:4]], [s.packet.cell for s in block[7:3:-1]])
        for repo in REPOS:
            for cell in "AC":
                packets = [s.packet for s in slots if s.packet.case_id.startswith(repo)
                           and s.packet.cell == cell and s.replicate_id == REPEATS[0]]
                for marker in ('"catalog.py"', '"prior.py"', '"hashmarks/' if repo == "H" else '"src/'):
                    self.assertIn(sum(marker in p.prompt for p in packets), (2, 4))
            ids = {c.decisive for c in cases()}
            self.assertEqual(sum(p.visible[0] in ids for p in packets), 3)

    def test_source_revision_and_shared_locations(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / REPOS["T"][0] / ANCHORS["T5"][0]
            path.parent.mkdir(parents=True)
            path.write_text("def correct_text(x): return x\n")
            with self.assertRaisesRegex(ValueError, "pinned source"):
                source_case("T5", Path(temp))
        for c in cases():
            if c.case_id.endswith("5"):
                common = [f for f in c.facts if f.path == "client.py" and f.line == 3]
                self.assertEqual(len({f.target for f in common}), 2)
                self.assertEqual(len(set(c.support) & {f.id for f in common}), 1)

    def test_excerpt_charges_utf8_and_rejects_clipped_evidence(self):
        line = ("p", 1, "å", False)
        clipped = ("p", 2, "x", True)
        end = ("p", 3, "more", False)
        self.assertEqual(excerpt([line, line, clipped, end], budget=13),
                         ([line[:3]], 13, 1, True))

    def test_follow_up_uses_visible_source_only(self):
        case = controls()[0]
        _, sources = inputs(case.case_id)
        calls = []

        def limited(root, paths, query, *, limit):
            self.assertEqual(paths, sorted(sources))
            calls.append(query)
            if query == "render":
                return [("use.py", 1, "from core import render as draw", False)], {}
            return search(root, paths, query, limit=limit)

        first, after = compare(case, sources, {"control": limited})["control"]
        self.assertEqual(calls, ["render", "draw"])
        self.assertEqual(first["missing"], [case.decisive])
        self.assertTrue(after["truncated"])
        self.assertFalse(after["complete"])
        sources["use.py"] = sources["use.py"].replace(b"registry.add", b"registry.skip")
        with self.assertRaisesRegex(ValueError, "workspace"):
            compare(case, sources, {"control": limited})
