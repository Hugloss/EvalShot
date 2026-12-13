"""Shared transport and portable reports for provider-backed focus probes."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .bounded_process import ProcessLimits, run_bounded
from .hashmarks_cli import (
    hashmarks_argv,
    hashmarks_base,
    read_packet,
    resolve_executable,
)
from .probe_contract import PROVIDER_SCHEMA_VERSION, build_probe_contract, iso_utc_now


def relative_path(root: Path, path: Path, *, allow_root: bool = False) -> str:
    # Preserve symlink names and missing members. Only the provider admits paths.
    relative = (root / path).relative_to(root)
    if ".." in relative.parts or (not allow_root and not relative.parts):
        raise ValueError(f"expected a repository-relative path: {path}")
    return relative.as_posix()


def checked_path(value: object) -> str:
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise ValueError("invalid provider path")
    if relative_path(Path("."), Path(value)) != value:
        raise ValueError("noncanonical provider path")
    return value


def count(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("invalid provider count")
    return value


@dataclass(frozen=True)
class FocusObservation:
    status: str
    packet: dict[str, Any] | None
    process: dict[str, Any]
    detail: str | None = None


def observe(
    repository_root: Path,
    executable: str,
    state_dir: Path,
    command: str,
    options: list[str],
    *,
    operand: str | None = None,
    limits: ProcessLimits,
    validate: Callable[[dict[str, Any]], None],
) -> FocusObservation:
    root = repository_root.resolve()
    if not root.is_dir():
        raise ValueError("repository root must be a directory")
    metrics: dict[str, Any] = {"limits": asdict(limits)}
    try:
        base = hashmarks_base(
            resolve_executable(executable), (root / state_dir).resolve()
        )
        argv = hashmarks_argv(base, command, *options, operand=operand)
        result = run_bounded(repository_root=root, argv=argv, limits=limits)
    except (OSError, ValueError) as exc:
        return FocusObservation("INCOMPLETE", None, metrics, str(exc))

    metrics.update(result.metrics())
    metrics["stdout_sha256"] = hashlib.sha256(result.stdout).hexdigest()
    metrics["stderr_sha256"] = hashlib.sha256(result.stderr).hexdigest()
    try:
        packet = read_packet(result)
    except ValueError as exc:
        failed = (
            result.return_code != 0
            or result.timed_out
            or result.executable_missing
            or result.stdout_truncated
            or result.stderr_truncated
        )
        return FocusObservation(
            "INCOMPLETE" if failed else "INVALID", None, metrics, str(exc)
        )
    try:
        validate(packet)
    except (ValueError, KeyError, TypeError) as exc:
        return FocusObservation(
            "INVALID", None, metrics, f"invalid {command} response: {exc}"
        )
    freshness = packet.get("freshness", {})
    if not isinstance(freshness, dict) or any(
        flag is not None and type(flag) is not bool
        for flag in (packet.get("stale"), freshness.get("stale"))
    ):
        return FocusObservation("INVALID", None, metrics, "invalid freshness")
    identity = packet.get("repository_identity")
    if identity is not None and (
        not isinstance(identity, str) or not identity.startswith("sha256:")
    ):
        return FocusObservation("INVALID", None, metrics, "invalid repository identity")
    if (
        freshness.get("state") == "stale"
        or freshness.get("stale") is True
        or packet.get("stale") is True
    ):
        return FocusObservation(
            "INCOMPLETE", packet, metrics, "stale Hashmarks evidence"
        )
    return FocusObservation("OBSERVED", packet, metrics)


def report(
    observation: FocusObservation,
    *,
    tool: str,
    tool_version: str = "1.0.0",
    configuration: dict[str, Any],
    candidates: list[dict[str, Any]],
    uncertainty: list[dict[str, Any]],
    deferred: list[dict[str, Any]],
    suggestions: list[dict[str, Any]],
    interpretation: dict[str, Any],
    evidence: dict[str, Any] | None = None,
    required: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    native = observation.packet or {}
    identity = native.get("repository_identity")
    if observation.detail:
        uncertainty = [
            {"code": "provider_unavailable", "message": observation.detail},
            *uncertainty,
        ]
    return build_probe_contract(
        schema_version=PROVIDER_SCHEMA_VERSION,
        tool_name=tool,
        tool_version=tool_version,
        generated_at=iso_utc_now(),
        repository={
            "root": ".",
            "identity": identity,
            "identity_kind": "hashmarks" if identity else "unavailable",
        },
        configuration_values=configuration,
        evidence={
            "status": observation.status,
            "packet": observation.packet,
            **(evidence or {}),
        },
        derived={
            "reported_candidates": len(candidates),
            "reported_suggestions": len(suggestions),
        },
        interpretation={
            **interpretation,
            "negative_evidence_admissible": False,
            "edit_authorized": False,
            "verification_sufficiency_established": False,
        },
        uncertainty=uncertainty,
        warnings=[],
        candidates=candidates,
        required_next_evidence=required or [],
        deferred_evidence=deferred,
        verification_suggestions=suggestions,
        economics={"process": observation.process},
    )


class FocusParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        super().error(
            f"{message}\nThe local source scanner was retired. Select --hashmarks-executable "
            "and --state-dir. Package, discovery, test root and ownership hint options "
            "have no equivalent. See docs/agent-economics-probes.md."
        )


def focus_parser(
    description: str, *, navigation: bool = False
) -> argparse.ArgumentParser:
    parser = FocusParser(description=description, allow_abbrev=False)
    parser.add_argument("--repository-root", type=Path, default=Path("."))
    parser.add_argument("--hashmarks-executable", required=True)
    parser.add_argument(
        "--state-dir", required=True, type=Path, help="Relative to repository root."
    )
    parser.add_argument("--timeout-seconds", type=float, default=60.0)
    parser.add_argument("--max-output-bytes", type=int, default=2_000_000)
    parser.add_argument("--artifact", "--artifact-path", type=Path)
    parser.add_argument("--format", choices=("human", "json"), default="human")
    parser.add_argument("--quiet", action="store_true")
    if navigation:
        parser.add_argument(
            "--source-root",
            type=Path,
            required=True,
            help="Scope for navigation-profile.",
        )
        parser.add_argument(
            "--limit", type=int, help="Optional provider limit on sampled callables."
        )
    return parser


def run_cli(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
    audit: Callable[..., dict[str, Any]],
) -> None:
    options = vars(args).copy()
    artifact = options.pop("artifact")
    fmt, quiet = options.pop("format"), options.pop("quiet")
    try:
        payload = audit(**options)
        if artifact:
            path = args.repository_root / artifact
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8"
            )
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    status = payload["evidence"]["status"]
    if not quiet:
        if fmt == "json":
            print(json.dumps(payload, allow_nan=False))
        else:
            print(f"{payload['tool']['name']}  {status}")
            for item in payload["uncertainty"]:
                print(item["message"])
            for row in payload["candidates"]:
                print(row["target"], json.dumps(row["facts"]))
            for row in payload["verification_suggestions"]:
                print(row["stage"], row.get("path") or row["name"])
    if status != "OBSERVED":
        raise SystemExit(2)
