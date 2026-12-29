"""Offline AC06 design diagnostics. Never authorizes trials or inference."""

import hashlib
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.harness.availability_study import _outcomes
from scripts.agent_economics.quality_debt import _analyzer_version

UNKNOWN = "UNKNOWN"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")

# Arm -> (hashmarks_exposed, ruff_available). Ruff is a native CLI, not a
# subject adapter; its identity is version + executable SHA-256 + the
# target repository's config presence, recorded per trial.
ARMS = {
    "A": {"hashmarks": False, "ruff": False, "label": "native"},
    "B": {"hashmarks": False, "ruff": True, "label": "native+Ruff"},
    "C": {"hashmarks": True, "ruff": False, "label": "native+Hashmarks"},
    "D": {"hashmarks": True, "ruff": True, "label": "native+Ruff+Hashmarks"},
}

# Ruff is Python-only. Read-only families are diagnostic only: Ruff
# availability may affect navigation, but there is no edit to lint.
RUFF_APPLICABILITY = {
    "MOD": "applicable",
    "VERIFY": "applicable",
    "UNDER": "diagnostic-only",
    "FLOW": "diagnostic-only",
    "ARCH": "diagnostic-only",
}


def ruff_applicability(family: str, *, python_target: bool) -> str:
    """Return applicable / diagnostic-only / non-applicable for a cell.

    Non-Python targets are non-applicable for every family: B and D are
    blocked cells, never zeros and never pooled with Python cells.
    """
    if family not in RUFF_APPLICABILITY:
        raise ValueError(f"unknown family: {family!r}")
    if type(python_target) is not bool:
        raise ValueError("target language must be known")
    if not python_target:
        return "non-applicable"
    return RUFF_APPLICABILITY[family]


def contrast_isolates(first: str, second: str) -> str | None:
    """Name the single factor a pair isolates, or None if it isolates none.

    A<->C and B<->D isolate Hashmarks exposure; A<->B and C<->D isolate
    Ruff availability. Any other pair confounds factors and must not be
    reported as an isolation contrast.
    """
    pair = frozenset((first, second))
    if pair == frozenset(("A", "C")) or pair == frozenset(("B", "D")):
        return "hashmarks"
    if pair == frozenset(("A", "B")) or pair == frozenset(("C", "D")):
        return "ruff"
    return None


def _require_hex(value, name, pattern=HEX64):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError(f"{name} must be a lowercase hex digest")
    return value


def validate_ruff_pin(pin: dict) -> dict:
    """Validate a frozen Ruff pin: version, executable SHA-256, config rule."""
    if not isinstance(pin, dict) or not pin:
        raise ValueError("ruff pin must be an object")
    if not isinstance(pin.get("version"), str) or not re.fullmatch(
        r"[0-9]+\.[0-9]+\.[0-9]+", pin["version"]
    ):
        raise ValueError("ruff pin requires a non-empty version")
    _require_hex(pin.get("executable_sha256"), "ruff executable_sha256")
    if not _known(pin.get("config")):
        raise ValueError(
            "ruff pin requires a config rule (e.g. 'target-repo-config' or 'none')"
        )
    options = pin.get("options")
    if not isinstance(options, list) or not all(
        isinstance(v, str) and v.strip() for v in options
    ):
        raise ValueError("ruff pin requires explicit options")
    if pin["config"] != "none":
        _require_hex(pin.get("config_sha256"), "ruff config_sha256")
    return dict(pin)


def validate_hashmarks_pin(pin: dict) -> dict:
    """Validate a Hashmarks pin: source commit, clean tree, executable SHA-256."""
    if not isinstance(pin, dict) or not pin:
        raise ValueError("hashmarks pin must be an object")
    _require_hex(pin.get("source_commit"), "hashmarks source_commit", HEX40)
    if pin.get("clean_tree") is not True:
        raise ValueError("hashmarks pin requires clean_tree=True")
    _require_hex(pin.get("executable_sha256"), "hashmarks executable_sha256")
    return dict(pin)


def _known(value):
    return isinstance(value, str) and value.strip().casefold() not in ("", UNKNOWN.casefold())


