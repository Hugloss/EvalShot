from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from benchmarks.__main__ import main
from benchmarks.harness.trace_diagnostics import (
    TraceDiagnosticError,
    build_normalized_navigation,
)


class NormalizedNavigationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.trace = root / "trace.json"
        self.evidence = root / "required.json"
        self.output = root / "out.json"
        common = {
            "task_id": "example-localization",
            "task_revision": "v1",
            "repository_identity": "sha256:example-repository",
        }
        self.header = {
            **common, "schema": "hashmarks.agent-trace.v2",
            "mode": "hashmarks", "run_id": "run-example-hashmarks",
        }
        self.required = {
            **common, "schema": "hashmarks.agent-retrieval-evidence.v1",
            "evidence_authority_identity": "grader:required-evidence:v1",
            "required_paths": ["src/example.py"],
        }
        self.evidence.write_bytes(json.dumps(self.required, indent=2).encode() + b"\n")
        self.args = [
            "trace-diagnostics", "--normalized-trace", str(self.trace),
            "--retrieval-evidence", str(self.evidence),
        ]

    def analyze(self, *events):
        self.trace.write_bytes(json.dumps({**self.header, "events": events}).encode())
        return build_normalized_navigation(self.trace, self.evidence)["summary"]

    def test_cli_binds_exact_files_without_promoting_trace_flags_or_queries(self):
        self.header.update(success=True, patch_correct=True)
        self.analyze(
            {"kind": "repository_search", "runner_sequence": 0,
             "query": "private text", "returned_paths": ["src/example.py"],
             "estimated_tokens": 80},
            {"kind": "file_read", "runner_sequence": 1,
             "path": "src/example.py", "estimated_tokens": 350},
        )
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([*self.args, "--output", str(self.output)]), 0)
        data = self.output.read_text()
        result = json.loads(data)
        self.assertEqual(result["schema"], "evalshot.normalized-navigation.v1")
        self.assertTrue(result["authority"]["diagnostic_only"])
        self.assertFalse(result["authority"]["correctness_joined"])
        self.assertNotIn("private text", data)
        self.assertNotIn("patch_correct", data)
        for key, path in (("trace_sha256", self.trace), ("evidence_sha256", self.evidence)):
            self.assertEqual(result[key], "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(result["summary"]["total_estimated_exploration_tokens"], 430)
        self.assertEqual(result["summary"]["duplicate_reads"], 0)

    def test_verified_bundle_mode_keeps_its_original_report(self):
        results = self.trace.parent / "results"
        results.mkdir()
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["trace-diagnostics", "--results", str(results)]), 0)
        data = json.loads(output.getvalue())
        self.assertEqual(data["schema"], "agents-cookbook-trace-diagnostics.v6")
        self.assertEqual(data["authority"]["source"], "verified-result-bundles")

    def test_trace_inputs_are_exclusive_and_cannot_be_overwritten(self):
        self.analyze()
        original = self.trace.read_bytes()
        for args in (
            self.args[:3],
            [*self.args, "--results", "results"],
            ["trace-diagnostics", "--results", "results", *self.args[3:]],
            [*self.args, "--output", str(self.trace)],
            [*self.args, "--output", str(self.evidence)],
        ):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args)
        self.assertEqual(self.trace.read_bytes(), original)

    def test_grep_and_subject_search_credit_the_same_returned_paths(self):
        for kind in ("grep", "hashmarks_grep", "hashmarks_find", "glob", "hashmarks_context"):
            with self.subTest(kind=kind):
                result = self.analyze(
                    {"kind": kind, "query": "x", "path": "src/example.py", "estimated_tokens": 5},
                    {"kind": kind, "query": "x", "returned_paths": ["src/example.py"], "estimated_tokens": 3},
                )
                self.assertTrue(result["required_evidence_complete"])
                self.assertEqual(result["required_paths_discovered"], 1)
                self.assertEqual(result["searches_before_first_required_evidence"], 1)
                self.assertEqual(result["tokens_before_all_required_evidence"], 5)
                self.assertEqual(result["duplicate_queries"], 1)
                self.assertEqual(result["duplicate_query_estimated_tokens"], 3)

    def test_root_scope_never_counts_as_discovery(self):
        for kind in ("grep", "repository_search", "hashmarks_find", "hashmarks_map"):
            with self.subTest(kind=kind):
                result = self.analyze(
                    {"kind": kind, "path": ".", "paths": ["./", "src/example.py"]},
                    {"kind": kind, "path": ".", "returned_paths": ["src/example.py"]},
                )
                self.assertEqual(result["events_before_first_required_evidence"], 1)
                self.assertEqual(result["required_paths_discovered"], 1)

    def test_root_scope_does_not_weaken_file_or_escape_checks(self):
        for event in (
            {"kind": "file_read", "path": "."},
            {"kind": "grep", "returned_paths": ["."]},
            {"kind": "grep", "evidence_paths": ["."]},
            {"kind": "grep", "path": "../"},
            {"kind": "grep", "paths": ["/"]},
        ):
            with self.subTest(event=event), self.assertRaises(TraceDiagnosticError):
                self.analyze(event)
        self.evidence.write_text(json.dumps({**self.required, "required_paths": ["."]}))
        with self.assertRaises(TraceDiagnosticError):
            self.analyze()

    def test_fields_are_not_additional_reads_or_token_charges(self):
        event = {
            "kind": "file_read", "path": "src/example.py",
            "returned_paths": ["./src/example.py"],
            "evidence_paths": ["src\\example.py"], "estimated_tokens": 80,
        }
        first = self.analyze(event)
        self.assertEqual(first["reads"], 1)
        self.assertEqual(first["duplicate_reads"], 0)
        self.assertEqual(first["duplicate_read_estimated_tokens"], 0)
        self.assertEqual(first["total_estimated_exploration_tokens"], 80)
        second = self.analyze(event, {**event, "kind": "hashmarks_source"})
        self.assertEqual(second["duplicate_reads"], 1)
        self.assertEqual(second["duplicate_read_estimated_tokens"], 80)

    def test_two_repeated_paths_count_as_one_event_and_mixed_cost_is_unknown(self):
        event = {"kind": "file_read", "paths": ["src/a", "src/b"], "estimated_tokens": 8}
        repeats = self.analyze(event, event)
        self.assertEqual(repeats["duplicate_read_paths"], 2)
        self.assertEqual(repeats["duplicate_reads"], 1)
        self.assertEqual(repeats["duplicate_read_estimated_tokens"], 8)
        mixed = self.analyze(event, {**event, "paths": ["src/a", "src/c"]})
        self.assertIsNone(mixed["duplicate_read_estimated_tokens"])

    def test_incomplete_path_observations_and_unknown_costs_remain_visible(self):
        self.required["required_paths"].append("src/other.py")
        self.evidence.write_text(json.dumps(self.required))
        result = self.analyze(
            {"kind": "file_read"},
            {"kind": "hashmarks_context", "evidence_paths": ["src/example.py"], "estimated_tokens": 7},
        )
        self.assertEqual(result["required_path_count"], 2)
        self.assertFalse(result["required_evidence_complete"])
        self.assertEqual(result["missing_required_paths"], ["src/other.py"])
        self.assertEqual(result["reads_before_first_required_evidence"], 1)
        self.assertIsNone(result["tokens_before_first_required_evidence"])
        self.assertIsNone(result["events_before_all_required_evidence"])
        self.assertEqual(result["events_without_estimates"], 1)
        self.assertEqual(result["reads_without_paths"], 1)
        self.assertIsNone(result["total_estimated_exploration_tokens"])
        self.assertIsNone(result["duplicate_read_estimated_tokens"])
        self.assertIsNone(result["duplicate_query_estimated_tokens"])
        self.assertIsNone(self.analyze()["total_estimated_exploration_tokens"])

    def test_costs_use_prior_events_only_and_zero_is_observed(self):
        self.required["required_paths"].append("src/other.py")
        self.evidence.write_text(json.dumps(self.required))
        result = self.analyze(
            {"kind": "grep", "estimated_tokens": 0},
            {"kind": "file_read", "path": "src/example.py", "estimated_tokens": 80},
            {"kind": "hashmarks_map", "returned_paths": ["src/other.py"]},
        )
        self.assertEqual(result["tokens_before_first_required_evidence"], 0)
        self.assertEqual(result["tokens_before_all_required_evidence"], 80)
        self.assertEqual(result["events_before_all_required_evidence"], 2)
        self.assertIsNone(result["total_estimated_exploration_tokens"])

    def test_identity_schema_and_required_population_are_qualified_before_analysis(self):
        for key, value in (
            ("schema", "wrong"), ("task_id", "other"), ("repository_identity", "other"),
            ("task_revision", "v2"), ("evidence_authority_identity", ""),
            ("required_paths", []), ("required_paths", ["a", "./a"]),
            ("required_paths", ["../x"]), ("required_paths", ["C:\\repo\\src"]),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(TraceDiagnosticError):
                self.evidence.write_text(json.dumps({**self.required, key: value}))
                self.analyze()

    def test_malformed_events_and_ambiguous_json_fail_closed(self):
        for event in (
            None, {"kind": "unrecognized"}, {"kind": "grep", "estimated_tokens": True},
            {"kind": "grep", "estimated_tokens": -1}, {"kind": "file_read", "path": "/abs"},
            {"kind": "grep", "returned_paths": "src/example.py"},
        ):
            with self.subTest(event=event), self.assertRaises(TraceDiagnosticError):
                self.analyze(event)
        for field in ('"events":[]', '"extra":1e9999'):
            self.trace.write_text(json.dumps({**self.header, "events": []})[:-1] + "," + field + "}")
            with self.assertRaises(TraceDiagnosticError):
                build_normalized_navigation(self.trace, self.evidence)
