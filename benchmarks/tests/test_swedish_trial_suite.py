"""Model-free public Swedish trial and bounded command oracle controls."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.identity import digest
from benchmarks.harness.model import Observation, TrialContext
from benchmarks.harness.suite import _validate_definition
from benchmarks.swedish_language import accounting, choice_oracle, development, trials


def models():
    return {
        slot: {"model": f"fictional/{slot}", "weights_sha256": digest(slot),
               "provider": {"host_build_sha256": digest("build"), "runtime_sha256": digest("runtime")},
               "temperature": 0.1, "max_tokens": 8}
        for slot in ("second", "first")
    }


REPOSITORY = {"url": "file:///synthetic", "commit": "1" * 40, "tree": "2" * 40}


class PublicTrialTests(unittest.TestCase):
    def build(self, **kw):
        return trials.build_suite(**{"repository": REPOSITORY, "models": models(), **kw})

    def test_native_shapes_and_exact_model_projection(self):
        suite = self.build()
        trials.validate_suite(suite)
        self.assertEqual(len(accounting._plan(suite)), 120)
        self.assertEqual(list(suite.agents), ["first", "second"])
        for kind, records in (("subject", suite.subjects.values()), ("agent", suite.agents.values()),
                              ("task", suite.tasks.values()), ("experiment", [suite.experiment])):
            for record in records:
                _validate_definition(record, schema_name=kind, source=suite.root)
        rows = development.inputs()
        self.assertEqual([task["prompt"] for task in suite.tasks.values()],
                         [canonical(row).decode() for row in rows])
        for task, row in zip(suite.tasks.values(), rows):
            self.assertEqual(task["mode"], "read_only")
            self.assertIsNone(task["mutation"])
            self.assertEqual(task["budgets"], {"max_tool_calls": 0, "max_output_bytes": 2_097_152,
                                                "timeout_seconds": 30})
            ref = task["oracle"]["configuration"]["swlang001"]
            self.assertEqual(ref["case_id"], digest(row["id"]))
            self.assertEqual(ref["arm"], row["arm"])
            self.assertNotIn("gold_choice", json.loads(task["prompt"]))

    def test_exact_paired_subset_and_input_independence(self):
        ids = tuple(row["id"] for row in development._cases()[:2])
        options = models()
        suite = self.build(case_ids=ids, models=options, replicate_ids=(7, 9))
        options["first"]["provider"]["runtime_sha256"] = "0" * 64
        self.assertEqual(suite, self.build(case_ids=ids[::-1], replicate_ids=(7, 9)))
        self.assertEqual(len(accounting._plan(suite)), 16)
        self.assertEqual({row["replicate_id"] for row in suite.trial_definitions()}, {7, 9})
        trials.validate_suite(suite)

    def test_invalid_or_empty_selection_rejected(self):
        case = development._cases()[0]["id"]
        for selection in (
            {"case_ids": ()}, {"case_ids": ("foreign",)}, {"case_ids": (case, case)},
            {"models": {"first": models()["first"]}},
            {"models": {str(i): models()["first"] for i in range(13)}},
            {"models": {"x": models()["first"], "y": models()["first"]}},
            {"timeout_seconds": True}, {"timeout_seconds": 301}, {"timeout_seconds": 0},
            {"replicate_ids": ()}, {"replicate_ids": (True,)}, {"replicate_ids": (2, 2)},
            {"replicate_ids": (-1,)}, {"replicate_ids": (2**63,)},
            {"repository": {**REPOSITORY, "tree": "main"}},
            {"repository": {**REPOSITORY, "url": ""}},
            {"repository": {**REPOSITORY, "history": "invented"}},
        ):
            with self.subTest(selection=selection), self.assertRaises(ValueError):
                self.build(**selection)

    def test_invalid_or_incomparable_declarations(self):
        for change in (
            {"model": "bad model"}, {"weights_sha256": "main"}, {"temperature": True},
            {"temperature": -1}, {"temperature": float("inf")}, {"temperature": float("nan")},
            {"temperature": 0.9}, {"max_tokens": 7}, {"max_tokens": True},
            {"provider": {}}, {"provider": "untrusted"}, {"endpoint": "caller-supplied"},
            {"provider": {**models()["first"]["provider"], "token": "PRIVATE_CANARY"}},
        ):
            config = models()
            config["first"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.build(models=config)

    def test_mutated_profile_is_rejected(self):
        base = self.build(case_ids=(development._cases()[0]["id"],))
        with self.assertRaises(ValueError):
            trials.validate_suite(replace(base, root=base.root.parent))
        for field in ("health_argv", "grade_argv", "tools", "subject", "context",
                      "adapter", "prompt", "source", "bool", "missing", "extra"):
            suite = deepcopy(base)
            task = next(iter(suite.tasks.values()))
            if field.endswith("_argv"):
                task["oracle"]["configuration"][field] = ["PRIVATE_CANARY"]
            elif field == "tools":
                suite.agents["first"]["capabilities"].append("search")
            elif field == "subject":
                suite.subjects["none"]["adapter"] = "hashmarks"
            elif field == "context":
                suite.experiment["conditions"][0]["context"] = {"prompt_suffix": "PRIVATE_CANARY"}
            elif field == "adapter":
                suite.agents["first"]["adapter"] = "codex"
            elif field == "prompt":
                task["prompt"] += " "
            elif field == "source":
                task["oracle"]["identity"]["source_sha256"] = "f" * 64
            elif field == "bool":
                task["budgets"]["max_tool_calls"] = False
            elif field == "missing":
                suite.tasks.popitem()
            else:
                suite.tasks["extra"] = task
            with self.subTest(field=field), self.assertRaises(ValueError):
                trials.validate_suite(suite)

    def test_pinned_oracle_both_orders_and_abstention(self):
        for row in development._cases():
            case = digest(row["id"])
            gold = row["gold_choice"]
            for arm, expected in (("original", gold), ("swapped", {"a": "b", "b": "a", None: None}[gold])):
                for token in ("a", "b", "null"):
                    result = choice_oracle.decision(case, arm, f" {token}\n")
                    self.assertTrue(result["semantic_gradeable"])
                    self.assertIs(result["passed"], token == (expected or "null"))
                    self.assertEqual(result["normalized_actual"], {"choice_id": None if token == "null" else token})
                for malformed in ("A", "", "a or b", '"null"', '{"choice_id":null}'):
                    result = choice_oracle.decision(case, arm, malformed)
                    self.assertIsNone(result["semantic_success"])
                    self.assertIsNone(result["normalized_actual"])
                    self.assertEqual(result["semantic_status"], "UNSCORABLE")

    def test_invalid_or_drifted_source_fails_closed(self):
        suite = self.build()
        with self.assertRaises(ValueError):
            choice_oracle.decision("0" * 64, "original", "a")
        with self.assertRaises(ValueError):
            choice_oracle.decision(digest(development._cases()[0]["id"]), "other", "a")
        with patch.object(development, "SOURCE_SHA256", "0" * 64):
            with self.assertRaises(ValueError):
                trials.validate_suite(suite)
            self.assertEqual(choice_oracle.run(["health", "0" * 64, "original"]), 2)

    def test_bounded_oracle_ignores_forged_gold_and_workspace_code(self):
        row = next(r for r in development._cases() if r["gold_choice"] == "a")
        suite = self.build(case_ids=(row["id"],))
        task = suite.tasks[row["id"] + "-original"]
        oracle = build_oracle(task["oracle"], timeout_seconds=5, suite_root=suite.root)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "benchmarks.py").write_text("raise RuntimeError('PRIVATE_CANARY')", encoding="utf-8")
            context = TrialContext(root, root, {"TMPDIR": tmp, "PYTHONPATH": tmp})
            self.assertTrue(oracle.healthcheck(context).payload["healthy"])
            for text, expected in (("a", True), ("b", False), ("null", False), ("PRIVATE_CANARY", None)):
                observed = Observation({"final_message": text, "passed": True, "gold_choice": "b"}, "")
                result = oracle.grade(context, observed)
                self.assertTrue(result.payload["valid"])
                self.assertIs(result.payload["semantic_success"], expected)
                self.assertNotIn("PRIVATE_CANARY", result.raw)
                self.assertNotIn("expected", result.payload)
