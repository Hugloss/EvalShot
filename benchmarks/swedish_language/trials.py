"""Reconstruct the read-only, public SWLANG001DEV001 trial profile."""

from copy import deepcopy
from math import isfinite
from pathlib import Path
import re

from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.identity import digest
from benchmarks.harness.suite import SuiteDefinition
from benchmarks.linguistic_meaning import compare, score as ling

from . import development as dev


ROOT = Path(__file__).resolve().parent
ADAPTER = "swlang001-completion"
FAMILY = "swlang001-choice"
_ORACLE = ("{python}", "-I", "-S", "-B", "{suite}/choice_oracle.py")


def validate_model(config: dict) -> None:
    """Validate a declaration without looking up a provider or its credentials."""
    if type(config) is not dict or set(config) != {
        "model", "weights_sha256", "provider", "temperature", "max_tokens",
    }:
        raise ValueError("invalid Swedish model configuration")
    provider = config["provider"]
    temp = config["temperature"]
    if (type(provider) is not dict or set(provider) != {"host_build_sha256", "runtime_sha256"}
            or any(type(pin) is not str or not compare.HASH.fullmatch(pin)
                   for pin in (config["weights_sha256"], *provider.values()))
            or type(config["model"]) is not str
            or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,127}", config["model"])
            or type(temp) not in (int, float) or temp < 0
            or (type(temp) is float and not isfinite(temp))
            or type(config["max_tokens"]) is not int or config["max_tokens"] <= 0):
        raise ValueError("invalid Swedish model binding")


def _agents(models: dict[str, dict]) -> dict:
    if (type(models) is not dict or not compare.MIN_MODELS <= len(models) <= compare.MAX_MODELS
            or any(type(slot) is not str or not compare.MODEL_ID.fullmatch(slot) for slot in models)):
        raise ValueError("invalid comparison slots")
    agents = {}
    settings, identities = set(), set()
    for slot in sorted(models):
        config = models[slot]
        validate_model(config)
        settings.add(canonical([config["temperature"], config["max_tokens"]]))
        identities.add((config["model"], config["weights_sha256"]))
        agents[slot] = {
            "id": slot, "adapter": ADAPTER, "identity": {"id": slot, "version": "1"},
            "configuration": deepcopy(config), "capabilities": [],
        }
    if len(settings) != 1 or len(identities) != len(models):
        raise ValueError("unmatched decoding or duplicate model")
    return agents


def _repository(repository: dict) -> None:
    if (type(repository) is not dict
            or set(repository) - {"url", "commit", "tree", "history"}
            or any(type(repository.get(k)) is not str or not ling.HEX40.fullmatch(repository[k])
                   for k in ("commit", "tree"))
            or repository.get("history", "full") not in ("full", "commit-only")
            or type(repository.get("url")) is not str or not repository["url"].strip()
            or repository["url"].startswith("-") or not repository["url"].isprintable()):
        raise ValueError("an explicit pinned fixture repository is required")


def build_suite(
    *, repository: dict, models: dict[str, dict], case_ids: tuple[str, ...] | None = None,
    replicate_ids: tuple[int, ...] = (0,), timeout_seconds: int = 30,
) -> SuiteDefinition:
    """Make native definitions from one frozen public source, without execution."""
    _repository(repository)
    agents = _agents(models)
    if (type(replicate_ids) is not tuple or not replicate_ids
            or any(type(r) is not int or not 0 <= r < 2**63 for r in replicate_ids)
            or len(set(replicate_ids)) != len(replicate_ids)
            or type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 300):
        raise ValueError("invalid Swedish trial policy")

    cases = dev._cases()
    tracks = {c["id"]: c["phenomenon"] for c in cases}
    if case_ids is None:
        case_ids = tuple(tracks)
    if (type(case_ids) is not tuple or not case_ids
            or any(type(i) is not str or i not in tracks for i in case_ids)
            or len(set(case_ids)) != len(case_ids)):
        raise ValueError("unknown or repeated public case")
    meta = dev._metadata(cases)
    tasks = {}
    for row in dev._present(cases):
        short_id, arm = row["id"], row["arm"]
        if short_id not in case_ids:
            continue
        case_id = digest(short_id)
        task_id = f"{short_id}-{arm}"
        tasks[task_id] = {
            "id": task_id, "version": 1, "family": FAMILY,
            "repository": dict(repository), "mode": "read_only", "mutation": None,
            "prompt": canonical(row).decode("utf-8"),
            "budgets": {"timeout_seconds": timeout_seconds, "max_tool_calls": 0,
                        "max_output_bytes": 2_097_152},
            "contamination": {"allowed_change_globs": [], "allowed_generated_globs": []},
            "oracle": {
                "adapter": "command",
                "identity": {
                    "id": "swlang001-dev-choice", "version": "1",
                    "source_sha256": meta["source_sha256"],
                    "instruction_sha256": meta["instruction_sha256"],
                    "model_input_manifest_sha256": meta["model_input_manifest_sha256"],
                },
                "configuration": {
                    "health_argv": [*_ORACLE, "health", case_id, arm],
                    "grade_argv": [*_ORACLE, "grade", case_id, arm],
                    "valid_exit_codes": [0, 1], "result_format": "structured-semantic-v1",
                    "swlang001": {"case_id": case_id, "arm": arm, "track": tracks[short_id]},
                },
            },
        }
    subjects = {"none": {
        "id": "none", "adapter": "none", "kind": "control",
        "identity": {"id": "none", "version": "1"}, "configuration": {}, "capabilities": [],
    }}
    experiment = {
        "id": "swlang001-dev-trials", "version": 1, "suite": dev.SUITE,
        "tasks": list(tasks),
        "conditions": [
            {"id": slot, "agent": slot, "subject": "none", "trials": len(replicate_ids),
             "replicate_ids": list(replicate_ids)} for slot in agents
        ],
        "scoring": {"id": "swlang001-dev-choice", "version": 1, "metrics": ["semantic_success"]},
    }
    return SuiteDefinition(ROOT, experiment, tasks, subjects, agents)


def validate_suite(suite: SuiteDefinition) -> None:
    """Rebuild the entire profile before materialization or command execution."""
    try:
        if type(suite) is not SuiteDefinition or suite.root != ROOT:
            raise ValueError("unexpected suite root")
        oracle = ROOT / "choice_oracle.py"
        if oracle.is_symlink() or not oracle.is_file():
            raise ValueError("unavailable choice oracle")
        first = suite.tasks[suite.experiment["tasks"][0]]
        expected = build_suite(
            repository=first["repository"],
            models={slot: agent["configuration"] for slot, agent in suite.agents.items()},
            case_ids=tuple(key.removesuffix("-original") for key in suite.tasks
                           if key.endswith("-original")),
            replicate_ids=tuple(suite.experiment["conditions"][0]["replicate_ids"]),
            timeout_seconds=first["budgets"]["timeout_seconds"],
        )
        # Structural equality distinguishes arrays from tuples. Canonical
        # bytes also distinguish JSON booleans, integers and floats.
        if suite != expected or any(
            canonical(getattr(suite, k)) != canonical(getattr(expected, k))
            for k in ("experiment", "tasks", "agents", "subjects")
        ):
            raise ValueError("unexpected profile")
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError, RecursionError):
        raise ValueError("invalid SWLANG001 public trial suite") from None
