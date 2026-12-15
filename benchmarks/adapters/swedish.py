"""SWLANG001's frozen assignment and compatibility surface for the shared host."""

from __future__ import annotations

from typing import TYPE_CHECKING

from benchmarks.adapters.completion import (
    Capture, CompletionHost, ModelCompletion, authenticated_answer, exchange_trace,
    request_binding, validate_model,
)
from benchmarks.swedish_language import development, trials

if TYPE_CHECKING:
    from benchmarks.harness.admission import CompletionAttempt


def assignment(*, task: dict, condition: dict, campaign_id: str, definition_id: str,
               trial_id: str, attempt: int, replicate_id: int) -> tuple[CompletionAttempt, bytes]:
    """Keep the original signed case, presentation order and full DEV manifest."""
    from benchmarks.harness.admission import CompletionAttempt

    ref = task["oracle"]["configuration"]["swlang001"]
    fields, request = request_binding(
        condition["agent_definition"]["configuration"], development.INSTRUCTION, task["prompt"],
    )
    return CompletionAttempt(
        campaign_id=campaign_id, definition_id=definition_id, trial_id=trial_id,
        attempt=attempt, replicate_id=replicate_id, case_id=ref["case_id"], arm=ref["arm"],
        manifest_sha256=development.validate()["model_input_manifest_sha256"], **fields,
    ), request


class SwedishCompletion(ModelCompletion):
    adapter = trials.ADAPTER
    validate_config = staticmethod(validate_model)

    @staticmethod
    def validate_suite(suite, *, condition, task=None):
        try:
            trials.validate_suite(suite)
        except ValueError:
            raise ValueError("invalid Swedish development suite") from None

    @staticmethod
    def assignment(*, suite, **kwargs):
        return assignment(**kwargs)
