"""Verification for published benchmark evidence bundles."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from benchmarks.harness.identity import (
    EXECUTION_EVIDENCE_CONTRACT,
    REPLICATE_EVIDENCE_CONTRACT,
    REPLICATE_SCORE_CONTRACT,
    TRIAL_OUTCOME_CONTRACT,
    canonical_json,
    definition_id,
    digest,
    execution_evidence_id,
    score_projection_id,
)
from benchmarks.harness.receipt import is_complete_receipt
from benchmarks.repair_qualification import MAX_REPAIR_BYTES, repair_candidate_digest


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _projection_error(receipt: dict, observations: dict[str, dict]) -> str | None:
    """Check receipt fields against the same trial's sealed adapter observations."""
    execution = receipt["execution"]
    if "outcome_contract" not in execution and "trial.outcome" not in observations:
        return None  # Historical bundles did not claim a sealed terminal outcome.
    if execution.get("outcome_contract") != TRIAL_OUTCOME_CONTRACT:
        return "unsupported trial outcome contract"
    scoring = receipt.get("scoring")
    measurements = receipt.get("measurements")
    if not isinstance(scoring, dict) or not isinstance(measurements, dict):
        return "trial outcome is missing grade or measurements"
    try:
        frozen = definition_id(
            experiment=receipt["experiment"], task=receipt["task"], condition=receipt["condition"],
            trial=execution["trial_index"], seed=execution.get("seed"),
            replicate_id=execution.get("replicate_id"),
        )
    except (KeyError, ValueError, TypeError):
        return "sealed trial definition inputs are missing or invalid"
    if frozen != receipt.get("definition_id"):
        return "sealed trial definition identity mismatch"
    expected = {
        "contract": TRIAL_OUTCOME_CONTRACT,
        "definition_id": receipt.get("definition_id"),
        "projection_identity": scoring.get("projection_identity"),
        "status": receipt.get("status"),
    }
    if observations.get("trial.outcome") != expected:
        return "terminal outcome differs from the sealed trial"
    agent = observations.get("agent.completed")
    oracle = observations.get("oracle.graded")
    if receipt.get("status") in {"PASS", "FAIL"} and (agent is None or oracle is None):
        return "terminal grade lacks a sealed observation"
    agent_payload = agent.get("payload") if agent is not None else {}
    if not isinstance(agent_payload, dict) or any(
        canonical_json(execution.get(field)) != canonical_json(agent_payload.get(observed))
        for field, observed in (("agent_terminal", "terminal_event"), ("agent_answer", "final_message"))
    ):
        return "agent outcome differs from the sealed trial"
    if canonical_json(measurements.get("agent")) != canonical_json(
        agent.get("measurements") if agent is not None else {}
    ):
        return "agent usage or measurements differ from the sealed trial"
    if oracle is not None and canonical_json(scoring.get("oracle_grade")) != canonical_json(
        oracle.get("payload")
    ):
        return "oracle grade differs from the sealed trial"
    return None


@dataclass(frozen=True)
class VerifiedBundle:
    receipt: dict
    receipt_sha256: str
    agent_trace: bytes | None
    repair_candidate: bytes | None = None


def verify_bundle(
    directory: Path, *, launch_claims: dict[str, dict] | None = None,
) -> tuple[bool, str | None]:
    """Validate bundle bytes, and the attempt when reading an admitted campaign."""
    bundle, reason = read_verified_bundle(directory, launch_claims=launch_claims)
    return bundle is not None, reason


def read_verified_bundle(
    directory: Path, *, launch_claims: dict[str, dict] | None = None,
) -> tuple[VerifiedBundle | None, str | None]:
    """Keep the exact receipt and trace checked against the sealed observations."""
    if directory.is_symlink() or not directory.is_dir():
        return None, "result bundle is not a real directory"
    result = directory / "result.json"
    if not result.is_file():
        return None, "result receipt is incomplete or invalid"
    try:
        raw = result.read_bytes()
    except OSError:
        return None, "result receipt is incomplete or invalid"
    if not is_complete_receipt(directory, expected_payload=raw):
        return None, "result receipt is incomplete or invalid"
    receipt = json.loads(raw)
    if not isinstance(receipt, dict):
        return None, "result receipt is not an object"
    loaded: dict[str, bytes] = {}
    valid, reason = _verify_contents(directory, receipt, loaded, launch_claims)
    if not valid:
        return None, reason
    return VerifiedBundle(
        receipt, _sha256(raw), loaded.get("agent_trace"), loaded.get("repair_candidate")
    ), None


