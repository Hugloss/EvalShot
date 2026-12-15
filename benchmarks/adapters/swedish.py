"""Tool-free public Swedish choice exchanges with a separately selected host."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import time
from typing import TYPE_CHECKING, Callable

from benchmarks.harness.host_input_attestation import (
    _completion_object, _hex64, canonical, verify_completion_receipt,
)
from benchmarks.harness.model import Observation, ParticipantIdentity, SubjectLifecycleMode
from benchmarks.swedish_language import development

if TYPE_CHECKING:
    from benchmarks.harness.admission import CompletionAttempt


@dataclass(frozen=True, slots=True, repr=False)
class Capture:
    """Original bytes held privately by the independent observing host."""

    request: bytes
    response: bytes
    receipt: bytes | None


@dataclass(frozen=True, slots=True, repr=False)
class CompletionHost:
    """Trusted operator handoff. No key, callable or address comes from a task."""

    campaign_id: str
    condition_id: str
    key: bytes
    exchange: Callable[[CompletionAttempt, bytes, int], Capture]

    def __post_init__(self):
        if (not _hex64(self.campaign_id) or type(self.condition_id) is not str
                or not self.condition_id or type(self.key) is not bytes
                or not 32 <= len(self.key) <= 4096 or not callable(self.exchange)):
            raise ValueError("invalid host binding")


def assignment(*, task: dict, condition: dict, campaign_id: str, definition_id: str,
               trial_id: str, attempt: int, replicate_id: int) -> tuple[CompletionAttempt, bytes]:
    """Derive the exact assignment from a validated suite and durable launch."""
    from benchmarks.harness.admission import CompletionAttempt

    config = condition["agent_definition"]["configuration"]
    ref = task["oracle"]["configuration"]["swlang001"]
    settings = {field: config[field] for field in ("temperature", "max_tokens")}
    request = canonical({
        "model": config["model"], **settings,
        "messages": [
            {"role": "system", "content": development.INSTRUCTION},
            {"role": "user", "content": task["prompt"]},
        ],
    })
    inventory = development.validate()
    return CompletionAttempt(
        campaign_id=campaign_id, definition_id=definition_id, trial_id=trial_id,
        attempt=attempt, replicate_id=replicate_id, case_id=ref["case_id"], arm=ref["arm"],
        manifest_sha256=inventory["model_input_manifest_sha256"],
        input_sha256=sha256(task["prompt"].encode()).hexdigest(),
        prompt_sha256=inventory["instruction_sha256"],
        request_sha256=sha256(request).hexdigest(),
        model_id=config["model"], weights_sha256=config["weights_sha256"],
        host_build_sha256=config["provider"]["host_build_sha256"],
        runtime_sha256=config["provider"]["runtime_sha256"],
        settings_sha256=sha256(canonical(settings)).hexdigest(),
    ), request


def authenticated_answer(expected: CompletionAttempt, capture: Capture, key: bytes) -> tuple[str, str]:
    if type(capture) is not Capture:
        raise ValueError("missing capture")
    result = verify_completion_receipt(
        expected=expected, receipt=capture.receipt, request=capture.request,
        response=capture.response, key=key,
    )
    if result["status"] != "MATCHED":
        raise ValueError("unverified completion")
    answer = _completion_object(capture.response)["choices"][0]["message"]["content"]
    return answer, result["receipt_sha256"]


def exchange_trace(expected: CompletionAttempt, capture: Capture, receipt_sha: str) -> bytes:
    return canonical({
        "schema": "evalshot.swlang001-exchange.v1",
        "request_sha256": expected.request_sha256,
        "response_sha256": sha256(capture.response).hexdigest(),
        "receipt_sha256": receipt_sha,
    }) + b"\n"


def _failure(*, timed_out: bool = False) -> Observation:
    return Observation({
        "terminal_complete": False, "final_message": None,
        "terminal_event": {"type": "turn.failed", "reason": "unverified host exchange"},
        "process": {"timed_out": timed_out},
    }, "")


@dataclass(frozen=True)
class SwedishCompletion:
    slot: str
    config: dict

    def identity(self) -> ParticipantIdentity:
        return ParticipantIdentity(self.slot, "swlang001-completion", "1",
                                   {"declared_config_sha256": sha256(canonical(self.config)).hexdigest()})

    def subject_lifecycle_mode(self) -> SubjectLifecycleMode:
        return SubjectLifecycleMode.ADAPTER

    def prepare(self, context, exposed_subject) -> Observation:
        # This is local adapter readiness. Host selection is execution-only.
        return Observation({"available": True, "version": "1", "provider_contacted": False}, "")

    def run(self, context, prompt, exposed_subject) -> Observation:
        raise ValueError("completion requires a campaign launch")

    def run_claimed(self, *, host: CompletionHost, task: dict, condition: dict,
                    campaign_id: str, definition_id: str, trial_id: str,
                    attempt: int, replicate_id: int) -> Observation:
        if (host.campaign_id != campaign_id or host.condition_id != self.slot
                or condition["id"] != self.slot):
            return _failure()
        expected, request = assignment(
            task=task, condition=condition, campaign_id=campaign_id,
            definition_id=definition_id, trial_id=trial_id, attempt=attempt,
            replicate_id=replicate_id,
        )
        timeout = task["budgets"]["timeout_seconds"]
        started = time.monotonic()
        try:
            capture = host.exchange(expected, request, timeout)
            if time.monotonic() - started > timeout:
                return _failure(timed_out=True)
            if type(capture) is not Capture or capture.request != request:
                return _failure()
            answer, receipt_sha = authenticated_answer(expected, capture, host.key)
        except TimeoutError:
            return _failure(timed_out=True)
        except Exception:
            # The runner records uncaught exception text. Never propagate host details.
            return _failure()
        trace = exchange_trace(expected, capture, receipt_sha).decode()
        return Observation({
            "terminal_complete": True, "final_message": answer,
            "terminal_event": {"type": "turn.completed", "receipt_sha256": receipt_sha},
            "process": {},
        }, trace, {"tool_calls": 0})
