"""Model-free caller readback through the ordinary campaign and bundle writers."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import shutil
import tempfile
import unittest

from benchmarks.harness.caller_readback import CallerReadbackError, read_caller_campaign
from benchmarks.harness.campaign_authority import claim_launch, record_interrupted_attempt
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.receipt import write_receipt
from benchmarks.harness.report import ReportError, validate_comparability
from benchmarks.tests.test_caller_review import CallerFixture


class CallerReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Build two real control campaigns once. Destructive checks use fresh
        # copies of the result store, never the originals or shared inputs.
        cls.root = Path(cls.enterClassContext(tempfile.TemporaryDirectory())).resolve()
        cls.fixtures = {}
        for comparator, channel in (("bare", "CLI"), ("baseline", "MCP")):
            fixture = CallerFixture(cls.root / comparator, comparator=comparator, channel=channel)
            fixture.admit()
            cls.fixtures[comparator] = fixture
            if comparator == "baseline":
                shutil.copytree(fixture.results_root, cls.root / "unlaunched")
            for row in fixture.suite.trial_definitions()[:2]:
                fixture.run(row)

    def setUp(self):
        self.fixture = self.fixtures["bare"]
        destination = Path(self.enterContext(tempfile.TemporaryDirectory())) / "results"
        self.results = shutil.copytree(self.fixture.results_root, destination)

    def read(self):
        return read_caller_campaign(suite=self.fixture.suite, results_root=self.results)

    def test_two_build_and_bare_projections_preserve_full_authority(self):
        for comparator, fixture in self.fixtures.items():
            with self.subTest(comparator=comparator):
                rows = fixture.suite.trial_definitions()
                slots = read_caller_campaign(suite=fixture.suite, results_root=fixture.results_root)
                self.assertEqual([s.definition_id for s in slots], [r["definition_id"] for r in rows])
                self.assertEqual({s.campaign_id for s in slots}, {fixture.campaign["campaign_id"]})
                self.assertEqual({s.subject_id for s in slots}, {comparator, "candidate"})
                self.assertEqual([s.status for s in slots], ["verified"] * 2 + ["unlaunched"] * 2)
                receipts = [s.bundle.receipt for s in slots if s.bundle]
                self.assertEqual(len({r["trial_id"] for r in receipts}), 2)
                # Nothing has been normalized in the receipts or legacy report.
                with self.assertRaisesRegex(ReportError, "mixed environment authority"):
                    validate_comparability(receipts)

    def test_distinguishes_unlaunched_lost_and_retired_without_admitting_retries(self):
        first = self.read()[0]
        self.assertEqual(first.status, "verified")
        (self.results / first.trial_id).rename(self.results.parent / "lost")
        self.assertEqual(self.read()[0].status, "missing")
        options = dict(results_root=self.results, campaign=self.fixture.campaign,
                       definition_id=first.definition_id, trial_id=first.trial_id)
        record_interrupted_attempt(**options)
        slots = self.read()
        self.assertEqual(slots[0].status, "missing")
        self.assertEqual(slots[0].trial_id, first.trial_id)
        self.assertIsNone(slots[0].bundle)
        self.assertEqual(slots[1].status, "verified")
        self.assertTrue(all(s.status == "unlaunched" and s.trial_id is None for s in slots[2:]))
        claim_launch(**options)
        with self.assertRaisesRegex(CallerReadbackError, "retries"):
            self.read()

    def test_swapped_claim_and_invalid_receipt_are_not_missing_results(self):
        first = self.read()[0]
        claim = self.results / ".campaign/claims" / (first.definition_id + ".json")
        original = claim.read_bytes()
        claim.write_bytes(original.replace(first.trial_id.encode(), b"f" * 64))
        with self.assertRaises(CallerReadbackError):
            self.read()
        claim.write_bytes(original)
        directory = self.results / first.trial_id
        for name in ("result.json", "result.sha256", "completion.json"):
            (directory / name).unlink()
        receipt = first.bundle.receipt
        receipt["execution"]["authority_epoch"]["epoch"] = 2
        write_receipt(directory, receipt)
        with self.assertRaisesRegex(CallerReadbackError, "epoch"):
            self.read()
        (directory / "agent-trace.jsonl").write_text("changed")
        with self.assertRaisesRegex(CallerReadbackError, "bundle"):
            self.read()

    def test_unrelated_environment_drift_and_bad_pins_block_even_before_launch(self):
        self.fixture = self.fixtures["baseline"]
        self.results = shutil.copytree(self.root / "unlaunched", self.results.parent / "empty")
        self.assertEqual({s.status for s in self.read()}, {"unlaunched"})
        manifest = self.results / ".campaign/authority.json"
        task_id = self.fixture.suite.experiment["tasks"][0]
        for field in ("common", "variable", "pin", "host", "selection", "tools", "guide"):
            with self.subTest(field=field):
                changed = deepcopy(self.fixture.campaign)
                candidate = changed["task_conditions"][task_id]["candidate"]
                if field == "common":
                    candidate["environment"]["caller_common_sha256"] = "0" * 64
                if field == "variable":
                    candidate["environment"]["environment_variables"].append("ZZZ_UNDECLARED")
                if field == "pin":
                    candidate["subject"]["observed"]["executable_sha256"] = "e" * 64
                if field == "host":
                    candidate["agent"]["reasoning_effort"] = "high"
                if field == "selection":
                    changed["selected_definitions"].pop()
                if field == "tools":
                    candidate["agent"]["native_config_observation"]["tools"].append("write")
                if field == "guide":
                    candidate["agent"]["native_config_observation"]["guidance_sha256"] = "a" * 64
                changed.pop("campaign_id")
                changed["campaign_id"] = digest(changed)
                manifest.write_bytes(canonical_json(changed))
                with self.assertRaises(CallerReadbackError):
                    self.read()
        manifest.write_bytes(canonical_json(self.fixture.campaign))
        stale = deepcopy(self.fixture.suite)
        stale.tasks[task_id]["prompt"] += " changed"
        with self.assertRaises(CallerReadbackError):
            read_caller_campaign(suite=stale, results_root=self.results)