def _verify_contents(
    directory: Path, receipt: dict, loaded: dict[str, bytes], launch_claims: dict[str, dict] | None,
) -> tuple[bool, str | None]:
    trial_id = receipt.get("trial_id")
    if not isinstance(trial_id, str) or directory.name != trial_id:
        return False, "result directory does not match trial_id"

    execution = receipt.get("execution")
    if not isinstance(execution, dict):
        return False, "result receipt has no execution evidence"
    artifacts = execution.get("artifacts")
    if not isinstance(artifacts, dict) or not artifacts:
        return False, "result receipt has no artifact manifest"

    for name, evidence in artifacts.items():
        if not isinstance(name, str) or not isinstance(evidence, dict):
            return False, "artifact manifest entry is invalid"
        relative = evidence.get("path")
        if not isinstance(relative, str) or not relative:
            return False, f"artifact {name} has no path"
        candidate = Path(relative)
        if candidate.is_absolute() or ".." in candidate.parts:
            return False, f"artifact {name} path escapes result bundle"
        path = directory / candidate
        if path.is_symlink():
            return False, f"artifact {name} must not be a symlink"
        try:
            resolved = path.resolve(strict=True)
            resolved.relative_to(directory.resolve())
        except (OSError, ValueError):
            return False, f"artifact {name} resolves outside result bundle"
        try:
            if name == "repair_candidate":
                if (
                    relative != "repair-candidate.bin"
                    or not path.is_file()
                    or receipt.get("backend") == "harbor"
                    or execution.get("outcome_contract") != TRIAL_OUTCOME_CONTRACT
                ):
                    return False, "invalid repair candidate artifact"
                with path.open("rb") as stream:
                    payload = stream.read(MAX_REPAIR_BYTES + 1)
                if len(payload) > MAX_REPAIR_BYTES:
                    return False, "oversized repair candidate"
            else:
                payload = path.read_bytes()
        except OSError:
            return False, f"artifact {name} is missing"
        if evidence.get("bytes") != len(payload):
            return False, f"artifact {name} byte count mismatch"
        if evidence.get("sha256") != _sha256(payload):
            return False, f"artifact {name} checksum mismatch"
        loaded[name] = payload

    declared_files = {
        "result.json",
        "result.sha256",
        "completion.json",
        *(str(value["path"]) for value in artifacts.values()),
    }
    actual_files = {path.name for path in directory.iterdir()}
    if actual_files != declared_files:
        return False, "result bundle contains undeclared or missing files"

    claim = None
    # Legacy seed receipts have no campaign ID. A neighboring campaign
    # manifest cannot retroactively give them the replicate contract.
    legacy_seed = (
        execution.get("evidence_contract") == EXECUTION_EVIDENCE_CONTRACT
        and "seed" in execution and "replicate_id" not in execution
        and "campaign_id" not in execution and receipt.get("backend") != "harbor"
    )
    if launch_claims is not None and not legacy_seed:
        definition = receipt.get("definition_id")
        if not isinstance(definition, str):
            return False, "receipt has no definition_id"
        claim = launch_claims.get(definition)
        if (
            claim is None or claim["trial_id"] != trial_id
            or claim["campaign_id"] != execution.get("campaign_id")
        ):
            return False, "receipt has no matching launch claim"
        if "launch_attempt" in execution and (
            type(execution["launch_attempt"]) is not int
            or execution["launch_attempt"] != claim["attempt"]
        ):
            return False, "receipt launch attempt differs from claim"
    if receipt.get("backend") == "harbor":
        return _verify_harbor_bundle(receipt, loaded)

    events_evidence = execution.get("events")
    if not isinstance(events_evidence, dict):
        return False, "result receipt has no sealed event evidence"
    events = loaded.get("events")
    seal = loaded.get("events_seal")
    if events is None or seal is None:
        return False, "event artifacts are missing from manifest"
    if events_evidence.get("events_sha256") != _sha256(events):
        return False, "event stream checksum differs from receipt"
    lines = events.splitlines()
    if events_evidence.get("event_count") != len(lines):
        return False, "event count differs from receipt"
    observations = {}
    for sequence, line in enumerate(lines):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            return False, f"event {sequence} is not valid JSON"
        if not isinstance(event, dict):
            return False, f"event {sequence} is not an object"
        kind = event.get("kind")
        if kind in ("agent.started", "agent.completed", "oracle.graded", "trial.outcome"):
            if kind in observations or not isinstance(event.get("payload"), dict):
                return False, f"invalid or repeated {kind} observation"
            observations[kind] = event["payload"]
        if event.get("trial_id") != trial_id:
            return False, f"event {sequence} trial identity mismatch"
        if event.get("sequence") != sequence:
            return False, f"event {sequence} sequence mismatch"
    try:
        seal_value = json.loads(seal)
    except json.JSONDecodeError:
        return False, "event seal is not valid JSON"
    if seal_value != events_evidence:
        return False, "event seal differs from receipt"
    if canonical_json(seal_value) != seal:
        return False, "event seal is not canonical JSON"
    # Older synthetic bundles can lack a launch event. Never infer an
    # attempt from an outcome or from the trial ID, which can span retries.
    started = observations.get("agent.started")
    if claim is not None:
        if started is None and "outcome_contract" in execution:
            return False, "sealed launch attempt is missing"
        if started is not None and ("attempt" in started or "outcome_contract" in execution):
            if type(started.get("attempt")) is not int or started["attempt"] != claim["attempt"]:
                return False, "sealed launch attempt differs from claim"
    if error := _projection_error(receipt, observations):
        return False, error
    try:
        expected = repair_candidate_digest(
            receipt.get("experiment"),
            receipt.get("task"),
            receipt.get("status"),
            observations.get("oracle.graded", {}).get("payload"),
        )
    except ValueError as exc:
        return False, str(exc)
    if expected is not None or "repair_candidate" in loaded:
        candidate = loaded.get("repair_candidate")
        if candidate is None or _sha256(candidate) != expected:
            return False, "repair candidate differs from the sealed oracle grade"

    contract = execution.get("evidence_contract")
    if "outcome_contract" in execution and contract is None:
        return False, "terminal outcome lacks execution evidence"
    if contract is not None:
        if contract not in {EXECUTION_EVIDENCE_CONTRACT, REPLICATE_EVIDENCE_CONTRACT}:
            return False, "unsupported execution evidence contract"
        trace = artifacts.get("agent_trace")
        scoring = receipt.get("scoring")
        authority = receipt.get("authority")
        if (
            not isinstance(trace, dict)
            or not isinstance(scoring, dict)
            or not isinstance(authority, dict)
        ):
            return False, "execution evidence is missing trace or scoring authority"
        try:
            evidence_identity = execution_evidence_id(
                task=receipt["task"],
                condition=receipt["condition"],
                trial=execution["trial_index"],
                **(
                    {"seed": execution["seed"]}
                    if contract == EXECUTION_EVIDENCE_CONTRACT
                    else {"replicate_id": execution["replicate_id"]}
                ),
                subject_identity=authority["subject"],
                agent_identity=authority["agent"],
                harness_identity=authority["harness"],
                environment_identity=authority["environment"],
                mutation_identity=authority["mutation"],
                agent_answer=execution["agent_answer"],
                workspace_root=execution["workspace_root"],
                location_observation=execution["location_observation"],
                agent_trace_sha256=trace["sha256"],
                **(
                    {
                        "campaign_id": execution["campaign_id"],
                        "admitted_state_sha256": execution["admitted_state_sha256"],
                    }
                    if contract == REPLICATE_EVIDENCE_CONTRACT
                    else {}
                ),
            )
            projection_identity = score_projection_id(
                execution_evidence=evidence_identity,
                oracle_identity=authority["oracle"]["declared"],
                **(
                    {"contract": REPLICATE_SCORE_CONTRACT}
                    if contract == REPLICATE_EVIDENCE_CONTRACT
                    else {}
                ),
            )
        except (KeyError, TypeError, ValueError):
            return False, "execution evidence identity inputs are invalid"
        if execution.get("evidence_identity") != evidence_identity:
            return False, "execution evidence identity mismatch"
        if scoring.get("projection_identity") != projection_identity:
            return False, "score projection identity mismatch"
    return True, None


