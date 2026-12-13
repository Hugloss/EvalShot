from __future__ import annotations

import copy
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.harness.identity import definition_id, execution_evidence_id
from benchmarks.harness.source import materialize_repository
from benchmarks.harness.suite import SuiteError, _validate_definition
from benchmarks.harness.workspace import WorkspaceError, materialize_git


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ("git", *args), cwd=root, check=check, capture_output=True,
        text=True, timeout=15,
    )


class CommitOnlyMaterializationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        git(self.source, "init", "--template=", "--initial-branch=main")
        git(self.source, "config", "user.name", "Benchmark fixture")
        git(self.source, "config", "user.email", "fixture@example.invalid")
        (self.source / "source.py").write_text("VALUE = 1\n", encoding="utf-8")
        git(self.source, "add", "source.py")
        git(self.source, "commit", "-m", "source under test")
        self.commit = git(self.source, "rev-parse", "HEAD").stdout.strip()
        self.tree = git(self.source, "rev-parse", "HEAD^{tree}").stdout.strip()
        (self.source / "oracle.json").write_text(
            '{"gold": "answer from a later commit"}\n', encoding="utf-8"
        )
        git(self.source, "add", "oracle.json")
        git(self.source, "commit", "-m", "later hidden oracle")
        self.future_commit = git(self.source, "rev-parse", "HEAD").stdout.strip()
        self.future_blob = git(
            self.source, "rev-parse", "HEAD:oracle.json"
        ).stdout.strip()
        git(self.source, "tag", "future-gold")
        git(self.source, "gc", "--quiet")
        self.repository = {
            "url": self.source.as_uri(), "commit": self.commit, "tree": self.tree,
        }

    def materialize(self, name: str, repository: dict, *, cached: bool) -> Path:
        destination = self.root / name
        actual = materialize_repository(
            repository=repository,
            destination=destination,
            cache_root=self.root / "cache",
            local_source=None if cached else self.source,
        )
        self.assertEqual(actual, self.commit)
        self.assertEqual(git(destination, "rev-parse", "HEAD").stdout.strip(), self.commit)
        self.assertEqual(git(destination, "rev-parse", "HEAD^{tree}").stdout.strip(), self.tree)
        return destination

    def test_commit_only_excludes_future_refs_objects_and_template_alternates(self):
        template = self.root / "template"
        (template / "objects/info").mkdir(parents=True)
        (template / "objects/info/alternates").write_text(
            str(self.source / ".git/objects") + "\n", encoding="utf-8"
        )
        for cached in (False, True):
            with self.subTest(cached=cached), patch.dict(
                os.environ, {"GIT_TEMPLATE_DIR": str(template)}
            ):
                destination = self.materialize(
                    f"commit-only-{cached}",
                    {**self.repository, "history": "commit-only"},
                    cached=cached,
                )
                self.assertFalse((destination / "oracle.json").exists())
                self.assertEqual(git(destination, "remote").stdout, "")
                self.assertEqual(git(destination, "for-each-ref").stdout, "")
                self.assertEqual(
                    git(destination, "rev-list", "--all").stdout.strip(), self.commit
                )
                self.assertEqual(
                    git(destination, "rev-parse", "--is-shallow-repository").stdout.strip(),
                    "true",
                )
                self.assertFalse((destination / ".git/objects/info/alternates").exists())
                self.assertFalse((destination / ".git/FETCH_HEAD").exists())
                for object_id in (self.future_commit, self.future_blob):
                    self.assertNotEqual(
                        git(destination, "cat-file", "-e", object_id, check=False).returncode,
                        0,
                    )
                self.assertNotEqual(
                    git(destination, "show", f"{self.future_commit}:oracle.json", check=False).returncode,
                    0,
                )
                self.assertNotEqual(
                    git(destination, "show", "future-gold:oracle.json", check=False).returncode,
                    0,
                )

    def test_omitted_and_explicit_full_history_keep_existing_materialization(self):
        for cached in (False, True):
            for history in (None, "full"):
                with self.subTest(cached=cached, history=history):
                    repository = dict(self.repository)
                    if history is not None:
                        repository["history"] = history
                    destination = self.materialize(
                        f"full-{cached}-{history}", repository, cached=cached
                    )
                    self.assertIn("origin", git(destination, "remote").stdout)
                    self.assertIn(
                        "answer from a later commit",
                        git(destination, "show", f"{self.future_commit}:oracle.json").stdout,
                    )

    def test_commit_only_rejects_ambient_object_store_before_materialization(self):
        for cached in (False, True):
            for variable in ("GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_OBJECT_DIRECTORY"):
                with self.subTest(cached=cached, variable=variable):
                    destination = self.root / f"redirected-{cached}-{variable}"
                    cache = self.root / f"redirected-cache-{cached}-{variable}"
                    with patch.dict(
                        os.environ, {variable: str(self.source / ".git/objects")}
                    ):
                        with self.assertRaisesRegex(WorkspaceError, variable):
                            materialize_repository(
                                repository={**self.repository, "history": "commit-only"},
                                destination=destination,
                                cache_root=cache,
                                local_source=None if cached else self.source,
                            )
                    self.assertFalse(destination.exists())
                    self.assertFalse(cache.exists())

    def test_commit_only_rejects_ambient_repository_metadata_without_touching_source(self):
        before = git(self.source, "rev-parse", "HEAD").stdout
        for variable, value in (
            ("GIT_DIR", str(self.source / ".git")),
            ("GIT_WORK_TREE", str(self.source)),
            ("GIT_COMMON_DIR", str(self.source / ".git")),
            ("GIT_INDEX_FILE", str(self.source / ".git/index")),
            ("GIT_CONFIG_COUNT", "0"),
        ):
            with self.subTest(variable=variable):
                destination = self.root / f"metadata-{variable}"
                with patch.dict(os.environ, {variable: value}):
                    with self.assertRaisesRegex(WorkspaceError, variable):
                        materialize_git(
                            source=self.source, commit=self.commit,
                            destination=destination, history="commit-only",
                        )
                self.assertFalse(destination.exists())
                self.assertEqual(git(self.source, "rev-parse", "HEAD").stdout, before)

    def test_commit_only_objects_survive_removing_the_source_and_cache(self):
        destinations = [
            self.materialize(
                f"independent-{cached}",
                {**self.repository, "history": "commit-only"},
                cached=cached,
            )
            for cached in (False, True)
        ]
        self.source.rename(self.root / "unavailable-source")
        (self.root / "cache").rename(self.root / "unavailable-cache")
        for destination in destinations:
            with self.subTest(destination=destination.name):
                self.assertEqual(git(destination, "rev-parse", "HEAD^{tree}").stdout.strip(), self.tree)
                self.assertEqual(git(destination, "show", "HEAD:source.py").stdout, "VALUE = 1\n")
                self.assertNotEqual(
                    git(destination, "cat-file", "-e", self.future_blob, check=False).returncode,
                    0,
                )

    def test_wrong_tree_remains_rejected_for_both_commit_only_source_paths(self):
        for cached in (False, True):
            with self.subTest(cached=cached):
                with self.assertRaisesRegex(WorkspaceError, "tree mismatch"):
                    self.materialize(
                        f"wrong-tree-{cached}",
                        {**self.repository, "tree": "0" * 40, "history": "commit-only"},
                        cached=cached,
                    )

    def test_unknown_history_fails_before_creating_a_workspace(self):
        destination = self.root / "invalid-history"
        with self.assertRaisesRegex(WorkspaceError, "unsupported repository history"):
            materialize_git(
                source=self.source, commit=self.commit,
                destination=destination, history="shallow-ish",
            )
        self.assertFalse(destination.exists())


class RepositoryHistoryContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.path = (
            Path(__file__).resolve().parents[1]
            / "suites/repository-intelligence/pilot-v1/tasks/locate-bounded-process-owner.json"
        )
        self.task = json.loads(self.path.read_text(encoding="utf-8"))

    def test_optional_history_is_validated_without_rewriting_frozen_tasks(self):
        original = copy.deepcopy(self.task)
        _validate_definition(self.task, schema_name="task", source=self.path)
        self.assertEqual(self.task, original)
        for history in ("full", "commit-only"):
            with self.subTest(history=history):
                task = copy.deepcopy(self.task)
                task["repository"]["history"] = history
                _validate_definition(task, schema_name="task", source=self.path)
        for history in (None, 1, "shallow-ish"):
            with self.subTest(invalid_history=history):
                task = copy.deepcopy(self.task)
                task["repository"]["history"] = history
                with self.assertRaises(SuiteError):
                    _validate_definition(task, schema_name="task", source=self.path)

    def test_history_scope_is_bound_into_definition_and_execution_identity(self):
        commit_only = copy.deepcopy(self.task)
        commit_only["repository"]["history"] = "commit-only"
        definition_arguments = {
            "experiment": {"id": "fixture", "version": 1},
            "condition": {"id": "fixture"}, "trial": 0, "seed": 1,
        }
        evidence_arguments = {
            "condition": {"id": "fixture"}, "trial": 0, "seed": 1,
            "subject_identity": {}, "agent_identity": {},
            "harness_identity": {}, "environment_identity": {},
            "mutation_identity": None, "agent_answer": None,
            "workspace_root": "workspace", "location_observation": None,
            "agent_trace_sha256": "0" * 64,
        }
        self.assertNotEqual(
            definition_id(task=self.task, **definition_arguments),
            definition_id(task=commit_only, **definition_arguments),
        )
        self.assertNotEqual(
            execution_evidence_id(task=self.task, **evidence_arguments),
            execution_evidence_id(task=commit_only, **evidence_arguments),
        )


if __name__ == "__main__":
    unittest.main()
