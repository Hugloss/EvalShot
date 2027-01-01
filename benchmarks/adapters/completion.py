"""Admitted, tool-free model completions with independently authenticated answers."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
import re
import time
from typing import TYPE_CHECKING, Callable

from benchmarks.harness.host_input_attestation import (
    MAX_COMPLETION_BYTES, _completion_object, _hex64, canonical, verify_completion_receipt,
)
from benchmarks.harness.identity import digest
from benchmarks.harness.model import Observation, ParticipantIdentity, SubjectLifecycleMode
from benchmarks.harness.suite import SuiteDefinition, _validate_participant_references

if TYPE_CHECKING:
    from benchmarks.harness.admission import ModelCompletionAttempt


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
    exchange: Callable[[ModelCompletionAttempt, bytes, int], Capture]
    provider_sha256: str | None = None

    def __post_init__(self):
        if (not _hex64(self.campaign_id) or type(self.condition_id) is not str
                or not self.condition_id or type(self.key) is not bytes
                or not 32 <= len(self.key) <= 4096 or not callable(self.exchange)
                or (self.provider_sha256 is not None and not _hex64(self.provider_sha256))):
            raise ValueError("invalid host binding")


def validate_model(config: dict) -> None:
    """Validate a declaration without looking up a provider or its credentials."""
    if type(config) is not dict or set(config) != {
        "model", "weights_sha256", "provider", "temperature", "max_tokens",
    }:
        raise ValueError("invalid model configuration")
    provider = config["provider"]
    temp = config["temperature"]
    if (type(provider) is not dict or set(provider) != {"host_build_sha256", "runtime_sha256"}
            or any(type(pin) is not str or not _hex64(pin)
                   for pin in (config["weights_sha256"], *provider.values()))
            or type(config["model"]) is not str
            or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,127}", config["model"])
            or type(temp) not in (int, float) or temp < 0
            or (type(temp) is float and not isfinite(temp))
            or type(config["max_tokens"]) is not int or config["max_tokens"] <= 0):
        raise ValueError("invalid model binding")


def request_binding(config: dict, instruction: str, prompt: str) -> tuple[dict, bytes]:
    """Bind the host to the exact two messages and pinned model, without oracle data."""
    settings = {field: config[field] for field in ("temperature", "max_tokens")}
    request = canonical({
        "model": config["model"], **settings,
        "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": prompt},
        ],
    })
    if len(request) > MAX_COMPLETION_BYTES:
        raise ValueError("completion request exceeds the receipt budget")
    return dict(
        input_sha256=sha256(prompt.encode()).hexdigest(),
        prompt_sha256=sha256(instruction.encode()).hexdigest(),
        request_sha256=sha256(request).hexdigest(),
        model_id=config["model"], weights_sha256=config["weights_sha256"],
        host_build_sha256=config["provider"]["host_build_sha256"],
        runtime_sha256=config["provider"]["runtime_sha256"],
        settings_sha256=sha256(canonical(settings)).hexdigest(),
    ), request


def response_limit(task: dict) -> int:
    limit = task["budgets"].get("max_output_bytes", MAX_COMPLETION_BYTES)
    if type(limit) is not int or limit <= 0:
        raise ValueError("invalid completion output budget")
    return min(MAX_COMPLETION_BYTES, limit)


def authenticated_answer(expected: ModelCompletionAttempt, capture: Capture, key: bytes) -> tuple[str, str]:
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


def _completion_usage(response: bytes, max_tokens: int) -> dict:
    """Extract only counts from an authenticated chat completion. Never infer usage."""
    usage = _completion_object(response).get("usage")
    if usage is None:
        return {"state": "unknown"}
    details = usage.get("prompt_tokens_details", {})
    if type(details) is not dict:
        return {"state": "invalid"}
    counts = {"input_tokens": usage.get("prompt_tokens"),
              "output_tokens": usage.get("completion_tokens"),
              "cached_tokens": details.get("cached_tokens")}
    total = usage.get("total_tokens")
    if any(n is not None and (type(n) is not int or n < 0 or n >= 2**63)
           for n in (*counts.values(), total)):
        return {"state": "invalid"}
    inputs, outputs, cached = counts.values()
    if (inputs == 0 or outputs == 0 or (outputs is not None and outputs > max_tokens)
            or (cached is not None and (inputs is None or cached > inputs))):
        return {"state": "invalid"}
    if inputs is None or outputs is None:
        return {"state": "partial", **counts}
    if total is not None and total != inputs + outputs:
        return {"state": "invalid"}
    return {"state": "reported", **counts}


def exchange_trace(expected: ModelCompletionAttempt, capture: Capture, receipt_sha: str) -> bytes:
    return canonical({
        "schema": expected.exchange_schema,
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
class ModelCompletion:
    slot: str
    config: dict

    adapter = "model-completion"

    @classmethod
    def validate_target(cls, suite: SuiteDefinition, slot: str, provider_sha256: str | None,
                        key: bytes) -> None:
        """Profiles with restricted audiences additionally verify the approved destination."""

    @staticmethod
    def validate_config(config: dict) -> None:
        if (type(config) is not dict or type(config.get("instruction")) is not str
                or not config["instruction"].strip()):
            raise ValueError("a frozen model instruction is required")
        validate_model({k: v for k, v in config.items() if k != "instruction"})

    @classmethod
    def validate_suite(cls, suite: SuiteDefinition, *, condition: dict, task: dict | None = None) -> None:
        """Check the selected trial, or a host's entire condition, without provider I/O."""
        experiment = suite.experiment
        _validate_participant_references(experiment, suite.subjects, suite.agents)
        conditions = experiment["conditions"]
        if len({c["id"] for c in conditions}) != len(conditions):
            raise ValueError("duplicate completion condition")
        for row in conditions:
            agent = suite.agents[row["agent"]]
            subject = suite.subjects[row["subject"]]
            if (agent["id"] != row["agent"] or agent["adapter"] != cls.adapter
                    or agent["capabilities"] or subject["id"] != row["subject"]
                    or subject["adapter"] != "none" or subject["kind"] != "control"
                    or subject["capabilities"] or subject["configuration"]):
                raise ValueError("model completions require a tool-free control")
            if ("context" in row or "replicate_ids" not in row or "seed" in row
                    or any(type(r) is not int or not 0 <= r < 2**63 for r in row["replicate_ids"])):
                raise ValueError("model completions require explicit replicates without context overrides")
            cls.validate_config(agent["configuration"])
        config = condition["agent_definition"]["configuration"]
        for name in experiment["tasks"] if task is None else (task["id"],):
            selected = suite.tasks[name]
            budget = selected["budgets"]
            if (selected["id"] != name or selected["mode"] != "read_only"
                    or selected["mutation"] is not None or selected.get("fixtures")
                    or selected["contamination"] != {"allowed_change_globs": [], "allowed_generated_globs": []}
                    or type(budget.get("max_tool_calls")) is not int or budget["max_tool_calls"] != 0
                    or type(budget.get("timeout_seconds")) is not int or budget["timeout_seconds"] <= 0):
                raise ValueError("invalid read-only completion task")
            oracle = selected["oracle"]
            if (oracle["adapter"] != "expected-json-v2"
                    or type(oracle["configuration"].get("expected")) is not dict):
                raise ValueError("completion task requires an independent JSON oracle")
            if not selected["prompt"].strip():
                raise ValueError("empty completion prompt")
            response_limit(selected)
            request_binding(config, config["instruction"], selected["prompt"])

    @staticmethod
    def assignment(*, suite: SuiteDefinition, task: dict, condition: dict,
                   **launch) -> tuple[ModelCompletionAttempt, bytes]:
        from benchmarks.harness.admission import ModelCompletionAttempt

        config = condition["agent_definition"]["configuration"]
        fields, request = request_binding(config, config["instruction"], task["prompt"])
        manifest = [(name, suite.tasks[name]["prompt"]) for name in suite.experiment["tasks"]]
        return ModelCompletionAttempt(
            **launch, case_id=digest(task["id"]), manifest_sha256=digest(manifest), **fields,
        ), request

    def identity(self) -> ParticipantIdentity:
        return ParticipantIdentity(self.slot, self.adapter, "1",
                                   {"declared_config_sha256": sha256(canonical(self.config)).hexdigest()})

    def subject_lifecycle_mode(self) -> SubjectLifecycleMode:
        return SubjectLifecycleMode.ADAPTER

    def prepare(self, context, exposed_subject) -> Observation:
        # This is local adapter readiness. Host selection is execution-only.
        return Observation({"available": True, "version": "1", "provider_contacted": False}, "")

    def run(self, context, prompt, exposed_subject) -> Observation:
        raise ValueError("completion requires a campaign launch")

    def run_claimed(self, *, host: CompletionHost, suite: SuiteDefinition,
                    task: dict, condition: dict,
                    campaign_id: str, definition_id: str, trial_id: str,
                    attempt: int, replicate_id: int) -> Observation:
        if (host.campaign_id != campaign_id or host.condition_id != condition["id"]
                or condition["agent"] != self.slot):
            return _failure()
        expected, request = self.assignment(
            suite=suite, task=task, condition=condition, campaign_id=campaign_id,
            definition_id=definition_id, trial_id=trial_id, attempt=attempt,
            replicate_id=replicate_id,
        )
        timeout = task["budgets"]["timeout_seconds"]
        started = time.monotonic()
        try:
            # Recheck at disclosure, even for an in-process transport and
            # even if admission checked the same target before the launch.
            self.validate_target(suite, self.slot, host.provider_sha256, host.key)
            capture = host.exchange(expected, request, timeout)
            elapsed = time.monotonic() - started
            if elapsed > timeout:
                return _failure(timed_out=True)
            if (type(capture) is not Capture or capture.request != request
                    or type(capture.response) is not bytes or len(capture.response) > response_limit(task)):
                return _failure()
            answer, receipt_sha = authenticated_answer(expected, capture, host.key)
            usage = _completion_usage(capture.response, self.config["max_tokens"])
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
        }, trace, {"tool_calls": 0, "exchange_us": round(elapsed * 1_000_000),
                   **{f"usage_{k}": v for k, v in usage.items() if v is not None}})
