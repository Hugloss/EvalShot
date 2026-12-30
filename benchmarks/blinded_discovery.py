"""Read-only operation discovery for the separate blinded development diagnostic.

The operator supplies the current sandbox's catalog and live CLI probes.
This module does not run commands, admit trials, or infer participant use.
"""

from __future__ import annotations

from collections.abc import Callable
from hashlib import sha256

from benchmarks.harness.availability_study import _catalog_observed
from benchmarks.hashmarks_task_evidence import decode_task_evidence
from scripts.agent_economics.bounded_process import ProcessResult
from scripts.agent_economics.hashmarks_cli import hashmarks_argv, read_packet


_SOURCE = {
    "list": '["list","."] — directory entries, including hidden files',
    "read": '["read","file"] or ["read","file",1,100] — first 180 lines or inclusive range up to 400 lines',
    "search": '["search","text"] or ["search","text","path"] — literal, case-sensitive matches',
    "more": '["more",1,16000] — use the call number and next byte offset shown on a partial page',
}
_SUBJECT = {
    "hashmarks_find": '["hashmarks_find","query"] — indexed repository matches and search limits',
    "hashmarks_task_evidence": '["hashmarks_task_evidence","question"] — candidate owners, related files and verification evidence',
}


def describe_operations(
    catalog: dict[str, str], *, require_hashmarks_first: bool = False,
) -> str:
    """Keep the same source examples and order across both conditions."""
    if catalog not in (_SOURCE, {**_SOURCE, **_SUBJECT}):
        raise ValueError("unexpected operation catalog")
    if type(require_hashmarks_first) is not bool or (require_hashmarks_first and catalog == _SOURCE):
        raise ValueError("required lookup needs an assisted catalog")
    rule = (
        "First call hashmarks_find or hashmarks_task_evidence with a query about this task. "
        "Wait for a successful result before source inspection or submission. "
        "After that, choose freely."
        if require_hashmarks_first else "Choose freely."
    )
    return "\n".join([
        "Read-only operations permitted for source inspection in this checkout.",
        f"{rule} Use one JSON array per call. Paths start at the repository root.",
        *(catalog[key] for key in (*_SOURCE, *_SUBJECT) if key in catalog),
        "Source files are authoritative. Large results include a continuation request.",
    ])


def lookup_argv(base: tuple[str, ...], operation: str, query: str) -> tuple[str, ...]:
    """Keep the CLI calls identical between availability checks and participant use."""
    if not isinstance(query, str) or not query.strip() or len(query) > 3000 or "\0" in query:
        raise ValueError("invalid lookup query")
    if operation == "hashmarks_task_evidence":
        return hashmarks_argv(base, "task-evidence", "--limit", "20", operand=query)
    if operation == "hashmarks_find":
        return hashmarks_argv(base, "find", operand=query)
    raise ValueError("unknown lookup operation")


def initial_lookup_argv(
    base: tuple[str, ...], request: list[object],
) -> tuple[str, ...]:
    """Gate the first evidence request, including an early attempt to finish.

    Task and menu retrieval are separate. The operator must keep the gate
    closed until validate_lookup_result succeeds on this session's first call.
    """
    if not base or not isinstance(request, list) or len(request) != 2:
        raise ValueError("initial lookup required")
    operation, query = request
    if not isinstance(operation, str) or not isinstance(query, str):
        raise ValueError("invalid lookup request")
    return lookup_argv(base, operation, query)


def validate_lookup_result(
    base: tuple[str, ...], operation: str, query: str, result: ProcessResult,
) -> None:
    """Check a live or preflight result against the requested command and query."""
    if not base:
        raise ValueError("missing lookup command")
    argv = lookup_argv(base, operation, query)
    if result.signal is not None or result.argv[-len(argv):] != argv:
        raise ValueError("interrupted or mismatched lookup")
    packet = read_packet(result)
    if operation == "hashmarks_task_evidence":
        packet = decode_task_evidence(packet)
        if packet["schema"] != "hashmarks.task-evidence.v5" or packet.get("task") != query:
            raise ValueError("task evidence query mismatch")
    elif (
        packet.get("schema") != "hashmarks.find.v2"
        or packet.get("query") != query
        or not isinstance(packet.get("results"), list)
    ):
        raise ValueError("invalid find response")


def operation_catalog(
    *,
    assisted: bool,
    proof: dict | None = None,
    base: tuple[str, ...] | None = None,
    queries: dict[str, str] | None = None,
    probe: Callable[[tuple[str, ...]], ProcessResult] | None = None,
) -> dict[str, str]:
    """Refuse partial availability instead of silently turning it into a control."""
    if assisted is False and all(v is None for v in (proof, base, queries, probe)):
        return dict(_SOURCE)
    if (
        assisted is not True or not isinstance(proof, dict)
        or not _catalog_observed({"subject_tool_catalog_proofs": [proof]}, "hashmarks")
        or not {"find", "task_evidence"}.issubset(proof["tool_names"])
        or not isinstance(queries, dict) or queries.keys() != _SUBJECT.keys()
        or not base or probe is None
    ):
        raise ValueError("incomplete or conflicting operation evidence")
    for operation in _SUBJECT:
        query = queries[operation]
        argv = lookup_argv(base, operation, query)
        result = probe(argv)
        validate_lookup_result(base, operation, query, result)
    return {**_SOURCE, **_SUBJECT}


def observation_page(
    raw: bytes, *, expected_sha256: str, offset: int = 0, limit: int = 16_000,
) -> tuple[str, int | None]:
    """Page the same captured bytes without dropping a split UTF-8 character."""
    if (
        type(raw) is not bytes or sha256(raw).hexdigest() != expected_sha256
        or type(offset) is not int or not 0 <= offset < max(1, len(raw))
        or type(limit) is not int or not 4 <= limit <= 20_000
    ):
        raise ValueError("invalid or changed observation")
    end = min(offset + limit, len(raw))
    while end < len(raw) and end > offset and raw[end] & 0xC0 == 0x80:
        end -= 1
    if end == offset and raw:
        raise ValueError("invalid observation boundary")
    return raw[offset:end].decode("utf-8"), end if end < len(raw) else None
