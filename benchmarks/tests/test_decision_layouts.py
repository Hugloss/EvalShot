"""Lossless presentation checks using only public development packets."""

from collections import Counter
import json
import unittest

from benchmarks.adapters.completion import request_binding
from benchmarks.decision_replay.layouts import LAYOUTS, variants, verify_block, verify_layout
from benchmarks.decision_replay.manifest import resolve_case
from benchmarks.decision_replay.packets import INSTRUCTION, packets
from benchmarks.decision_replay.pilot import cases
from benchmarks.decision_replay.pilot_pairs import pairs
from benchmarks.decision_replay.shortcuts import RULES, caller, predict
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.tests.test_decision_manifest import inventory_case


def rows(prompt):
    return [json.loads(row) for row in prompt.splitlines()[1:]]


def inventory(prompt):
    return Counter(map(canonical_json, rows(prompt)))


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.base = packets(cases()[0], last=False)[2].prompt

    def test_paired_controls_retain_all_visible_data_and_no_new_answer_cue(self):
        reports = []
        for pair in pairs():
            for cell in ("A", "C"):
                base, changed = pair.presentations(cell)
                for reverse in (False, True):
                    before, after = [variants(p.prompt, reverse=reverse) for p in (base, changed)]
                    self.assertEqual(list(before), list(LAYOUTS))
                    self.assertEqual(rows(before["order"]), rows(before["aligned"]))
                    for name, rendered in before.items():
                        reports.append(verify_layout(base.prompt, rendered, name, reverse=reverse))
                        self.assertEqual(rendered.partition("\n")[0], base.prompt.partition("\n")[0])
                        self.assertEqual(inventory(rendered), inventory(base.prompt))
                        self.assertEqual(inventory(after[name]), inventory(changed.prompt))
                        handles = [r["id"] for r in rows(rendered)]
                        self.assertEqual(handles, [r["id"] for r in rows(after[name])])
                        if name != "aligned":
                            self.assertEqual(len(rendered.encode()), len(base.prompt.encode()))
                        for fields in RULES.values():
                            prediction = predict(base.prompt, fields, caller)
                            self.assertEqual(predict(rendered, fields, caller), prediction)
                            self.assertEqual(predict(after[name], fields, caller), prediction)
        self.assertEqual(len(reports), 192)
        self.assertEqual(digest(reports), "0720f3a9593e13a09db4cd125f01b41a0327b05b19cdabef93f26d3dd3598c7f")

    def test_reverse_whole_block_and_match_order_control(self):
        a, b = variants(self.base), variants(self.base, reverse=True)
        self.assertEqual(a["flat"], self.base)
        for k in LAYOUTS:
            self.assertEqual(rows(a[k]), rows(b[k])[::-1])
        for layout, keys in (("source", ("path", "line")), ("order", ("line", "path"))):
            self.assertEqual(rows(a[layout]),
                             sorted(rows(self.base), key=lambda r: tuple(r[k] for k in keys)))

    def test_reject_hints_missing_or_substituted_evidence_and_unexpected_order(self):
        original = self.base
        altered = variants(original)["order"]
        header, *items = map(json.loads, altered.splitlines())
        same_line = dict(items[0], id="newid")
        for changed in (
            [dict(header, question="Look at the binding first."), *items],
            [dict(header, actions=header["actions"][::-1]), *items],
            [header, dict(items[0], highlight=True), *items[1:]],
            [header, dict(items[0], target="wrong"), *items[1:]],
            [header, dict(items[0], line=True), *items[1:]],
            [header, dict(items[0], text="read this carefully"), *items[1:]],
            [header, items[0], items[0], *items[2:]],
            [header, same_line, *items], [header, *items[1:]], [header, *items[::-1]],
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                verify_layout(original, b"".join(map(canonical_json, changed)).decode(), "order")
        with self.assertRaises(ValueError):
            verify_layout(original, altered.replace('{"id":', '{"id":"hint","id":', 1), "order")
        with self.assertRaises(ValueError):
            verify_layout(original, altered, "order", clipped=True)
        with self.assertRaises(ValueError):
            variants(original, max_bytes=len(original.encode()))
        with self.assertRaises(ValueError):
            variants(original, layouts=("source", "source"))
        with self.assertRaises(ValueError):
            variants(original, layouts=("flat", "hints"))

    def test_non_code_corpus_and_identical_arm_rejection(self):
        manifest, data = inventory_case()
        stock = resolve_case(manifest, data, expected_digest=digest(manifest))
        for p in packets(stock, last=False):
            # For this three-row fixture source and order are identical.
            with self.assertRaisesRegex(ValueError, "identical"):
                variants(p.prompt)
            eligible = variants(p.prompt, layouts=("flat", "order", "aligned"))
            self.assertEqual(rows(eligible["order"]), rows(eligible["aligned"]))
            self.assertEqual(inventory(eligible["aligned"]), inventory(p.prompt))

    def test_frozen_instruction_budget_and_request(self):
        model = dict(model="offline/control", temperature=0, max_tokens=96,
                     weights_sha256="1"*64, provider=dict(host_build_sha256="2"*64,
                                                         runtime_sha256="3"*64))
        views = variants(self.base)
        requests = {k: request_binding(model, INSTRUCTION, v)[1] for k, v in views.items()}
        group = verify_block(self.base, requests, model=model)
        self.assertEqual(len({r["binding"]["settings_sha256"] for r in group.values()}), 1)
        self.assertEqual(len({r["binding"]["request_sha256"] for r in group.values()}), 4)
        self.assertGreater(group["aligned"]["delta_bytes"], 0)
        self.assertIsNone(group["aligned"]["clipped"])
        for request in (
            request_binding(model, INSTRUCTION + " Compare versions.", views["aligned"])[1],
            request_binding(dict(model, max_tokens=120), INSTRUCTION, views["aligned"])[1],
            requests["order"], requests["aligned"][:-1],
        ):
            with self.assertRaises(ValueError):
                verify_block(self.base, dict(requests, aligned=request), model=model)
        del requests["aligned"]
        with self.assertRaises(ValueError):
            verify_block(self.base, requests, model=model)
