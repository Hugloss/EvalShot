"""Hashmarks CLI transport for both standalone probes and benchmark adapters.

Callers select the installation, workspace, disclosure, process limits and
environment. The provider owns evidence semantics and option defaults.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .bounded_process import ProcessResult


def resolve_executable(executable: str) -> str:
    if not executable.strip():
        raise ValueError("select a Hashmarks executable explicitly")
    resolved = shutil.which(executable)
    if resolved is None:
        raise ValueError(f"Hashmarks executable not found: {executable}")
    return str(Path(resolved).resolve())


def hashmarks_base(executable: str, state_dir: Path | None) -> tuple[str, ...]:
    base = (executable, "--workspace", ".")
    return base if state_dir is None else (*base, "--state-dir", str(state_dir))


def hashmarks_argv(
    base: Sequence[str],
    command: str,
    *options: str,
    operand: str | None = None,
) -> tuple[str, ...]:
    args = (*base, command, *options)
    return args if operand is None else (*args, "--", operand)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key in Hashmarks response")
    return result


def read_packet(result: ProcessResult) -> dict[str, Any]:
    if result.executable_missing or result.timed_out:
        raise ValueError("Hashmarks command could not finish")
    if result.stdout_truncated or result.stderr_truncated:
        raise ValueError("Hashmarks command exceeded its output bounds")
    if result.return_code != 0:
        raise ValueError(f"Hashmarks command failed with exit {result.return_code}")
    try:
        packet = json.loads(
            result.stdout.decode("utf-8"), object_pairs_hook=_unique_object
        )
        # Reject both JavaScript constants and overflowing JSON exponents.
        json.dumps(packet, allow_nan=False, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError) as exc:
        raise ValueError("invalid Hashmarks JSON") from exc
    if not isinstance(packet, dict):
        raise ValueError("Hashmarks response must be an object")
    return packet
