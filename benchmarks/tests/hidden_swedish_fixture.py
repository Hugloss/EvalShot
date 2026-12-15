"""Fictional SVTEST001 materials and test-only keys. No real review or source."""

from dataclasses import asdict
from hashlib import sha256
import hmac

from benchmarks.adapters.completion import Capture
from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.tests.test_linguistic_cohort import case, manifest


def signed_fixture(expected, request, answer, key):
    """Independently encode a fictional observation in the TEST domain."""
    response = canonical({"model": expected.model_id, "choices": [{
        "index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": answer},
    }]})
    record = {
        "schema": "evalshot.svtest001-completion.v1", "attempt": asdict(expected),
        "request_bytes": len(request), "response_bytes": len(response),
        "response_sha256": sha256(response).hexdigest(),
        "http_status": 200, "finish_reason": "stop",
    }
    record["mac_sha256"] = hmac.new(
        key, b"evalshot.svtest001-completion.v1\0" + canonical(record), sha256,
    ).hexdigest()
    return Capture(request, response, canonical(record))


class HiddenFixture:
    """Nine synthetic cases, seventeen presentations, two fictional conditions."""

    def __init__(self):
        self.ids, self.payloads, self.materials, self.answers = {}, {}, {}, {}
        tests = []

        def add(name, track, rubric, original, gold, responses):
            row = case(name, track=track)
            self.ids[name] = key = row["id"]
            inputs = {"original": canonical_json(original)}
            if len(responses) == 2:
                field = "options" if "options" in original else "items"
                inputs["swapped"] = canonical_json({**original, field: original[field][::-1]})
            for arm, answer in zip(inputs, responses, strict=True):
                self.payloads[key, arm] = inputs[arm]
                self.answers[key, arm] = answer
            self.materials[key] = dict(inputs=inputs, gold=canonical_json(gold), rubric=canonical_json(rubric))
            row.update(inputs={arm: sha256(value).hexdigest() for arm, value in inputs.items()},
                       gold_sha256=digest(gold), rubric_sha256=digest(rubric))
            tests.append(row)

        add("boundary", "compounds", {"kind": "boundary", "stratum": "compound"},
            {"word": "snökoja"}, {"references": [[[3, 4]]]}, ['{"gaps":[[3,4]]}'])
        for kind, track in (("compound_meaning", "compounds"), ("figurative", "figurative"),
                            ("synonym", "synonyms")):
            items = [{"text": f"PRIVATE prov {len(tests)}.{i}.", "focus": ["prov"]} for i in (1, 2)]
            if kind != "figurative":
                for item in items:
                    item["probe"] = "Test"
            choices = [True, False]
            if kind == "synonym":
                choices = [{"equivalent": True, "grammatical": False},
                           {"equivalent": None, "grammatical": True}]
            replies = [canonical({"answers": order}).decode() for order in (choices, choices[::-1])]
            add(kind, track, {"kind": kind}, {"items": items}, {"answers": choices}, replies)
        for n, track in enumerate(("syntax", "logic", "reference", "reading", "pragmatics")):
            ambiguous = track == "reference"
            add(track, track, {"kind": "choice"},
                {"text": f"PRIVATE övning {n}.", "options": ["Ett", "Två"]},
                {"choice_id": None if ambiguous else "a"}, ["null", "null"] if ambiguous else ["a", "b"])

        prior = [case("dev-" + t, "DEV", t) for t in sorted({r["track"] for r in tests})]
        self.cohort = manifest(*prior, *tests)
        self.keys = {"first": b"1" * 32, "second": b"2" * 32}
        self.models = {
            slot: {"model": "fictional/" + slot, "weights_sha256": digest(["weights", slot]),
                   "provider": {"host_build_sha256": digest("host"), "runtime_sha256": digest(slot)},
                   "temperature": 0, "max_tokens": 128} for slot in self.keys
        }
        self.targets = {
            slot: {"provider_sha256": sha256(f"https://{slot}.invalid/v1/chat/completions".encode()).hexdigest(),
                   "key_sha256": sha256(key).hexdigest(),
                   "permissions": {s: digest(["permission", slot, s]) for s in self.cohort["sources"]}}
            for slot, key in self.keys.items()
        }

    def options(self, repository, *, approval_key=b"3" * 32, **approval_edits):
        raw = canonical_json(self.cohort)
        index = [{"id": row["id"], "arm": arm, "input_sha256": pin}
                 for row in self.cohort["cases"] if row["split"] == "TEST"
                 for arm, pin in row["inputs"].items()]
        index.sort(key=lambda item: digest([item["id"], item["arm"]]))
        scope = {
            "schema": "evalshot.svtest001-scope.v1",
            "cohort_sha256": sha256(raw).hexdigest(), "policy_sha256": digest(self.cohort["policy"]),
            "input_index_sha256": sha256(b"".join(map(canonical_json, index))).hexdigest(),
            "repository": repository, "models": self.models, "targets": self.targets,
            "replicate_ids": [0], "timeout_seconds": 30,
        }
        signed = {"schema": "evalshot.svtest001-approval.v1", "scope_sha256": digest(scope),
                  "expires_at": 4102444800, "rights_verified": True, "reviews_verified": True,
                  "test_isolated": True, "provider_disclosure_verified": True, **approval_edits}
        signed["mac_sha256"] = hmac.new(
            approval_key, b"evalshot.svtest001-approval.v1\0" + canonical(signed), sha256,
        ).hexdigest()
        return dict(repository=repository, models=self.models, targets=self.targets, cohort_raw=raw,
                    expected_sha256=scope["cohort_sha256"], policy_sha256=scope["policy_sha256"],
                    materials=self.materials, approval=canonical(signed), approval_key=approval_key)

    def build(self, repository):
        from benchmarks.swedish_language.hidden import build_suite

        return build_suite(**self.options(repository))
