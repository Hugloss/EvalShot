"""Offline preregistration checks for #117. No freeze or execution authority."""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path
from statistics import NormalDist

from benchmarks.harness.availability_study import SCHEMA, build_availability_study
from benchmarks.harness.evaluation_assurance import _bootstrap

# Provisional discussion targets from #117 - explicitly NOT thresholds.
PROVISIONAL_TARGETS = {
    "confusion_events_reduction": 0.20,
    "wrong_owner_reduction": 0.25,
    "difficult_task_improvement": "meaningful (undefined)",
    "easy_task_or_correctness_regression": "none material (undefined)",
    "tokens_per_verified_success_increase": "none material (undefined)",
}

HYPOTHESES = {
    "H1": {
        "claim": "Hashmarks reduces observable confusion",
        "metric": "confirmed confusion events per assigned trial, per category",
    },
    "H2": {
        "claim": "Hashmarks reduces wrong-owner selections",
        "metric": "confirmed wrong_owner episodes per assigned trial",
    },
    "H3": {
        "claim": "No material correctness regression",
        "metric": "paired semantic-success transitions, per family",
    },
    "H4": {
        "claim": "No material economic regression",
        "metric": "tokens/bytes/time per verified success",
    },
}

CONCLUSIONS = ("positive", "negative", "inconclusive")


def expected_definitions() -> set[str]:
    return {
        f"{family}{n:03d}"
        for family in ("UNDER", "FLOW", "ARCH", "MOD", "VERIFY")
        for n in range(1, 7)
    }


def account_definitions(coverage_map: Path) -> dict:
    """Account for all 30 definitions from the coverage map.

    Every definition must appear exactly once with a fit of gap /
    partial / mapped. 'Mapped' is a development candidate only: no
    definition counts as family-qualified from this map.
    """
    seen: Counter = Counter()
    fits: dict[str, str] = {}
    for line in coverage_map.read_text(encoding="utf-8").splitlines():
        if not re.match(r"^\|\s*[A-Z]+[0-9]+\s*\|", line):
            continue
        cells = [part.strip() for part in line.strip("|").split("|")]
        if (
            len(cells) != 5
            or not all(cells)
            or cells[3] not in {"mapped", "partial", "gap"}
        ):
            raise ValueError(f"malformed coverage row: {line}")
        seen[cells[0]] += 1
        fits[cells[0]] = cells[3]
    missing = sorted(expected_definitions() - set(seen))
    duplicates = sorted(k for k, v in seen.items() if v != 1)
    unknown = sorted(set(seen) - expected_definitions())
    return {
        "total": len(seen),
        "missing": missing,
        "duplicates": duplicates,
        "unknown": unknown,
        "fits": fits,
        "qualified": [],  # the map confers no family qualification
        "complete": not (missing or duplicates or unknown),
    }


def freeze_blockers(
    *,
    ac03: dict,
    qualified_scopes: list[str],
    ac06_arms: list[str],
    reserve: dict,
    thresholds_justified: bool,
    sample_size_justified: bool,
    uncertainty_method: str | None,
    regression_bounds_justified: bool,
    budget_authorized: bool,
) -> list[str]:
    """List missing declarations. A clean checklist cannot verify custody or authorize execution."""
    blockers: list[str] = []
    if ac03.get("stable_matched_pilot") is not True:
        blockers.append("AC03: no stable matched pilot disposition")
    if ac03.get("paired_base_rates") is not True:
        blockers.append(
            "AC03: no paired base/transition rates to justify thresholds or sample size"
        )
    for scope in ("AC04", "AC05", "AC06"):
        if not isinstance(qualified_scopes, list) or scope not in qualified_scopes:
            blockers.append(f"{scope}: no qualified scope for confirmation")
    if (
        not isinstance(ac06_arms, list)
        or not all(isinstance(a, str) for a in ac06_arms)
        or len(set(ac06_arms)) != len(ac06_arms)
        or set(ac06_arms) not in ({"A", "C"}, {"B", "D"}, {"A", "B", "C", "D"})
    ):
        blockers.append("AC06: no eligible comparison arms frozen")
    if reserve.get("frozen_before_tuning") is not True:
        blockers.append("reserve: held-out cases not frozen before tuning")
    count = reserve.get("independent_oracle_reviews")
    if type(count) is not int or count < 2:
        blockers.append("reserve: fewer than two independent oracle reviews")
    if reserve.get("private_custody_verified") is not True:
        blockers.append("reserve: private custody / isolation not verified")
    if thresholds_justified is not True:
        blockers.append(
            "thresholds: provisional targets not yet justified (not thresholds)"
        )
    if sample_size_justified is not True:
        blockers.append("sample size: not justified from paired pilot rates")
    if not isinstance(uncertainty_method, str) or uncertainty_method.strip().casefold() in (
        "",
        "unknown",
    ):
        blockers.append("uncertainty method: not chosen and recorded before outcomes")
    if regression_bounds_justified is not True:
        blockers.append(
            "regression bounds: materiality not justified from pilot variance"
        )
    if budget_authorized is not True:
        blockers.append(
            "budget: operator authorization for the confirmation run missing"
        )
    return blockers


