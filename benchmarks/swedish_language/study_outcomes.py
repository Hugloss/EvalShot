"""Private SVSTUDY001 descriptive metrics over reverified SVTEST001 grades."""

from collections import Counter, defaultdict
from statistics import fmean

from benchmarks.linguistic_meaning import score as ling
from benchmarks.linguistic_meaning.development import _ratio

from . import hidden_oracle as oracle


_BOUNDARY = ("boundary_compound", "boundary_derivation", "boundary_stem")
_BINARY = ("compound_meaning", "figurative", "equivalent", "grammatical")
_GAPS = ("matched_gaps", "predicted_gaps", "reference_gaps")


def _aligned(kind, axis, row, arm):
    """The oracle has already realigned contexts. Undo only the choice permutation."""
    if kind == "choice":
        answer = row["choice_id"]
        return (answer if arm == "original" else ling._swapped(answer),)
    if kind == "synonym":
        return tuple(answer[axis] for answer in row["answers"])
    return tuple(row["answers"])


def _observe(counts, expected, actual, correct):
    """One context, with either one order or both eligible orders."""
    abstained = None in actual
    counts["gradeable"] += 1
    counts["correct"] += correct
    counts["abstentions"] += abstained
    if expected is None:
        counts["ambiguous"] += 1
        counts["unsafe_guesses"] += not correct
        return
    counts["answerable"] += 1
    counts["covered"] += not abstained
    counts["selected_correct"] += correct
    if expected is True:
        counts["positives"] += 1
        counts["true_positives"] += correct
        counts["false_negatives"] += False in actual
        counts["positive_abstentions"] += abstained
    elif expected is False:
        counts["negatives"] += 1
        counts["true_negatives"] += correct
        counts["false_positives"] += True in actual
        counts["negative_abstentions"] += abstained


def _selective(counts, planned_answerable, binary):
    result = {
        "planned_answerable": planned_answerable,
        **{field: counts[field] for field in ("answerable", "covered", "selected_correct",
                                             "ambiguous", "unsafe_guesses")},
        "answerable_abstentions": counts["answerable"] - counts["covered"],
        "covered_errors": counts["covered"] - counts["selected_correct"],
        "correct_abstentions": counts["ambiguous"] - counts["unsafe_guesses"],
        "coverage": _ratio(counts["covered"], counts["answerable"]),
        "planned_coverage": _ratio(counts["covered"], planned_answerable),
        "precision": _ratio(counts["selected_correct"], counts["covered"]),
    }
    if binary:
        # In a disagreement one arm can be wrong and the other an abstention.
        result["confusion"] = {
            **{field: counts[field] for field in (
                "positives", "negatives", "true_positives", "true_negatives",
                "false_positives", "false_negatives", "positive_abstentions", "negative_abstentions",
            )},
            "misses": counts["positives"] - counts["true_positives"],
        }
    return result


def _word(counts, axis, key, grade):
    metrics = grade["metrics"]["boundary"]
    if (axis != "boundary_" + metrics["stratum"] or metrics["words"] != 1
            or metrics["exact_words"] != grade["passed"]
            or any(type(metrics[k]) is not int or metrics[k] < 0 for k in _GAPS)
            or metrics["matched_gaps"] > min(metrics["predicted_gaps"], metrics["reference_gaps"])):
        raise ValueError("invalid boundary evidence")
    refs, actual = key["references"], grade["normalized_actual"]["gaps"]
    counts["gradeable"] += 1
    counts["correct"] += grade["passed"]
    counts["abstentions"] += actual is None
    counts["multiple_references"] += len(refs) > 1
    counts["exact_multiple"] += len(refs) > 1 and grade["passed"]
    counts["exact_nonfirst"] += grade["passed"] and actual != refs[0]
    for field in _GAPS:
        counts[field] += metrics[field]


def _boundaries(counts):
    hits, predicted, reference = (counts[k] for k in _GAPS)
    gaps = {
        **{k: counts[k] for k in _GAPS},
        "precision": _ratio(hits, predicted), "recall": _ratio(hits, reference),
        "f1": _ratio(2 * hits, predicted + reference),
    }
    # The frozen oracle validates each paired offset against the original word.
    # A gap is therefore the same event in both coordinate systems.
    return {
        "words": counts["gradeable"], "exact_words": counts["correct"],
        **{k: counts[k] for k in ("multiple_references", "exact_multiple", "exact_nonfirst")},
        "codepoints": gaps, "utf8_bytes": dict(gaps),
    }


