"""Model-free lifecycle controls for ordinary multilingual completion suites."""

from dataclasses import asdict, replace
from hashlib import sha256
import hmac
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from benchmarks.adapters.completion import Capture, CompletionHost
from benchmarks.adapters.registry import build_oracle
from benchmarks.harness import campaign_authority as authority
from benchmarks.harness import trusted_http_provider as provider
from benchmarks.harness.admission import TrialAdmissionError, _git_value
from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.identity import digest
from benchmarks.harness.model import Observation
from benchmarks.harness.preflight import preflight_trial
from benchmarks.harness.runner import TrialRunnerError, run_trial
from benchmarks.harness.suite import load_suite
from benchmarks.tests.test_trusted_http_provider import FakeOpener, FakeResponse


INSTRUCTION = 'Return a JSON object with the key "answer" in the question language.'
QUESTIONS = {
    "english": ("What is the capital of Italy?", "Rome"),
    "spanish": ("¿Cuál es la capital de Francia?", "París"),
}
KEY = b"synthetic-test-secret-for-offline-completions"


def fixture_repository(path):
    path.mkdir(parents=True, exist_ok=True)
    _git_value(path, ("git", "init", "--template=", "-q"))
    _git_value(path, ("git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                      "commit", "--allow-empty", "-qm", "inert test workspace"))
    return {"url": path.as_uri(), "commit": _git_value(path, ("git", "rev-parse", "HEAD")),
            "tree": _git_value(path, ("git", "rev-parse", "HEAD^{tree}"))}


def write_suite(root, repository):
    def write(name, record):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(canonical(record))

    write("experiment.json", {
        "id": "capitals", "version": 1, "suite": "geography", "tasks": list(QUESTIONS),
        "conditions": [{"id": "first", "agent": "first", "subject": "none",
                        "trials": 1, "replicate_ids": [7]}],
        "scoring": {"id": "exact", "version": 1, "metrics": ["semantic_success"]},
    })
    write("subjects/none.json", {
        "id": "none", "adapter": "none", "kind": "control",
        "identity": {"id": "none", "version": "1"}, "configuration": {}, "capabilities": [],
    })
    write("agents/first.json", {
        "id": "first", "adapter": "model-completion", "capabilities": [],
        "identity": {"id": "first", "version": "1"},
        "configuration": {
            "instruction": INSTRUCTION, "model": "fictional/first", "weights_sha256": digest("weights"),
            "provider": {"host_build_sha256": digest("build"), "runtime_sha256": digest("runtime")},
            "temperature": 0, "max_tokens": 16,
        },
    })
    for name, (question, answer) in QUESTIONS.items():
        write(f"tasks/{name}.json", {
            "id": name, "version": 1, "repository": repository, "prompt": question,
            "mode": "read_only", "mutation": None,
            "budgets": {"timeout_seconds": 30, "max_tool_calls": 0, "max_output_bytes": 2_097_152},
            "contamination": {"allowed_change_globs": [], "allowed_generated_globs": []},
            "oracle": {"adapter": "expected-json-v2", "identity": {"id": "exact", "version": "2"},
                       "configuration": {"expected": {"answer": answer}}},
        })
    return load_suite(root)


def signed_capture(expected, request, answer, key, *, usage=None):
    """Independently sign fictional response bytes for a single attempt."""
    response = canonical({**({"usage": usage} if usage is not None else {}),
                          "model": expected.model_id, "choices": [{
        "index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": answer},
    }]})
    record = {
        "schema": "evalshot.model-completion.v1", "attempt": asdict(expected),
        "request_bytes": len(request), "response_bytes": len(response),
        "response_sha256": sha256(response).hexdigest(),
        "http_status": 200, "finish_reason": "stop",
    }
    record["mac_sha256"] = hmac.new(
        key, b"evalshot.model-completion.v1\0" + canonical(record), sha256,
    ).hexdigest()
    return Capture(request, response, canonical(record))


class ModelCompletionTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        repo = root / "inert"
        self.suite = write_suite(root / "suite", fixture_repository(repo))
        self.options = dict(suite=self.suite, harness_root=repo, local_source=repo,
                            cache_root=root / "cache", work_root=root / "work",
                            results_root=root / "results")

    def admit(self):
        return authority.admit_campaign(rows=self.suite.trial_definitions(), **self.options)

    def test_preflight_needs_no_host_and_execution_requires_one_before_setup(self):
        trial = dict(task_id="english", condition_id="first", trial_index=0)
        with patch("benchmarks.harness.trusted_http_provider.build_opener") as opener, \
                patch("benchmarks.harness.host_input_attestation.load_host_key") as credentials:
            self.assertEqual(preflight_trial(**self.options, **trial).status, "READY")
            campaign = self.admit()
            with patch("benchmarks.harness.admission.materialize_repository") as materialize:
                with self.assertRaises(TrialRunnerError):
                    run_trial(**self.options, campaign=campaign, **trial)
                materialize.assert_not_called()
            credentials.assert_not_called()
            opener.assert_not_called()
        self.assertEqual(authority.read_launch_lineage(self.options["results_root"], campaign), ({}, {}))

    def test_one_host_two_languages_independent_grades_and_no_replay(self):
        campaign = self.admit()
        calls = []

        def exchange(expected, request, timeout):
            # The same signed fixture answer passes English and fails Spanish.
            capture = signed_capture(expected, request, '{"answer":"Rome"}', KEY)
            calls.append((expected, request, timeout, capture))
            return capture

        host = CompletionHost(campaign["campaign_id"], "first", KEY, exchange)
        for row, status in zip(self.suite.trial_definitions(), ("PASS", "FAIL"), strict=True):
            task = row["task_id"]
            trial = dict(campaign=campaign, task_id=task, condition_id="first",
                         trial_index=0, completion_host=host)
            result = run_trial(**self.options, **trial)
            self.assertEqual(result.status, status)
            expected, request, timeout, capture = calls[-1]
            self.assertNotIn("arm", asdict(expected))
            self.assertEqual((expected.trial_id, expected.definition_id, expected.replicate_id, timeout),
                             (result.trial_id, row["definition_id"], 7, 30))
            question, gold = QUESTIONS[task]
            self.assertEqual(json.loads(request), {
                "model": "fictional/first", "temperature": 0, "max_tokens": 16,
                "messages": [{"role": "system", "content": INSTRUCTION},
                             {"role": "user", "content": question}],
            })
            receipt = json.loads((result.result_dir / "result.json").read_bytes())
            self.assertEqual(receipt["execution"]["agent_terminal"]["receipt_sha256"],
                             sha256(capture.receipt).hexdigest())
            grade = receipt["scoring"]["oracle_grade"]
            self.assertEqual((grade["actual"], grade["expected"]), ({"answer": "Rome"}, {"answer": gold}))
            self.assertTrue(run_trial(**self.options, **trial).reused)
        self.assertEqual(len(calls), 2)

    def test_missing_and_forged_receipts_leave_no_grade_or_private_answer(self):
        campaign = self.admit()
        captures = []

        def unverified(expected, request, timeout):
            capture = signed_capture(expected, request, "PRIVATE_RESPONSE", b"!" * 32)
            captures.append(capture if captures else replace(capture, receipt=None))
            return captures[-1]

        host = CompletionHost(campaign["campaign_id"], "first", KEY, unverified)
        grade = self.enterContext(patch("benchmarks.adapters.oracles.ExpectedJsonOracle.grade"))
        for task in QUESTIONS:
            result = run_trial(**self.options, campaign=campaign, task_id=task,
                               condition_id="first", trial_index=0, completion_host=host)
            self.assertEqual(result.status, "INCOMPLETE")
            receipt = json.loads((result.result_dir / "result.json").read_bytes())
            self.assertIsNone(receipt["execution"]["agent_answer"])
            grade.assert_not_called()
            for path in result.result_dir.iterdir():
                if path.is_file():
                    raw = path.read_bytes()
                    self.assertNotIn(b"PRIVATE_RESPONSE", raw)
                    self.assertNotIn(KEY, raw)
        self.assertEqual(len(captures), 2)

    def test_general_adapter_cannot_relabel_the_reserved_swedish_suite(self):
        self.suite.experiment["suite"] = "SWLANG001DEV001"
        with patch("benchmarks.harness.admission.materialize_repository") as materialize:
            with self.assertRaises(TrialAdmissionError):
                self.admit()
            materialize.assert_not_called()

    def test_grade_requires_unambiguous_json_with_matching_types(self):
        definition = self.suite.tasks["english"]["oracle"]
        definition["configuration"]["expected"] = {"ok": True}
        oracle = build_oracle(definition, timeout_seconds=5)
        for answer, passed in (
            ('{"ok":true}', True), ('{"ok":1}', False),
            ('{"ok":false,"ok":true}', False), ('{"ok":NaN}', False),
            (r'{"ok":"\ud800"}', False),
        ):
            with self.subTest(answer=answer):
                grade = oracle.grade(None, Observation({"final_message": answer}, ""))
                self.assertIs(grade.payload["passed"], passed)
                canonical(grade.payload)

    def test_unselected_task_cannot_start_preflight_work(self):
        self.suite.experiment["tasks"].remove("spanish")
        self.suite.tasks["spanish"]["oracle"]["adapter"] = "command"
        with patch("benchmarks.harness.admission.materialize_repository") as materialize:
            result = preflight_trial(**self.options, task_id="spanish",
                                     condition_id="first", trial_index=0)
            self.assertEqual(result.status, "ERROR")
            materialize.assert_not_called()

    def test_completion_cannot_trigger_a_subject_probe_during_campaign_admission(self):
        self.suite.experiment["subject_exposure_contract"] = {"require_probe_contract": True}
        self.suite.subjects["none"].update(kind="tool", exposure_probe={"required_tool": "none_fetch"})
        with patch.object(authority, "probe_subject_catalog_contracts") as probe:
            with self.assertRaises(authority.CampaignAuthorityError):
                self.admit()
            probe.assert_not_called()

    def test_duplicate_condition_cannot_select_another_agent(self):
        self.suite.agents["second"] = dict(self.suite.agents["first"], id="second")
        conditions = self.suite.experiment["conditions"]
        conditions.append(dict(conditions[0], agent="second"))
        with patch("benchmarks.harness.admission.materialize_repository") as materialize:
            with self.assertRaisesRegex(TrialAdmissionError, "duplicate completion condition"):
                self.admit()
            materialize.assert_not_called()

    def test_request_over_budget_is_refused_before_starting_a_trial(self):
        self.suite.tasks["english"]["prompt"] = "é" * 1_048_576
        with patch("benchmarks.harness.admission.materialize_repository") as materialize:
            with self.assertRaisesRegex(TrialAdmissionError, "request exceeds"):
                self.admit()
            materialize.assert_not_called()

    def test_generic_tasks_cannot_authorize_tools_commands_or_host_selection(self):
        task = self.suite.tasks["english"]
        agent = self.suite.agents["first"]
        for owner, change in (
            (agent["configuration"], {"endpoint": "https://unselected.invalid"}),
            (agent["configuration"], {"instruction": " "}),
            (agent, {"capabilities": ["read"]}),
            (self.suite.experiment["conditions"][0], {"context": {"prompt_suffix": "change"}}),
            (task["budgets"], {"max_tool_calls": False}),
            (task["budgets"], {"max_output_bytes": 0}),
            (task["oracle"], {"adapter": "command"}),
            (task, {"mode": "edit"}),
        ):
            with self.subTest(change=change), patch.dict(owner, change), \
                    patch("benchmarks.harness.admission.materialize_repository") as materialize:
                with self.assertRaises(TrialAdmissionError):
                    self.admit()
                materialize.assert_not_called()

    def test_dispatch_rechecks_frozen_inputs_and_honors_the_smaller_output_budget(self):
        self.suite.tasks["english"]["budgets"]["max_output_bytes"] = 20
        campaign = self.admit()
        exchange = Mock(side_effect=lambda expected, request, timeout:
                        signed_capture(expected, request, '{"answer":"Rome"}', KEY))
        host = CompletionHost(campaign["campaign_id"], "first", KEY, exchange)
        options = dict(**self.options, campaign=campaign, task_id="english",
                       condition_id="first", trial_index=0, completion_host=host)
        with patch.dict(self.suite.agents["first"]["configuration"], instruction="new"), \
                self.assertRaises(TrialRunnerError):
            run_trial(**options)
        exchange.assert_not_called()
        self.assertEqual(run_trial(**options).status, "INCOMPLETE")
        exchange.assert_called_once()

    def test_https_reserves_only_the_admitted_question_and_verifies_the_response(self):
        campaign = self.admit()
        transport = FakeOpener()
        self.enterContext(patch.object(provider, "build_opener", return_value=transport))
        answer = '{"answer":"París"}'
        observations = []

        def reserve(expected, request, destination, timeout):
            capture = signed_capture(expected, request, answer, KEY)
            transport.result = FakeResponse(body=capture.response)
            observations.append((expected, request, 200, capture.response))
            return True

        def observe(expected, request, status, response):
            if observations != [(expected, request, status, response)]:
                return None
            return signed_capture(expected, request, answer, KEY).receipt

        options = dict(suite=self.suite, results_root=self.options["results_root"],
                       expected_campaign_id=campaign["campaign_id"], condition_id="first",
                       endpoint="https://provider.invalid/v1/chat/completions",
                       approved_origin="https://provider.invalid", api_key="fixture",
                       verification_key=KEY, reserve=reserve, observe=observe)
        with self.assertRaises(ValueError):
            provider.swedish_completion_host(**options)
        host = provider.completion_host(**options)
        self.assertFalse(transport.calls)
        result = run_trial(**self.options, campaign=campaign, task_id="spanish",
                           condition_id="first", trial_index=0, completion_host=host)
        self.assertEqual(result.status, "PASS")
        [(sent, _)] = transport.calls
        [(attempt, request, _, _)] = observations
        self.assertEqual(sent.data, request)
        self.assertEqual(json.loads(request)["messages"][1]["content"], QUESTIONS["spanish"][0])
        self.assertEqual(attempt.trial_id, result.trial_id)
        with self.assertRaises(ValueError):
            host.exchange(attempt, request, 30)
        self.assertEqual(len(transport.calls), 1)
