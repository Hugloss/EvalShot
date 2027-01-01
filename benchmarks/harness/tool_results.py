"""Host-neutral MCP tool result evidence."""

from __future__ import annotations

import json
from typing import Any


_FAILURE_STATUSES = frozenset(
    {
        "cancelled",
        "canceled",
        "error",
        "failed",
        "failure",
        "rejected",
    }
)


def result_bytes(value: object) -> int | None:
    """Return exact serialized result size when a captured result is observable."""
    if isinstance(value, str):
        return len(value.encode("utf-8"))
    if isinstance(value, (dict, list)):
        return len(
            json.dumps(
                value,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                default=str,
            ).encode("utf-8")
        )
    if isinstance(value, bytes):
        return len(value)
    return None


def _empty_result(result: object) -> bool:
    """Distinguish empty MCP framing from an observed application payload."""
    if isinstance(result, list):
        return not result
    if not isinstance(result, dict):
        return False
    if not result:
        return True
    if not any(key in result for key in (
        "content", "structuredContent", "structured_content", "isError", "is_error", "_meta",
    )):
        return False
    if any(result.get(key) for key in ("structuredContent", "structured_content")):
        return False
    content = result.get("content")
    if not isinstance(content, list):
        return not content
    return all(
        isinstance(block, dict) and block.get("type") == "text" and not block.get("text")
        for block in content
    )


def tool_result_evidence(
    *,
    operation: str,
    status: object,
    result_present: bool,
    result: object,
    error: object = None,
    basis: str,
) -> dict[str, Any]:
    """Project one subject-tool call into result evidence without retaining payload."""
    normalized_status = (
        status.strip().lower()
        if isinstance(status, str) and status.strip()
        else None
    )
    measured = result_bytes(result) if result_present else None
    # A completed host call may carry an MCP tool failure. Only the envelope
    # owns isError. Opaque text and structuredContent are application data.
    flags = [
        result[key] for key in ("isError", "is_error") if key in result
    ] if result_present and isinstance(result, dict) else []
    error_present = any(flag is True for flag in flags) or not (
        error is None
        or error is False
        or error == ""
    )
    explicit_failure = (
        normalized_status in _FAILURE_STATUSES
        or error_present
    )
    if explicit_failure:
        outcome = "failed"
    elif measured is None or any(type(flag) is not bool for flag in flags):
        outcome = "result-unobserved"
    elif measured == 0 or _empty_result(result):
        outcome = "empty-result"
    else:
        outcome = "successful-result-observed"

    return {
        "operation": operation,
        "status": normalized_status,
        "result_bytes": measured,
        "error_present": error_present,
        "result_basis": basis,
        "outcome": outcome,
    }
