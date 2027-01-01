"""Opt-in Hashmarks caller study. Only a trusted, explicitly supplied host can run it.

The controller owns the sources, protocol and oracle. The host owns isolation,
the actual model and tools, and independent observations of the worker session.
A suite cannot load a host or assert its own runtime observations.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from contextlib import AbstractContextManager, ExitStack
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

from benchmarks.adapters.hashmarks import HashmarksSubject
from benchmarks.adapters.subjects import NoneSubject
from benchmarks.harness.caller_pairs import PairedReviewDesign, arm_order, paired_arm_order
from benchmarks.harness.caller_transition import (
    CallerSession, CallerTransition, TurnEvidence, run_caller_single, run_caller_transition,
)
from benchmarks.harness.identity import digest
from benchmarks.harness.model import Observation, ParticipantIdentity, SubjectLifecycleMode, TrialContext
from benchmarks.harness.runtime_authority import validate_hashmarks_bindings
from benchmarks.harness.suite import SuiteDefinition
from benchmarks.harness.workspace import isolated_environment, snapshot

ADAPTER = "caller-review-v1"
SCHEMA = "evalshot.caller-review.v1"
ADAPTER_V2 = "caller-review-v2"
SCHEMA_V2 = "evalshot.caller-review.v2"
ADAPTERS = (ADAPTER, ADAPTER_V2)
READS = ("list", "read", "search")
TRANSITION = "The supplied edit is now present. Compare with your first read."


def _sha(value: object) -> bool:
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


@dataclass(frozen=True, kw_only=True)
class CallerProfile:
    schema: str
    split: str
    channel: str
    cache: str
    effort: str
    comparator: str
    host: str
    model: str
    host_sha256: str
    transitions: dict[str, str]
    scope: str
    design: PairedReviewDesign | None = None

    def __post_init__(self):
        if (self.schema not in (SCHEMA, SCHEMA_V2) or self.channel not in ("CLI", "MCP")
                or self.cache not in ("cold", "warm")
                or self.effort not in ("low", "high") or self.comparator not in ("bare", "baseline")
                or self.scope not in ("control", "observed") or not _sha(self.host_sha256)
                or not all(type(v) is str and v.strip() for v in (self.host, self.model))
                or type(self.transitions) is not dict
                or any(not _sha(v) for v in self.transitions.values())):
            raise ValueError("invalid caller review configuration")
        if self.schema == SCHEMA:
            if self.design is not None or self.split not in ("public", "private"):
                raise ValueError("invalid legacy caller profile")
        else:
            d = self.design
            if (type(d) is not PairedReviewDesign or d.cases_by_split is None
                    or d.candidate_arm != "candidate"
                    or not set(d.interfaces) <= {"CLI", "MCP"}
                    or not set(d.caches) <= {"cold", "warm"}
                    or not set(d.efforts) <= {"low", "high"}
                    or not set(d.comparators) <= {"bare", "baseline"}
                    or d.bare_arm != ("bare" if "bare" in d.comparators else None)
                    or self.split not in d.splits
                    or any(v not in choices for v, choices in zip(
                        (self.channel, self.cache, self.effort, self.comparator), d.axes))):
                raise ValueError("unsupported caller design or profile outside declared grid")


def parse_caller_profile(definition: dict) -> CallerProfile:
    """Decode an explicit JSON profile, without importing a host from configuration."""
    if definition["adapter"] not in ADAPTERS or set(definition["configuration"]) != {"caller_review"}:
        raise ValueError("caller review requires an explicit profile")
    try:
        raw = definition["configuration"]["caller_review"]
        if type(raw) is not dict:
            raise ValueError("caller profile must be a JSON object")
        raw = dict(raw)
        if definition["adapter"] == ADAPTER:
            if raw["schema"] != SCHEMA or "design" in raw:
                raise ValueError("legacy caller profile cannot declare a design")
        else:
            if raw["schema"] != SCHEMA_V2:
                raise ValueError("caller adapter and schema mismatch")
            if type(raw["design"]) is not dict:
                raise ValueError("caller design must be a JSON object")
            design = dict(raw["design"])
            for key in ("splits", "interfaces", "caches", "efforts", "comparators", "replicate_ids"):
                if type(design[key]) is not list:
                    raise ValueError("caller design axes must be JSON arrays")
                design[key] = tuple(design[key])
            membership = design["cases_by_split"]
            if type(membership) is not dict or any(type(v) is not list for v in membership.values()):
                raise ValueError("caller design requires ordered case lists")
            if set(membership) != set(design["splits"]):
                raise ValueError("caller cases must cover declared splits")
            design["cases_by_split"] = tuple((split, tuple(membership[split])) for split in design["splits"])
            raw["design"] = PairedReviewDesign(**design)
        return CallerProfile(**raw)
    except (KeyError, TypeError) as exc:
        raise ValueError("invalid caller profile fields") from exc


def caller_profile(suite: SuiteDefinition) -> CallerProfile:
    if len(suite.agents) != 1:
        raise ValueError("caller review requires one pinned agent")
    agent_id, agent = next(iter(suite.agents.items()))
    profile = parse_caller_profile(agent)
    repeats = profile.design.replicate_ids if profile.design else (85101, 85102)
    subjects = suite.subjects
    conditions = suite.experiment["conditions"]
    bindings = validate_hashmarks_bindings(subjects)
    if (set(subjects) != {profile.comparator, "candidate"}
            or len(conditions) != 2 or {c["id"] for c in conditions} != set(subjects)
            or any(c["agent"] != agent_id or c["subject"] != c["id"] or "context" in c
                   or "seed" in c or c.get("trials") != len(repeats)
                   or c.get("replicate_ids") != list(repeats)
                   or any(type(rep) is not int for rep in c["replicate_ids"])
                   for c in conditions)
            or set(bindings) != set(subjects) - {"bare"}
            or any(binding.role != arm for arm, binding in bindings.items())
            or "bare" in subjects and subjects["bare"]["adapter"] != "none"):
        raise ValueError("invalid caller arms or repeats")
    if (not suite.tasks or len(suite.experiment["tasks"]) != len(suite.tasks)
            or set(suite.experiment["tasks"]) != set(suite.tasks)):
        raise ValueError("invalid caller case membership")
    if profile.design:
        if (tuple(suite.experiment["tasks"]) != dict(profile.design.cases_by_split)[profile.split]
                or not set(profile.transitions) <= set(suite.tasks)):
            raise ValueError("caller cases or transitions differ from declared design")
    elif set(profile.transitions) != set(suite.tasks).intersection({"replacement"}):
        raise ValueError("caller transition must be frozen for the replacement case only")
    ordered = [
        {"task_id": case, "condition_id": arm, "replicate_id": rep}
        for case in suite.experiment["tasks"] for rep in repeats
        for arm in (paired_arm_order(profile.design, case, profile.channel, profile.cache,
                                     profile.effort, profile.comparator, rep) if profile.design
                    else arm_order(case, profile.channel, profile.cache,
                                   profile.effort, profile.comparator, rep))
    ]
    if (suite.experiment.get("execution_order") != ordered
            or any(type(row["replicate_id"]) is not int for row in suite.experiment["execution_order"])):
        raise ValueError("caller comparison requires the frozen reversed order")
    for name, task in suite.tasks.items():
        if (name != task["id"] or task["mode"] != "read_only" or task["mutation"] is not None
                or task["repository"].get("history") != "commit-only"
                or task["oracle"]["adapter"] != "expected-json-v2"
                or task["contamination"] != {"allowed_change_globs": [], "allowed_generated_globs": []}
                or task["budgets"] != {"timeout_seconds": 600, "max_tool_calls": 100,
                                       "max_output_bytes": 50_000_000}):
            raise ValueError("caller task must use the frozen read-only policy")
    return profile


@dataclass(frozen=True, kw_only=True)
class WorkerAccess:
    """Controller-to-host request. Never send these controller paths to the worker."""
    workspace: Path
    home: Path
    state: Path | None
    channel: str
    argv: tuple[str, ...]
    budgets: dict[str, int]


@dataclass(frozen=True, kw_only=True)
class HostObservation:
    """Observed by the operator's trusted monitor, never inferred from requested settings."""
    scope: str
    host: str
    host_sha256: str
    model: str
    effort: str
    session_id: str
    state_id: str
    workspace: Path
    home: Path
    state: Path | None
    tools: tuple[str, ...]
    channel: str
    launcher_sha256: str | None
    catalog_sha256: str | None
    # Effective worker permissions. The isolated controller may write its own state.
    permissions: tuple[str, ...]
    fresh_session: bool
    guidance_sha256: str | None
    cpu_affinity: tuple[int, ...]


