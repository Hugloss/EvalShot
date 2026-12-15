"""SVSTUDY001 paired family statistics. No per-case evidence leaves this module."""

from collections import defaultdict
from fractions import Fraction
import math
import random

from benchmarks.linguistic_meaning.cohort import MAX_CASES


def _validate(families, first, second, minimum):
    if (type(minimum) is not int or minimum <= 0 or not isinstance(families, dict)
            or len(families) > MAX_CASES or any(
                type(k) is not str or not k or type(v) is not int for k, v in families.items())):
        raise ValueError("invalid study family plan")
    for slot in (first, second):
        if not isinstance(slot, dict) or not slot.keys() <= families.keys():
            raise ValueError("unplanned study observation")
        for decisions in slot.values():
            if (type(decisions) is not tuple or not decisions
                    or any(type(d) is not bool for d in decisions)):
                raise ValueError("invalid study decisions")
    if any(len(first[k]) != len(second[k]) for k in first.keys() & second.keys()):
        raise ValueError("unaligned study decisions")


def _bootstrap(differences):
    """Resample family effects in 1,000 pairs of mirrored bootstrap draws."""
    values = sorted(map(float, differences))
    if values[0] == values[-1]:
        return None, "CONSTANT_EFFECT"
    reflected = values[::-1]
    n = len(values)
    ranks = range(n)
    rng = random.Random(0)
    draws = []
    for _ in range(1_000):
        indices = rng.choices(ranks, k=n)
        draws.append(math.fsum(map(values.__getitem__, indices)) / n)
        draws.append(math.fsum(map(reflected.__getitem__, indices)) / n)
    draws.sort()
    low, high = draws[49], draws[1950]
    if low == high:
        return None, "ZERO_WIDTH"
    return [low, high], "POINTWISE_PERCENTILE"


def _mcnemar(gains, losses):
    """Twice the smaller tail of Binomial(gains + losses, 1/2), capped at one."""
    n = gains + losses
    # Sum exact integers using adjacent binomial coefficients. Convert once.
    term = total = 1
    for i in range(1, min(gains, losses) + 1):
        term = term * (n - i + 1) // i
        total += term
    probability = min(1.0, (2 * total) / (1 << n))
    if probability == 0:
        return math.nextafter(0.0, 1.0), True
    return probability, False


def _macro(slot, cases):
    return sum(Fraction(sum(slot[k]), len(slot[k])) for k in cases) / len(cases)


def summarize(families: dict[str, int], first: dict[str, tuple[bool, ...]],
              second: dict[str, tuple[bool, ...]], *, minimum: int) -> dict:
    """Compare two aligned endpoints, withholding each incomplete family as a whole."""
    _validate(families, first, second, minimum)
    groups = defaultdict(list)
    for case, family in families.items():
        groups[family].append(case)
    pairs = [(_macro(first, cases), _macro(second, cases)) for cases in groups.values()
             if all(k in first and k in second for k in cases)]
    planned, n = len(groups), len(pairs)
    missing = planned - n
    differences = [b - a for a, b in pairs]
    total = sum(differences)
    gains = sum(a < 1 and b == 1 for a, b in pairs)
    losses = sum(a == 1 and b < 1 for a, b in pairs)
    both = sum(a == b == 1 for a, b in pairs)
    low_support = n < max(2, minimum)
    interval = p_value = None
    underflow = False
    if missing or low_support:
        support = "INCOMPLETE" if missing else "INSUFFICIENT_SUPPORT"
        interval_status = support
    else:
        support = "COMPLETE"
        interval, interval_status = _bootstrap(differences)
        p_value, underflow = _mcnemar(gains, losses)
    return {
        "planned_families": planned, "complete_families": n, "missing_families": missing,
        "support": support, "low_support": low_support,
        "first_macro_accuracy": float(sum(a for a, _ in pairs) / n) if n else None,
        "second_macro_accuracy": float(sum(b for _, b in pairs) / n) if n else None,
        "second_minus_first": float(total / n) if n else None,
        "planned_effect_bounds": [float((total - missing) / planned),
                                  float((total + missing) / planned)] if planned else None,
        "interval_95": interval, "interval_status": interval_status,
        "family_gains": gains, "family_losses": losses, "both_perfect": both,
        "neither_perfect": n - gains - losses - both, "discordant_families": gains + losses,
        "p_value": p_value, "p_value_underflow": underflow,
    }


def holm(p_values: list | tuple) -> list:
    """Adjust a fixed family of tests, retaining unavailable hypotheses in the divisor."""
    if type(p_values) not in (list, tuple) or any(
            x is not None and (type(x) not in (float, int) or not 0 <= x <= 1) for x in p_values):
        raise ValueError("invalid study p-values")
    m = len(p_values)
    adjusted = [None] * m
    running = 0.0
    observed = sorted((p, i) for i, p in enumerate(p_values) if p is not None)
    for rank, (p, index) in enumerate(observed):
        running = max(running, min(1.0, (m - rank) * p))
        adjusted[index] = running
    return adjusted