def _contrast(cases, contrasts, vectors):
    groups = defaultdict(list)
    for case in cases:
        groups[contrasts[case]].append(case)
    complete = [members for members in groups.values() if all(case in vectors for case in members)]
    means = [fmean(fmean(vectors[c]) for c in members) for members in complete]
    return {
        "planned": len(groups), "complete": len(complete), "missing": len(groups) - len(complete),
        "all_correct": means.count(1.0), "macro_joint_accuracy": fmean(means) if means else None,
    }


def _summarize(axis, units, grades, gold, contrasts):
    if axis not in (*_BOUNDARY, *_BINARY, "choice"):
        raise ValueError("unknown outcome")
    boundary = axis in _BOUNDARY
    kind = ("boundary" if boundary else "synonym" if axis in oracle._SYNONYM_AXES else axis)
    arms = ("original",) if boundary else ling.ARMS
    width = 1 if boundary or kind == "choice" else 2
    if any((case, rep) not in units or arm not in arms for case, rep, arm in grades):
        raise ValueError("unplanned presentation")
    planned = len(units) * width
    by_order = {arm: Counter() for arm in arms}
    joint = by_order["original"] if boundary else Counter()
    planned_answerable = 0
    cases = Counter(case for case, _ in units)
    decisions = defaultdict(list)
    for case, rep in sorted(units):
        key = oracle._decode(gold[case], 65_536)
        if not boundary:
            expected = _aligned(kind, axis, key, "original")
            planned_answerable += sum(v is not None for v in expected)
        orders = []
        for arm in arms:
            if (case, rep, arm) not in grades:
                continue
            grade = grades[case, rep, arm]
            if (grade["kind"] != kind or grade["valid"] is not True
                    or grade["semantic_gradeable"] is not True or type(grade["passed"]) is not bool):
                raise ValueError("non-gradeable presentation")
            if boundary:
                _word(joint, axis, key, grade)
                decisions[case].append(grade["passed"])
                continue
            actual = grade["normalized_actual"]
            correct = oracle.axis_outcomes(kind, gold[case], actual, arm)[axis]
            aligned = _aligned(kind, axis, actual, arm)
            for target, answer, hit in zip(expected, aligned, correct, strict=True):
                _observe(by_order[arm], target, (answer,), hit)
            orders.append((aligned, correct))
        if not boundary and len(orders) == 2:
            (a, hits_a), (b, hits_b) = orders
            for i, target in enumerate(expected):
                hit = hits_a[i] and hits_b[i]
                _observe(joint, target, (a[i], b[i]), hit)
                joint["consistent"] += a[i] == b[i]
                decisions[case].append(hit)
    vectors = {c: tuple(values) for c, values in decisions.items() if len(values) == width * cases[c]}

    def metrics(counts):
        n = counts["gradeable"]
        row = {
            "planned": planned, "gradeable": n, "missing": planned - n,
            "gradeable_coverage": _ratio(n, planned), "abstentions": counts["abstentions"],
        }
        if not boundary:
            row["selective"] = _selective(counts, planned_answerable, axis in _BINARY)
        return row

    summary = {
        **metrics(joint), "cases": len(cases), "complete_cases": len(vectors),
        "replicates": len({rep for _, rep in units}),
        "jointly_correct": joint["correct"], "joint_accuracy": _ratio(joint["correct"], joint["gradeable"]),
        "consistent": None if boundary else joint["consistent"],
        "consistency": None if boundary else _ratio(joint["consistent"], joint["gradeable"]),
        "by_order": {arm: {**metrics(c), "correct": c["correct"],
                           "accuracy": _ratio(c["correct"], c["gradeable"])}
                     for arm, c in by_order.items()},
        "contrasts": _contrast(cases, contrasts, vectors),
    }
    if boundary:
        summary["boundary"] = _boundaries(joint)
    return summary, vectors


def summary_and_vectors(*, axis, units, grades, gold, contrasts):
    """Trusted in-process consumer only. The second return value must never be exported."""
    try:
        return _summarize(axis, units, grades, gold, contrasts)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, OverflowError):
        pass
    raise ValueError("Swedish outcome evidence rejected")
