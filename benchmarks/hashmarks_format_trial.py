"""Read one frozen Hashmarks format export as a digest-bound task fixture.

Hashmarks owns the export. EvalShot checks the exact input and retains the
independent command oracle's grade for this attempt only.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("duplicate key in format trial")
    return value


def validate_format_trial(raw: bytes, *, prompt: str, expected_identity: str) -> None:
    try:
        row = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(row, dict):
            raise ValueError("expected one format trial object")
        fields = {
            "case_id",
            "variant",
            "prompt",
            "tool_response",
            "study_axis",
            "source_schema",
        }
        if "mcp_projection" in row:
            fields.add("mcp_projection")
        if set(row) != fields | {"trial_identity", "exported_response_utf8_bytes"}:
            raise ValueError("unexpected format trial fields")
        payload = {key: row[key] for key in fields}
        encoded = json.dumps(
            payload,
            allow_nan=False,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode()
    except (ValueError, RecursionError) as exc:
        raise ValueError("invalid format trial fixture") from exc
    identity = "sha256:" + hashlib.sha256(encoded).hexdigest()
    if row["trial_identity"] != identity or expected_identity != identity:
        raise ValueError("format trial identity mismatch")
    if row["prompt"] != prompt:
        raise ValueError("format trial prompt mismatch")
    response = row["tool_response"]
    if not isinstance(response, str):
        response = json.dumps(
            response, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        )
    size = row["exported_response_utf8_bytes"]
    if type(size) is not int or len(response.encode()) != size:
        raise ValueError("format trial response size mismatch")