def _verify_harbor_bundle(
    receipt: dict[str, object],
    loaded: dict[str, bytes],
) -> tuple[bool, str | None]:
    """Verify Harbor reward evidence without applying native receipt semantics."""
    execution = receipt.get("execution")
    result = receipt.get("harbor")
    if not isinstance(execution, dict) or not isinstance(result, dict):
        return False, "Harbor receipt lacks execution evidence"
    if (
        not isinstance(execution.get("campaign_id"), str)
        or not isinstance(receipt.get("definition_id"), str)
        or type(execution.get("launch_attempt")) is not int
        or execution["launch_attempt"] < 1
    ):
        return False, "Harbor receipt identity is invalid"
    if receipt.get("trial_id") != digest({
        "campaign_id": execution["campaign_id"],
        "definition_id": receipt["definition_id"],
    }):
        return False, "Harbor trial identity does not bind campaign and definition"
    if execution.get("job_name") != (
        f"h{str(receipt['trial_id'])[:24]}-a{execution['launch_attempt']:06d}"
    ):
        return False, "Harbor job name does not bind launch attempt"
    raw = loaded.get("harbor_result")
    if raw is None or raw != canonical_json(result):
        return False, "Harbor result artifact differs from receipt"
    for receipt_key, result_key in (
        ("task_id", "task"),
        ("harness", "harness"),
        ("subject", "subject"),
        ("model", "model"),
    ):
        if receipt.get(receipt_key) != result.get(result_key):
            return False, f"Harbor {receipt_key} differs from job result"
    if receipt.get("replicate_id") != result.get("attempt"):
        return False, "Harbor replicate differs from job result"
    reward = result.get("reward")
    return_code = result.get("harbor_return_code")
    if result.get("status") not in {"COMPLETE", "INCOMPLETE"}:
        return False, "Harbor result has invalid status"
    completed = result.get("status") == "COMPLETE"
    expected_success = completed and type(reward) in {int, float} and reward > 0
    if "success" in result and result["success"] is not expected_success:
        return False, "Harbor success flag disagrees with completed reward"
    if completed:
        if (
            type(return_code) is not int
            or return_code != 0
            or type(reward) not in {int, float}
            or not 0 <= reward <= 1
        ):
            return False, "Harbor completed result has invalid reward or exit status"
        if receipt.get("status") != ("PASS" if reward > 0 else "FAIL"):
            return False, "Harbor reward and receipt outcome disagree"
        reward_bytes = loaded.get("reward")
        if reward_bytes is None:
            return False, "Harbor reward artifact is missing"
        try:
            observed = float(reward_bytes.decode("utf-8").strip())
        except (UnicodeDecodeError, ValueError):
            try:
                value = json.loads(reward_bytes)
                observed = float(value.get("reward") if isinstance(value, dict) else value)
            except (UnicodeDecodeError, ValueError, TypeError, AttributeError):
                return False, "Harbor reward artifact is invalid"
        if observed != reward:
            return False, "Harbor reward artifact differs from receipt"
    elif receipt.get("status") != "INCOMPLETE":
        return False, "Harbor incomplete result has a completed outcome"
    if result.get("trial_id") != execution.get("job_name"):
        return False, "Harbor job identity differs from receipt"
    return True, None
