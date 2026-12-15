"""SVTEST001 controls. Only synthetic approvals, inert Git and fictional hosts."""

from copy import deepcopy
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
import pickle
import tempfile
import unittest
from unittest.mock import Mock, patch

from benchmarks.adapters.completion import CompletionHost
from benchmarks.harness import campaign_authority as authority
from benchmarks.harness import report as native_report
from benchmarks.harness import trusted_http_provider as provider
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.runner import TrialRunnerError, run_trial
from benchmarks.swedish_language import hidden, hidden_oracle, hidden_report, study_report
from benchmarks.tests.hidden_swedish_fixture import HiddenFixture, signed_fixture
from benchmarks.tests.test_model_completion import fixture_repository
from benchmarks.tests.test_swedish_exchange import signed_fixture as public_fixture


class HiddenApprovalTests(unittest.TestCase):
    repo = {"url": "file:///synthetic", "commit": "a" * 40, "tree": "b" * 40}

    def reject(self, options):
        with self.assertRaises(ValueError) as failure:
            hidden.build_suite(**options)
        self.assertNotIn("PRIVATE", str(failure.exception))
        self.assertIsNone(failure.exception.__context__)

    def test_signed_negative_decisions_and_expired_or_inauthentic_authority(self):
        f = HiddenFixture()
        f.build(self.repo)
        for field in ("rights_verified", "reviews_verified", "test_isolated",
                      "provider_disclosure_verified"):
            for value in (False, 1):
                with self.subTest(field=field, value=value):
                    self.reject(f.options(self.repo, **{field: value}))
        self.reject(f.options(self.repo, expires_at=1))
        self.reject(f.options(self.repo, approval_key=f.keys["first"]))
        for change in ({"approval": b""}, {"approval_key": b"4" * 32},
                       {"approval": f.options(self.repo)["approval"] + b"\n"}):
            self.reject({**f.options(self.repo), **change})

    def test_each_scope_pin_is_mandatory(self):
        options = HiddenFixture().options(self.repo)
        for change in ({"timeout_seconds": 29}, {"replicate_ids": (0, 1)},
                       {"repository": {**self.repo, "tree": "0"*40}},
                       {"expected_sha256": digest("changed")}, {"policy_sha256": digest("changed")}):
            self.reject({**options, **change})
        for field in ("provider_sha256", "key_sha256", "permissions", "weights_sha256"):
            altered = deepcopy(options)
            table = altered["models" if field == "weights_sha256" else "targets"]["first"]
            if field == "permissions":
                table[field] = dict.fromkeys(table[field], digest("another permit"))
            else:
                table[field] = digest("other")
            self.reject(altered)

    def test_even_a_fresh_mac_cannot_override_missing_permissions_or_review(self):
        for failure in ("slot", "permission", "overlap", "stale", "dispute", "exposure"):
            f = HiddenFixture()
            test = next(c for c in f.cohort["cases"] if c["id"] == f.ids["syntax"])
            if failure == "slot":
                del f.targets["first"]
            elif failure == "permission":
                f.targets["second"]["permissions"].clear()
            elif failure == "overlap":
                f.cohort["cases"][0]["document"] = test["document"]
            elif failure == "stale":
                test["word"] = digest("new word")
            elif failure == "dispute":
                f.cohort["reviews"][test["id"]][1]["decision"] = "ambiguous"
            else:
                test["exposure"] = "viewed"
                for review in f.cohort["reviews"][test["id"]]:
                    review["task_digest"] = digest(test)
            with self.subTest(failure=failure):
                self.reject(f.options(self.repo))

    def test_missing_extra_or_substituted_private_materials(self):
        f = HiddenFixture()
        for field in ("missing", "extra", "input", "gold", "rubric"):
            options = deepcopy(f.options(self.repo))
            materials = options["materials"]
            row = materials[f.ids["syntax"]]
            if field == "missing":
                del materials[f.ids["syntax"]]
            elif field == "extra":
                materials[digest("extra")] = row
            elif field == "input":
                for arm, raw in row["inputs"].items():
                    row["inputs"][arm] = canonical_json({**json.loads(raw), "text": "PRIVATE drift"})
            elif field == "gold":
                row[field] = canonical_json({"choice_id": "b"})
            else:
                materials[f.ids["boundary"]][field] = canonical_json({
                    "kind": "boundary", "stratum": "derivation",
                })
            with self.subTest(field=field):
                self.reject(options)

    def test_even_reviewed_and_signed_inputs_cannot_carry_gold_fields(self):
        f = HiddenFixture()
        key = f.ids["syntax"]
        row = next(c for c in f.cohort["cases"] if c["id"] == key)
        for arm, raw in f.materials[key]["inputs"].items():
            payload = canonical_json({**json.loads(raw), "gold": "PRIVATE_LEAK"})
            f.materials[key]["inputs"][arm] = payload
            row["inputs"][arm] = sha256(payload).hexdigest()
        for review in f.cohort["reviews"][key]:
            review["task_digest"] = digest(row)
        self.reject(f.options(self.repo))

    def test_build_freezes_callers_materials_and_scope(self):
        f = HiddenFixture()
        suite = f.build(self.repo)
        task = next(t for t in suite.tasks.values()
                    if t["oracle"]["configuration"]["case_id"] == f.ids["syntax"])
        row = f.materials[f.ids["syntax"]]
        original_gold = row["gold"]
        row["inputs"]["original"] = b"PRIVATE_SUBSTITUTION"
        row["gold"] = canonical_json({"choice_id": "b"})
        f.targets["first"]["permissions"].clear()
        f.models["first"]["provider"].clear()
        hidden.validate_suite(suite)
        self.assertEqual(hidden.gold_bytes(suite, task), original_gold)

    def test_serialization_excludes_private_material_and_custodian_key(self):
        options = HiddenFixture().options(self.repo)
        suite = hidden.build_suite(**options)
        serialized = repr(asdict(suite))
        self.assertNotIn(options["approval_key"].decode(), serialized)
        self.assertNotIn("PRIVATE", serialized)
        self.assertNotIn("choice_id", serialized)
        self.assertNotIn("alternatives_sha256", serialized)
        with self.assertRaises(TypeError):
            pickle.dumps(suite)
        with self.assertRaises(AttributeError):
            suite._private = replace(suite._private, read_only=False)
        with self.assertRaises(AttributeError):
            del suite._private

    def test_direct_adapter_cannot_send_to_another_provider(self):
        f = HiddenFixture()
        suite = f.build(self.repo)
        row = suite.trial_definitions()[0]
        slot = row["condition_id"]
        invoke = Mock()
        host = CompletionHost(digest("campaign"), slot, f.keys[slot], invoke,
                              provider_sha256=digest("unapproved"))
        adapter = hidden.HiddenCompletion(slot, f.models[slot])
        result = adapter.run_claimed(
            suite=suite, task=suite.tasks[row["task_id"]],
            condition=suite.expanded_condition(suite.experiment["conditions"][0]),
            host=host, campaign_id=host.campaign_id, definition_id=row["definition_id"],
            trial_id=digest("trial"), attempt=1, replicate_id=0,
        )
        self.assertFalse(result.payload["terminal_complete"])
        invoke.assert_not_called()

    def test_assignment_rejects_cross_task_or_instruction_substitution(self):
        suite = HiddenFixture().build(self.repo)
        row = suite.trial_definitions()[0]
        options = dict(
            suite=suite, task=suite.tasks[row["task_id"]],
            condition=suite.expanded_condition(suite.experiment["conditions"][0]),
            campaign_id=digest("campaign"), definition_id=row["definition_id"],
            trial_id=digest("trial"), attempt=1, replicate_id=0,
        )
        with self.assertRaises(ValueError):
            hidden.HiddenCompletion.assignment(**{**options, "definition_id": digest("foreign")})
        with patch.object(hidden_oracle, "instruction", return_value="PRIVATE_SUBSTITUTION"):
            with self.assertRaisesRegex(ValueError, "^SVTEST001 assignment rejected$"):
                hidden.HiddenCompletion.assignment(**options)


class HiddenExchangeTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        repo = root / "inert"
        self.f = HiddenFixture()
        self.pin = fixture_repository(repo)
        self.suite = self.f.build(self.pin)
        self.rows = self.suite.trial_definitions()
        self.results = root / "private-results"
        self.options = dict(suite=self.suite, harness_root=repo, local_source=repo,
                            cache_root=root / "cache", work_root=root / "work",
                            results_root=self.results)
        self.captures, self.calls = {}, []
        self.opener = self.enterContext(patch("benchmarks.harness.trusted_http_provider.build_opener"))
        self.campaign = authority.admit_campaign(rows=self.rows, **self.options)
        self.assertEqual(len(self.rows), 34)
        self.assertEqual(authority.read_launch_lineage(self.results, self.campaign), ({}, {}))

    def tearDown(self):
        self.opener.assert_not_called()

    def host(self, slot):
        def exchange(expected, request, timeout):
            self.calls.append((expected, request, timeout))
            launch = expected.trial_id, expected.attempt
            key = (expected.case_id, expected.arm)
            reply = self.f.answers[key]
            signer = signed_fixture
            if slot == "second" and expected.arm == "swapped":
                if expected.case_id == self.f.ids["logic"]:
                    raise TimeoutError("PRIVATE_TIMEOUT")
                if expected.case_id == self.f.ids["reading"]:
                    expected = replace(expected, attempt=expected.attempt+1)
                if expected.case_id == self.f.ids["pragmatics"]:
                    expected = replace(expected, model_id="other")
                if expected.case_id == self.f.ids["figurative"]:
                    signer = public_fixture
                if expected.case_id == self.f.ids["syntax"]:
                    reply = "a"
            capture = signer(expected, request, reply, self.f.keys[slot])
            self.captures[launch] = capture
            return capture

        return CompletionHost(self.campaign["campaign_id"], slot, self.f.keys[slot], exchange,
                              provider_sha256=self.f.targets[slot]["provider_sha256"])

    def execute(self, row, host):
        return run_trial(**self.options, campaign=self.campaign, task_id=row["task_id"],
                         condition_id=row["condition_id"], trial_index=row["trial"],
                         completion_host=host)

    def test_wrong_destination_or_key_cannot_consume_a_launch(self):
        row = self.rows[0]
        host = self.host(row["condition_id"])
        for bad in (None, replace(host, key=b"0"*32), replace(host, provider_sha256=digest("other"))):
            with self.assertRaises(TrialRunnerError):
                self.execute(row, bad)
        audit_only = hidden.build_suite(**self.f.options(self.pin), for_report=True)
        hidden.validate_suite(audit_only, for_report=True)
        with patch.dict(self.options, suite=audit_only), self.assertRaises(TrialRunnerError):
            self.execute(row, host)
        with patch.object(hidden.time, "time", return_value=4102444801), self.assertRaises(TrialRunnerError):
            self.execute(row, host)
        task = self.suite.tasks[row["task_id"]]
        with patch.dict(task, {"prompt": "PRIVATE_SUBSTITUTION"}), self.assertRaises(TrialRunnerError):
            self.execute(row, host)
        self.assertFalse(self.calls)
        self.assertEqual(authority.read_launch_lineage(self.results, self.campaign), ({}, {}))

    def test_partial_or_public_campaign_is_rejected_before_publication(self):
        paths = (self.options["local_source"] / "results", self.results.parent / "subset")
        for destination, rows in zip(paths, (self.rows, self.rows[:-1])):
            with self.assertRaisesRegex(authority.CampaignAuthorityError, "private TEST"):
                authority.admit_campaign(**{**self.options, "results_root": destination}, rows=rows)
            self.assertFalse(destination.exists())
        alias = self.results.parent / "alias"
        alias.symlink_to(self.results, target_is_directory=True)
        with patch.dict(self.options, results_root=alias), self.assertRaises(TrialRunnerError):
            self.execute(self.rows[0], self.host("first"))
        self.assertFalse(self.calls)

    def test_https_rechecks_approval_after_reservation_before_opening_socket(self):
        rows = [r for r in self.rows if r["condition_id"] == "first"]
        clock = Mock(return_value=2_000_000_000)

        def delayed(*_):
            clock.return_value = 4102444801
            return True

        reserve, observe = Mock(side_effect=delayed), Mock()

        def host(origin):
            return provider.completion_host(
                suite=self.suite, results_root=self.results, expected_campaign_id=self.campaign["campaign_id"],
                condition_id="first", endpoint=origin + "/v1/chat/completions", approved_origin=origin,
                api_key="FICTIONAL", verification_key=self.f.keys["first"], reserve=reserve, observe=observe,
            )

        with self.assertRaises(ValueError):
            host("https://second.invalid")
        reserve.assert_not_called()
        with patch.object(hidden.time, "time", clock):
            result = self.execute(rows[0], host("https://first.invalid"))
        self.assertEqual(result.status, "INCOMPLETE")
        reserve.assert_called_once()
        self.assertEqual(reserve.call_args.args[2], self.f.targets["first"]["provider_sha256"])
        observe.assert_not_called()
        self.opener.assert_not_called()

        # A still-active reservation can expire while building the TLS opener.
        clock.return_value = 2_000_000_000
        reserve.side_effect = None
        reserve.return_value = True
        socket = Mock()

        def delayed_setup(*_):
            delayed()
            return socket

        with patch.object(hidden.time, "time", clock), \
                patch.object(provider, "build_opener", side_effect=delayed_setup) as setup:
            result = self.execute(rows[1], host("https://first.invalid"))
        self.assertEqual(result.status, "INCOMPLETE")
        setup.assert_called_once()
        socket.open.assert_not_called()
        observe.assert_not_called()

    def test_signed_native_matrix_failures_reuse_and_private_regrade(self):
        self.assertNotIn(b"PRIVATE", canonical_json(self.suite.tasks))
        self.assertNotIn(b"PRIVATE", canonical_json(self.campaign))
        raw = canonical_json(self.f.cohort)
        frozen = study_report.plan(
            suite=self.suite, cohort_raw=raw, campaign_id=self.campaign["campaign_id"],
            mode="matrix", evalshot_commit=self.pin["commit"], evalshot_dirty=False)
        for row in self.rows:
            result = self.execute(row, self.host(row["condition_id"]))
            attempt, request, timeout = self.calls[-1]
            self.assertEqual((attempt.trial_id, attempt.definition_id, attempt.attempt, timeout),
                             (result.trial_id, row["definition_id"], 1, 30))
            self.assertEqual(attempt.receipt_schema, "evalshot.svtest001-completion.v1")
            content = self.f.payloads[attempt.case_id, attempt.arm]
            kind = json.loads(self.f.materials[attempt.case_id]["rubric"])["kind"]
            self.assertEqual(json.loads(request)["messages"], [
                {"role": "system", "content": hidden_oracle.instruction(kind)},
                {"role": "user", "content": content.decode()},
            ])
            self.assertEqual(attempt.input_sha256, sha256(content).hexdigest())
            events = (result.result_dir / "events.jsonl").read_bytes().splitlines()
            started, = [e["payload"] for e in map(json.loads, events) if e["kind"] == "agent.started"]
            self.assertEqual(started["prompt_sha256"], attempt.input_sha256)
            self.assertIsNone(result.diagnostic)
            if row["condition_id"] == "first":
                self.assertEqual(result.status, "PASS")
            if result.status == "INCOMPLETE":
                self.assertNotIn(b"PRIVATE_TIMEOUT", (result.result_dir / "result.json").read_bytes())
        first = self.rows[0]
        self.assertTrue(self.execute(first, self.host(first["condition_id"])).reused)
        self.assertEqual(len(self.calls), 34)
        with self.assertRaisesRegex(native_report.ReportError, "aggregate report"):
            native_report.build_report(suite=self.suite, results_root=self.results)
        # Expiration prevents new dispatch but cannot erase historical evidence.
        with patch.object(hidden.time, "time", return_value=4102444801):
            audit_only = hidden.build_suite(**self.f.options(self.pin), for_report=True)
            report = hidden_report.compare(
                suite=audit_only, results_root=self.results, keys=self.f.keys, captures=self.captures,
                expected_campaign_id=self.campaign["campaign_id"],
            )
            study, receipt = study_report.compare(
                suite=audit_only, cohort_raw=raw, results_root=self.results,
                keys=self.f.keys, captures=self.captures, plan_raw=canonical_json(frozen),
                expected_plan_sha256=digest(frozen))
        self.assertEqual(receipt["report_sha256"], digest(study))
        self.assertEqual(study["accounting"], report["accounting"])
        self.assertEqual(study["multiplicity"], {"method": "HOLM", "planned": 12, "available": 0})
        self.assertFalse(study["all_planned_presentations_gradeable"])
        self.assertEqual(study["by_track"]["syntax"]["by_outcome"]["choice"]
                         ["pairs"][0]["family"]["family_losses"], 1)
        self.assertNotRegex(json.dumps(study), r"PRIVATE|[a-f0-9]{64}|fictional/")
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertFalse(report["model_inference_verified"])
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertNotRegex(json.dumps(report), r"[a-f0-9]{64}|fictional/")
        counts = report["accounting"]
        self.assertEqual((counts["launch_attempts"], counts["gradeable"]), (34, 30))
        self.assertEqual((counts["planned"], counts["published"], counts["agent_timeouts"]), (34, 34, 1))
        self.assertEqual((counts["outcomes"]["PASS"], counts["outcomes"]["FAIL"],
                          counts["outcomes"]["INCOMPLETE"]), (29, 1, 4))
        tracks = report["by_track"]
        self.assertEqual(len(tracks), 8)

        def pair(track, axis):
            return tracks[track]["by_outcome"][axis]["pairs"][0]

        self.assertEqual(pair("compounds", "boundary_compound")["both_correct"], 1)
        self.assertEqual(pair("compounds", "compound_meaning")["both_correct"], 2)
        for axis in ("equivalent", "grammatical"):
            self.assertEqual(pair("synonyms", axis)["both_correct"], 2)
        self.assertEqual(pair("reference", "choice")["both_correct"], 1)
        self.assertEqual(pair("syntax", "choice")["first_only_correct"], 1)
        self.assertEqual(pair("figurative", "figurative")["missing"], 2)
        for track in ("logic", "reading", "pragmatics"):
            self.assertEqual(pair(track, "choice")["missing"], 1)
