"""Model-free coverage of AC02 review handoff, decisions and campaign admission."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from benchmarks.__main__ import main
from benchmarks.harness import campaign_authority as campaign
from benchmarks.harness import oracle_review_runner as runner
from benchmarks.harness.admission import TrialAdmissionError, snapshot_task_inputs
from benchmarks.harness.identity import digest
from benchmarks.harness.oracle_reviews import (
    OracleReviewError,
    admitted_review_digest,
    case_digest,
    oracle_review_path,
    validate_oracle_reviews,
)
from benchmarks.harness.source import _run_git
from benchmarks.harness.suite import SuiteError, load_suite
from benchmarks.harness.workspace import snapshot

BASE = Path(__file__).resolve().parents[1] / "suites/repository-intelligence"


def _decision(row, reviewer, decision="approve"):
    """Synthetic private returns for a disposable copy of the suite only."""
    return {
        "reviewer": reviewer,
        "task_digest": row["task_digest"],
        "case_digest": row["case_digest"],
        "decision": decision,
        "blinded": True,
        "checks": {
            "ambiguity": True,
            "feasibility": True,
            "answer_isolation": True,
            "oracle": True,
        },
        "return_sha256": digest([reviewer, row["case_digest"], decision]),
    }


class ConfusionPilotReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = shutil.copytree(BASE / "agent-confusion-pilot-v1", self.root / "suite")
        self.suite = load_suite(self.path)
        self.review = oracle_review_path(self.suite)
        self.evidence = json.loads(self.review.read_bytes())
        self.rows = self.evidence["tasks"]
        # Exercise pending and rejected states in the disposable copy,
        # independent of the pilot's current real decisions.
        for row in self.rows.values():
            row["reviews"] = []
        self._save()
        provenance = self.path / "provenance.json"
        value = json.loads(provenance.read_text())
        value.update(status="draft-unapproved", frozen=False, admission="pending",
                     oracle_review_sha256=None, gates_pending=["case reviews"])
        provenance.write_text(json.dumps(value), encoding="utf-8")
        self.destination = self.root / "review"

    def _save(self):
        self.review.write_text(json.dumps(self.evidence), encoding="utf-8")
        return hashlib.sha256(self.review.read_bytes()).hexdigest()

    def _approve(self, *reviewers):
        for row in self.rows.values():
            row["reviews"] = [_decision(row, reviewer) for reviewer in reviewers]
        return self._save()

    def _freeze(self, review_hash, pending=()):
        path = self.path / "provenance.json"
        value = json.loads(path.read_bytes())
        value.update(
            status="frozen",
            frozen=True,
            admission="approved",
            gates_pending=list(pending),
            oracle_review_sha256=review_hash,
        )
        path.write_text(json.dumps(value), encoding="utf-8")

    def _admit(self):
        return campaign.admit_campaign(
            suite=self.suite,
            rows=self.suite.trial_definitions(),
            results_root=self.root / "results",
            harness_root=BASE.parents[2],
            cache_root=self.root / "cache",
            work_root=self.root / "work",
        )

    def test_optional_missing_reviews_have_a_complete_blocked_status_and_guide(self):
        other = load_suite(BASE / "pilot-v1")
        status = validate_oracle_reviews(other, require_complete=False)
        self.assertFalse(status["present"])
        self.assertFalse(status["complete"])
        self.assertEqual(status["pending_tasks"], other.experiment["tasks"])
        self.assertEqual(status["missing_review_tasks"], status["pending_tasks"])
        self.assertIsNone(admitted_review_digest(other))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["oracle-review", "--suite", str(other.root)]), 0)
        self.assertIn("BLOCKED", out.getvalue())
        with self.assertRaisesRegex(SystemExit, "missing"):
            main(["oracle-review", "--suite", str(other.root), "--execute"])

    def test_pilot_cannot_discard_the_review_file_or_its_declaration(self):
        self.review.unlink()
        with self.assertRaisesRegex(SystemExit, "evidence is missing"):
            main(["oracle-review", "--suite", str(self.path)])
        del self.suite.experiment["oracle_reviews"]
        (self.path / "experiment.json").write_text(json.dumps(self.suite.experiment))
        with self.assertRaisesRegex(SuiteError, "requires declared"):
            load_suite(self.path)

    def test_draft_is_visible_but_cannot_probe_or_invoke_the_owner_reviewer(self):
        before = self.review.read_bytes()
        args = ["--suite", str(self.path)]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["oracle-review", *args]), 0)
        guide = out.getvalue()
        self.assertIn("BLOCKED: 0/6", guide)
        self.assertIn("--prepare", guide)
        self.assertNotIn("expected owner", guide)
        for task_id in self.suite.experiment["tasks"]:
            self.assertIn(task_id, guide)
        with self.assertRaisesRegex(SystemExit, "two independent approvals"):
            main(["oracle-review-check", *args, "--require-complete"])
        with patch.object(runner, "run_bounded") as run:
            with self.assertRaisesRegex(SystemExit, "--prepare"):
                main(["oracle-review", *args, "--execute"])
            run.assert_not_called()
        self.assertEqual(self.review.read_bytes(), before)
        with patch.object(campaign, "_observe_subject_catalogs") as probe:
            with self.assertRaisesRegex(OracleReviewError, "0/6"):
                self._admit()
            probe.assert_not_called()
        self.assertFalse((self.root / "results").exists())

    def test_both_independent_approvals_and_exact_freeze_needed_before_catalog(self):
        with patch.object(
            campaign, "_observe_subject_catalogs", side_effect=RuntimeError("probe")
        ) as probe:
            self._approve("one")
            with self.assertRaisesRegex(OracleReviewError, "0/6"):
                self._admit()
            seal = self._approve("one", "two")
            self.assertEqual(
                validate_oracle_reviews(self.suite, require_complete=True)["approved_tasks"], 6
            )
            with self.assertRaisesRegex(OracleReviewError, "not frozen"):
                self._admit()
            self._freeze(seal, pending=["calibration"])
            status = validate_oracle_reviews(self.suite, require_complete=True)
            self.assertTrue(status["frozen"])
            self.assertFalse(status["admission_approved"])
            with self.assertRaisesRegex(OracleReviewError, "admission is still pending"):
                self._admit()
            self._freeze("a" * 64)
            with self.assertRaisesRegex(OracleReviewError, "not frozen"):
                self._admit()
            probe.assert_not_called()
            self._freeze(seal)
            self.assertEqual(admitted_review_digest(self.suite), seal)
            with self.assertRaisesRegex(RuntimeError, "probe"):
                self._admit()
            probe.assert_called_once()

    def test_audit_reports_reviews_separately_from_admission_and_rechecks_evidence(self):
        config = self.root / "audit.env"
        config.write_text(
            f"BENCHMARK_SUITE_PATH={self.path}\n"
            f"BENCHMARK_CAMPAIGN_ROOT={self.root}/store\n"
            f"BENCHMARK_HARNESS_REPO_ROOT={BASE.parents[2]}\n"
            "BENCHMARK_AGENT=opencode-native\nBENCHMARK_OPENCODE_AGENT=build\n"
            f"HASHMARKS_BENCH_SOURCE={self.root}/unused\n"
        )
        args = [
            "campaign-audit",
            "--env-file",
            str(config),
            "--cache",
            str(self.root / "cache"),
            "--work",
            str(self.root / "work"),
            "--results",
            str(self.root / "results"),
        ]
        seal = self._approve("one", "two")
        observed = {
            "selected_definitions": [],
            "task_conditions": {},
            "task_inputs": {},
            "oracle_review_sha256": seal,
        }
        with patch("benchmarks.__main__.audit_campaign", return_value=observed):
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(args), 2)
            report = json.loads(out.getvalue())
            self.assertTrue(report["oracle_review"]["complete"])
            self.assertFalse(report["ready_for_campaign"])
            self._freeze(seal)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(args), 0)
            self.assertTrue(json.loads(out.getvalue())["ready_for_campaign"])
            self._freeze(self._approve("different", "reviewers"))
            with self.assertRaisesRegex(SystemExit, "changed during audit"):
                main(args)

    def test_reject_or_revise_cannot_be_outvoted(self):
        for decision in ("reject", "revise"):
            with self.subTest(decision=decision):
                self._approve("one", "two")
                row = self.rows["code_owners-02"]
                row["reviews"].append(_decision(row, "third", decision))
                self._save()
                status = validate_oracle_reviews(self.suite, require_complete=False)
                self.assertEqual(status["non_unique_tasks"], ["code_owners-02"])
                with self.assertRaisesRegex(OracleReviewError, "5/6"):
                    admitted_review_digest(self.suite)
                with self.assertRaisesRegex(OracleReviewError, "revise or retire"):
                    runner.prepare_case_reviews(self.suite, destination=self.destination)

    def test_approval_shape_identity_and_digest_cannot_be_weakened(self):
        row = self.rows["freshness-00"]
        for changes in (
            {"reviewer": "ONE"},
            {"reviewer": "one "},
            {"blinded": 1},
            {"decision": "unique"},
            {"task_digest": "0" * 64},
            {"case_digest": "0" * 64},
            {"checks": {}},
            {"return_sha256": "unverified"},
            {"answer": "private"},
            {"return_sha256": _decision(self.rows["verification-00"], "one")["return_sha256"]},
        ):
            with self.subTest(changes=changes):
                self._approve("one", "two")
                row["reviews"][1].update(changes)
                self._save()
                with self.assertRaises(OracleReviewError):
                    validate_oracle_reviews(self.suite, require_complete=False)
        for field in ("ambiguity", "feasibility", "answer_isolation", "oracle"):
            with self.subTest(field=field):
                self._approve("one", "two")
                row["reviews"][1]["checks"][field] = False
                self._save()
                with self.assertRaisesRegex(OracleReviewError, "invalid case checks"):
                    admitted_review_digest(self.suite)
        row["review_requirement"] = {"minimum_independent_reviews": 1}
        self._approve("one")
        with self.assertRaisesRegex(OracleReviewError, "invalid case review fields"):
            admitted_review_digest(self.suite)

    def test_changed_task_experiment_or_external_grader_invalidates_returns(self):
        self._freeze(self._approve("one", "two"))
        for name in ("cases.json", "oracle.py"):
            with self.subTest(name=name):
                path = self.path / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                with self.assertRaisesRegex(OracleReviewError, "stale case review"):
                    admitted_review_digest(self.suite)
                path.write_bytes(original)
        with (
            patch.dict(self.suite.experiment, version=100),
            self.assertRaisesRegex(OracleReviewError, "stale case review"),
        ):
            admitted_review_digest(self.suite)
        self.suite.tasks["code_owners-02"]["oracle"]["configuration"]["expected"]["path"] = "other"
        with self.assertRaisesRegex(OracleReviewError, "stale oracle review"):
            admitted_review_digest(self.suite)

    def test_review_change_during_admission_prevents_publication(self):
        original = self._approve("one", "two")
        self._freeze(original)

        def change(**kwargs):
            self._freeze(self._approve("different", "reviewers"))
            return {"oracle_review_sha256": original}

        with (
            patch.object(campaign, "_observe_subject_catalogs", return_value=[]),
            patch.object(campaign, "audit_campaign", side_effect=change),
            self.assertRaisesRegex(campaign.CampaignAuthorityError, "changed during admission"),
        ):
            self._admit()
        self.assertFalse((self.root / "results/.campaign/authority.json").exists())

    def test_saved_and_dispatch_paths_recheck_freeze_even_when_review_bytes_match(self):
        rows = self.suite.trial_definitions()
        receipt = {
            "selected_definitions": sorted(row["definition_id"] for row in rows),
            "suite_identity": campaign.campaign_suite_identity(self.suite),
            "oracle_review_sha256": self._approve("one", "two"),
        }
        with (
            patch.object(campaign, "read_campaign", return_value=receipt),
            self.assertRaisesRegex(OracleReviewError, "not frozen"),
        ):
            campaign.verify_saved_campaign(
                suite=self.suite,
                rows=rows,
                results_root=self.root,
                harness_root=BASE.parents[2],
            )
        with (
            patch.object(campaign, "_read_manifest", return_value=receipt),
            self.assertRaisesRegex(campaign.CampaignAuthorityError, "not frozen"),
        ):
            campaign.verify_trial_authority(
                results_root=self.root,
                campaign=receipt,
                admission=SimpleNamespace(suite=self.suite),
            )

    def _local_source(self):
        source = self.root / "source"
        source.mkdir()

        def git(*args):
            return _run_git(source, ("git", *args)).decode().strip()

        git("init", "--template=", "--initial-branch=main")
        git("config", "user.name", "Benchmark fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("commit", "--allow-empty", "-m", "baseline")
        repository = {
            "url": source.as_uri(),
            "commit": git("rev-parse", "HEAD"),
            "tree": git("rev-parse", "HEAD^{tree}"),
            "history": "commit-only",
        }
        (source / "answer.json").write_text("private future object")
        git("add", "answer.json")
        git("commit", "-m", "later answer")
        for task_id, task in self.suite.tasks.items():
            task["repository"] = repository
            (self.path / "tasks" / f"{task_id}.json").write_text(json.dumps(task))
            self.rows[task_id].update(
                repository=repository,
                task_digest=digest(task),
                case_digest=case_digest(self.suite, task),
            )
        self._approve("private-reviewer")

    def test_peer_answer_in_current_tree_blocks_review_and_trial_inputs(self):
        self._local_source()
        # The first five source trees once shipped the sixth task's answer.
        # A shallow checkout still includes files present in the pinned tree.
        source = self.root / "source"
        leaked = source / "benchmarks" / "other" / "tasks" / "code_owners-02.json"
        leaked.parent.mkdir(parents=True)
        leaked.write_bytes((self.path / "tasks" / leaked.name).read_bytes())
        with self.assertRaisesRegex(TrialAdmissionError, "pilot task definition"):
            snapshot_task_inputs(self.suite, source)
        _run_git(source, ("git", "add", "."))
        _run_git(source, ("git", "commit", "-m", "exposed peer task"))
        commit = _run_git(source, ("git", "rev-parse", "HEAD")).decode().strip()
        tree = _run_git(source, ("git", "rev-parse", "HEAD^{tree}")).decode().strip()
        for key, task in self.suite.tasks.items():
            task["repository"].update(commit=commit, tree=tree)
            self.rows[key].update(task_digest=digest(task), case_digest=case_digest(self.suite,task))
        self._approve("one")
        with self.assertRaisesRegex(OracleReviewError, "cannot prepare"):
            runner.prepare_case_reviews(self.suite, destination=self.destination)
        self.assertFalse(self.destination.exists())

    def test_prepare_stages_all_actual_patches_and_fixture_without_answers_or_prior_votes(self):
        self._local_source()
        before = self.review.read_bytes()
        with redirect_stdout(io.StringIO()) as out, patch.object(runner, "run_bounded") as run:
            self.assertEqual(
                main(
                    ["oracle-review", "--suite", str(self.path), "--prepare", str(self.destination)]
                ),
                0,
            )
            run.assert_not_called()
        packets = json.loads(out.getvalue())["packets"]
        self.assertEqual([p["task_id"] for p in packets], self.suite.experiment["tasks"])
        self.assertEqual(self.review.read_bytes(), before)
        for packet in packets:
            task_id = packet["task_id"]
            task = self.suite.tasks[task_id]
            directory = self.destination / packet["packet"]
            self.assertEqual({p.name for p in directory.iterdir()}, {"workspace", "request.json"})
            request = json.loads((directory / "request.json").read_bytes())
            self.assertEqual(
                set(request),
                {
                    "task_id",
                    "task_digest",
                    "case_digest",
                    "prompt",
                    "mode",
                    "allowed_changes",
                    "instructions",
                    "workspace_sha256",
                },
            )
            self.assertEqual(request["prompt"], task["prompt"])
            self.assertEqual(request["case_digest"], self.rows[task_id]["case_digest"])
            self.assertEqual(request["task_digest"], digest(task))
            self.assertNotIn("private-reviewer", json.dumps(request))
            self.assertNotIn("unique owner", request["instructions"])
            if task["mode"] == "edit":
                self.assertIn("partial repairs", request["instructions"])
            if task["oracle"]["adapter"] == "expected-json-v2":
                self.assertIn("ambiguity", request["instructions"])
            workspace = directory / "workspace"
            files = snapshot(workspace)
            self.assertEqual(request["workspace_sha256"], digest(files))
            if task["mutation"]:
                self.assertEqual(sorted(files), sorted(task["mutation"]["changed_paths"]))
            else:
                (fixture,) = task["fixtures"]
                self.assertEqual(list(files), [fixture["target"]])
                self.assertEqual(files[fixture["target"]]["sha256"], fixture["sha256"])
        with self.assertRaisesRegex(OracleReviewError, "new review directory"):
            runner.prepare_case_reviews(self.suite, destination=self.destination)

    def test_failed_staging_publishes_no_partial_packets(self):
        self._local_source()
        fixture = self.suite.tasks["code_owners-02"]["fixtures"][0]
        (self.path / fixture["artifact"]).write_text("changed after validation")
        with self.assertRaisesRegex(OracleReviewError, "cannot prepare"):
            runner.prepare_case_reviews(self.suite, destination=self.destination)
        self.assertFalse(self.destination.exists())
