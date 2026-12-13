"""Read one frozen Hashmarks format export as a digest-bound task fixture.

Hashmarks owns the export. EvalShot checks the exact input and retains the
independent command oracle's grade for this attempt only.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

_QUERY = "hashmarks.repository-intelligence-query.v1"
_ENVELOPE = "hashmarks.evidence-presentation-envelope.v1"
_PROJECTION = "hashmarks.evidence-presentation.v1"
_FORMATS = {
    "typed-json": "structured",
    "compact-json": "compact",
    "grouped-text": "text",
}


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("duplicate key in format trial")
    return value


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_mcp(value: Any) -> None:
    # Validate the supplied transport shape. Hashmarks owns the tool catalog,
    # projection instructions and their semantic agreement with the contract.
    if (
        not isinstance(value, dict)
        or value.get("schema") != "hashmarks.mcp-projection.v1"
    ):
        raise ValueError("invalid format trial MCP projection")
    tools = value.get("tools")
    if (
        not isinstance(tools, list)
        or not tools
        or not all(map(_text, tools))
        or len(tools) != len(set(tools))
        or not _text(value.get("instructions"))
    ):
        raise ValueError("invalid format trial MCP tools or instructions")
    for field in ("source_contract_identity", "projection_identity"):
        digest = value.get(field)
        if (
            not isinstance(digest, str)
            or not digest.startswith("sha256:")
            or len(digest) != 71
            or any(c not in "0123456789abcdef" for c in digest[7:])
        ):
            raise ValueError("invalid format trial MCP identity")


def _check_projection(value: Any, fmt: str, source: str | None) -> None:
    if (
        not isinstance(value, dict)
        or value.get("schema") != _PROJECTION
        or value.get("format") != fmt
        or not _text(value.get("source_schema"))
        or (source is not None and value["source_schema"] != source)
        or (fmt == "text" and not _text(value.get("text")))
        or (fmt != "text" and "text" in value)
    ):
        raise ValueError("format trial projection does not match the arm")


def _check_production(response: Any, variant: str, source: str) -> None:
    if not isinstance(response, dict):
        raise TypeError("production-response requires an object")
    if source == _QUERY:
        # Query responses retain their own envelope, including for formatted arms.
        underlying = response.get("result")
        if (
            response.get("schema") != source
            or not isinstance(underlying, dict)
            or not _text(response.get("surface"))
            or not _text(response.get("query_identity"))
            or not _text(underlying.get("schema"))
            or response.get("producer_schema") != underlying["schema"]
        ):
            raise ValueError("invalid format trial query envelope")
        source = underlying["schema"]
    elif variant == "native-json":
        if response.get("schema") != source:
            raise ValueError("native response differs from the declared schema")
        return
    else:
        native = response.get("result")
        if (
            response.get("schema") != _ENVELOPE
            or not isinstance(native, dict)
            or native.get("schema") != source
            or not _text(response.get("operation"))
            or not _text(response.get("result_mode"))
        ):
            raise ValueError("invalid format trial presentation envelope")
    if variant == "native-json":
        if "presentation" in response:
            raise ValueError("unexpected presentation on native query")
    else:
        _check_projection(response.get("presentation"), _FORMATS[variant], source)


def _check_encoding(response: Any, variant: str, source: str) -> None:
    if not isinstance(response, str) or not response.strip():
        raise ValueError("encoding-only requires a nonblank string")
    # Encoding-only renders the compact projection of the underlying result.
    # A query export does not carry the original envelope in this study axis.
    producer = None if source == _QUERY else source
    if variant == "grouped-text":
        headers = [
            line.removeprefix("Metadata: ")
            for line in response.split("\n")
            if line.startswith("Metadata: ")
        ]
        if len(headers) != 1:
            raise ValueError("missing or duplicate grouped-text metadata")
        metadata = json.loads(headers[0], object_pairs_hook=_unique)
        json.dumps(metadata, allow_nan=False, ensure_ascii=False).encode()
        _check_projection(metadata, "compact", producer)
        return
    projected = json.loads(response, object_pairs_hook=_unique)
    _check_projection(projected, "compact", producer)
    expected = json.dumps(
        projected,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        indent=2 if variant == "typed-json" else None,
        separators=None if variant == "typed-json" else (",", ":"),
    )
    if response != expected:
        raise ValueError("format trial JSON encoding differs from the selected arm")


def _check_arm(row: dict[str, Any]) -> None:
    if not all(
        _text(row[field]) for field in ("case_id", "prompt", "source_schema", "variant")
    ):
        raise ValueError("missing format trial fields")
    if "mcp_projection" in row:
        _check_mcp(row["mcp_projection"])
    axis, variant = row["study_axis"], row["variant"]
    if axis == "production-response" and (
        variant == "native-json" or variant in _FORMATS
    ):
        _check_production(row["tool_response"], variant, row["source_schema"])
    elif axis == "encoding-only" and variant in _FORMATS:
        _check_encoding(row["tool_response"], variant, row["source_schema"])
    else:
        raise ValueError("invalid format trial axis or variant")


def validate_format_trial(raw: bytes, *, prompt: str, expected_identity: str) -> None:
    try:
        row = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(row, dict):
            raise TypeError("expected one format trial object")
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
        _check_arm(row)
        payload = {key: row[key] for key in fields}
        encoded = json.dumps(
            payload,
            allow_nan=False,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode()
    except (ValueError, TypeError, RecursionError) as exc:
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
