"""Adapter registry for frozen benchmark definitions."""

from __future__ import annotations

import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any

from benchmarks.adapters.caller_review import ADAPTERS as CALLER_ADAPTERS, CallerAgent, parse_caller_profile
from benchmarks.adapters.codex import CodexAgent
from benchmarks.adapters.completion import ModelCompletion
from benchmarks.adapters.oh_goon import OhGoonAgent
from benchmarks.adapters.enola import EnolaSubject
from benchmarks.adapters.hashmarks import HashmarksSubject
from benchmarks.adapters.opencode_native import OpenCodeNativeAgent
from benchmarks.adapters.oracles import (
    CommandOracle,
    ExpectedJsonOracle,
    RepositoryLocationOracle,
)
from benchmarks.adapters.subjects import NoneSubject
from benchmarks.harness.runtime_authority import HashmarksSourceBinding
from benchmarks.harness.suite import SuiteDefinition


class AdapterConfigurationError(ValueError):
    pass


def _completion_type(adapter: str) -> type[ModelCompletion] | None:
    if adapter == ModelCompletion.adapter:
        return ModelCompletion
    if adapter == "swlang001-completion":
        from .swedish import SwedishCompletion

        return SwedishCompletion
    if adapter == "svtest001-completion":
        from benchmarks.swedish_language.hidden import HiddenCompletion

        return HiddenCompletion
    return None


def completion_adapter(suite: SuiteDefinition) -> type[ModelCompletion] | None:
    """Keep the frozen Swedish validator even if a participant was substituted."""
    if (suite.experiment.get("id") == "svtest001-trials"
            or suite.experiment.get("suite") == "SVTEST001"
            or getattr(suite, "private_profile", None) == "SVTEST001"):
        return _completion_type("svtest001-completion")
    if (suite.experiment.get("id") == "swlang001-dev-trials"
            or suite.experiment.get("suite") == "SWLANG001DEV001"):
        return _completion_type("swlang001-completion")
    for condition in suite.experiment.get("conditions", ()):
        if adapter := _completion_type(suite.agents[condition["agent"]].get("adapter", "")):
            return adapter
    return None


def build_subject(definition: dict[str, Any]):
    adapter = definition["adapter"]
    config = definition.get("configuration", {})
    if adapter == "none":
        return NoneSubject()
    if adapter == "hashmarks":
        return HashmarksSubject(
            source_binding=HashmarksSourceBinding.from_subject(definition),
            timeout_seconds=int(config.get("timeout_seconds", 120)),
        )
    if adapter == "enola":
        return EnolaSubject(timeout_seconds=int(config.get("timeout_seconds", 180)))
    raise AdapterConfigurationError(f"unknown subject adapter: {adapter}")


def build_agent(definition: dict[str, Any], *, budgets: dict[str, Any], suite_root: Path | None = None):
    adapter = definition["adapter"]
    config = definition.get("configuration", {})
    if adapter in CALLER_ADAPTERS:
        try:
            return CallerAgent(definition["id"], parse_caller_profile(definition))
        except (KeyError, TypeError, ValueError) as exc:
            raise AdapterConfigurationError("invalid caller profile") from exc
    if completion := _completion_type(adapter):
        completion.validate_config(config)
        return completion(definition["id"], config)

    timeout_seconds = min(
        int(config.get("timeout_seconds", budgets["timeout_seconds"])),
        int(budgets["timeout_seconds"]),
    )
    max_output_bytes = int(budgets.get("max_output_bytes", 50_000_000))
    max_tool_calls = (
        int(budgets["max_tool_calls"]) if "max_tool_calls" in budgets else None
    )

    if adapter == "oh-goon":
        required = ("runtime", "hashmarks_version", "model", "reasoning_effort", "profile", "workspace_subdirectory")
        if any(not isinstance(config.get(key), str) or not config[key].strip() for key in required):
            raise AdapterConfigurationError("Oh-Goon needs explicit runtime, released producer, model, profile, and candidate directory")
        if config["runtime"] not in {"baseline", "candidate"}:
            raise AdapterConfigurationError("Oh-Goon runtime must select baseline or candidate")
        directory = PurePosixPath(config["workspace_subdirectory"])
        if directory.is_absolute() or ".." in directory.parts or str(directory) in {"", "."}:
            raise AdapterConfigurationError("Oh-Goon candidate directory must be contained and explicit")
        if max_tool_calls is not None:
            raise AdapterConfigurationError("Oh-Goon does not expose authoritative tool-call counts")
        skill = None
        if config.get("skill") is not None:
            if suite_root is None or not isinstance(config["skill"], str):
                raise AdapterConfigurationError("Oh-Goon Skill needs its explicit suite root")
            skill = (suite_root / config["skill"]).resolve(strict=True)
            if not skill.is_relative_to(suite_root.resolve()) or not skill.is_dir():
                raise AdapterConfigurationError("Oh-Goon Skill escapes its suite")
        return OhGoonAgent(**{key: config[key] for key in required}, skill_directory=skill,
            timeout_seconds=timeout_seconds, max_output_bytes=max_output_bytes)

    if adapter == "codex":
        model = config.get("model")
        native_host = config.get("native_host", False) is True
        if native_host and (
            model is not None or config.get("reasoning_effort") is not None
        ):
            raise AdapterConfigurationError(
                "native Codex model settings belong to the host config"
            )
        if model is not None and not isinstance(model, str):
            raise AdapterConfigurationError("codex model must be a string or null")
        reasoning_effort = config.get("reasoning_effort")
        if reasoning_effort is not None and not isinstance(
            reasoning_effort,
            str,
        ):
            raise AdapterConfigurationError(
                "codex reasoning_effort must be a string or null"
            )
        unexpected = {
            key
            for key in (
                "local_provider",
                "local_base_url",
                "ollama_host",
            )
            if config.get(key) is not None
        }
        if unexpected:
            raise AdapterConfigurationError(
                "Codex benchmark adapter does not run local models: "
                + ", ".join(sorted(unexpected))
            )
        diagnostic_required_tool = config.get("diagnostic_required_tool")
        if diagnostic_required_tool is not None and (
            not native_host
            or not isinstance(diagnostic_required_tool, str)
            or not diagnostic_required_tool.strip()
            or diagnostic_required_tool != diagnostic_required_tool.strip()
        ):
            raise AdapterConfigurationError(
                "diagnostic required tool needs native Codex and a canonical tool name"
            )
        controlled_subject = config.get("controlled_subject")
        if controlled_subject is not None and (
            not native_host
            or not isinstance(controlled_subject, str)
            or re.fullmatch(r"[A-Za-z0-9_-]+", controlled_subject) is None
        ):
            raise AdapterConfigurationError(
                "controlled subject needs native Codex and a canonical MCP server name"
            )
        return CodexAgent(
            model=model,
            reasoning_effort=reasoning_effort,
            native_host=native_host,
            timeout_seconds=timeout_seconds,
            max_output_bytes=max_output_bytes,
            max_tool_calls=max_tool_calls,
            diagnostic_required_tool=diagnostic_required_tool,
            controlled_subject=controlled_subject,
        )

    if adapter == "opencode-native":
        forbidden = {
            key
            for key in (
                "model",
                "provider",
                "local_provider",
                "base_url",
                "api_key",
            )
            if key in config
        }
        if forbidden:
            raise AdapterConfigurationError(
                "native OpenCode model/provider/auth belong to the "
                "installed OpenCode config, not the benchmark: "
                + ", ".join(sorted(forbidden))
            )
        diagnostic_required_tool = config.get("diagnostic_required_tool")
        if diagnostic_required_tool is not None and (
            not isinstance(diagnostic_required_tool, str)
            or not diagnostic_required_tool.strip()
            or diagnostic_required_tool != diagnostic_required_tool.strip()
        ):
            raise AdapterConfigurationError(
                "diagnostic required tool must be a nonempty canonical tool name"
            )
        return OpenCodeNativeAgent(
            timeout_seconds=timeout_seconds,
            max_output_bytes=max_output_bytes,
            max_tool_calls=max_tool_calls,
            diagnostic_required_tool=diagnostic_required_tool,
        )

    raise AdapterConfigurationError(f"unknown agent adapter: {adapter}")