class ObservedSession(CallerSession, Protocol):
    def observe(self) -> HostObservation: ...
    def bind(self, attempt_id: str) -> None: ...


class CallerHost(Protocol):
    def open(self, access: WorkerAccess) -> AbstractContextManager[ObservedSession]:
        """Prepare without inference, enforce budgets and expose a trusted monitor."""
        ...


def _state_digest(state: Path | None) -> str | None:
    if state is None:
        return None
    if not state.is_dir() or state.is_symlink() or (state / ".git").exists():
        raise ValueError("invalid caller state")
    return digest(snapshot(state, regular_files_with_modes=True))


def _catalog(context: TrialContext, subject: HashmarksSubject) -> dict:
    # Even initialize/tools-list can create metadata. Never use the worker state.
    from benchmarks.harness.mcp_catalog import probe_mcp_tool_catalog
    with tempfile.TemporaryDirectory(dir=context.control_root) as tmp:
        root = Path(tmp)
        env = isolated_environment(root, source=context.environment)
        env["HASHMARKS_BENCH_SOURCE"] = context.environment["HASHMARKS_BENCH_SOURCE"]
        probe = TrialContext(context.workspace, root, env)
        exposure = subject.mcp_exposure(probe)
        return probe_mcp_tool_catalog(
            context=probe, exposure=exposure, subject_id="hashmarks",
            required_tool="hashmarks_structural_locality",
        )