def check_comparability(cells: list[dict]) -> dict:
    """Check a single assigned contrast. Missing telemetry stays separate."""
    reasons, unknowns = [], []
    arms = [c.get("arm") for c in cells]
    factor = (
        contrast_isolates(*arms) if len(arms) == 2 and all(map(_known, arms)) else None
    )
    if factor is None:
        reasons.append("expected two arms differing by one factor")
    for field in (
        "suite_revision",
        "family",
        "task_id",
        "input_sha256",
        "settings_sha256",
        "engine_revision",
        "host",
        "budget_sha256",
        "native_tools_sha256",
    ):
        values = [c.get(field) for c in cells]
        if not all(
            _known(x) and (not field.endswith("_sha256") or HEX64.fullmatch(x))
            for x in values
        ):
            reasons.append(f"missing or invalid {field}")
        elif len(set(values)) != 1:
            reasons.append(f"mismatched {field}")
    ids = [c.get("replicate_id") for c in cells]
    if not all(type(v) is int and v > 0 for v in ids) or len(set(ids)) != 1:
        reasons.append("invalid or mismatched replicate_id")

    for tool, validate in (
        ("ruff", validate_ruff_pin),
        ("hashmarks", validate_hashmarks_pin),
    ):
        # Record the same planned pin across the pair, even on the absent side.
        pins = [c.get(f"{tool}_pin") for c in cells]
        if any(pin is not None for pin in pins) or any(
            _known(a) and ARMS.get(a, {}).get(tool) for a in arms
        ):
            try:
                checked = [validate(pin) for pin in pins]
                if any(pin != checked[0] for pin in checked):
                    reasons.append(f"mismatched {tool} pin")
            except ValueError:
                reasons.append(f"invalid {tool} pin")
        for cell, arm in zip(cells, arms, strict=True):
            if not _known(arm) or arm not in ARMS:
                continue
            present = cell.get(f"{tool}_present")
            invoked = cell.get(f"{tool}_invoked")
            if type(present) is not bool:
                unknowns.append(f"{arm}.{tool}_present")
            if present is not ARMS[arm][tool]:
                reasons.append(f"{arm}: {tool} exposure not established")
            if type(invoked) is not bool:
                unknowns.append(f"{arm}.{tool}_invoked")
            elif invoked and present is not True:
                reasons.append(f"{arm}: unexpected {tool} invocation")
    return {
        "comparable": not reasons,
        "factor": factor,
        "reasons": reasons,
        "unknowns": unknowns,
    }


def _cell_identity(row: dict) -> tuple:
    return tuple(
        row.get(field)
        for field in ("suite_revision", "family", "host", "engine_revision", "arm")
    )


def _identified(key: tuple) -> bool:
    return all(map(_known, key)) and key[-1] in ARMS


def economics(rows: list[dict]) -> dict:
    """Summarize one assigned cell without imputing missing usage or outcomes."""
    seen = set()
    for row in rows:
        identity = _cell_identity(row)
        if not _identified(identity) or identity != _cell_identity(rows[0]):
            raise ValueError("separate suites, families, hosts, revisions and arms")
        key = (row.get("task_id"), row.get("replicate_id"))
        if not _known(key[0]) or type(key[1]) is not int or key[1] < 1 or key in seen:
            raise ValueError("invalid or duplicate assignment")
        seen.add(key)
    summary = _outcomes([{"success": r.get("verified_success")} for r in rows])
    summary["invocation"] = {
        tool: {
            "observed": sum(r.get(f"{tool}_invoked") is True for r in rows),
            "unknown": sum(type(r.get(f"{tool}_invoked")) is not bool for r in rows),
        }
        for tool in ("hashmarks", "ruff")
    }
    summary["costs"] = {}
    for key in ("tokens", "duration_ms", "exposure_bytes", "return_bytes"):
        values = [r.get(key) for r in rows]
        if any(
            x is not None and (type(x) not in (int, float) or not 0 <= x < float("inf"))
            for x in values
        ):
            raise ValueError(f"invalid {key}")
        observed = [v for v in values if v is not None]
        total = sum(observed) if rows and len(observed) == len(rows) else None
        summary["costs"][key] = {
            "observed_trials": len(observed),
            "per_assignment": total / len(rows) if total is not None else None,
            "per_verified_success": total / summary["successes"]
            if total is not None
            and summary["successes"]
            and not summary["unknown_outcomes"]
            else None,
        }
    summary["causal"] = False
    return summary


