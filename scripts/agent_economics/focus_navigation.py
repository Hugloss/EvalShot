"""Project a single bounded navigation profile into file-level review candidates."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from .bounded_process import ProcessLimits
from .focus_evidence import (
    FocusObservation,
    checked_path,
    count,
    observe,
    relative_path,
)


def _validate_profile(packet: dict[str, Any], scope: str, limit: int | None) -> None:
    if (
        packet["schema"] != "hashmarks.navigation-profile.v1"
        or packet["provider"] != "hashmarks"
        or packet["execution_effect"] != "none"
        or packet["negative_evidence_admissible"] is not False
        or not isinstance(packet["bounds"], dict)
        or not isinstance(packet["freshness"], dict)
    ):
        raise ValueError("unexpected navigation contract")
    for field in (
        "provider_implementation_identity",
        "repository_identity",
        "measurement_configuration_identity",
        "evidence_identity",
    ):
        if not isinstance(packet[field], str) or not packet[field].startswith(
            "sha256:"
        ):
            raise ValueError(f"invalid {field}")
    selection = packet["selection"]
    targets = packet["targets"]
    if (
        not isinstance(targets, list)
        or selection["basis"] != "longest-indexed-callables"
        or selection["path"] != scope
        or (limit is not None and selection["limit"] != limit)
        or count(selection["limit"]) < len(targets)
        or count(selection["selected_count"]) != len(targets)
        or count(selection["eligible_count"])
        != len(targets) + count(selection["omitted_count"])
    ):
        raise ValueError("navigation selection differs from request")
    seen = set()
    file_lengths = {}
    for row in targets:
        target = row["target"]
        if not isinstance(target, str) or target in seen:
            raise ValueError("invalid or duplicate navigation target")
        seen.add(target)
        path, _, name = target.partition("::")
        if not name or not Path(checked_path(path)).is_relative_to(scope):
            raise ValueError("navigation target outside scope")
        length = row["file"]["lines"]
        if length is not None:
            count(length)
        if file_lengths.setdefault(path, length) != length:
            raise ValueError("conflicting source length for a single file")
        if not count(row["span_lines"]) or not isinstance(row["coverage"], dict):
            raise ValueError("missing span or coverage")
        paths = row["verification_paths"]
        if not isinstance(paths, list) or len(paths) + count(
            row["verification_paths_omitted"]
        ) != count(row["dimensions"]["verifier_file_count"]):
            raise ValueError("invalid verifier preview")
        for item in paths:
            checked_path(item)


def navigation(
    repository_root: Path,
    source_root: Path,
    hashmarks_executable: str,
    state_dir: Path,
    limit: int | None,
    timeout_seconds: float,
    max_output_bytes: int,
) -> tuple[FocusObservation, str, list[dict[str, Any]], list[dict[str, Any]]]:
    scope = relative_path(repository_root.resolve(), source_root, allow_root=True)
    options = [f"--path={scope}"]
    if limit is not None:
        options.extend(("--limit", str(count(limit))))
    observation = observe(
        repository_root,
        hashmarks_executable,
        state_dir,
        "navigation-profile",
        options,
        limits=ProcessLimits(timeout_seconds, max_output_bytes, 100_000),
        validate=lambda packet: _validate_profile(packet, scope, limit),
    )
    uncertainty = [
        {
            "code": "bounded_callables",
            "message": "Only files represented by the sampled callables are in scope.",
        },
        {
            "code": "unavailable_dimensions",
            "message": "File import counts, branch counts and exact test ownership are unavailable.",
        },
    ]
    if observation.status != "OBSERVED":
        return observation, scope, [], uncertainty
    packet = observation.packet
    assert packet is not None
    if packet["freshness"].get("state") != "current":
        uncertainty.append(
            {"code": "unknown_freshness", "message": "Navigation freshness is unknown."}
        )
    omitted = packet["selection"]["omitted_count"]
    if omitted:
        uncertainty.append(
            {
                "code": "omitted_callables",
                "message": f"Hashmarks omitted {omitted} eligible callables.",
            }
        )
    by_path = defaultdict(list)
    for row in packet["targets"]:
        by_path[row["target"].partition("::")[0]].append(row)
    candidates = []
    for path, rows in by_path.items():
        previews = sorted({test for row in rows for test in row["verification_paths"]})
        issues = []
        if not previews or any(row["verification_paths_omitted"] for row in rows):
            issues.append(
                {
                    "code": "bounded_verification",
                    "message": "Test relationships remain incomplete.",
                }
            )
        lines = rows[0]["file"]["lines"]
        if lines is None:
            issues.append(
                {
                    "code": "file_lines_unavailable",
                    "message": "Source file length is unknown.",
                }
            )
        candidates.append(
            {
                "target": path,
                "facts": {
                    "source_lines": lines,
                    "branch_points": None,
                    "fan_in": None,
                    "fan_out": None,
                    "confirmed_tests": None,
                },
                "evidence": {
                    "sampled_targets": [row["target"] for row in rows],
                    "related_verification_preview": previews,
                },
                "derived": {
                    "largest_sampled_span": max(row["span_lines"] for row in rows)
                },
                "interpretation": {
                    "sample_only": True,
                    "exact_test_ownership": "unavailable",
                },
                "recommendations": {},
                "uncertainty": issues,
                "required_next_evidence": [],
                "verification_suggestions": [
                    {
                        "kind": "related_path",
                        "path": test,
                        "stage": "inspect",
                        "reason": "Hashmarks verifier preview",
                    }
                    for test in previews
                ],
            }
        )
    return observation, scope, candidates, uncertainty
