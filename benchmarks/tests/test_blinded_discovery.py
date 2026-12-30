"""Offline controls for alternate read-only discovery, without participant calls."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import unittest

from benchmarks.blinded_discovery import (
    describe_operations, lookup_argv, observation_page, operation_catalog,
)
from benchmarks.harness.identity import digest
from scripts.agent_economics.bounded_process import ProcessResult
from scripts.agent_economics.hashmarks_cli import hashmarks_base


class BlindedDiscoveryTests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).parent / "fixtures/hashmarks-task-evidence/current-producer.json"
        task = json.loads(fixture.read_bytes())["full"]
        self.packets = {
            "task-evidence": task,
            "find": {"schema": "hashmarks.find.v2", "query": "needle", "results": []},
        }
        self.queries = {"hashmarks_find": "needle", "hashmarks_task_evidence": task["task"]}
        self.base = hashmarks_base("fixture", Path("state"))
        self.calls = []

    def probe(self, argv):
        self.calls.append(argv)
        packet = self.packets[argv[len(self.base)]]
        return ProcessResult(
            argv=argv, cwd=".", command_identity="fixture", environment_identity="fixture",
            environment_variables=(), return_code=0, signal=None, timed_out=False,
            executable_missing=False, stdout=json.dumps(packet).encode(), stderr=b"",
            stdout_truncated=False, stderr_truncated=False, elapsed_ms=1,
            process_tree_termination="not-needed",
        )

    def catalog(self, **overrides):
        proof = {
            "subject_id": "hashmarks", "required_tool": "hashmarks_task_evidence",
            "required_operation": "task_evidence", "protocol_version": "2024-11-05",
            "tool_names": ["find", "task_evidence"],
        }
        proof.update(catalog_sha256=digest(proof), required_tool_visible=True)
        args = dict(assisted=True, proof=proof, base=self.base, queries=self.queries, probe=self.probe)
        return operation_catalog(**{**args, **overrides})

    def test_control_hides_optional_operations_and_never_probes(self):
        bare = operation_catalog(assisted=False)
        self.assertEqual(set(bare), {"list", "read", "search", "more"})
        with self.assertRaises(ValueError):
            self.catalog(assisted=False)
        self.assertEqual(self.calls, [])
        optional = self.catalog()
        self.assertEqual(optional.keys() - bare.keys(), self.queries.keys())
        self.assertTrue(all(bare[k] == optional[k] for k in bare))
        self.assertEqual(self.calls, [
            lookup_argv(self.base, name, query) for name, query in self.queries.items()
        ])
        self.assertEqual(lookup_argv(self.base, "hashmarks_find", "--help")[-2:], ("--", "--help"))
        with self.assertRaises(ValueError):
            lookup_argv(self.base, "undeclared", "query")

    def test_missing_drifted_or_unusable_evidence_refuses_the_assisted_arm(self):
        incomplete = {
            "subject_id": "hashmarks", "required_tool": "hashmarks_task_evidence",
            "required_operation": "task_evidence", "protocol_version": "2024-11-05",
            "tool_names": ["task_evidence"],
        }
        incomplete.update(catalog_sha256=digest(incomplete), required_tool_visible=True)
        for args in ({"proof": None}, {"proof": {"tool_names": ["find", "task_evidence"]}},
                     {"proof": incomplete}, {"queries": {"hashmarks_find": "needle"}},
                     {"probe": None}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.catalog(**args)
        self.assertEqual(self.calls, [])
        for change in ({"timed_out": True}, {"return_code": 1}, {"signal": 9},
                       {"stdout_truncated": True}, {"stdout": b"{}"}, {"argv": ("other",)}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.catalog(probe=lambda argv: replace(self.probe(argv), **change))
        for name in self.queries:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.catalog(queries={**self.queries, name: "unrelated"})

    def test_second_operation_must_also_return_bound_evidence(self):
        self.packets["task-evidence"]["consumer_action"] = "changed"
        with self.assertRaises(ValueError):
            self.catalog()
        self.assertEqual(len(self.calls), 2)

    def test_examples_are_literal_arrays_with_exact_operation_names(self):
        bare = operation_catalog(assisted=False)
        assisted = self.catalog()
        for catalog in (bare, assisted):
            # Session records serialize keys in sorted order.
            saved = json.loads(json.dumps(catalog, sort_keys=True))
            menu = describe_operations(saved)
            self.assertEqual(menu, describe_operations(catalog))
            for name, line in catalog.items():
                self.assertIn(line, menu.splitlines())
                for example in line.split(" — ")[0].split(" or "):
                    self.assertEqual(json.loads(example)[0], name)
        self.assertNotIn("hashmarks", describe_operations(bare))
        with self.assertRaises(ValueError):
            describe_operations(dict(assisted, read="read file"))
        with self.assertRaises(ValueError):
            describe_operations(dict(bare, hashmarks_find="unverified"))

    def test_paging_preserves_every_byte_including_a_split_character(self):
        raw = ("x" * 15999 + "🌲" + "å" * 30000).encode()
        pin = sha256(raw).hexdigest()
        pages, offset = [], 0
        while offset is not None:
            page, offset = observation_page(raw, expected_sha256=pin, offset=offset)
            self.assertLessEqual(len(page.encode()), 16000)
            pages.append(page)
        self.assertGreater(len(pages), 1)
        self.assertEqual("".join(pages).encode(), raw)
        for start in (-1, True, 16000, len(raw)):
            with self.subTest(start=start), self.assertRaises(ValueError):
                observation_page(raw, expected_sha256=pin, offset=start)
        with self.assertRaises(ValueError):
            observation_page(raw + b"more", expected_sha256=pin, offset=15999)
