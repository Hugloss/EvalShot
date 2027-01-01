"""Read one admitted caller-review campaign without rerunning its participants."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import TYPE_CHECKING, Literal

from benchmarks.adapters.registry import build_oracle, build_subject
from benchmarks.harness.bundle import VerifiedBundle, read_verified_bundle
from benchmarks.harness.campaign_authority import (
    CampaignAuthorityError,
    _base_authority_epoch_id,
    _global_agent_authority,
    _global_subject_authority,
    read_authority_epochs,
    read_campaign,
    read_launch_lineage,
    verify_campaign_suite_authority,
)
from benchmarks.harness.identity import (
    REPLICATE_EVIDENCE_CONTRACT, TRIAL_OUTCOME_CONTRACT, digest, execution_id,
)
from benchmarks.harness.oracle_reviews import admitted_review_digest
from benchmarks.harness.runtime_authority import HASHMARKS_SOURCE_KEYS, validate_hashmarks_bindings
from benchmarks.harness.suite import SuiteDefinition

if TYPE_CHECKING:
    from benchmarks.adapters.caller_review import CallerProfile


class CallerReadbackError(ValueError):
    """The stored campaign cannot support this comparison."""


@dataclass(frozen=True)
class VerifiedCallerSlot:
    campaign_id: str
    task_id: str
    condition_id: str
    subject_id: str
    replicate_id: int
    definition_id: str
    trial_id: str | None
    status: Literal["unlaunched", "missing", "verified"]
    bundle: VerifiedBundle | None


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise CallerReadbackError(message)


def _check_condition(
    suite: SuiteDefinition, campaign: dict, condition: dict, authority: dict, bindings: dict,
    profile: CallerProfile,
) -> str:
    """Check exact participant authority before projecting the common environment."""
    from benchmarks.adapters.caller_review import READS

    key = condition["subject"]
    agent = authority["agent"]
    subject = authority["subject"]
    config = agent["native_config_observation"]
    env = authority["environment"]
    names = env["environment_variables"]
    pin = bindings.get(key)
    _require(
        _global_agent_authority(authority) == campaign["agents"][condition["agent"]]
        and _global_subject_authority(authority) == campaign["subjects"][key]
        and agent["model"] == profile.model
        and agent["reasoning_effort"] == profile.effort
        and agent["executable_sha256"] == profile.host_sha256
        and agent["version"] == profile.host
        and agent["execution_runtime_identity"] == {
            "schema": profile.schema, "scope": profile.scope, "permissions": ["workspace-read"],
            "cpus": [0, 1],
        }
        and config["channel"] == (profile.channel if pin else "bare")
        and config["cache"] == profile.cache
        and config["controller_syncs"] == int(pin is not None and profile.cache == "warm")
        and type(config["indexed"]) is int and config["indexed"] >= 0
        and bool(config["indexed"]) == bool(config["controller_syncs"])
        and config["launcher_sha256"] == (pin.executable_sha256 if pin else None),
        "caller participant differs from admitted identity",
    )
    _require(
        subject["declared"] == asdict(build_subject(suite.subjects[key]).identity())
        and (pin is not None) == (key != "bare")
        and ("HASHMARKS_BENCH_SOURCE" in names) == (pin is not None)
        and not set(names).intersection(HASHMARKS_SOURCE_KEYS.values()),
        "caller source selection changed",
    )
    source = subject["source_identity"]
    observed = subject["observed"]
    exposure = subject["mcp_exposure"]
    if pin:
        _require(
            pin.role == key and source["working_copy_clean"] is True
            and source["commit"] == pin.commit and source["tree"] == pin.tree
            and source["executable_sha256"] == pin.executable_sha256
            and observed["executable_sha256"] == pin.executable_sha256
            and observed["source"] == source and Path(source["root"]).is_absolute(),
            "caller checkout or launcher differs from pin",
        )
    else:
        _require(suite.subjects[key]["adapter"] == "none"
                 and source is None and observed is None, "bare subject has source evidence")
    if pin and profile.channel == "MCP":
        tools = config["tools"]
        _require(
            exposure["name"] == exposure["semantic_identity"]["name"] == "hashmarks"
            and exposure["semantic_identity"]["transport"] == "stdio"
            and exposure["command"] == str(Path(source["root"]) / ".venv/bin/hashmarks")
            and re.fullmatch("[0-9a-f]{64}", config["catalog_sha256"]) is not None
            and tools == sorted(set(tools)) and "hashmarks_structural_locality" in tools
            and {t for t in tools if not t.startswith("hashmarks_")} == set(READS),
            "MCP exposure differs from pinned launcher",
        )
    else:
        _require(
            exposure is None and config["catalog_sha256"] is None
            and config["tools"] == sorted((*READS, "hashmarks") if pin else READS),
            "unexpected caller tool exposure",
        )

    # The common digest is independently computed at admission with only the
    # selected source omitted. Never manufacture it from a saved full digest.
    common = env["caller_common_sha256"]
    _require(
        re.fullmatch("[0-9a-f]{64}", common) is not None
        and re.fullmatch("[0-9a-f]{64}", env["environment_sha256"]) is not None
        and (pin is None) == (common == env["environment_sha256"])
        and names == sorted(set(names)), "invalid caller environment authority",
    )
    return common_runtime_digest(authority)


def common_runtime_digest(authority: dict) -> str:
    """Compare complete environments after pin verification, including interpreter and OS."""
    env = authority["environment"]
    names = env["environment_variables"]
    common = env["caller_common_sha256"]
    return digest({
        "harness": authority["harness"],
        "environment": {
            **env, "environment_sha256": common,
            "environment_variables": [name for name in names if name != "HASHMARKS_BENCH_SOURCE"],
        },
    })


def _verify_receipt(
    bundle: VerifiedBundle, row: dict, campaign: dict, expected: dict, oracle: dict,
) -> None:
    receipt = bundle.receipt
    execution = receipt["execution"]
    epoch_id = _base_authority_epoch_id(
        campaign=campaign, task_id=row["task_id"], condition_id=row["condition_id"],
        authority=expected,
    )
    _require(
        execution["outcome_contract"] == TRIAL_OUTCOME_CONTRACT
        and execution["evidence_contract"] == REPLICATE_EVIDENCE_CONTRACT
        and digest(execution["authority_epoch"]) == digest({
            "epoch": 1, "epoch_id": epoch_id, "transitioned": False,
            "changed_components": [], "changed_fields": [],
        })
        and receipt["definition_id"] == row["definition_id"]
        and execution["replicate_id"] == row["replicate_id"]
        and execution["trial_index"] == row["trial"],
        "caller receipt has a different assignment or epoch",
    )
    # Reconstruct the runner's nested authority. Campaign authority flattens
    # stable agent fields and keeps the command outside the receipt.
    observed = dict(expected["agent"])
    declared = observed.pop("declared")
    subject = expected["subject"]
    exposure = subject["mcp_exposure"]
    observed["mcp_exposure"] = exposure and exposure["semantic_identity"]
    authority = {
        "agent": {"available": True, "declared": declared, "observed": observed},
        "subject": {
            "available": True, "declared": subject["declared"], "observed": subject["observed"],
        },
        "harness": expected["harness"], "environment": expected["environment"],
        "oracle": oracle, "mutation": None,
    }
    _require(digest(receipt["authority"]) == digest(authority),
             "caller receipt differs from admitted condition")


def _read(suite: SuiteDefinition, root: Path) -> tuple[VerifiedCallerSlot, ...]:
    from benchmarks.adapters.caller_review import caller_profile

    profile = caller_profile(suite)
    campaign = read_campaign(root)
    verify_campaign_suite_authority(suite=suite, campaign=campaign)
    rows = suite.trial_definitions()
    selected = sorted(row["definition_id"] for row in rows)
    _require(
        selected and len(selected) == len(set(selected))
        and campaign["selected_definitions"] == selected
        and campaign["contract"] == "benchmark-campaign-authority.v5"
        and campaign["oracle_review_sha256"] == admitted_review_digest(suite),
        "expected the complete caller campaign with its frozen review",
    )
    campaign_id = campaign["campaign_id"]
    _require(not read_authority_epochs(root, campaign_id), "caller authority drift")
    claims, interrupted = read_launch_lineage(root, campaign)
    launched = dict(claims)
    for definition, attempts in interrupted.items():
        _require(len(attempts) == 1 and definition not in claims, "caller retries are not comparable")
        launched[definition] = attempts[0]
    _require(set(launched) == {row["definition_id"] for row in rows[:len(launched)]},
             "caller launches are outside the ordered schedule")
    directories = {
        p.name for p in root.iterdir() if not p.name.startswith(".")
        and (p.is_dir() or p.is_symlink() or re.fullmatch("[0-9a-f]{64}", p.name))
    }
    _require(directories <= {c["trial_id"] for c in claims.values()}, "unexpected caller bundle")

    conditions = {c["id"]: c for c in suite.experiment["conditions"]}
    bindings = validate_hashmarks_bindings(suite.subjects)
    common = set()
    environments = {}
    oracles = {}
    for task_id in suite.experiment["tasks"]:
        task = suite.tasks[task_id]
        oracle = build_oracle(task["oracle"], timeout_seconds=task["budgets"]["timeout_seconds"])
        oracles[task_id] = {"declared": asdict(oracle.identity()), "healthy": True}
        guidance = set()
        for key, condition in conditions.items():
            expected = campaign["task_conditions"][task_id][key]
            common.add(_check_condition(suite, campaign, condition, expected, bindings, profile))
            guidance.add(expected["agent"]["native_config_observation"]["guidance_sha256"])
            full = expected["environment"]["environment_sha256"]
            _require(environments.setdefault(key, full) == full, "caller installation drift")
        _require(len(guidance) == 1, "caller guidance differs across arms")
    _require(len(common) == 1 and len(set(environments.values())) == 2,
             "caller harness or common environment changed")

    states = {}
    slots = []
    for row in rows:
        task_id, condition_id = row["task_id"], row["condition_id"]
        definition = row["definition_id"]
        claim = launched.get(definition)
        bundle = trial_id = None
        status = "unlaunched"
        if claim:
            expected = campaign["task_conditions"][task_id][condition_id]
            trial_id = execution_id(
                definition=definition, subject_identity=expected["subject"],
                agent_identity=expected["agent"], oracle_identity=oracles[task_id],
                harness_identity=expected["harness"], environment_identity=expected["environment"],
                mutation_identity=None,
            )
            _require(trial_id == claim["trial_id"], "caller launch identity differs from admission")
            status = "missing"
            if trial_id in directories:
                bundle, _ = read_verified_bundle(root / trial_id, launch_claims=claims)
                _require(bundle is not None, "invalid caller result bundle")
                _verify_receipt(bundle, row, campaign, expected, oracles[task_id])
                state = bundle.receipt["execution"]["admitted_state_sha256"]
                _require(re.fullmatch("[0-9a-f]{64}", state) is not None
                         and states.setdefault(task_id, state) == state,
                         "caller workspace changed")
                status = "verified"
        slots.append(VerifiedCallerSlot(
            campaign_id, task_id, condition_id, conditions[condition_id]["subject"],
            row["replicate_id"], definition, trial_id, status, bundle,
        ))
    return tuple(slots)


def read_caller_campaign(*, suite: SuiteDefinition, results_root: Path) -> tuple[VerifiedCallerSlot, ...]:
    """Reconcile the whole suite in schedule order. Invalid evidence is never a missing result."""
    try:
        return _read(suite, results_root)
    except CallerReadbackError:
        raise
    except (CampaignAuthorityError, OSError, KeyError, TypeError, ValueError, AttributeError):
        raise CallerReadbackError("invalid or incomplete caller campaign authority") from None