def by_host_revision(rows: list[dict]) -> dict:
    groups = {}
    unknown = 0
    for row in rows:
        key = _cell_identity(row)
        if not _identified(key):
            unknown += 1
        else:
            groups.setdefault(key, []).append(row)
    return {
        "assigned": len(rows),
        "unknown_identity": unknown,
        "cells": [
            {
                "suite_revision": suite,
                "family": family,
                "host": host,
                "engine_revision": revision,
                "arm": arm,
                **economics(group),
            }
            for (suite, family, host, revision, arm), group in sorted(groups.items())
        ],
    }


def presentation_observation(
    *,
    catalog,
    native_output,
    submitted_request,
    interpretation,
    independently_captured=False,
):
    """Project observation states only. Never copy request or response content."""

    def state(value):
        return value if type(value) is bool else UNKNOWN

    return {
        "catalog": state(catalog),
        "native_output": state(native_output),
        "submitted_request": state(submitted_request)
        if independently_captured is True
        else UNKNOWN,
        "interpretation": state(interpretation),
    }


def pilot_blockers(*, stable, successes, failures, invocations, returns):
    blockers = []
    if stable is not True:
        blockers.append("stable matched pilot")
    for label, count in (
        ("baseline successes", successes),
        ("baseline failures", failures),
        ("voluntary invocations", invocations),
        ("observable returns", returns),
    ):
        if type(count) is not int or count < 1:
            blockers.append(label)
    if not blockers and not returns <= invocations <= successes + failures:
        blockers.append("inconsistent pilot counts")
    return blockers


def campaign_bound(*, cases, replicates, revisions, hosts, arms):
    """Number of assignments in one rectangular block, before any retries."""
    dimensions = (cases, replicates, revisions, hosts, arms)
    if any(type(n) is not int or n < 1 for n in dimensions) or arms not in (2, 4):
        raise ValueError("invalid design dimensions")
    return cases * replicates * revisions * hosts * arms


def capture_ruff_pin(executable: str, *, timeout_seconds: int = 10) -> dict:
    """Observe an explicitly trusted binary. Caller supplies config and options."""
    path = Path(executable).resolve(strict=True)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    with TemporaryDirectory() as work:
        version = _analyzer_version(Path(work), str(path), timeout_seconds)
    if not re.fullmatch(r"ruff [0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("invalid Ruff version response")
    if hashlib.sha256(path.read_bytes()).hexdigest() != before:
        raise ValueError("Ruff executable changed during probe")
    return {"version": version.removeprefix("ruff "), "executable_sha256": before}


def readiness_blockers(
    *,
    pilot,
    qualified_families,
    revisions,
    host_eligibility,
    ruff_pin,
    cases,
    replicates,
    authorized_assignments,
):
    """Planning checklist for a complete four-arm block. Never grants admission."""
    blockers = pilot_blockers(**pilot)
    for family in ("AC04", "AC05"):
        if (
            not isinstance(qualified_families, (list, tuple, set))
            or family not in qualified_families
        ):
            blockers.append(f"{family} family qualification")
    if (
        not isinstance(revisions, (list, tuple))
        or len(revisions) < 2
        or not all(_known(v) and v == v.strip() for v in revisions)
        or len(set(revisions)) != len(revisions)
    ):
        blockers.append("distinct eligible revisions")
    if (
        not isinstance(host_eligibility, dict)
        or not host_eligibility
        or not all(_known(h) and ok is True for h, ok in host_eligibility.items())
    ):
        blockers.append("selected host eligibility")
    try:
        validate_ruff_pin(ruff_pin)
    except ValueError:
        blockers.append("Ruff configuration")
    if (
        isinstance(revisions, (list, tuple))
        and revisions
        and isinstance(host_eligibility, dict)
        and host_eligibility
    ):
        bound = campaign_bound(
            cases=cases,
            replicates=replicates,
            revisions=len(revisions),
            hosts=len(host_eligibility),
            arms=4,
        )
        if type(authorized_assignments) is not int or authorized_assignments != bound:
            blockers.append("assignment budget")
    return blockers
