"""Synthetic model completion and SWLANG001 receipts. No provider traffic."""

from dataclasses import asdict, replace
import hashlib
import hmac
import json
import unittest

from benchmarks.harness.admission import CompletionAttempt, ModelCompletionAttempt
from benchmarks.harness.host_input_attestation import verify_completion_receipt


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class CompletionReceiptTests(unittest.TestCase):
    def setUp(self):
        self.key = b"\x42" * 32
        self.prompt = "Svara på svenska."
        self.payload = "Syntetisk privat fråga"
        self.model = "fixture/hidden-model"
        self.settings = {"temperature": 0.1, "max_tokens": 64}
        self.request = {
            "model": self.model, **self.settings,
            "messages": [{"role": "system", "content": self.prompt},
                         {"role": "user", "content": self.payload}],
        }
        self.message = {"role": "assistant", "content": "Privat testsvar"}
        self.choice = {"index": 0, "finish_reason": "stop", "message": self.message}
        self.response = {"model": self.model, "choices": [self.choice]}
        self.expected = CompletionAttempt(
            campaign_id=sha(b"campaign"), definition_id=sha(b"definition"), trial_id=sha(b"trial"),
            attempt=1, replicate_id=0, case_id="hidden-case", arm="original",
            manifest_sha256=sha(b"manifest"), input_sha256=sha(self.payload.encode()),
            prompt_sha256=sha(self.prompt.encode()), request_sha256=sha(encode(self.request)),
            model_id=self.model, weights_sha256=sha(b"weights"), host_build_sha256=sha(b"host"),
            runtime_sha256=sha(b"runtime"), settings_sha256=sha(encode(self.settings)),
        )

    def capture(self, *, request=None, response=None, schema="evalshot.swlang001-completion.v1",
                domain=None, fields=None):
        # Independently build a test-only keyed assertion, including for bad
        # envelopes. A good MAC alone must never pass the semantic checks.
        request = encode(self.request) if request is None else request
        response = encode(self.response) if response is None else response
        expected = replace(self.expected, request_sha256=sha(request))
        if domain is None:
            domain = schema.encode("ascii") + b"\0"
        record = {
            "schema": schema, "attempt": asdict(expected),
            "request_bytes": len(request), "response_bytes": len(response),
            "response_sha256": sha(response), "http_status": 200, "finish_reason": "stop",
            **(fields or {}),
        }
        record["mac_sha256"] = hmac.new(self.key, domain + encode(record), hashlib.sha256).hexdigest()
        return dict(expected=expected, request=request, response=response,
                    receipt=encode(record), key=self.key)

    def check(self, capture, status="REJECTED", schema="evalshot.swlang001-completion-check.v1"):
        result = verify_completion_receipt(**capture)
        self.assertEqual(result, {
            "schema": schema, "status": status,
            "receipt_sha256": sha(capture["receipt"]) if status == "MATCHED" else None,
            "campaign_qualification": "UNQUALIFIED", "trial_admitted": False,
            "model_identity_attested": False, "model_inference_verified": False,
        })

    def test_synthetic_match_is_repeatable_and_unqualified(self):
        capture = self.capture()
        # This synthetic receipt predates the general completion protocol.
        self.assertEqual(sha(capture["receipt"]),
                         "05f8ab2da15dd4051cf37bafe1b4c774cc6c4d6d5c2f1c237f1413d382cbf2c2")
        self.check(capture, "MATCHED")
        self.check(capture, "MATCHED")
        self.check({**capture, "receipt": None}, "MISSING")

    def test_completion_protocol_comes_from_the_admitted_attempt(self):
        generic = "evalshot.model-completion.v1"
        report = "evalshot.model-completion-check.v1"
        legacy = self.capture()
        self.check(self.capture(schema=generic))
        self.check(self.capture(domain=generic.encode("ascii") + b"\0"))

        # The same frozen messages and key can be used without Swedish choice arms.
        fields = asdict(self.expected)
        fields.pop("arm")
        self.expected = ModelCompletionAttempt(**fields)
        capture = self.capture(schema=generic)
        self.assertEqual(json.loads(capture["receipt"])["attempt"], fields)
        self.check(capture, "MATCHED", report)
        self.check({**capture, "receipt": None}, "MISSING", report)
        for invalid in (
            self.capture(),  # Signed with a Swedish schema and domain, but no arm.
            self.capture(schema=generic, domain=b"evalshot.swlang001-completion.v1\0"),
            {**capture, "receipt": legacy["receipt"]},
            {**capture, "response": capture["response"] + b" "},
            {**capture, "expected": replace(self.expected, attempt=2)},
            {**capture, "key": b"X" * 32},
        ):
            self.check(invalid, schema=report)
        self.check({**legacy, "receipt": capture["receipt"]})

        class UnknownAttempt(ModelCompletionAttempt):
            pass

        self.check({**capture, "expected": UnknownAttempt(**fields)})

    def test_optional_metadata_bound_to_original_bytes(self):
        self.response.update(id="private-id", object="chat.completion", created=1,
                             usage={"completion_tokens": 3})
        self.choice["logprobs"] = None
        self.message.update(refusal=None, tool_calls=[])
        capture = self.capture()
        self.check(capture, "MATCHED")
        self.response["usage"]["completion_tokens"] = 4
        self.check({**capture, "response": encode(self.response)})

    def test_replay_under_different_assignment_or_runtime(self):
        capture = self.capture()
        for field in asdict(self.expected):
            change = {"arm": "swapped", "case_id": "other", "model_id": "different",
                      "attempt": 2, "replicate_id": 1}.get(field, sha(b"different"))
            with self.subTest(field=field):
                self.check({**capture, "expected": replace(self.expected, **{field: change})})

    def test_malformed_expectations(self):
        for field, value in (("replicate_id", True), ("attempt", 0), ("attempt", 2**63),
                             ("arm", "control"), ("model_id", "x\n"), ("case_id", "x" * 129),
                             ("weights_sha256", "A" * 64), ("campaign_id", "unbound")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                replace(self.expected, **{field: value})
        self.check({**self.capture(), "expected": asdict(self.expected)})

    def test_wrong_key_domain_and_malformed_mac(self):
        capture = self.capture()
        for key in (b"x" * 32, self.key[:31], b"x" * 4097):
            self.check({**capture, "key": key})
        self.check(self.capture(domain=b"agentscookbook:host-model-input-attestation:v1\0"))
        record = json.loads(capture["receipt"])
        for value in (None, "0" * 64, "f" * 63):
            self.check({**capture, "receipt": encode({**record, "mac_sha256": value})})

    def test_signed_receipt_extras_drift_and_noninteger_counters(self):
        for change in ({"http_status": 201}, {"request_bytes": 1}, {"response_bytes": 2},
                       {"schema": "legacy"}, {"extra": True}, {"finish_reason": "length"},
                       {"attempt": {**asdict(self.expected), "attempt": True}},
                       {"attempt": {**asdict(self.expected), "replicate_id": 0.0}}):
            self.check(self.capture(fields=change))

    def test_modified_raw_bytes_and_receipt_duplicates(self):
        capture = self.capture()
        for key in ("request", "response"):
            self.check({**capture, key: capture[key] + b"\n"})
        self.check({**capture, "receipt": b'{"http_status":200,' + capture["receipt"][1:]})

    def test_signed_request_drift_or_tools(self):
        for change in ({"model": "other"}, {"temperature": 0.2}, {"max_tokens": True},
                       {"tools": []}, {"stream": True}, {"messages": []},
                       {"messages": list(reversed(self.request["messages"]))}):
            self.check(self.capture(request=encode({**self.request, **change})))
        for field in (self.prompt, self.payload):
            raw = encode(self.request).replace(field.encode(), b"changed")
            self.check(self.capture(request=raw))

    def test_signed_partial_or_wrong_completion(self):
        for change in ({"choices": []}, {"choices": [self.choice, self.choice]},
                       {"model": "different"}, {"created": False}, {"usage": 0},
                       {"object": "chat.completion.chunk"}, {"hidden": "unexpected"}):
            self.check(self.capture(response=encode({**self.response, **change})))
        for change in ({"index": False}, {"finish_reason": "length"}, {"message": None}):
            self.check(self.capture(response=encode(
                {**self.response, "choices": [{**self.choice, **change}]})))

    def test_signed_refusal_or_tool_call(self):
        for change in ({"tool_calls": [{}]}, {"refusal": "no"}, {"role": "tool"},
                       {"function_call": {}}, {"content": " "}, {"content": []}):
            choice = {**self.choice, "message": {**self.message, **change}}
            self.check(self.capture(response=encode({**self.response, "choices": [choice]})))

    def test_signed_invalid_and_duplicate_json(self):
        for body in (b"\xff", b"[]", b'{"a":', b"[" * 2000 + b"]" * 2000,
                     encode(self.response).replace(b'"index":0', b'"index":0,"index":0')):
            self.check(self.capture(response=body))
        for value in (b"NaN", b"Infinity", b"1e500", b'"\\udfff"'):
            raw = b'{"usage":{"x":' + value + b'},' + encode(self.response)[1:]
            self.check(self.capture(response=raw))

    def test_bounds_apply_even_to_otherwise_valid_captures(self):
        self.check(self.capture(request=encode(self.request).ljust(2_097_153)))
        self.check(self.capture(response=encode(self.response).ljust(2_097_153)))
        capture = self.capture()
        self.check({**capture, "receipt": capture["receipt"].ljust(16_385)})
