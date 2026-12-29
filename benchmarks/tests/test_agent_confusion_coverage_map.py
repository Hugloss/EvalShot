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
        fits = {"AC04": Counter(), "AC05": Counter()}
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
            group = "AC05" if key.startswith(("MOD", "VERIFY")) else "AC04"
            fits[group][fit] += 1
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
        self.assertEqual(fits["AC04"], Counter(partial=8, gap=7, mapped=3))
        self.assertEqual(fits["AC05"], Counter(partial=5, gap=5, mapped=2))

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


DRAFT = SUITES / "agent-confusion-draft-v1"


class DraftSuiteTests(unittest.TestCase):
    def test_suite_loads_and_plans_three_matched_pairs(self):
        suite = load_suite(DRAFT)
        self.assertEqual(
            set(suite.tasks),
            {"under004-reexport-00", "under004-reexport-01", "flow006-affected-00"},
        )
        trials = suite.trial_definitions()
        self.assertEqual(len(trials), 6)
        self.assertEqual(
            {t["condition_id"] for t in trials},
            {"none-opencode-native", "hashmarks-opencode-native"},
        )
        bare, assisted = "none-opencode-native", "hashmarks-opencode-native"
        self.assertEqual(
            [(t["task_id"], t["condition_id"], t["replicate_id"]) for t in trials],
            [
                (task, arm, 1)
                for i, task in enumerate(suite.experiment["tasks"])
                for arm in ((assisted, bare) if i % 2 else (bare, assisted))
            ],
        )
        sources = {
            t["repository"]["url"]
            for t in suite.tasks.values()
            if t["family"] == "under004"
        }
        self.assertEqual(len(sources), 2)

    def test_both_development_batches_bind_reviews_without_admitting_execution(self):
        from benchmarks.harness.oracle_reviews import (
            OracleReviewError,
            admitted_review_digest,
            validate_oracle_reviews,
        )

        for root, tasks in ((DRAFT, 3), (SUITES / "agent-confusion-repair-v1", 2)):
            with self.subTest(suite=root.name):
                suite = load_suite(root)
                result = validate_oracle_reviews(suite, require_complete=True)
                self.assertEqual(result["approved_tasks"], tasks)
                self.assertTrue(result["frozen"])
                self.assertFalse(result["admission_approved"])
                self.assertEqual(len(suite.trial_definitions()), 2 * tasks)
                self.assertTrue((root / "score.py").is_file())
                with self.assertRaisesRegex(
                    OracleReviewError, "admission is still pending"
                ):
                    admitted_review_digest(suite)

    def test_review_requirement_cannot_be_removed(self):
        from dataclasses import replace

        from benchmarks.harness.oracle_reviews import (
            OracleReviewError,
            admitted_review_digest,
        )

        suite = load_suite(DRAFT)
        stripped = dict(suite.experiment)
        del stripped["oracle_reviews"]
        with self.assertRaisesRegex(OracleReviewError, "requires declared"):
            admitted_review_digest(replace(suite, experiment=stripped))

    def test_no_prompt_supplies_an_answer_path_even_across_tasks(self):
        suite = load_suite(DRAFT)
        for task in suite.tasks.values():
            self.assertEqual(task["repository"]["history"], "commit-only")
            expected = task["oracle"]["configuration"]["expected"]
            for value in expected.values():
                for path in value if isinstance(value, list) else [value]:
                    if path.endswith(".py"):
                        for other in suite.tasks.values():
                            self.assertNotIn(path, other["prompt"])

    def test_strict_oracle_distinguishes_implementation_from_reexport(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            control = root / "control"
            context = TrialContext(root, control, isolated_environment(control))
            suite = load_suite(DRAFT)
            task = suite.tasks["under004-reexport-00"]
            oracle = build_oracle(
                task["oracle"], timeout_seconds=30, suite_root=suite.root
            )
            expected = task["oracle"]["configuration"]["expected"]
            cases = [
                (json.dumps(expected), True),
                (json.dumps(dict(reversed(list(expected.items())))), True),
                # Import-site confusion: __init__ is not the implementation.
                (
                    json.dumps(
                        dict(expected, implementation_path="hashmarks/__init__.py")
                    ),
                    False,
                ),
                # Swapped fields.
                (
                    json.dumps(
                        dict(
                            expected,
                            implementation_path=expected["reexport_path"],
                            reexport_path=expected["implementation_path"],
                        )
                    ),
                    False,
                ),
                # Missing field.
                (
                    json.dumps(
                        {
                            "symbol": expected["symbol"],
                            "implementation_path": expected["implementation_path"],
                        }
                    ),
                    False,
                ),
                # Direct-import decoy module as re-export.
                (json.dumps(dict(expected, reexport_path="hashmarks/cas.py")), False),
                # Duplicate key must fail strict parsing.
                ('{"symbol":"hash_bytes",' + json.dumps(expected)[1:], False),
            ]
            for answer, passes in cases:
                with self.subTest(answer=answer):
                    result = oracle.grade(
                        context, Observation({"final_message": answer}, "")
                    )
                    self.assertIs(result.payload["valid"], True)
                    self.assertIs(result.payload["passed"], passes)

    def test_second_instance_distinguishes_lazy_export_from_consumer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            control = root / "control"
            context = TrialContext(root, control, isolated_environment(control))
            suite = load_suite(DRAFT)
            task = suite.tasks["under004-reexport-01"]
            oracle = build_oracle(
                task["oracle"], timeout_seconds=30, suite_root=suite.root
            )
            expected = task["oracle"]["configuration"]["expected"]
            cases = [
                (json.dumps(expected), True),
                # The CLI imports the function but does not define it.
                (
                    json.dumps(
                        dict(
                            expected,
                            implementation_path="scripts/agent_economics/refactor_focus_cli.py",
                        )
                    ),
                    False,
                ),
                (
                    json.dumps(
                        dict(
                            expected,
                            implementation_path=expected["reexport_path"],
                            reexport_path=expected["implementation_path"],
                        )
                    ),
                    False,
                ),
                (json.dumps(dict(expected, symbol="__getattr__")), False),
            ]
            for answer, passes in cases:
                with self.subTest(answer=answer):
                    result = oracle.grade(
                        context, Observation({"final_message": answer}, "")
                    )
                    self.assertIs(result.payload["valid"], True)
                    self.assertIs(result.payload["passed"], passes)
            self.assertNotIn(
                "scripts/agent_economics/refactor_focus_workflow.py", task["prompt"]
            )
            self.assertNotIn("scripts/agent_economics/__init__.py", task["prompt"])

    def test_flow006_explains_the_static_import_boundary(self):
        prompt = load_suite(DRAFT).tasks["flow006-affected-00"]["prompt"]
        for clause in (
            "under the hashmarks package",
            "including type-only imports",
            "or any name from it",
            "Stop at this second hop",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, prompt)

    def test_flow006_oracle_requires_complete_sorted_importer_sets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            control = root / "control"
            context = TrialContext(root, control, isolated_environment(control))
            suite = load_suite(DRAFT)
            task = suite.tasks["flow006-affected-00"]
            oracle = build_oracle(
                task["oracle"], timeout_seconds=30, suite_root=suite.root
            )
            expected = task["oracle"]["configuration"]["expected"]
            cases = [
                (json.dumps(expected), True),
                # Direct-only answer misses the indirect chain.
                (json.dumps(dict(expected, indirect_importers=[])), False),
                # Test files are decoys, not production importers.
                (
                    json.dumps(
                        dict(
                            expected,
                            indirect_importers=sorted(
                                expected["indirect_importers"]
                                + ["tests/test_hashmarks.py"]
                            ),
                        )
                    ),
                    False,
                ),
                # context_cache is direct, not indirect.
                (
                    json.dumps(
                        dict(
                            expected,
                            direct_importers=[
                                p
                                for p in expected["direct_importers"]
                                if not p.endswith("/context_cache.py")
                            ],
                            indirect_importers=sorted(
                                expected["indirect_importers"]
                                + ["hashmarks/codemap/context_cache.py"]
                            ),
                        )
                    ),
                    False,
                ),
                # Unsorted arrays are not the frozen answer form.
                (
                    json.dumps(
                        dict(
                            expected,
                            direct_importers=list(
                                reversed(expected["direct_importers"])
                            ),
                        )
                    ),
                    False,
                ),
            ]
            indirect = expected["indirect_importers"]
            # At the pinned revision merkle imports only for type checking.
            # The other three import only an exception from file_store.
            for path in (
                "hashmarks/merkle.py",
                "hashmarks/codemap/indexing_lifecycle.py",
                "hashmarks/codemap/repository_delta.py",
                "hashmarks/repository_retry.py",
            ):
                self.assertIn(path, indirect)
                partial = [item for item in indirect if item != path]
                cases.append(
                    (json.dumps(dict(expected, indirect_importers=partial)), False)
                )
            # repository_cli imports repository_retry, one hop too far.
            third_hop = "hashmarks/repository_cli.py"
            self.assertNotIn(third_hop, indirect)
            extended = sorted([*indirect, third_hop])
            cases.append(
                (json.dumps(dict(expected, indirect_importers=extended)), False)
            )
            for answer, passes in cases:
                with self.subTest(answer=answer):
                    result = oracle.grade(
                        context, Observation({"final_message": answer}, "")
                    )
                    self.assertIs(result.payload["valid"], True)
                    self.assertIs(result.payload["passed"], passes)


class BoundaryCaseTests(unittest.TestCase):
    def setUp(self):
        self.suite = load_suite(SUITES / "agent-confusion-boundary-v1")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        control = root / "control"
        self.context = TrialContext(root, control, isolated_environment(control))

    def assert_grade(self, task_id, expected_pass, **changes):
        spec = self.suite.tasks[task_id]["oracle"]
        oracle = build_oracle(spec, timeout_seconds=30, suite_root=self.suite.root)
        answer = dict(spec["configuration"]["expected"], **changes)
        grade = oracle.grade(self.context, Observation({"final_message": json.dumps(answer)}, ""))
        self.assertIs(grade.payload["valid"], True)
        self.assertIs(grade.payload["passed"], expected_pass)

    def test_wrapper_and_nearby_forwarder_are_distinct(self):
        key = "under004-wrapper-00"
        self.assert_grade(
            key, True, wrapper_symbol="_module_for_changed_path",
            implementation_symbol="module_path_for_file", module="api.views",
        )
        self.assert_grade(key, False, implementation_symbol="source_module_path")
        self.assert_grade(key, False, module="api.views.__init__")
        self.assert_grade(key, False, implementation_path="scripts/agent_economics/change_impact.py")

    def test_reversing_the_import_reverses_the_verdict_under_the_same_rule(self):
        from hashlib import sha256

        product = "hashmarks/portable_scalar.py"
        evaluation = "scripts/agent_evaluation/agent_runner_journal.py"
        for index, (source, target) in enumerate(((evaluation, product), (product, evaluation))):
            key = f"arch006-import-{index:02d}"
            mutation = self.suite.tasks[key]["mutation"]
            patch = (self.suite.root / mutation["artifact"]).read_bytes()
            self.assertEqual(sha256(patch).hexdigest(), mutation["sha256"])
            self.assertEqual(mutation["changed_paths"], [source])
            module = target.removesuffix(".py").replace("/", ".")
            self.assertIn(f"+import {module} as support", patch.decode().splitlines())
            self.assert_grade(
                key, True, importer=source, imported=target, violation=source == product,
                policy_path="scripts/agent_evaluation/README.md", forbidden_importer=product,
            )
            self.assert_grade(key, False, violation=source != product)
            self.assert_grade(key, False, violation=index)
            self.assert_grade(key, False, importer=target, imported=source)
            self.assert_grade(key, False, policy_path="AGENTS.md")
            self.assert_grade(key, False, forbidden_importer=evaluation)

    def test_review_and_execution_authority_cannot_be_omitted(self):
        from benchmarks.harness.oracle_reviews import (
            OracleReviewError, admitted_review_digest, validate_oracle_reviews,
        )

        self.assertEqual(len(self.suite.trial_definitions()), 6)
        review = validate_oracle_reviews(self.suite, require_complete=True)
        self.assertEqual(review["approved_tasks"], 3)
        self.assertTrue(review["frozen"])
        self.assertFalse(review["admission_approved"])
        with self.assertRaisesRegex(OracleReviewError, "admission is still pending"):
            admitted_review_digest(self.suite)
        self.suite.experiment.pop("oracle_reviews")
        with self.assertRaisesRegex(OracleReviewError, "requires declared"):
            admitted_review_digest(self.suite)
