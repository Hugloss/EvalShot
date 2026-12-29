"""Declared behavior checks on two disposable, evaluator-controlled workspaces."""

import hashlib
import os
import re
import stat
from contextlib import ExitStack
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from benchmarks.harness.contamination import classify_contamination
from benchmarks.harness.identity import digest
from benchmarks.harness.workspace import snapshot
from scripts.agent_economics.bounded_process import (
    ProcessLimits,
    ProcessResult,
    run_bounded,
)

if TYPE_CHECKING:
    from benchmarks.harness.bundle import VerifiedBundle

SCHEMA = "evalshot.repair-behavior-qualification.v2"
DEFAULT_LIMITS = ProcessLimits(timeout_seconds=10)


# Only the independently reviewed public repair case may export a file.
# Never select a path based on a participant's answer or arbitrary manifest.
_RECEIPT_REPAIR_TASK = (
    "7b1726e5d3e6cef505718fdcef3fcfdad77dea756e5da5c27b95a84d314af15e"
)
_RECEIPT_OWNER = Path("benchmarks/harness/receipt.py")
MAX_REPAIR_BYTES = 128 * 1024


def repair_candidate_digest(experiment, task, status, grade) -> str | None:
    """Identify a graded file in the frozen public development batch only."""
    if (
        status not in ("PASS", "FAIL")
        or not isinstance(experiment, dict)
        or experiment.get("id") != "repository-intelligence-agent-confusion-repair-v1"
        or not isinstance(task, dict)
        or digest(task) != _RECEIPT_REPAIR_TASK
    ):
        return None
    rubric = grade.get("rubric") if isinstance(grade, dict) else None
    if not isinstance(rubric, dict) or "candidate_sha256" not in rubric:
        raise ValueError("missing repair candidate observation")
    expected = rubric["candidate_sha256"]
    if expected is None and status == "FAIL":
        return None  # The oracle could not identify a regular, bounded source.
    if not isinstance(expected, str) or not re.fullmatch("[0-9a-f]{64}", expected):
        raise ValueError("invalid repair candidate digest")
    return expected


