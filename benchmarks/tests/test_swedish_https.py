"""Admitted Swedish exchanges with a synthetic opener. No network or models."""

from dataclasses import replace
from hashlib import sha256
import unittest
from unittest.mock import Mock, patch
from urllib.error import URLError

from benchmarks.harness import trusted_http_provider as provider
from benchmarks.harness.host_input_attestation import canonical
from benchmarks.tests import test_swedish_exchange as exchange
from benchmarks.tests.test_trusted_http_provider import FakeOpener, FakeResponse


ORIGIN = "https://provider.invalid"
ENDPOINT = ORIGIN + "/v1/chat/completions"
CANARY = "PRIVATE_AUTH_CANARY"


class SwedishHTTPSTests(unittest.TestCase):
    admit = exchange.ExchangeTests.admit
    execute = exchange.ExchangeTests.execute
    compare = exchange.ExchangeTests.compare

    def setUp(self):
        self.fake = FakeOpener()
        self.transport = self.enterContext(patch.object(provider, "build_opener", return_value=self.fake))
        exchange.ExchangeTests.setUp(self)
        self.admit()
        self.reserved = set()
        self.observed = []
        self.transport.assert_not_called()

    def reserve(self, expected, request, endpoint_sha256, timeout_seconds):
        self.calls.append((expected, request, endpoint_sha256, timeout_seconds, len(self.fake.calls)))
        key = (expected.trial_id, expected.attempt)
        if key in self.reserved:
            return False
        self.reserved.add(key)
        return True

    def observe(self, expected, request, status, response):
        self.observed.append((expected, request, status, response))
        answer = "a" if expected.arm == "original" else "b"
        capture = exchange.signed_fixture(expected, request, answer, self.keys["first"])
        if capture.response != response:
            return None
        self.captures[expected.trial_id, expected.attempt] = capture
        return capture.receipt

    def host(self, **overrides):
        options = {
            "suite": self.suite, "results_root": self.results,
            "expected_campaign_id": self.campaign["campaign_id"], "condition_id": "first",
            "endpoint": ENDPOINT, "approved_origin": ORIGIN, "api_key": CANARY,
            "verification_key": self.keys["first"], "reserve": self.reserve, "observe": self.observe,
        }
        return provider.swedish_completion_host(**{**options, **overrides})

    def response(self, row, status=200):
        answer = "a" if row["task_id"].endswith("-original") else "b"
        return FakeResponse(status=status, body=canonical({
            "model": "fictional/first", "choices": [{
                "index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": answer},
            }],
        }))

    def assert_private(self):
        self.assertNotIn(CANARY, repr(self.calls) + repr(self.observed))
        for path in self.results.rglob("*"):
            if path.is_file():
                self.assertNotIn(CANARY.encode(), path.read_bytes())

    def test_exact_exchange_is_reserved_observed_and_graded_once(self):
        host = self.host()
        self.assertNotIn(CANARY, repr(host))
        self.transport.assert_not_called()
        self.assertFalse(self.calls)
        row = self.rows[0]
        self.fake.result = self.response(row)
        result = self.execute(row, host)
        self.assertEqual(result.status, "PASS")
        self.assertTrue(self.execute(row, host).reused)
        [(expected, request, endpoint_sha, timeout, prior_calls)] = self.calls
        self.assertEqual(prior_calls, 0)
        self.assertEqual(endpoint_sha, sha256(ENDPOINT.encode()).hexdigest())
        self.assertEqual(expected.trial_id, result.trial_id)
        [(sent, seconds)] = self.fake.calls
        self.assertEqual((sent.full_url, sent.data), (ENDPOINT, request))
        self.assertGreater(seconds, 0)
        self.assertLessEqual(seconds, timeout)
        self.assertEqual(sent.get_header("Authorization"), "Bearer " + CANARY)
        self.assertEqual(self.observed, [(expected, request, 200, self.fake.result.body)])
        self.assertEqual(self.compare()["by_track"]["syntax"]["by_model"][0]["matched_presentations"], 1)
        with self.assertRaises(ValueError):
            host.exchange(expected, request, timeout)
        self.assertEqual((len(self.calls), len(self.fake.calls)), (1, 1))
        self.assert_private()

    def test_expired_preflight_never_reserves_or_dispatches(self):
        row = self.rows[0]
        timeout = self.suite.tasks[row["task_id"]]["budgets"]["timeout_seconds"]
        with patch.object(provider, "monotonic", side_effect=[0, timeout]):
            self.assertEqual(self.execute(row, self.host()).status, "INCOMPLETE")
        self.assertFalse(self.calls)
        self.transport.assert_not_called()
        self.assertEqual(self.compare()["accounting"]["agent_timeouts"], 1)

    def test_expired_reservation_consumed_without_transport_or_retry(self):
        clock = Mock(return_value=4.0)

        def delayed(*args):
            reserved = self.reserve(*args)
            clock.return_value += args[-1] + 1
            return reserved

        host = self.host(reserve=delayed)
        with patch.object(provider, "monotonic", clock):
            self.assertEqual(self.execute(self.rows[0], host).status, "INCOMPLETE")
            self.assertTrue(self.execute(self.rows[0], host).reused)
        self.assertEqual((len(self.calls), len(self.reserved)), (1, 1))
        self.transport.assert_not_called()
        self.assertFalse(self.observed)
        self.assertEqual(self.compare()["accounting"]["agent_timeouts"], 1)
        self.assert_private()

    def test_setup_and_reservation_share_one_deadline(self):
        clock = Mock(return_value=10.0)

        def delayed(*args):
            clock.return_value += 2.5
            return self.reserve(*args)

        def setup(*_):
            clock.return_value += 0.75
            return self.fake

        self.transport.side_effect = setup
        row = self.rows[0]
        self.fake.result = self.response(row)
        timeout = self.suite.tasks[row["task_id"]]["budgets"]["timeout_seconds"]
        with patch.object(provider, "monotonic", clock):
            self.assertEqual(self.execute(row, self.host(reserve=delayed)).status, "PASS")
        self.assertEqual(self.calls[0][3], timeout)
        self.assertEqual(self.fake.calls[0][1], timeout - 3.25)

    def test_expiry_during_transport_setup_never_opens_socket(self):
        clock = Mock(return_value=10.0)

        def setup(*_):
            clock.return_value += self.calls[0][3]
            return self.fake

        self.transport.side_effect = setup
        with patch.object(provider, "monotonic", clock):
            self.assertEqual(self.execute(self.rows[0], self.host()).status, "INCOMPLETE")
        self.assertEqual(len(self.reserved), 1)
        self.assertFalse(self.fake.calls)
        self.assertFalse(self.observed)
        self.assertEqual(self.compare()["accounting"]["agent_timeouts"], 1)

    def test_claim_that_changes_during_reservation_prevents_transport(self):
        from benchmarks.harness import campaign_authority as authority

        read = authority.read_launch_lineage

        def changed_claim(*args, **kwargs):
            claims, history = read(*args, **kwargs)
            if self.reserved:
                claims = {key: {**claim, "trial_id": "a" * 64} for key, claim in claims.items()}
            return claims, history

        host = self.host()

        def exchange_with_drift(*args):
            with patch.object(authority, "read_launch_lineage", side_effect=changed_claim):
                return host.exchange(*args)

        result = self.execute(self.rows[0], replace(host, exchange=exchange_with_drift))
        self.assertEqual(result.status, "INCOMPLETE")
        self.assertEqual(len(self.reserved), 1)
        self.transport.assert_not_called()
        self.assertFalse(self.observed)
        self.assertEqual(self.compare()["accounting"]["agent_timeouts"], 0)
        self.assert_private()

    def test_absent_or_nonboolean_reservation_prevents_transport(self):
        for row, decision in zip(self.rows[::2], (False, 1)):
            reserve = Mock(return_value=decision)
            self.assertEqual(self.execute(row, self.host(reserve=reserve)).status, "INCOMPLETE")
            reserve.assert_called_once()
        self.transport.assert_not_called()
        self.assertFalse(self.observed)

    def test_altered_request_and_stale_launch_rejected_before_reservation(self):
        host = self.host()

        def altered(expected, request, timeout):
            return host.exchange(expected, request + b" ", timeout)

        def stale(expected, request, timeout):
            return host.exchange(replace(expected, attempt=expected.attempt + 1), request, timeout)

        for row, change in zip(self.rows[::2], (altered, stale)):
            self.assertEqual(self.execute(row, replace(host, exchange=change)).status, "INCOMPLETE")
        self.assertFalse(self.calls)
        self.transport.assert_not_called()

    def test_invalid_scope_or_destination_rejected_at_construction(self):
        for change in (
            {"expected_campaign_id": "a" * 64}, {"condition_id": "unknown"},
            {"endpoint": "https://other.invalid/v1/chat/completions"},
            {"endpoint": ORIGIN + "/other"}, {"approved_origin": "http://provider.invalid"},
            {"api_key": CANARY + "\r\n"}, {"reserve": None}, {"observe": None},
        ):
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError) as raised:
                self.host(**change)
            self.assertNotIn(CANARY, str(raised.exception))
        self.assertFalse(self.calls)
        self.transport.assert_not_called()

    def test_only_200_may_reach_observer_and_missing_receipt_never_grades(self):
        observe = Mock(return_value=None)
        host = self.host(observe=observe)
        for row, status in zip(self.rows[::2], (201, 200)):
            self.fake.result = self.response(row, status)
            self.assertEqual(self.execute(row, host).status, "INCOMPLETE")
        self.assertEqual(len(self.fake.calls), 2)
        observe.assert_called_once()
        self.assertEqual(observe.call_args.args[2], 200)
        self.assertEqual(self.compare()["accounting"]["gradeable"], 0)
        self.assert_private()

    def test_provider_failure_consumes_reservation_without_leak_or_retry(self):
        self.fake.result = RuntimeError(CANARY)
        result = self.execute(self.rows[0], self.host())
        self.assertEqual(result.status, "INCOMPLETE")
        self.assertEqual((len(self.reserved), len(self.fake.calls)), (1, 1))
        self.assertFalse(self.observed)
        self.assert_private()

    def test_wrapped_and_direct_timeouts_are_retained_without_leaking_details(self):
        for row, error in zip(self.rows[::2], (TimeoutError(CANARY), URLError(TimeoutError(CANARY)))):
            self.fake.result = error
            self.assertEqual(self.execute(row, self.host()).status, "INCOMPLETE")
        self.assertEqual(len(self.fake.calls), 2)
        self.assertEqual(self.compare()["accounting"]["agent_timeouts"], 2)
        self.assertFalse(self.observed)
        self.assert_private()
