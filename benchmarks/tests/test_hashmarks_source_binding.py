"""Model-free readiness of independently pinned Hashmarks installations."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

from benchmarks.adapters.hashmarks import HashmarksSubject
from benchmarks.config import BenchmarkConfig
from benchmarks.harness.admission import _native_subject_preparation, admit_trial
from benchmarks.harness.model import Observation, ParticipantIdentity, SubjectLifecycleMode, TrialStatus
from benchmarks.harness.readiness import _subject_runtime_check
from benchmarks.harness.runtime_authority import required_runtime_authority, transport_runtime_authority
from benchmarks.harness.suite import SuiteDefinition, SuiteError, load_runtime_suite, load_suite
from benchmarks.harness.workspace import _run_git


PILOT = Path(__file__).resolve().parents[1] / "suites/repository-intelligence/pilot-v1"
KEYS = {
    "baseline": "HASHMARKS_BENCH_BASELINE_SOURCE",
    "candidate": "HASHMARKS_BENCH_CANDIDATE_SOURCE",
}


def installation(root: Path, role: str) -> dict:
    root.mkdir()
    (root / ".gitignore").write_text(".venv/\n")
    (root / "revision").write_text(role + "\n")
    _run_git(root, ("git", "init", "-q", "--object-format=sha1"))
    _run_git(root, ("git", "add", ".gitignore", "revision"))
    _run_git(root, (
        "git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", role,
    ))
    commit, tree = _run_git(root, ("git", "rev-parse", "HEAD", "HEAD^{tree}")).decode().split()
    launcher = root / ".venv/bin/hashmarks"
    launcher.parent.mkdir(parents=True)
    # Reject the generic --version probe and every command other than version.
    launcher.write_text(f'#!/bin/sh\n[ "$*" = version ] || exit 2\necho {role}\n')
    launcher.chmod(0o755)
    return {
        "id": role,
        "adapter": "hashmarks",
        "configuration": {"source_binding": {
            "role": role, "commit": commit, "tree": tree,
            "executable_sha256": hashlib.sha256(launcher.read_bytes()).hexdigest(),
        }},
    }


class HashmarksSourceBindingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.roots = {role: self.root / f"{role} source" for role in KEYS}
        subjects = {role: installation(path, role) for role, path in self.roots.items()}
        subjects["none"] = {"id": "none", "adapter": "none"}
        self.suite = SuiteDefinition(
            self.root,
            {"conditions": [
                {"id": f"review-{name}", "subject": name, "agent": "reader"}
                for name in subjects
            ]},
            {}, subjects, {"reader": {"adapter": "codex"}},
        )
        self.env = {key: str(self.roots[role]) for role, key in KEYS.items()}

    def check(self, role, env):
        env_file = self.root / "runtime.env"
        env_file.write_text("".join(f"{key}={value}\n" for key, value in env.items()))
        config = BenchmarkConfig.load(env_file, host={"PATH": os.environ["PATH"]})
        with tempfile.TemporaryDirectory(dir=self.root) as scratch:
            return _subject_runtime_check(
                self.suite, role, Path(scratch), config.runtime_environment(),
            )

    def test_only_selected_arms_require_their_source(self):
        for selected, expected in (
            (["none"], ()),
            (["none", "candidate"], (KEYS["candidate"],)),
            (["baseline"], (KEYS["baseline"],)),
            (["candidate", "baseline"], tuple(sorted(KEYS.values()))),
        ):
            with self.subTest(selected=selected):
                rows = [{"condition_id": f"review-{name}"} for name in selected]
                self.assertEqual(required_runtime_authority(self.suite, rows), expected)

    def test_both_real_launchers_pass_version_under_the_same_mcp_name(self):
        observed = set()
        expose = HashmarksSubject.mcp_exposure

        def record(subject, context):
            exposure = expose(subject, context)
            observed.add((exposure.name, exposure.command))
            return exposure

        with patch.object(HashmarksSubject, "mcp_exposure", record):
            for role in KEYS:
                with self.subTest(role=role):
                    result = self.check(role, self.env)
                    self.assertTrue(result.ok, result.reason)
                    self.assertEqual(observed, {
                        ("hashmarks", str(self.roots[role] / ".venv/bin/hashmarks"))
                    })
                    observed.clear()

    def test_shared_or_swapped_paths_cannot_supply_a_missing_or_wrong_arm(self):
        before, after = self.env[KEYS["baseline"]], self.env[KEYS["candidate"]]
        for env in (
            {KEYS["baseline"]: before, "HASHMARKS_BENCH_SOURCE": after},
            {KEYS["baseline"]: after, KEYS["candidate"]: before},
            {KEYS["baseline"]: before, KEYS["candidate"]: before},
        ):
            with self.subTest(env=env):
                self.assertFalse(self.check("candidate", env).ok)

    def test_rejects_source_or_launcher_drift_even_when_version_still_works(self):
        role = "candidate"
        root = self.roots[role]
        for relative in ("revision", "untracked", ".venv/bin/hashmarks"):
            path = root / relative
            original = path.read_bytes() if path.exists() else None
            with self.subTest(relative=relative):
                path.write_bytes((original or b"") + b"# changed\n")
                self.assertFalse(self.check(role, self.env).ok)
            if original is None:
                path.unlink()
            else:
                path.write_bytes(original)

    def test_checks_each_git_pin_independently_of_the_executable(self):
        binding = self.suite.subjects["candidate"]["configuration"]["source_binding"]
        for field in ("commit", "tree"):
            with self.subTest(field=field), patch.dict(binding, {field: "a" * 40}):
                self.assertFalse(self.check("candidate", self.env).ok)

    def test_controller_paths_are_selected_only_for_bound_subjects(self):
        shared = "HASHMARKS_BENCH_SOURCE"
        source = {**self.env, shared: "/legacy"}
        legacy = load_suite(PILOT)
        for options, expected in (
            ({}, {shared: "/legacy"}),  # direct evidence
            ({"suite": legacy, "subject_id": "none"}, {shared: "/legacy"}),
            ({"suite": legacy, "subject_id": "hashmarks"}, {shared: "/legacy"}),
            ({"suite": self.suite, "subject_id": "none"}, {}),
            ({"suite": self.suite, "subject_id": "candidate"},
             {shared: self.env[KEYS["candidate"]]}),
        ):
            destination = {}
            transport_runtime_authority(source, destination, **options)
            self.assertEqual(destination, expected)
        for invalid in (
            {"BENCHMARK_PASSTHROUGH_ENV_KEYS": KEYS["baseline"]},
            {KEYS["candidate"]: "relative"},
            {KEYS["candidate"]: ""},
        ):
            destination = {}
            with self.assertRaises(ValueError):
                transport_runtime_authority(
                    {**source, **invalid}, destination, suite=self.suite, subject_id="candidate",
                )
            self.assertEqual(destination, {})

    def test_loader_rejects_missing_mislabeled_or_duplicate_build_pins(self):
        directory = self.root / "suite"
        (directory / "subjects").mkdir(parents=True)
        shutil.copytree(PILOT / "agents", directory / "agents")
        pilot = load_suite(PILOT)
        conditions = [
            dict(pilot.experiment["conditions"][0], id=role, subject=role) for role in KEYS
        ]
        (directory / "experiment.json").write_text(json.dumps({
            **pilot.experiment, "conditions": conditions,
        }))
        for role in KEYS:
            (directory / "subjects" / f"{role}.json").write_text(json.dumps({
                **pilot.subjects["hashmarks"], **self.suite.subjects[role],
            }))
        valid = load_runtime_suite(directory)
        candidate = valid.subjects["candidate"]
        pin = candidate["configuration"]["source_binding"]
        other = valid.subjects["baseline"]["configuration"]["source_binding"]
        for invalid in (
            {}, {"source_binding": None},
            *({"source_binding": {**pin, **delta}} for delta in (
                {"commit": other["commit"]}, {"tree": other["tree"]},
                {"role": "baseline"}, {"role": "unused"}, {"tree": "truncated"},
                {"executable_sha256": "z" * 64}, {"root": "/unexpected"},
            )),
        ):
            with self.subTest(invalid=invalid):
                (directory / "subjects/candidate.json").write_text(json.dumps({
                    **candidate, "configuration": invalid,
                }))
                with self.assertRaisesRegex(SuiteError, "source_binding"):
                    load_runtime_suite(directory)

    def test_pinned_launcher_rejects_symlink_even_for_identical_content(self):
        launcher = self.roots["baseline"] / ".venv/bin/hashmarks"
        target = self.root / "other-copy"
        launcher.rename(target)
        launcher.symlink_to(target)
        self.assertFalse(self.check("baseline", self.env).ok)

    def test_native_digest_and_drift_before_and_after_admission(self):
        suite = load_suite(PILOT)
        suite.subjects.pop("hashmarks")
        suite.subjects.update({role: self.suite.subjects[role] for role in KEYS})
        condition = suite.experiment["conditions"][1]
        condition["subject"] = "candidate"
        pin = suite.subjects["candidate"]["configuration"]["source_binding"]
        native = {
            "verified": True, "subject": "hashmarks",
            "executable_sha256": pin["executable_sha256"],
        }
        prepared = Observation({
            "available": True, "native_subject_identity": native,
            "mcp_exposure": {"name": "hashmarks"},
        }, "")
        agent = Mock()
        agent.identity.return_value = ParticipantIdentity("fixture", "agent", "1")
        agent.subject_lifecycle_mode.return_value = SubjectLifecycleMode.AGENT_NATIVE
        agent.prepare.return_value = prepared

        def materialize(**kwargs):
            kwargs["destination"].mkdir()

        with (
            patch("benchmarks.harness.admission.materialize_repository", materialize),
            patch("benchmarks.harness.admission.build_agent", return_value=agent),
            patch("benchmarks.harness.admission.seed_codex_auth", return_value="fixture"),
            admit_trial(
                suite=suite, task_id="locate-bounded-process-owner",
                condition_id=condition["id"], trial_index=0,
                harness_root=self.root, harness_authority={"repository": "fixture"},
                cache_root=self.root / "cache", work_root=self.root / "runs",
                source=self.env,
            ) as admission,
        ):
            self.assertEqual(admission.initial_outcome(), (None, None))
            self.assertEqual(admission.context.environment["HASHMARKS_BENCH_SOURCE"],
                             str(self.roots["candidate"]))
            with patch.dict(native, {"executable_sha256": "0" * 64}):
                self.assertFalse(_native_subject_preparation(
                    admission.subject, prepared,
                ).payload["available"])
            (self.roots["candidate"] / "revision").write_text("changed")
            self.assertEqual(admission.initial_outcome()[0], TrialStatus.INCOMPLETE)
            with self.assertRaisesRegex(ValueError, "clean"):
                admission.cleanup_subject()
            with self.assertRaisesRegex(ValueError, "clean"):
                admission.subject.cleanup(admission.context)
            agent.run.assert_not_called()
