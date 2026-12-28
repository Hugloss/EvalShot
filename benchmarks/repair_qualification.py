"""Declared behavior checks on two disposable, evaluator-controlled workspaces."""

from dataclasses import asdict, dataclass
from pathlib import Path

from benchmarks.harness.contamination import classify_contamination
from benchmarks.harness.identity import digest
from benchmarks.harness.workspace import snapshot
from scripts.agent_economics.bounded_process import (
    ProcessLimits,
    ProcessResult,
    run_bounded,
)

SCHEMA = "evalshot.repair-behavior-qualification.v2"
DEFAULT_LIMITS = ProcessLimits(timeout_seconds=10)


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
    return roots, identity, scope


def repair_inputs_match(
    evidence: dict[str, object],
    *,
    before: Path,
    after: Path,
    checks: RepairChecks,
    limits: ProcessLimits = DEFAULT_LIMITS,
) -> bool:
    """Compare trusted evidence with current inputs, without running commands.

    Matching inputs alone establish neither the origin nor the verdict.
    """
    _, identity, _ = _inputs(before, after, checks, limits)
    return evidence.get("schema") == SCHEMA and evidence.get("inputs") == identity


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
    roots, identity, scope = _inputs(before, after, checks, limits)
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
