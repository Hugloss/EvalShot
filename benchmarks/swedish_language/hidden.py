"""SVTEST001. Private Swedish TEST admission, completion binding and oracle."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import hmac
import os
from pathlib import Path
import time
from types import MappingProxyType

from benchmarks.adapters.completion import ModelCompletion, request_binding, validate_model
from benchmarks.harness.admission import HiddenCompletionAttempt
from benchmarks.harness.campaign_authority import campaign_suite_identity
from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.identity import definition_id, digest
from benchmarks.harness.model import Observation, ParticipantIdentity
from benchmarks.harness.suite import SuiteDefinition
from benchmarks.linguistic_meaning import cohort
from benchmarks.linguistic_meaning.compare import _strict_object

from . import hidden_oracle, trials


PROFILE = "SVTEST001"
_APPROVAL = "evalshot.svtest001-approval.v1"
_INVALID = (ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError, RecursionError)


@dataclass(frozen=True, slots=True, repr=False)
class _Custody:
    """Only immutable bytes, pins and validity limits survive the initial audit."""

    suite_pin: str
    expires_at: int
    read_only: bool
    targets: MappingProxyType
    materials: MappingProxyType
    task_pins: MappingProxyType
    conditions: MappingProxyType

    def __deepcopy__(self, memo):
        return self  # No mutable members, including the values in the maps.


class HiddenSuite(SuiteDefinition):
    """Keep evaluator-only custody outside the serializable SuiteDefinition fields."""

    __slots__ = ("_private",)
    private_profile = PROFILE

    def __init__(self, *, scope, cohort_raw, materials, approval, approval_key, for_report):
        definitions, expires = _assemble(scope, cohort_raw, materials, approval, approval_key, for_report)
        super().__init__(**definitions)
        custody = _Custody(
            campaign_suite_identity(self), expires, for_report,
            MappingProxyType({slot: (ref["provider_sha256"], ref["key_sha256"])
                              for slot, ref in scope["targets"].items()}),
            MappingProxyType({case_id: (tuple(record["inputs"].items()), record["gold"], record["rubric"])
                              for case_id, record in materials.items()}),
            MappingProxyType({k: digest(v) for k, v in self.tasks.items()}),
            MappingProxyType({c["id"]: digest(self.expanded_condition(c))
                              for c in self.experiment["conditions"]}),
        )
        object.__setattr__(self, "_private", custody)

    def __setattr__(self, name, value):
        raise AttributeError("immutable TEST suite")

    def __delattr__(self, name):
        raise AttributeError("immutable TEST suite")

    def __getstate__(self):
        raise TypeError("private suites cannot be serialized")

    def __deepcopy__(self, memo):
        # Native trial setup snapshots public definitions, never private files or keys.
        copied = object.__new__(type(self))
        SuiteDefinition.__init__(copied, self.root, deepcopy(self.experiment), deepcopy(self.tasks),
                                 deepcopy(self.subjects), deepcopy(self.agents))
        object.__setattr__(copied, "_private", self._private)
        return copied


def _check_approval(scope, approval, key, *, for_report):
    if type(key) is not bytes or not 32 <= len(key) <= 4096:
        raise ValueError("invalid review authority")
    signed = _strict_object(approval, limit=16_384)
    if canonical(signed) != approval:
        raise ValueError("noncanonical approval")
    expires = signed["expires_at"]
    if type(expires) is not int or expires <= 0 or (not for_report and expires <= time.time()):
        raise ValueError("expired or invalid approval")
    mac = signed.pop("mac_sha256")
    cohort._pin(mac)
    expected = canonical({
        "schema": _APPROVAL, "scope_sha256": digest(scope), "expires_at": expires,
        "rights_verified": True, "reviews_verified": True, "test_isolated": True,
        "provider_disclosure_verified": True,
    })
    if (canonical(signed) != expected or not hmac.compare_digest(
            mac, hmac.new(key, _APPROVAL.encode() + b"\0" + expected, sha256).hexdigest())):
        raise ValueError("invalid independent approval")
    return expires


def _check_targets(targets, agents, sources, approval_key):
    cohort._fields(targets, set(agents))
    for target in targets.values():
        cohort._fields(target, {"provider_sha256", "key_sha256", "permissions"})
        cohort._pin(target["provider_sha256"])
        cohort._pin(target["key_sha256"])
        if target["key_sha256"] == sha256(approval_key).hexdigest():
            raise ValueError("separate custodian and host keys required")
        cohort._fields(target["permissions"], sources)
        for value in target["permissions"].values():
            cohort._pin(value)


def _material(case, record):
    cohort._fields(record, {"inputs", "gold", "rubric"})
    cohort._fields(record["inputs"], set(case["inputs"]))
    kind = hidden_oracle.validate_case(case["track"], **record)
    for field in ("gold", "rubric"):
        if sha256(record[field]).hexdigest() != case[field + "_sha256"]:
            raise ValueError("changed reference")
    for arm, payload in record["inputs"].items():
        if sha256(payload).hexdigest() != case["inputs"][arm]:
            raise ValueError("changed input")
    return kind


def _assemble(scope, raw, materials, approval, approval_key, for_report):
    audit, index = cohort.audit(raw, expected_sha256=scope["cohort_sha256"],
                                policy_sha256=scope["policy_sha256"])
    if audit["status"] != "CHECKED_UNVERIFIED" or not index:
        raise ValueError("blocked cohort")
    scope = {**scope, "input_index_sha256": audit["input_index_sha256"]}
    expires = _check_approval(scope, approval, approval_key, for_report=for_report)
    data = _strict_object(raw, limit=cohort.MAX_BYTES)
    cases = {c["id"]: c for c in data["cases"] if c["split"] == "TEST"}
    repository = scope["repository"]
    trials._repository(repository)
    agents = trials._agents(scope["models"])
    _check_targets(scope["targets"], agents, {c["source"] for c in cases.values()}, approval_key)
    for agent in agents.values():
        agent["adapter"] = HiddenCompletion.adapter

    replicates, timeout = scope["replicate_ids"], scope["timeout_seconds"]
    if (type(timeout) is not int or not 1 <= timeout <= 300 or not replicates
            or any(type(r) is not int or not 0 <= r < 2**63 for r in replicates)
            or len(replicates) != len(set(replicates))):
        raise ValueError("invalid trial policy")
    cohort._fields(materials, set(cases))
    kinds = {key: _material(case, materials[key]) for key, case in cases.items()}
    binding = {
        "id": "svtest001-oracle", "version": "1", "scope_sha256": digest(scope),
        "approval_sha256": sha256(approval).hexdigest(),
        "cohort_sha256": scope["cohort_sha256"], "policy_sha256": scope["policy_sha256"],
        "input_index_sha256": audit["input_index_sha256"],
    }
    tasks = {}
    for entry in index:
        case_id, arm = entry["id"], entry["arm"]
        row, kind = cases[case_id], kinds[case_id]
        task_id = digest([PROFILE, case_id, arm])
        tasks[task_id] = {
            "id": task_id, "version": 1, "family": "svtest001",
            "repository": dict(repository), "mode": "read_only", "mutation": None,
            # Only the selected payload is resolved at the host request boundary.
            "prompt": entry["input_sha256"],
            "budgets": {"max_tool_calls": 0, "max_output_bytes": 2_097_152,
                        "timeout_seconds": timeout},
            "contamination": {"allowed_change_globs": [], "allowed_generated_globs": []},
            "oracle": {
                "adapter": "svtest001-oracle",
                "identity": {
                    **binding, "source_sha256": row["source"], "task_sha256": digest(row),
                    "gold_sha256": row["gold_sha256"], "rubric_sha256": row["rubric_sha256"],
                    "instruction_sha256": sha256(hidden_oracle.instruction(kind).encode()).hexdigest(),
                },
                "configuration": {"case_id": case_id, "arm": arm, "track": row["track"], "kind": kind},
            },
        }
    subjects = {"none": {
        "id": "none", "adapter": "none", "kind": "control",
        "identity": {"id": "none", "version": "1"}, "configuration": {}, "capabilities": [],
    }}
    experiment = {
        "id": "svtest001-trials", "version": 1, "suite": PROFILE, "tasks": list(tasks),
        "conditions": [{"id": slot, "agent": slot, "subject": "none",
                        "trials": len(replicates), "replicate_ids": list(replicates)}
                       for slot in agents],
        "scoring": {"id": "svtest001-oracle", "version": 1, "metrics": ["semantic_success"]},
    }
    return dict(root=trials.ROOT, experiment=experiment, tasks=tasks, subjects=subjects,
                agents=agents), expires


def build_suite(*, repository, models, targets, cohort_raw: bytes, expected_sha256: str,
                policy_sha256: str, materials, approval: bytes, approval_key: bytes,
                replicate_ids=(0,), timeout_seconds=30, for_report=False) -> HiddenSuite:
    """Check independent authority and resolve exactly the declared private inventory."""
    try:
        if type(replicate_ids) is not tuple or type(for_report) is not bool:
            raise ValueError("explicit replicates required")
        scope = {
            "schema": "evalshot.svtest001-scope.v1", "cohort_sha256": expected_sha256,
            "policy_sha256": policy_sha256, "repository": repository, "models": models,
            "targets": targets, "replicate_ids": list(replicate_ids),
            "timeout_seconds": timeout_seconds,
        }
        return HiddenSuite(scope=deepcopy(scope), cohort_raw=cohort_raw,
                           materials=deepcopy(materials), approval=approval,
                           approval_key=approval_key, for_report=for_report)
    except _INVALID:
        pass
    raise ValueError("SVTEST001 private admission rejected")


def _custody(suite, for_report):
    if type(suite) is not HiddenSuite or type(suite._private) is not _Custody:
        raise ValueError("missing private inventory")
    bound = suite._private
    if not for_report and (bound.read_only or time.time() >= bound.expires_at):
        raise ValueError("inactive authorization")
    return bound


def validate_suite(suite, *, for_report=False):
    """Match the native definitions against the originally audited snapshot."""
    try:
        bound = _custody(suite, for_report)
        if (suite.root != trials.ROOT or suite.tasks.keys() != bound.task_pins.keys()
                or campaign_suite_identity(suite) != bound.suite_pin):
            raise ValueError("changed definition")
        return
    except _INVALID:
        pass
    raise ValueError("SVTEST001 private suite rejected")


def check_store(results_root: Path):
    """Keep raw native evidence under a private directory outside a Git tree."""
    try:
        private = False
        path = results_root.absolute()
        if ".." in path.parts:
            raise ValueError("noncanonical store")
        for directory in (path, *path.parents):
            if directory.is_symlink() or (directory / ".git").exists():
                raise ValueError("invalid store")
            if not private and directory.exists():
                info = directory.stat()
                if not directory.is_dir() or info.st_uid != os.getuid():
                    raise ValueError("untrusted store")
                private = not info.st_mode & 0o077
        if private:
            return
    except (OSError, ValueError):
        pass
    raise ValueError("SVTEST001 requires a private store outside Git")


def verify_keys(suite, keys):
    try:
        cohort._fields(keys, set(suite.agents))
        for slot, key in keys.items():
            if (type(key) is not bytes or not 32 <= len(key) <= 4096
                    or sha256(key).hexdigest() != suite._private.targets[slot][1]):
                raise ValueError("wrong key")
        return
    except _INVALID:
        pass
    raise ValueError("SVTEST001 host keys rejected")


def _resolve(suite, task):
    if digest(task) != suite._private.task_pins[task["id"]]:
        raise ValueError("SVTEST001 definition drift")
    ref = task["oracle"]["configuration"]
    inputs, gold, rubric = suite._private.materials[ref["case_id"]]
    return ref, {"inputs": dict(inputs), "gold": gold, "rubric": rubric}


def gold_bytes(suite, task):
    return _resolve(suite, task)[1]["gold"]


def stratum(suite, task):
    return _strict_object(_resolve(suite, task)[1]["rubric"], limit=1024).get("stratum")


def grade(suite, task, answer):
    ref, record = _resolve(suite, task)
    return hidden_oracle.grade(ref["track"], **record, arm=ref["arm"], answer=answer)


class HiddenOracle:
    """In-process grader with no source path, executable manifest or model access."""

    def __init__(self, suite, definition):
        if type(suite) is not HiddenSuite:
            raise ValueError("SVTEST001 requires private authority")
        ref = definition["configuration"]
        self.suite = suite
        self.task = suite.tasks[digest([PROFILE, ref["case_id"], ref["arm"]])]
        if self.task["oracle"] != definition:
            raise ValueError("SVTEST001 oracle mismatch")

    def identity(self):
        return ParticipantIdentity("svtest001-oracle", "oracle", "1", self.task["oracle"]["identity"])

    def healthcheck(self, context):
        return Observation({"healthy": True}, "")

    def grade(self, context, observation):
        return Observation(grade(self.suite, self.task, observation.payload["final_message"]), "")


class HiddenCompletion(ModelCompletion):
    adapter = "svtest001-completion"
    validate_config = staticmethod(validate_model)

    @staticmethod
    def validate_suite(suite, *, condition, task=None):
        validate_suite(suite)

    @staticmethod
    def validate_target(suite, slot, provider_sha256, key):
        try:
            validate_suite(suite)
            provider, key_pin = suite._private.targets[slot]
            if (provider_sha256 != provider or type(key) is not bytes
                    or sha256(key).hexdigest() != key_pin):
                raise ValueError("wrong destination")
            _custody(suite, False)  # Approval may expire during the inventory check.
            return
        except _INVALID:
            pass
        raise ValueError("SVTEST001 provider rejected")

    @staticmethod
    def assignment(*, suite, task, condition, for_report=False, **launch):
        try:
            bound = _custody(suite, for_report)
            if digest(condition) != bound.conditions[condition["id"]]:
                raise ValueError("unknown assignment")
            ref, record = _resolve(suite, task)
            replicate_id = launch["replicate_id"]
            if launch["definition_id"] != definition_id(
                experiment=suite.experiment, task=task, condition=condition,
                trial=condition["replicate_ids"].index(replicate_id), replicate_id=replicate_id,
            ):
                raise ValueError("assignment identity drift")
            prompt = record["inputs"][ref["arm"]]
            instruction = hidden_oracle.instruction(ref["kind"])
            if (sha256(prompt).hexdigest() != task["prompt"]
                    or sha256(instruction.encode()).hexdigest() != task["oracle"]["identity"]["instruction_sha256"]):
                raise ValueError("changed request inputs")
            fields, request = request_binding(
                condition["agent_definition"]["configuration"],
                instruction, prompt.decode("utf-8"),
            )
            return HiddenCompletionAttempt(
                **launch, case_id=ref["case_id"], arm=ref["arm"],
                manifest_sha256=task["oracle"]["identity"]["input_index_sha256"], **fields,
            ), request
        except _INVALID:
            pass
        raise ValueError("SVTEST001 assignment rejected")
