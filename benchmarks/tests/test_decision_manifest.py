"""Public development controls, verified independently of any retrieval result."""

import ast
from hashlib import sha256
import unittest

from benchmarks.decision_replay.controls import PINS, controls, inputs
from benchmarks.decision_replay.manifest import SCHEMA, resolve_case
from benchmarks.harness.identity import digest


def inventory_case():
    sources = {"ledger": b"bin 1\nbin 1 sealed empty\nbin 1 counted\n", "index": b"bin 2\n"}
    return {
        "schema": SCHEMA, "case_id": "stock", "revision": "count-v1",
        "target": "one", "question": "Is bin 1 empty?", "closed_scope": True,
        "actions": {"empty": "absent", "stocked": "confirm", "inspect": "uncertain"},
        "sources": {p: sha256(data).hexdigest() for p, data in sources.items()},
        "facts": [dict(id="ab1200de", target="one", path="ledger", line=1),
                  dict(id="af33884b", target="two", path="index", line=1),
                  dict(id="be544348", target="one", path="ledger", line=2),
                  dict(id="cc5580ef", target="one", path="ledger", line=3)],
        "decisive": "be544348", "substitute": "cc5580ef", "answer": "empty",
        "support": ["ab1200de", "be544348"], "uncertainty_support": ["ab1200de"],
    }, sources


class ManifestTests(unittest.TestCase):
    def test_source_controls_and_use_kinds(self):
        late, easy = controls()
        for case, number, callee, decision, source_hash in (
            (late, 302, "registry.add", "registration",
             "07fad9106231d049c73c3a926dfe6a41396d0d910d4dacfeab67c9f8d0f0131e"),
            (easy, 2, "draw", "direct",
             "bbd9856449892cf28d6ecc9ce94a357e6f1b0b0df78972246fef0eb34660acba"),
        ):
            _, files = inputs(case.case_id)
            source = files["use.py"]
            self.assertEqual(sha256(source).hexdigest(), source_hash)
            tree = ast.parse(source)
            self.assertEqual(ast.unparse(tree.body[0]), "from core import render as draw")
            self.assertFalse(any(isinstance(n, ast.Name) and n.id == "draw"
                                 and isinstance(n.ctx, ast.Store) for n in ast.walk(tree)))
            calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
            self.assertEqual([(n.lineno, ast.unparse(n.func)) for n in calls], [(number, callee)])
            if case is late:
                self.assertEqual(ast.unparse(calls[0].args[0]), "draw")
                self.assertEqual(sum(isinstance(n, ast.Assign) for n in tree.body), 300)
            self.assertEqual(case.answer, decision)
            self.assertEqual({(f.path, f.line) for f in case.facts if f.id in case.support},
                             {("use.py", 1), ("use.py", number)})
            self.assertEqual(case.uncertain, "insufficient")

    def test_changed_source_and_changed_oracle_fail_original_pin(self):
        m, sources = inputs("late")
        sources["use.py"] = sources["use.py"].replace(b"registry.add(draw)", b"draw(1)")
        with self.assertRaisesRegex(ValueError, "source inventory"):
            resolve_case(m, sources, expected_digest=PINS["late"])
        m["answer"] = "direct"
        with self.assertRaisesRegex(ValueError, "freeze"):
            resolve_case(m, sources, expected_digest=PINS["late"])

    def test_invalid_fresh_declarations(self):
        for edit in (
            lambda m: m["facts"].append(m["facts"][0]),
            lambda m: m["facts"][1].update(line=True),
            lambda m: m["facts"][0].update(path="missing"),
            lambda m: m["facts"][0].update(line=2),
            lambda m: m.update(support=[m["decisive"], "f101bf98"]),
            lambda m: m.update(uncertainty_support=[m["decisive"]]),
            lambda m: m.update(support=[m["substitute"], m["decisive"]]),
            lambda m: m.update(answer="absent"),
            lambda m: m.update(question="def demo(registry): registry.add(draw)"),
        ):
            with self.subTest(edit=edit):
                m, sources = inputs("late")
                edit(m)
                with self.assertRaises(ValueError):
                    resolve_case(m, sources, expected_digest=digest(m))

    def test_substitute_cannot_reveal_decisive_line(self):
        m, sources = inputs("easy")
        sources["ref.py"] = b"def demo(): return draw(1)\n"
        m["sources"]["ref.py"] = sha256(sources["ref.py"]).hexdigest()
        with self.assertRaisesRegex(ValueError, "survives withholding"):
            resolve_case(m, sources, expected_digest=digest(m))

    def test_other_subject_supports_verified_absence(self):
        m, sources = inventory_case()
        case = resolve_case(m, sources, expected_digest=digest(m))
        self.assertEqual((case.target, case.answer, case.uncertain), ("one", "empty", "inspect"))
        m["closed_scope"] = False
        with self.assertRaisesRegex(ValueError, "unsupported absence"):
            resolve_case(m, sources, expected_digest=digest(m))
