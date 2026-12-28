"""Public development candidates are distinct from qualified family results."""

import json
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.model import Observation, TrialContext
from benchmarks.harness.suite import load_suite
from benchmarks.harness.workspace import isolated_environment

ROOT = Path(__file__).resolve().parents[2]
SUITES = ROOT / "benchmarks/suites/repository-intelligence"
MAP = ROOT / "docs/agent-confusion-ac04-ac05-coverage-map.md"


class CoverageMapTests(unittest.TestCase):
    def test_every_definition_has_one_complete_row(self):
        expected = {
            f"{family}{number:03d}"
            for family in ("UNDER", "FLOW", "ARCH", "MOD", "VERIFY")
            for number in range(1, 7)
        }
        seen = Counter()
        suites = {}
        for line in MAP.read_text(encoding="utf-8").splitlines():
            if not re.match(r"^\|\s*[A-Z]+[0-9]+\s*\|", line):
                continue
            cells = [part.strip() for part in line.strip("|").split("|")]
            self.assertEqual(len(cells), 5, line)
            self.assertTrue(all(cells), line)
            key, obligation, candidates, fit, control = cells
            self.assertIn(fit, {"gap", "partial", "mapped"}, line)
            seen[key] += 1
            if key == "ARCH006":
                self.assertIn("boundary", obligation.lower())
                self.assertIn("direction", obligation.lower())
                self.assertIn("permitted", control.lower())
            if candidates == "None":
                self.assertEqual(fit, "gap", line)
                continue
            modes = set()
            for reference in candidates.split(", "):
                self.assertRegex(reference, r"^`[a-z0-9-]+/[a-z0-9_-]+`$")
                suite_id, task_id = reference[1:-1].split("/")
                if suite_id not in suites:
                    suites[suite_id] = load_suite(SUITES / suite_id)
                suite = suites[suite_id]
                self.assertIn(task_id, suite.experiment["tasks"], line)
                modes.add(suite.tasks[task_id]["mode"])
            if fit == "mapped":
                if key.startswith(("UNDER", "FLOW", "ARCH")):
                    self.assertIn("read_only", modes, line)
                if key.startswith("MOD"):
                    self.assertIn("edit", modes, line)
        self.assertEqual(seen, Counter(expected))

    def test_strict_owner_control_rejects_conflicting_and_partial_answers(self):
        # Exercise the existing strict adapter before proposing reuse. Never
        # change the frozen matrix, its scores or the pilot oracle in place.
        for name, task_id in (
            ("agent-matrix-v2", "locate-receipt-completion-owner"),
            ("agent-confusion-pilot-v1", "code_owners-02"),
        ):
            with self.subTest(suite=name), tempfile.TemporaryDirectory() as tmp:
                suite = load_suite(SUITES / name)
                task = suite.tasks[task_id]
                spec = task["oracle"]
                if name == "agent-confusion-pilot-v1":
                    self.assertEqual(spec["adapter"], "expected-json-v2")
                else:
                    spec = dict(spec, adapter="expected-json-v2", identity={
                        "id": "owner-strict-control", "version": "1",
                    })
                oracle = build_oracle(spec, timeout_seconds=30, suite_root=suite.root)
                root = Path(tmp)
                ctrl = root / "control"
                context = TrialContext(root, ctrl, isolated_environment(ctrl))
                expected = spec["configuration"]["expected"]
                correct = json.dumps(expected)
                for answer, passes in (
                    (correct, True),
                    (json.dumps(dict(reversed(list(expected.items())))), True),
                    (json.dumps(dict(expected, path="decoy.py")), False),
                    (json.dumps({"path": expected["path"]}), False),
                    ('{"path":"decoy.py",' + correct[1:], False),
                ):
                    result = oracle.grade(context, Observation({"final_message": answer}, ""))
                    self.assertIs(result.payload["valid"], True)
                    self.assertIs(result.payload["passed"], passes)