def planning_evidence(*, suite, results_root, baseline_condition, available_condition, schema=SCHEMA):
    """Read one verified study for planning only, preserving every assigned pair."""
    study = build_availability_study(
        suite=suite,
        results_root=results_root,
        baseline_condition=baseline_condition,
        available_condition=available_condition,
        schema=schema,
    )
    primary = study["primary_availability_intention_to_treat"]
    qualified = study["study_measurement_qualified"]
    families = {}
    seen = set()
    for pair in primary["pairs"]:
        key = (pair["task_id"], pair["replicate_id"])
        if key in seen:
            raise ValueError("duplicate assignment in planning evidence")
        seen.add(key)
        family = suite.tasks[key[0]]["family"]
        totals = families.setdefault(
            family,
            {
                "assigned_pairs": 0,
                "gains": 0,
                "losses": 0,
                "both_pass": 0,
                "both_fail": 0,
                "unresolved": 0,
            },
        )
        totals["assigned_pairs"] += 1
        left, right = pair["baseline_success"], pair["available_success"]
        if (
            not qualified
            or type(left) is not bool
            or type(right) is not bool
            or pair["delta"] is None
        ):
            totals["unresolved"] += 1
        elif left == right:
            totals["both_pass" if left else "both_fail"] += 1
        else:
            totals["losses" if left else "gains"] += 1
    if len(seen) != primary["expected_pairs"]:
        raise ValueError("planning evidence does not cover the assignment")
    # Keep raw assignment counts even when one contaminated or missing
    # receipt withholds all study-level transitions. Never derive correctness
    # or a rate from a receipt status.
    remaining = {
        (task, replicate, arm)
        for task, replicate in seen
        for arm in (baseline_condition, available_condition)
    }
    for trial in study["trials"]:
        task = trial["task_id"]
        arm = trial["condition_id"]
        slot = (task, trial.get("replicate_id", trial.get("seed")), arm)
        if slot not in remaining:
            raise ValueError("unexpected or duplicate planning trial")
        remaining.remove(slot)
        totals = families[suite.tasks[task]["family"]]
        counts = totals.setdefault("assigned_statuses", {}).setdefault(arm, {})
        status = trial["status"]
        counts[status] = counts.get(status, 0) + 1
    if remaining:
        raise ValueError("missing planning trial")
    for totals in families.values():
        n = totals["assigned_pairs"]
        known = not totals["unresolved"]
        totals["baseline_only_rate"] = totals["losses"] / n if known else None
        totals["candidate_only_rate"] = totals["gains"] / n if known else None
        totals["discordance_observed"] = (
            bool(totals["losses"] + totals["gains"]) if known else None
        )
    return {
        "campaign_id": study["campaign_id"],
        "assigned_pairs": len(seen),
        "study_measurement_qualified": qualified,
        "families": families,
        "voluntary_adoption": study["voluntary_adoption"],
        "confirmation_authorized": False,
    }


def paired_sample_size(
    *,
    p_baseline_only: float,
    p_candidate_only: float,
    alpha: float = 0.05,
    power: float = 0.8,
) -> int:
    """Normal-approximation McNemar sample size from pilot discordance.

    ``p_baseline_only`` / ``p_candidate_only`` are the paired
    transition rates (baseline-only correct, candidate-only correct)
    measured on a pilot. Returns the number of *paired* cases needed
    to detect the discordance imbalance. Refuses to compute when
    there is no discordance evidence (both rates zero, i.e. no pilot
    base rates) or when the rates are not a real imbalance — a
    sample size cannot be invented before outcomes exist.
    """
    if any(
        type(x) not in (float, int) or not math.isfinite(x)
        for x in (p_baseline_only, p_candidate_only, alpha, power)
    ):
        raise ValueError("finite numeric probabilities required")
    if p_baseline_only + p_candidate_only > 1:
        raise ValueError("discordance probabilities cannot sum above one")
    for name, value in (
        ("p_baseline_only", p_baseline_only),
        ("p_candidate_only", p_candidate_only),
    ):
        if not (0.0 <= value <= 1.0):
            raise ValueError(f"{name} must be a proportion in [0, 1]")
    if p_baseline_only + p_candidate_only == 0.0:
        raise ValueError("no discordance: pilot base rates are missing")
    if p_baseline_only == p_candidate_only:
        raise ValueError(
            "no imbalance: equal discordance rates need no sample-size claim"
        )
    if not (0.0 < alpha < 1.0 and 0.5 < power < 1.0):
        raise ValueError(
            "alpha and power must be conventional (alpha in (0,1), power in (0.5,1))"
        )
    # Two-sided alpha, target power.
    z_alpha = _z_quantile(1.0 - alpha / 2.0)
    z_beta = _z_quantile(power)
    p_discordant = p_baseline_only + p_candidate_only
    delta = abs(p_baseline_only - p_candidate_only)
    if delta**2 == 0:
        raise ValueError("imbalance too small for this approximation")
    n = ((z_alpha + z_beta) ** 2 * p_discordant) / (delta**2)
    if not math.isfinite(n):
        raise ValueError("sample size exceeds numeric range")
    return max(1, math.ceil(n))


