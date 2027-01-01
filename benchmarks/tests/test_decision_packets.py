"""Blinding, balanced assignments and tamper checks. No model is contacted."""

from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.adapters.completion import request_binding
from benchmarks.decision_replay.controls import controls
from benchmarks.decision_replay.manifest import resolve_case
from benchmarks.decision_replay.packets import packets, verify_replay, write_replay
from benchmarks.harness.identity import digest
from benchmarks.harness.suite import load_suite
from benchmarks.tests.test_decision_manifest import inventory_case


def prepare(root, cases, repeats=(13, 29)):
    model = dict(model="offline/demo", weights_sha256="1"*64, temperature=0, max_tokens=96,
                 provider=dict(host_build_sha256="3"*64, runtime_sha256="2"*64))
    repo = dict(url="urn:offline", commit="4"*40, tree="5"*40)
    pin = write_replay(root, cases, model=model, repository=repo,
                       replicate_ids=repeats, timeout_seconds=30)
    return load_suite(root), pin


class PacketTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cases = controls()

    def test_exact_presentation_and_coverage_contrasts(self):
        for index, case in enumerate(self.cases):
            cells = packets(case, last=bool(index))
            self.assertEqual(len({p.prompt for p in cells}), 4)
            self.assertEqual(len({p.prompt.splitlines()[0] for p in cells}), 1)
            for x, y in ((0, 1), (2, 3)):
                a, b = cells[x], cells[y]
                self.assertEqual(Counter(a.prompt.splitlines()), Counter(b.prompt.splitlines()))
                self.assertEqual(a.summary()["bytes"], b.summary()["bytes"])
                targets = [json.loads(row)["target"] for row in b.prompt.splitlines()[1:]]
                self.assertEqual(sum(l != r for l, r in zip(targets, targets[1:])), 1)
            for x, y in ((0, 2), (1, 3)):
                a, b = cells[x], cells[y]
                changed = [(u, v) for u, v in zip(a.visible, b.visible, strict=True) if u != v]
                self.assertEqual(changed, [(case.substitute, case.decisive)])
                self.assertEqual(b.visible[-1 if index else 0], case.decisive)
                self.assertNotIn(case.decisive, a.prompt)
                self.assertNotIn("def demo(", a.prompt)
                self.assertIn("def demo(", b.prompt)

    def test_flat_splits_focal_group_even_when_distractors_are_unsorted(self):
        case = self.cases[0]
        first, second, third, fourth, decisive, other = case.facts
        # Both distractor groups are contiguous, but in reverse alphabetic order.
        case = replace(case, facts=(first, third, replace(second, target="z"),
                                    replace(fourth, target="a"), decisive, other))
        for last in (False, True):
            for packet in packets(case, last=last):
                rows = [json.loads(row) for row in packet.prompt.splitlines()[1:]]
                adjacent = rows[-2 if last else 1]
                self.assertEqual(adjacent["target"] == case.target, packet.cell in "BD")

    def test_native_loader_freeze_replay_and_transport(self):
        suite, pin = prepare(self.root / "one", self.cases)
        other, rebuilt = prepare(self.root / "two", self.cases)
        self.assertEqual(pin, rebuilt)
        rows = verify_replay(suite, self.cases, expected_digest=pin)
        self.assertEqual(rows, verify_replay(other, self.cases, expected_digest=pin))
        self.assertEqual(len({r.definition_id for r in rows}), 16)
        for start in (0, 8):
            cells = [r.packet.cell for r in rows[start:start+8]]
            self.assertEqual(cells[:4], cells[4:][::-1])
            self.assertEqual(set(cells[:4]), set("ABCD"))
        config = suite.agents["reader"]["configuration"]
        for row in rows:
            p = row.packet
            task = suite.tasks[p.task_id]
            _, raw = request_binding(config, config["instruction"], task["prompt"])
            self.assertEqual(json.loads(raw)["messages"][-1]["content"], p.prompt)
            for hidden in (p.task_id, '"case_id"', '"cell"', "Hashmarks", "expected-json", "substitute"):
                self.assertNotIn(hidden, raw.decode())
            self.assertEqual(task["budgets"]["max_tool_calls"], 0)

    def test_edited_suite_or_source_cannot_pass_freeze(self):
        suite, pin = prepare(self.root / "replay", self.cases)
        for edit in (
            lambda s, t: t.update(prompt=t["prompt"] + " more"),
            lambda s, t: t["oracle"]["configuration"]["expected"].update(decision="direct"),
            lambda s, t: t["repository"].update(commit="a"*40),
            lambda s, t: s.agents["reader"]["configuration"].update(temperature=1),
            lambda s, t: s.experiment["execution_order"].pop(),
            lambda s, t: s.experiment["execution_order"].reverse(),
            lambda s, t: s.experiment["execution_order"].__setitem__(1, s.experiment["execution_order"][0]),
            lambda s, t: s.experiment["tasks"].pop(),
        ):
            changed = deepcopy(suite)
            edit(changed, changed.tasks[changed.experiment["tasks"][0]])
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                verify_replay(changed, self.cases, expected_digest=pin)
        late, easy = self.cases
        with self.assertRaises(ValueError):
            verify_replay(suite, (replace(late, revision="changed"), easy), expected_digest=pin)

    def test_bad_grid_and_other_subject(self):
        for repeats in ((1,), (1, 1), (1, True), (2, -2)):
            with self.assertRaises(ValueError):
                prepare(self.root / "bad", self.cases, repeats)
        with self.assertRaises(ValueError):
            prepare(self.root / "dup", (self.cases[0],)*2)
        m, sources = inventory_case()
        case = resolve_case(m, sources, expected_digest=digest(m))
        other, pin = prepare(self.root / "inventory", (case,))
        self.assertEqual(len(verify_replay(other, (case,), expected_digest=pin)), 8)
        with self.assertRaisesRegex(ValueError, "distinct group"):
            packets(replace(case, facts=tuple(f for f in case.facts if f.target == case.target)),
                    last=False)
