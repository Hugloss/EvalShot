"""Plan advisory verification stages for one caller-supplied change set."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .bounded_process import ProcessLimits
from .focus_evidence import checked_path, count, observe, relative_path, report


@dataclass(frozen=True)
class GateSpec:
    name: str
    command: str


def _validate_impact(
    packet: dict[str, Any], paths: list[str], depth: int | None, limit: int | None
) -> None:
    if (
        packet["schema"] != "hashmarks.task-change-impact.v1"
        or packet["authority"] != "advisory"
        or packet["owner"] != "external"
        or packet["completeness"] != "not-claimed"
    ):
        raise ValueError("unexpected impact contract")
    count(packet["generation"])
    changed = packet["changed"]
    accounting = packet["changed_evidence"]
    if (
        not isinstance(changed, list)
        or sorted(checked_path(row["path"]) for row in changed) != paths
        or accounting["complete"] is not True
        or count(accounting["reported"]) != len(paths)
        or count(accounting["accounted_for"]) != len(paths)
    ):
        raise ValueError("changed paths do not match request")
    for row in changed:
        if (
            row["state"] not in ("indexed", "excluded", "missing")
            or not isinstance(row["roles"], list)
            or not all(isinstance(role, str) for role in row["roles"])
        ):
            raise ValueError("invalid changed file")
    bounds = packet["bounds"]
    if (count(bounds["depth"]) != depth and depth is not None) or (
        count(bounds["per_surface"]) != limit and limit is not None
    ):
        raise ValueError("impact bounds do not match request")
    if not isinstance(packet["surfaces"], dict):
        raise TypeError("invalid impact surfaces")
    rows = packet["surfaces"].get("verification", [])
    if not isinstance(rows, list) or len(rows) > bounds["per_surface"]:
        raise ValueError("invalid verification surface")
    seen = set(paths)
    for row in rows:
        path = checked_path(row["path"])
        if (
            path in seen
            or not isinstance(row["via"], str)
            or not row["via"]
            or count(row["depth"]) < 1
            or (
                "reverse_depth" in row
                and (row["via"] != "task-owner-path" or count(row["reverse_depth"]) < 1)
            )
        ):
            raise ValueError("invalid verification route")
        seen.add(path)


def test_focus_audit(
    *,
    repository_root: Path,
    changed_paths: Iterable[Path | str],
    hashmarks_executable: str,
    state_dir: Path,
    task: str = "Locate verification for the reported changes",
    impact_max_depth: int | None = None,
    impact_limit: int | None = None,
    max_tests_per_stage: int = 50,
    gates: Iterable[GateSpec] = (),
    timeout_seconds: float = 60.0,
    max_output_bytes: int = 2_000_000,
) -> dict[str, Any]:
    root = repository_root.resolve()
    paths = sorted({relative_path(root, Path(item)) for item in changed_paths})
    gates = list(gates)
    if not paths or len(paths) > 10_000 or not task.strip():
        raise ValueError("provide a task and 1 to 10,000 changed paths")
    if count(max_tests_per_stage) < 1:
        raise ValueError("max_tests_per_stage must be positive")
    options = [f"--changed={path}" for path in paths]
    for flag, value in (
        ("--max-depth", impact_max_depth),
        ("--impact-limit", impact_limit),
    ):
        if value is not None:
            options.extend((flag, str(count(value))))
    observation = observe(
        root,
        hashmarks_executable,
        state_dir,
        "change-impact",
        options,
        operand=task,
        limits=ProcessLimits(timeout_seconds, max_output_bytes, 100_000),
        validate=lambda packet: _validate_impact(
            packet, paths, impact_max_depth, impact_limit
        ),
    )
    candidates, suggestions, deferred, required = [], [], [], []
    uncertainty = [
        {
            "code": "advisory_impact",
            "message": "Related verification is advisory. Exact ownership, freshness and complete test coverage are unavailable.",
        }
    ]
    if observation.status == "OBSERVED":
        packet = observation.packet
        assert packet is not None
        stages = {"direct": [], "affected": []}
        for row in packet["changed"]:
            available = row["state"] == "indexed"
            if available and "verification" in row["roles"]:
                stages["direct"].append(
                    {"path": row["path"], "via": "changed-verification"}
                )
            issues = []
            if not available:
                issues.append(
                    {
                        "code": row["state"],
                        "message": f"{row['path']} is {row['state']} in Hashmarks.",
                    }
                )
                uncertainty.extend(issues)
            candidates.append(
                {
                    "target": row["path"],
                    "facts": row,
                    "evidence": {},
                    "derived": {},
                    "interpretation": {"verification_scope": "change-set"},
                    "recommendations": {},
                    "uncertainty": issues,
                    "required_next_evidence": [],
                    "verification_suggestions": [],
                }
            )
        for row in packet["surfaces"].get("verification", []):
            # A task-owner route can coexist with a shorter observed reverse
            # route. The owner depth by itself says nothing about directness.
            reverse_depth = (
                row["depth"]
                if row["via"] == "reverse-impact"
                else row.get("reverse_depth")
            )
            stages["direct" if reverse_depth == 1 else "affected"].append(row)
        for stage, rows in stages.items():
            for index, row in enumerate(rows):
                item = {
                    "kind": "verification_path",
                    "stage": stage,
                    "path": row["path"],
                    "reason": row["via"],
                    "impact_depth": row.get("depth"),
                }
                if "reverse_depth" in row:
                    item["reverse_depth"] = row["reverse_depth"]
                if index >= max_tests_per_stage:
                    deferred.append({**item, "reason": "max_tests_per_stage"})
                else:
                    suggestions.append(item)
        if not suggestions:
            uncertainty.append(
                {
                    "code": "unresolved_verification",
                    "message": "No verification path was observed in this bounded response.",
                }
            )
        suggestions.extend(
            {"kind": "gate", "stage": "broader_gate", **asdict(gate)} for gate in gates
        )
        if not gates:
            required.append(
                {
                    "kind": "determine_repository_gates",
                    "reason": "No broader gates were supplied.",
                }
            )
    return report(
        observation,
        tool="test-focus",
        tool_version="1.1.0",
        configuration={
            "changed_paths": paths,
            "task": task,
            "impact_max_depth": impact_max_depth,
            "impact_limit": impact_limit,
            "max_tests_per_stage": max_tests_per_stage,
            "gates": [asdict(gate) for gate in gates],
        },
        candidates=candidates,
        uncertainty=uncertainty,
        deferred=deferred,
        required=required,
        suggestions=suggestions,
        interpretation={
            "verification_scope": "change-set",
            "direct": "changed verification or one reverse-impact hop",
            "affected": "other provider verification routes",
            "gates_executed": False,
        },
    )
