"""Bounded controller-side Hashmarks CLI/MCP observation sequence adapter.

Uses the existing bounded subprocess and native tool schema owners. No model
host, shell command, or new process manager is admitted by this adapter.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
import time
from pathlib import Path
from typing import Any

from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.native_observation_economics import (
    mcp_frames, validate_mcp_catalog,
)
from scripts.agent_economics.bounded_process import (
    ProcessLimits, ProcessResult, StopStdinExchange, run_bounded,
)
from scripts.agent_economics.hashmarks_cli import hashmarks_base

_READ_CLI = frozenset(("source-observation", "orient", "find", "structural-locality", "task-evidence", "tests"))
_READ_MCP = frozenset(("source_observation", "repository_context", "find", "structural_locality", "task_evidence", "tests"))
_CONTROL_FLAGS = frozenset(("--workspace", "--state-dir", "--save-full", "--output", "--write", "--timeout"))


def validate_hashmarks_calls(transport: str, calls: Sequence[Mapping[str, Any]]) -> None:
    for call in calls:
        if transport == "cli":
            argv = call["argv"]
            if argv[0] not in _READ_CLI or any(value.split("=", 1)[0] in _CONTROL_FLAGS for value in argv[1:]):
                raise ValueError("unapproved native CLI operation or controller override")
        elif call["tool"] not in _READ_MCP:
            raise ValueError("unapproved native MCP operation")


def _rpc(identity: str, method: str, params: Mapping[str, Any]) -> bytes:
    return canonical({"jsonrpc": "2.0", "id": identity, "method": method, "params": dict(params)}) + b"\n"


def _ready(
    identity: str, calls: Sequence[Mapping[str, Any]],
):
    def predicate(raw: bytes) -> bool:
        try:
            frames = mcp_frames(raw, complete=False)
            if identity not in frames:
                return False
            if "error" in frames[identity]:
                raise StopStdinExchange()
            if identity == "init":
                init = frames["init"].get("result")
                info = init.get("serverInfo") if isinstance(init, dict) else None
                if not isinstance(info, dict) or info.get("name") != "Hashmarks":
                    raise StopStdinExchange()
            if identity == "catalog":
                validate_mcp_catalog(frames, calls)
            return True
        except (ValueError, KeyError, TypeError) as exc:
            raise StopStdinExchange() from exc
    return predicate


def run_mcp_sequence(
    *, executable: str, workspace: Path, state: Path,
    environment: Mapping[str, str], calls: Sequence[Mapping[str, Any]],
    limits: ProcessLimits,
) -> ProcessResult:
    validate_hashmarks_calls("mcp", calls)
    stages = [
        (_rpc("init", "initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "evalshot-native-observation", "version": "1"}}), _ready("init", calls)),
        (canonical({"jsonrpc": "2.0", "method": "notifications/initialized"}) + b"\n" + _rpc("catalog", "tools/list", {}), _ready("catalog", calls)),
    ]
    for index, call in enumerate(calls):
        identity = f"call-{index}"
        stages.append((_rpc(identity, "tools/call", {"name": call["tool"], "arguments": call["arguments"]}), _ready(identity, calls)))
    return run_bounded(
        repository_root=workspace, argv=(*hashmarks_base(executable, state), "mcp"),
        environment=environment, inherit_environment=False, limits=limits,
        stdin_stages=tuple(stages),
    )


def run_cli_sequence(
    *, executable: str, workspace: Path, state: Path,
    environment: Mapping[str, str], calls: Sequence[Mapping[str, Any]],
    limits: ProcessLimits,
) -> list[ProcessResult]:
    validate_hashmarks_calls("cli", calls)
    result = []
    deadline = time.monotonic() + limits.timeout_seconds
    for call in calls:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        observed = run_bounded(
            repository_root=workspace,
            argv=(*hashmarks_base(executable, state), *call["argv"]),
            environment=environment, inherit_environment=False,
            limits=replace(limits, timeout_seconds=remaining), close_stdin=True,
        )
        result.append(observed)
        if observed.return_code != 0 or observed.timed_out or observed.stdout_truncated or observed.stderr_truncated or observed.executable_missing:
            break
    return result
