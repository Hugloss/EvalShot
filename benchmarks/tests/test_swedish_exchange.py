"""Use the real native lifecycle and bounded oracle with a synthetic host."""

from dataclasses import asdict, replace
from hashlib import sha256
import hmac
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.adapters.swedish import Capture, CompletionHost
from benchmarks.harness import campaign_authority as authority
from benchmarks.harness.admission import _git_value
from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.identity import digest
from benchmarks.harness.runner import TrialRunnerError, run_trial
from benchmarks.swedish_language import development, trials, verified_pairs


def signed_fixture(expected, request, answer, key):
    response = canonical({"model": expected.model_id, "choices": [{
        "index": 0, "finish_reason": "stop",
        "message": {"role": "assistant", "content": answer},
    }]})
    record = {
        "schema": "evalshot.swlang001-completion.v1", "attempt": asdict(expected),
        "request_bytes": len(request), "response_bytes": len(response),
        "response_sha256": sha256(response).hexdigest(),
        "http_status": 200, "finish_reason": "stop",
    }
    record["mac_sha256"] = hmac.new(
        key, b"evalshot.swlang001-completion.v1\0" + canonical(record), sha256,
    ).hexdigest()
    return Capture(request, response, canonical(record))


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        repo = root / "inert"
        repo.mkdir()
        _git_value(repo, ("git", "init", "--template=", "-q"))
        _git_value(repo, ("git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                          "commit", "--allow-empty", "-qm", "inert test workspace"))
        pin = {"url": repo.as_uri(), "commit": _git_value(repo, ("git", "rev-parse", "HEAD")),
               "tree": _git_value(repo, ("git", "rev-parse", "HEAD^{tree}"))}
        self.keys = {"first": b"1" * 32, "second": b"2" * 32}
        models = {
            slot: {"model": "fictional/" + slot, "weights_sha256": digest(slot),
                   "provider": {"host_build_sha256": digest("host"), "runtime_sha256": digest(slot)},
                   "temperature": 0, "max_tokens": 16}
            for slot in self.keys
        }
        self.suite = trials.build_suite(repository=pin, models=models,
                                        case_ids=("sw01-d71d9a",), replicate_ids=(7,))
        self.results = root / "private-results"
        self.options = dict(suite=self.suite, harness_root=repo, local_source=repo,
                            cache_root=root / "cache", work_root=root / "work",
                            results_root=self.results)
        self.rows = self.suite.trial_definitions()
        self.captures = {}
        self.calls = []

    def admit(self):
        self.campaign = authority.admit_campaign(rows=self.rows, **self.options)
        self.assertFalse(self.calls)
        self.assertEqual(authority.read_launch_lineage(self.results, self.campaign), ({}, {}))

    def host(self, slot):
        def exchange(expected, request, timeout):
            payload = json.loads(request)["messages"]
            self.calls.append((expected, payload, timeout))
            answer = "b" if slot == "first" and expected.arm == "swapped" else "a"
            capture = signed_fixture(expected, request, answer, self.keys[slot])
            self.captures[expected.trial_id, expected.attempt] = capture
            return capture

        return CompletionHost(self.campaign["campaign_id"], slot, self.keys[slot], exchange)

    def execute(self, row, host, **kwargs):
        return run_trial(**self.options, campaign=self.campaign, task_id=row["task_id"],
                         condition_id=row["condition_id"], trial_index=row["trial"],
                         completion_host=host, **kwargs)

    def compare(self):
        return verified_pairs.compare(
            suite=self.suite, results_root=self.results, keys=self.keys, captures=self.captures,
            expected_campaign_id=self.campaign["campaign_id"],
        )

    def test_native_launch_reuse_and_reconciliation(self):
        self.admit()
        for row in self.rows:
            host = self.host(row["condition_id"])
            result = self.execute(row, host)
            expected, messages, timeout = self.calls[-1]
            self.assertEqual((expected.trial_id, expected.definition_id, expected.attempt),
                             (result.trial_id, row["definition_id"], 1))
            self.assertEqual((expected.replicate_id, timeout), (7, 30))
            self.assertEqual(messages[0]["content"], development.INSTRUCTION)
            self.assertIn(json.loads(messages[1]["content"]), development.inputs())
            self.assertEqual(result.status, "FAIL" if host.condition_id == "second"
                             and expected.arm == "swapped" else "PASS")
        self.assertTrue(self.execute(self.rows[0], self.host("first")).reused)
        self.assertEqual(len(self.calls), 4)
        report = self.compare()
        self.assertEqual(report["campaign_qualification"], "UNQUALIFIED")
        self.assertEqual(report["accounting"]["gradeable"], 4)
        pair = report["by_track"]["syntax"]["pairs"][0]
        self.assertEqual((pair["gradeable"], pair["first_only_correct"]), (1, 1))
        capture_id = next(iter(self.captures))
        saved = self.captures.pop(capture_id)
        self.assertEqual(self.compare()["by_track"]["syntax"]["pairs"][0]["gradeable"], 0)
        self.captures[capture_id] = replace(saved, response=saved.response + b" ")
        self.assertEqual(self.compare()["by_track"]["syntax"]["pairs"][0]["missing"], 1)

    def test_host_failures_do_not_grade_reveal_or_retry(self):
        self.admit()
        attempts = []

        def fail(expected, request, timeout):
            attempts.append(expected)
            if len(attempts) == 1:
                raise TimeoutError("PRIVATE_TIMEOUT")
            if len(attempts) == 2:
                raise ValueError("PRIVATE_CREDENTIAL")
            capture = signed_fixture(expected, request, "PRIVATE_RESPONSE", b"!" * 32)
            if len(attempts) == 3:
                return replace(capture, receipt=None)
            return capture

        for row in self.rows:
            result = self.execute(row, replace(self.host(row["condition_id"]), exchange=fail))
            self.assertEqual(result.status, "INCOMPLETE")
            for path in result.result_dir.iterdir():
                self.assertNotIn(b"PRIVATE_", path.read_bytes())
        self.assertEqual(len(attempts), 4)
        counts = self.compare()["accounting"]
        self.assertEqual((counts["agent_timeouts"], counts["gradeable"],
                          counts["explicit_abstentions"]), (1, 0, 0))

    def test_missing_or_different_host_cannot_consume_a_launch(self):
        self.admit()
        for host in (None, self.host("second"), replace(self.host("first"), campaign_id=digest("x"))):
            with self.assertRaises(TrialRunnerError):
                self.execute(self.rows[0], host)
        self.assertFalse(self.calls)
        self.assertEqual(authority.read_launch_lineage(self.results, self.campaign), ({}, {}))

    def test_mutated_command_or_adapter_rejected_before_materialization(self):
        self.suite.tasks[self.rows[0]["task_id"]]["oracle"]["configuration"]["health_argv"] = ["bad"]
        self.suite.agents["first"]["adapter"] = "codex"
        with patch("benchmarks.harness.admission.materialize_repository") as materialize:
            with self.assertRaisesRegex(RuntimeError, "invalid Swedish development suite"):
                self.admit()
            materialize.assert_not_called()

    def test_progress_callback_cannot_replace_the_admitted_question(self):
        self.admit()
        row = self.rows[0]
        task = self.suite.tasks[row["task_id"]]
        original = task["prompt"]

        def change(stage):
            if stage == "agent-execution":
                task["prompt"] = "PRIVATE_SUBSTITUTION"
                self.suite.agents["first"]["configuration"]["model"] = "new-model"

        self.execute(row, self.host("first"), on_progress=change)
        expected, messages, _ = self.calls[0]
        self.assertEqual(messages[1]["content"], original)
        self.assertEqual(expected.model_id, "fictional/first")
