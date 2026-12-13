"""Prioritize oversized files among Hashmarks navigation observations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .focus_evidence import count, report
from .focus_navigation import navigation


def refactor_focus_audit(
    *,
    repository_root: Path,
    source_root: Path,
    hashmarks_executable: str,
    state_dir: Path,
    limit: int | None = None,
    file_line_threshold: int = 800,
    function_line_threshold: int = 80,
    top_n: int = 3,
    timeout_seconds: float = 60.0,
    max_output_bytes: int = 2_000_000,
) -> dict[str, Any]:
    if (
        min(count(top_n), count(file_line_threshold), count(function_line_threshold))
        < 1
    ):
        raise ValueError("thresholds and top_n must be positive")
    observation, scope, rows, uncertainty = navigation(
        repository_root,
        source_root,
        hashmarks_executable,
        state_dir,
        limit,
        timeout_seconds,
        max_output_bytes,
    )
    spans = {
        row["target"]: row["span_lines"]
        for row in (observation.packet or {}).get("targets", [])
    }
    candidates, deferred = [], []
    for row in rows:
        lines = row["facts"]["source_lines"]
        if lines is None:
            deferred.append(
                {"target": row["target"], "reason": "file_lines_unavailable"}
            )
            continue
        if lines <= file_line_threshold:
            continue
        row["derived"]["long_sampled_callables"] = [
            target
            for target in row["evidence"]["sampled_targets"]
            if spans[target] > function_line_threshold
        ]
        row["required_next_evidence"] = [
            {
                "kind": "measure_refactor_locality",
                "reason": "File size alone cannot justify a split.",
            },
            {
                "kind": "test_focus",
                "reason": "Related verification paths do not establish coverage.",
            },
        ]
        candidates.append(row)
    candidates.sort(
        key=lambda row: (
            -len(row["derived"]["long_sampled_callables"]),
            -row["facts"]["source_lines"],
            row["target"],
        )
    )
    deferred.extend(
        {"target": row["target"], "reason": "top_n"} for row in candidates[top_n:]
    )
    return report(
        observation,
        tool="refactor-focus",
        configuration={
            "source_root": scope,
            "limit": limit,
            "top_n": top_n,
            "file_line_threshold": file_line_threshold,
            "function_line_threshold": function_line_threshold,
        },
        candidates=candidates[:top_n],
        uncertainty=uncertainty,
        deferred=deferred,
        suggestions=[],
        interpretation={
            "scope": "sampled files above the file threshold",
            "investigation_only": True,
            "ranking": ["long_sampled_callables", "source_lines", "path"],
        },
    )