def build_oracle(definition: dict[str, Any], *, timeout_seconds: int, suite_root=None, suite=None):
    adapter = definition["adapter"]
    identity = definition["identity"]
    config = definition["configuration"]
    if adapter == "svtest001-oracle":
        from benchmarks.swedish_language.hidden import HiddenOracle

        return HiddenOracle(suite, definition)
    if adapter in ("expected-json", "expected-json-v2"):
        expected = config.get("expected")
        if not isinstance(expected, dict):
            raise AdapterConfigurationError(
                "expected-json oracle requires object configuration.expected"
            )
        return ExpectedJsonOracle(
            str(identity["id"]),
            str(identity["version"]),
            expected,
            strict=adapter == "expected-json-v2",
        )
    if adapter == "repository-location-json":
        expected = config.get("expected")
        if not isinstance(expected, dict):
            raise AdapterConfigurationError(
                "repository-location-json oracle requires object configuration.expected"
            )
        return RepositoryLocationOracle(
            str(identity["id"]),
            str(identity["version"]),
            expected,
        )
    if adapter == "command":
        health = config.get("health_argv")
        grade = config.get("grade_argv")
        if not (
            isinstance(health, list)
            and health
            and all(isinstance(value, str) and value for value in health)
            and isinstance(grade, list)
            and grade
            and all(isinstance(value, str) and value for value in grade)
        ):
            raise AdapterConfigurationError(
                "command oracle requires non-empty health_argv and grade_argv"
            )

        def expand(values):
            return tuple(
                sys.executable
                if value == "{python}"
                else value.replace("{suite}", str(suite_root))
                if suite_root is not None
                else value
                for value in values
            )

        valid_exit_codes = config.get("valid_exit_codes")
        result_format = config.get("result_format", "text")
        if result_format not in {"text", "lexigram-v1", "structured-semantic-v1"}:
            raise AdapterConfigurationError("unknown command oracle result_format")
        if valid_exit_codes is not None and not (
            isinstance(valid_exit_codes, list)
            and valid_exit_codes
            and all(
                isinstance(value, int) and not isinstance(value, bool) and value >= 0
                for value in valid_exit_codes
            )
        ):
            raise AdapterConfigurationError(
                "command oracle valid_exit_codes must be nonempty integers"
            )
        trial_identity = config.get("format_trial_identity")
        if "format_trial_identity" in config and (
            result_format != "structured-semantic-v1"
            or not isinstance(trial_identity, str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", trial_identity)
        ):
            raise AdapterConfigurationError("invalid format trial identity or result format")
        return CommandOracle(
            str(identity["id"]),
            str(identity["version"]),
            expand(health),
            expand(grade),
            timeout_seconds=min(
                int(config.get("timeout_seconds", timeout_seconds)),
                timeout_seconds,
            ),
            valid_exit_codes=tuple(valid_exit_codes)
            if valid_exit_codes is not None
            else None,
            result_format=result_format,
            format_trial_identity=trial_identity,
        )
    raise AdapterConfigurationError(f"unknown oracle adapter: {adapter}")