def capture_repair_candidate(root: Path, state: dict, expected: str) -> bytes:
    """Read only the file matching both the sealed grade and final observation."""
    info = state.get(_RECEIPT_OWNER.as_posix(), {})
    if info.get("kind") != "file" or info.get("sha256") != expected:
        raise ValueError("repair candidate differs from the graded workspace")
    if not hasattr(os, "O_NOFOLLOW") or os.open not in os.supports_dir_fd:
        raise ValueError("safe repair evidence capture unavailable")
    flags = os.O_RDONLY | os.O_NOFOLLOW
    with ExitStack() as stack:
        directory = os.open(root, flags | os.O_DIRECTORY)
        stack.callback(os.close, directory)
        for part in _RECEIPT_OWNER.parts[:-1]:
            directory = os.open(part, flags | os.O_DIRECTORY, dir_fd=directory)
            stack.callback(os.close, directory)
        fd = os.open(_RECEIPT_OWNER.name, flags | os.O_NONBLOCK, dir_fd=directory)
        stack.callback(os.close, fd)
        before = os.fstat(fd)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_size != info.get("size")
            or before.st_size > MAX_REPAIR_BYTES
        ):
            raise ValueError("invalid repair candidate file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            payload = stream.read(MAX_REPAIR_BYTES + 1)
        if (
            len(payload) != before.st_size
            or hashlib.sha256(payload).hexdigest() != expected
        ):
            raise ValueError("repair candidate changed during capture")
        return payload


@dataclass(frozen=True)
class RepairChecks:
    defect_regression: tuple[str, ...]
    preservation: tuple[tuple[str, ...], ...]
    allowed_change_globs: tuple[str, ...]
    failure_stderr: str


def _inputs(before: Path, after: Path, checks: RepairChecks, limits: ProcessLimits):
    if (
        not isinstance(checks.preservation, tuple)
        or not checks.preservation
        or not checks.allowed_change_globs
        or not isinstance(checks.failure_stderr, str)
        or not checks.failure_stderr.strip()
        or checks.failure_stderr.splitlines() != [checks.failure_stderr]
    ):
        raise ValueError(
            "declare preservation controls, edit scope and a failure diagnostic"
        )
    for parts in (
        checks.defect_regression,
        *checks.preservation,
        checks.allowed_change_globs,
    ):
        if (
            not isinstance(parts, tuple)
            or not parts
            or not all(isinstance(s, str) and s for s in parts)
        ):
            raise ValueError("empty or malformed repair command or scope")
    roots = (before.resolve(), after.resolve())
    if not all(root.is_dir() for root in roots):
        raise ValueError("both workspaces must exist")
    if roots[0].is_relative_to(roots[1]) or roots[1].is_relative_to(roots[0]):
        raise ValueError("before and after must be disjoint workspaces")
    old, new = (snapshot(root, regular_files_with_modes=True) for root in roots)
    scope = classify_contamination(
        before=old,
        after=new,
        allowed_change_globs=checks.allowed_change_globs,
        allowed_generated_globs=(),
    )
    identity = {
        "before_sha256": digest(old),
        "after_sha256": digest(new),
        "checks_sha256": digest(asdict(checks)),
        "limits_sha256": digest(asdict(limits)),
    }
    return roots, identity, scope, old, new


def repair_inputs_match(
    evidence: dict[str, object],
    *,
    before: Path,
    after: Path,
    checks: RepairChecks,
    limits: ProcessLimits = DEFAULT_LIMITS,
    verified_bundle: "VerifiedBundle | None" = None,
) -> bool:
    """Compare trusted evidence with current inputs, without running commands.

    Matching inputs alone establish neither the origin nor the verdict.
    """
    _, identity, scope, old, new = _inputs(before, after, checks, limits)
    if evidence.get("schema") != SCHEMA or evidence.get("inputs") != identity:
        return False
    if verified_bundle is None:
        return True

    # Compare both sides from the same observation. Admission uses content
    # snapshots, while the independent behavioral replay also checks modes.
    receipt = verified_bundle.receipt
    candidate = verified_bundle.repair_candidate
    expected = repair_candidate_digest(
        receipt["experiment"],
        receipt["task"],
        receipt["status"],
        receipt["scoring"]["oracle_grade"],
    )
    if candidate is None or expected is None or scope["contaminated"]:
        return False
    admitted = {
        path: {k: v for k, v in entry.items() if k != "mode"}
        for path, entry in old.items()
    }
    target = _RECEIPT_OWNER.as_posix()
    return (
        receipt["execution"].get("admitted_state_sha256") == digest(admitted)
        and checks.allowed_change_globs == (target,)
        and new.get(target, {}).get("sha256") == expected
        and hashlib.sha256(candidate).hexdigest() == expected
    )


def _observed(result: ProcessResult, code: int) -> bool:
    return (
        result.return_code == code
        and result.signal is None
        and not result.timed_out
        and not result.executable_missing
        and not result.stdout_truncated
        and not result.stderr_truncated
    )


def check_repair(
    *,
    before: Path,
    after: Path,
    checks: RepairChecks,
    limits: ProcessLimits = DEFAULT_LIMITS,
) -> dict[str, object]:
    """Qualify observable behavior only. Stop if either workspace changes."""
    roots, identity, scope, _, _ = _inputs(before, after, checks, limits)
    controls: list[dict[str, object]] = []
    report: dict[str, object] = {
        "schema": SCHEMA,
        "inputs": identity,
        "scope": scope,
        "status": "NOT_QUALIFIED",
        "defect_precondition": "NOT_ESTABLISHED",
        "defect_postcondition": "NOT_QUALIFIED",
        "preservation": "NOT_QUALIFIED",
        "before": None,
        "after": None,
        "controls": controls,
        "semantic_root_cause": "NOT_ADJUDICATED",
        "agent_improvement": "NOT_MEASURED",
    }
    if scope["contaminated"] or identity["before_sha256"] == identity["after_sha256"]:
        report["reason"] = (
            "outside-edit-scope" if scope["contaminated"] else "no-change"
        )
        return report

    preserved = True
    for index, argv in enumerate((checks.defect_regression, *checks.preservation)):
        pair = report
        if index:
            pair = {"before": None, "after": None}
            controls.append(pair)
        for side, root in zip(("before", "after"), roots, strict=True):
            result = run_bounded(
                repository_root=root,
                argv=argv,
                limits=limits,
                inherit_environment=False,
                environment={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
                close_stdin=True,
            )
            pair[side] = result.metrics()
            # A command can affect either workspace. Do not execute another
            # command against inputs different from the ones just checked.
            if not repair_inputs_match(
                report,
                before=before,
                after=after,
                checks=checks,
                limits=limits,
            ):
                report["reason"] = "verification-input-drift"
                return report
            if index:
                preserved &= _observed(result, 0)
            elif side == "before":
                if (
                    _observed(result, 1)
                    and checks.failure_stderr.encode() in result.stderr.splitlines()
                ):
                    report["defect_precondition"] = "OBSERVED_FAILURE"
            elif _observed(result, 0):
                report["defect_postcondition"] = "PASS"

    if preserved:
        report["preservation"] = "PASS"
        if (
            report["defect_precondition"] == "OBSERVED_FAILURE"
            and report["defect_postcondition"] == "PASS"
        ):
            report["status"] = "PASS"
    return report
