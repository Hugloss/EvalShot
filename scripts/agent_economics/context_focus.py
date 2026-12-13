"""Observe an explicitly selected Hashmarks context command without source analysis."""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .bounded_process import ProcessLimits, run_bounded
from .workspace_state import WorkspaceStateError, changed_tracked_paths, tracked_workspace_state

OBSERVATION_SCHEMA = "evalshot-hashmarks-context-observation.v1"
CONTEXT_SCHEMA = "hashmarks.context-pack.v2"
DISCLOSURES = ("orient", "outline", "evidence", "source")


class ContextObservationError(ValueError):
    pass


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-finite JSON value: {value}")


def _context_packet(raw: bytes, *, task: str, level: str) -> dict[str, Any]:
    """Check transport shape and request binding; Hashmarks owns its semantics."""
    packet = json.loads(
        raw.decode("utf-8"), object_pairs_hook=_unique_object,
        parse_constant=_reject_constant,
    )
    # JSON numeric literals can overflow Python floats even without NaN tokens.
    # Validate serializability, including provider extensions, without rewriting them.
    json.dumps(packet, allow_nan=False)
    if not isinstance(packet, dict) or packet.get("schema") != CONTEXT_SCHEMA:
        raise ValueError("unsupported Hashmarks context schema")
    if packet.get("query") != task or packet.get("disclosure") != level:
        raise ValueError("Hashmarks context does not match the requested query/disclosure")
    if not isinstance(packet.get("abstained"), bool):
        raise ValueError("Hashmarks abstention is unavailable")
    if packet.get("stale") is not None and not isinstance(packet["stale"], bool):
        raise ValueError("invalid Hashmarks freshness field")
    if "stale" not in packet or "identity_generation" not in packet:
        raise ValueError("Hashmarks freshness fields are unavailable")
    for name in ("budget", "estimated_tokens", "generation"):
        if type(packet.get(name)) is not int or packet[name] < 0:
            raise ValueError(f"invalid Hashmarks {name}")
    generation = packet["identity_generation"]
    if generation is not None and (type(generation) is not int or generation < 0):
        raise ValueError("invalid Hashmarks identity generation")
    if not isinstance(packet.get("confidence"), str):
        raise ValueError("Hashmarks confidence field is unavailable")
    warnings = packet.get("warnings")
    if not isinstance(warnings, list) or not all(isinstance(item, str) for item in warnings):
        raise ValueError("invalid Hashmarks warnings")
    items = packet.get("items")
    if not isinstance(items, list):
        raise ValueError("invalid Hashmarks context items")
    for item in items:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("path"), str) or not item["path"]
            or not isinstance(item.get("representation"), str)
            or not isinstance(item.get("content"), str)
            or type(item.get("estimated_tokens")) is not int
            or item["estimated_tokens"] < 0
        ):
            raise ValueError("invalid Hashmarks context item")
    return packet


def _tracked_state(root: Path) -> tuple[dict[str, object] | None, str | None]:
    try:
        return tracked_workspace_state(root), None
    except (WorkspaceStateError, OSError, UnicodeError) as exc:
        return None, str(exc)


def observe_hashmarks_context(
    *,
    repository_root: Path,
    task: str,
    hashmarks_executable: str,
    state_dir: Path,
    level: str,
    budget: int | None = None,
    limit: int | None = None,
    timeout_seconds: float = 60.0,
    max_stdout_bytes: int = 2_000_000,
    max_stderr_bytes: int = 100_000,
) -> dict[str, Any]:
    """Capture native provider evidence; never rediscover, rank or parse source."""
    root = repository_root.resolve()
    if not root.is_dir():
        raise ContextObservationError(f"repository root does not exist: {root}")
    task = task.strip()
    if not task:
        raise ContextObservationError("task must be nonempty")
    if level not in DISCLOSURES:
        raise ContextObservationError("select a Hashmarks disclosure level explicitly")
    for name, value in (("budget", budget), ("limit", limit)):
        if value is not None and (type(value) is not int or value < 1):
            raise ContextObservationError(f"{name} must be a positive integer when supplied")
    if not hashmarks_executable.strip():
        raise ContextObservationError("select a Hashmarks executable explicitly")
    executable = shutil.which(hashmarks_executable)
    if executable is None:
        raise ContextObservationError(f"Hashmarks executable not found: {hashmarks_executable}")
    executable = str(Path(executable).resolve())
    state = (root / state_dir).resolve() if not state_dir.is_absolute() else state_dir.resolve()
    argv = [
        executable, "--workspace", ".", "--state-dir", str(state),
        "context", "--level", level,
    ]
    if budget is not None:
        argv.extend(("--budget", str(budget)))
    if limit is not None:
        argv.extend(("--limit", str(limit)))
    argv.extend(("--", task))

    before, before_error = _tracked_state(root)
    observed_at = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    result = run_bounded(
        repository_root=root, argv=tuple(argv),
        limits=ProcessLimits(
            timeout_seconds=timeout_seconds, max_stdout_bytes=max_stdout_bytes,
            max_stderr_bytes=max_stderr_bytes,
        ),
    )
    after, after_error = _tracked_state(root)
    changed = changed_tracked_paths(before, after) if before is not None and after is not None else None
    packet = None
    status, classification = "INCOMPLETE", "provider_execution_unavailable"
    detail = None
    if result.executable_missing:
        classification = "executable_missing"
    elif result.timed_out:
        classification = "timeout"
    elif result.stdout_truncated or result.stderr_truncated:
        classification = "output_limit_exceeded"
    elif result.return_code != 0:
        classification = "provider_nonzero_exit"
    elif changed:
        status, classification = "INVALID", "tracked_workspace_mutation"
    else:
        try:
            packet = _context_packet(result.stdout, task=task, level=level)
        except (ValueError, UnicodeError) as exc:
            status, classification, detail = "INVALID", "invalid_provider_packet", str(exc)
        else:
            status, classification = "OBSERVED", "provider_packet_observed"

    return {
        "schema": OBSERVATION_SCHEMA,
        "status": status, "classification": classification, "detail": detail,
        "observed_at": observed_at,
        "request": {
            "repository_root": str(root), "task": task,
            "hashmarks_executable": hashmarks_executable,
            "resolved_executable": executable, "state_dir": str(state),
            "level": level, "budget": budget, "limit": limit, "argv": argv,
        },
        "packet": packet,
        "process": {
            **result.metrics(),
            "limits": {
                "timeout_seconds": timeout_seconds,
                "max_stdout_bytes": max_stdout_bytes,
                "max_stderr_bytes": max_stderr_bytes,
            },
        },
        "raw_output": {
            "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
            "stderr_sha256": hashlib.sha256(result.stderr).hexdigest(),
            "stderr": result.stderr.decode("utf-8", errors="replace"),
        },
        "source_observation": {
            "scope": "Git-tracked bytes only; provider evidence may include other inputs",
            "before_identity": before.get("identity") if before is not None else None,
            "after_identity": after.get("identity") if after is not None else None,
            "changed_tracked_paths": changed,
            "before_unavailable": before_error, "after_unavailable": after_error,
        },
        "claims": {
            "provider_packet_reinterpreted": False,
            "provider_ranking_recomputed": False,
            "provider_implementation_identity_attested": False,
            "freshness_independently_established": False,
            "empty_context_proves_absence": False,
            "benchmark_qualification": False,
        },
    }