def _z_quantile(p: float) -> float:
    return NormalDist().inv_cdf(p)


def paired_difference_interval(rows: list[dict]) -> dict:
    """Reuse the harness bootstrap for one matched family, host and revision.

    Require complete verified pairs. Give tasks equal weight and keep
    repeated observations of one task in the same cluster.
    """
    strata = set()
    groups = {}
    seen = set()
    for row in rows:
        task, family, host, revision = (
            row.get(k) for k in ("task_id", "family", "host", "engine_revision")
        )
        if any(
            not isinstance(x, str) or x.strip() in ("", "UNKNOWN")
            for x in (task, family, host, revision)
        ):
            raise ValueError("missing pair identity")
        strata.add((family, host, revision))
        replicate = row.get("replicate_id")
        if type(replicate) is not int or replicate < 1 or (task, replicate) in seen:
            raise ValueError("invalid or duplicate pair")
        seen.add((task, replicate))
        before, after = row.get("baseline_success"), row.get("available_success")
        if type(before) is not bool or type(after) is not bool:
            raise ValueError("both paired outcomes must be observed")
        groups.setdefault((task, host, revision), []).append(int(after) - int(before))
    if len(strata) != 1:
        raise ValueError("expected one nonempty family, host and revision")
    result = _bootstrap(groups)
    interval = result["interval_95"]
    if interval is not None and interval[0] == interval[1]:
        result.update(
            state="INSUFFICIENT_EVIDENCE",
            reason="degenerate-resampling",
            interval_95=None,
        )
    return dict(result, n_pairs=len(seen))


def check_regression_bound(
    *,
    baseline_successes: int,
    candidate_successes: int,
    baseline_assigned: int,
    candidate_assigned: int,
    max_regression: float,
) -> dict:
    """Check a candidate against an absolute regression bound.

    The bound is per family and absolute (in success-rate points),
    frozen before outcomes. Refuses to judge when the baseline has
    no successes or no assigned trials: with no easy-task baseline
    there is nothing a regression could be measured against (the
    AC03 outcome — 0/6 in both arms — is exactly this case).
    """
    if any(
        type(x) is not int
        for x in (
            baseline_successes,
            candidate_successes,
            baseline_assigned,
            candidate_assigned,
        )
    ):
        raise ValueError("integer counts required")
    if baseline_assigned != candidate_assigned or not (
        0 <= baseline_successes <= baseline_assigned
        and 0 <= candidate_successes <= candidate_assigned
    ):
        raise ValueError("invalid matched counts")
    if baseline_assigned <= 0 or candidate_assigned <= 0:
        raise ValueError("assigned denominators must be positive")
    if baseline_successes == 0:
        raise ValueError("no baseline successes: regression is unmeasurable")
    if type(max_regression) not in (int, float) or not (0.0 <= max_regression <= 1.0):
        raise ValueError("max_regression must be a proportion in [0, 1]")
    baseline_rate = baseline_successes / baseline_assigned
    candidate_rate = candidate_successes / candidate_assigned
    regression = (baseline_successes - candidate_successes) / baseline_assigned
    return {
        "baseline_rate": baseline_rate,
        "candidate_rate": candidate_rate,
        "regression": regression,
        "max_regression": max_regression,
        "within_bound": regression <= max_regression,
    }


def conclusion_for(
    *, paired_evidence: bool, powered: bool, independently_accepted: str | None
) -> str:
    """Only carry forward an independently accepted verdict on adequate evidence."""
    if (
        paired_evidence is not True
        or powered is not True
        or independently_accepted not in CONCLUSIONS
    ):
        return "inconclusive"
    return independently_accepted