class CallerAgent:
    def __init__(self, agent_id: str, profile: CallerProfile):
        self.agent_id = agent_id
        self.profile = profile
        self.session = None
        self.turns: list[TurnEvidence] = []

    def identity(self):
        return ParticipantIdentity(self.agent_id, "coding_agent", self.profile.schema)

    def subject_lifecycle_mode(self):
        return SubjectLifecycleMode.ADAPTER

    def prepare(self, context, exposed_subject):
        return Observation({"available": False, "reason": "explicit caller monitor required"}, "")

    def prepare_observed(self, context: TrialContext, subject, host: CallerHost,
                         resources: ExitStack, budgets: dict) -> tuple[Observation, Observation]:
        started = time.monotonic()
        profile = self.profile
        state = context.control_root / "hashmarks-state"
        home = Path(context.environment["HOME"])
        if (self.session is not None or any(home.iterdir()) or state.exists() or state.is_symlink()
                or os.path.lexists(context.workspace / ".git")
                or getattr(os, "sched_getaffinity", lambda _: set())(0) != {0, 1}):
            raise ValueError("caller startup needs fresh roots and CPUs 0,1")
        self.before = snapshot(context.workspace, regular_files_with_modes=True)
        guide = self.before.get("AGENTS.md", {})
        if guide.get("size", 0) > 65536:
            raise ValueError("root guidance exceeds budget")
        argv, tools, launcher, catalog, exposure = (), READS, None, None, None
        syncs = 0
        indexed = 0
        if isinstance(subject, NoneSubject):
            channel = "bare"
            prepared = subject.prepare(context)
            state = None
        elif isinstance(subject, HashmarksSubject) and subject.source_binding:
            channel = profile.channel
            launcher = subject.source_binding.executable_sha256
            state.mkdir()
            syncs = int(profile.cache == "warm")
            prepared = subject.prepare(context, sync=bool(syncs))
            if not prepared.payload.get("available") or ("sync" in prepared.payload) != bool(syncs):
                raise ValueError("caller source preparation failed")
            if syncs:
                sync = json.loads(prepared.raw)
                indexed = sync.get("indexed") if isinstance(sync, dict) else None
                if (type(indexed) is not int or indexed < 1 or sync.get("build_state") != "COMPLETE"
                        or type(sync.get("skipped")) is not int or sync["skipped"] != 0):
                    raise ValueError("unverified controller sync")
            if any(state.iterdir()) != bool(syncs):
                raise ValueError("caller cache does not match the selected setup")
            if channel == "MCP":
                catalog = _catalog(context, subject)
                tools += tuple("hashmarks_" + name for name in catalog["tool_names"])
                exposure = subject.mcp_exposure(context)
                argv = (exposure.command, *exposure.args)
            else:
                tools += ("hashmarks",)
                argv = subject._base(context)
        else:
            raise ValueError("caller review requires pinned Hashmarks or bare control")
        self.cache_digest = _state_digest(state)
        self.access = WorkerAccess(workspace=context.workspace, home=home, state=state,
                                   channel=channel, argv=argv, budgets=dict(budgets))
        self.session = resources.enter_context(host.open(self.access))
        self.monitor = self.session.observe()
        obs = self.monitor
        if (type(obs) is not HostObservation or obs.fresh_session is not True
                or (obs.scope, obs.host, obs.host_sha256, obs.model, obs.effort) != (
                    profile.scope, profile.host, profile.host_sha256, profile.model, profile.effort)
                or (obs.workspace, obs.home, obs.state) != (context.workspace, home, state)
                or obs.cpu_affinity != (0, 1) or any(type(c) is not int for c in obs.cpu_affinity)
                or obs.permissions != ("workspace-read",)
                or obs.channel != channel or obs.launcher_sha256 != launcher
                or obs.catalog_sha256 != (catalog and catalog["catalog_sha256"])
                or obs.guidance_sha256 != guide.get("sha256")
                or sorted(obs.tools) != sorted(tools)
                or not all(type(v) is str and v.strip() for v in (obs.session_id, obs.state_id))):
            raise ValueError("caller host, isolation or surface differs from the frozen assignment")
        self.recheck()
        self.setup_ms = round((time.monotonic() - started) * 1000)
        return prepared, Observation({
            "available": True, "version": obs.host, "model": obs.model,
            "reasoning_effort": obs.effort, "executable_sha256": obs.host_sha256,
            "mcp_exposure": exposure.semantic_identity if exposure else None,
            "execution_runtime_identity": {"schema": profile.schema, "scope": obs.scope,
                                           "permissions": list(obs.permissions), "cpus": [0, 1]},
            "native_config_observation": {
                "channel": channel, "cache": profile.cache, "controller_syncs": syncs,
                "indexed": indexed, "tools": sorted(tools), "catalog_sha256": obs.catalog_sha256,
                "launcher_sha256": launcher, "guidance_sha256": obs.guidance_sha256,
            },
        }, "", {"setup_ms": self.setup_ms})

    def recheck(self):
        if self.session.observe() != self.monitor:
            raise ValueError("caller runtime changed")
        if not self.turns and _state_digest(self.access.state) != self.cache_digest:
            raise ValueError("caller state changed before first use")

    def turn(self, text: str) -> TurnEvidence:
        self.recheck()
        turn = self.session.turn(text)
        self.turns.append(turn)
        try:
            self.recheck()
            if (turn.session_id, turn.state_id) != (self.monitor.session_id, self.monitor.state_id):
                raise ValueError("caller session or state changed")
            for tool in turn.tools:
                if (tool.name not in self.monitor.tools
                        or tool.channel != ("repository" if tool.name in READS else self.access.channel)):
                    raise ValueError("caller tool was not offered")
            if (sum(len(t.tools) for t in self.turns) > self.access.budgets["max_tool_calls"]
                    or sum(t.duration_ms for t in self.turns) > self.access.budgets["timeout_seconds"] * 1000):
                raise ValueError("caller turn exceeded budgets")
        except Exception:
            # Retain the failed request for audit. It cannot authorize an edit.
            return replace(turn, complete=False, error="caller observation outside admitted scope")
        return turn

    def validate_plan(self, task: dict, plan: CallerTransition | None):
        pin = self.profile.transitions.get(task["id"])
        if pin is None and plan is None:
            return
        if (type(plan) is not CallerTransition or plan.digest != pin
                or plan.prompt != task["prompt"] or plan.transition != TRANSITION
                or plan.before_sha256 != {k: v["sha256"] for k, v in self.before.items()}):
            raise ValueError("caller edit differs from frozen transition")

    def run_claimed(self, context, task, trial_id, plan):
        self.validate_plan(task, plan)
        self.recheck()
        self.session.bind(trial_id)
        if (os.path.lexists(context.workspace / ".git")
                or snapshot(context.workspace, regular_files_with_modes=True) != self.before):
            raise ValueError("caller inputs changed during session binding")
        started = time.monotonic()
        if plan is not None:
            result = run_caller_transition(
                context, session=self, attempt_id=trial_id, plan=plan,
                expected_sha256=self.profile.transitions[task["id"]], setup_ms=self.setup_ms,
            )
        else:
            result = run_caller_single(
                context, session=self, attempt_id=trial_id, prompt=task["prompt"],
                expected_sha256=hashlib.sha256(task["prompt"].encode()).hexdigest(),
                setup_ms=self.setup_ms,
            )
        proof = result.payload["caller_transition"]
        result.payload["terminal_event"]["caller_review"] = proof
        if proof["verified"]:
            tools = [tool for turn in self.turns for tool in turn.tools]
            elapsed = round((time.monotonic() - started) * 1000)
            metrics = result.measurements
            metrics["elapsed_ms"] = elapsed
            metrics.update(tool_summary(tools, self.access.channel))
            if (max(elapsed, metrics["duration_ms"]) > self.access.budgets["timeout_seconds"] * 1000
                    or len(tools) > self.access.budgets["max_tool_calls"]
                    or len(result.raw.encode()) > self.access.budgets["max_output_bytes"]):
                result.payload["budget_violation"] = "caller review exceeded frozen bounds"
        if plan is not None and proof["edit_verified"]:
            # The runner compares against committed bytes even when turn two fails.
            self.expected_after = {
                path: {"kind": "file", "size": len(text.encode()), "sha256": plan.after_sha256[path]}
                for path, text in plan.after.items()
            }
        return result


def tool_summary(tools, channel: str) -> dict:
    calls = [tool for tool in tools if tool.name not in READS]
    use = ("bare" if channel == "bare" else "non_use" if not calls
           else "used" if any(call.error is None for call in calls) else "failed")
    result = {"subject_use": use, "subject_requests": len(calls),
              "subject_errors": sum(t.error is not None for t in calls)}
    if calls:
        result["first_use_ms"] = calls[0].duration_ms
        result["later_work_ms"] = sum(t.duration_ms for t in calls[1:])
    return result
