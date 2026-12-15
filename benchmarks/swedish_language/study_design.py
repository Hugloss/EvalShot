"""SVSTUDY001 collection targets and count-only review diagnostics."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from math import ceil, comb, log
from pathlib import Path

from benchmarks.harness.identity import digest
from benchmarks.linguistic_meaning import cohort, editorial
from benchmarks.linguistic_meaning.compare import MAX_MODELS, _strict_object
from benchmarks.linguistic_meaning.prior_exposure import Batch

from . import hidden


MINIMUM = ceil(log(2 / 0.05) / (2 * 0.10 ** 2))
MAX_COMPONENT = 12
MIN_COVERAGE = 0.95
KNOWN = "known-root-unseen-word"
_LEXICAL = {
    "compounds": ("boundary_compound", "boundary_derivation", "boundary_stem", "compound_meaning"),
    "synonyms": ("equivalent", "grammatical"),
    "figurative": ("figurative",),
}
_INVALID = (KeyError, TypeError, IndexError, AttributeError, OSError, RuntimeError,
            ValueError, OverflowError, RecursionError)


@dataclass(frozen=True, slots=True, repr=False)
class ReviewBatch:
    """Original blank-review batch plus the independently locked returns, in slot order."""

    batch: Batch
    directory: Path
    control_sha256: str
    returns: tuple[Path, Path]
    return_sha256: tuple[str, str]
    reviewers: tuple[str, str]


def design(mode="matrix", *, root_policy="unseen-root", slots=2, replicates=1, tracks=()):
    """Minimum balanced collection, before attrition and additional related cases."""
    known = root_policy == KNOWN
    if (mode not in ("matrix", "tokenizer") or root_policy not in ("unseen-root", KNOWN)
            or type(slots) is not int or not 2 <= slots <= MAX_MODELS
            or type(replicates) is not int or not 1 <= replicates < 2**63
            or type(tracks) is not tuple or any(type(t) is not str for t in tracks)
            or len(set(tracks)) != len(tracks) or not set(tracks) <= cohort.TRACKS
            or (mode == "tokenizer" and slots != 2)
            or (known and (mode != "tokenizer" or set(tracks) - {"compounds"}))):
        raise ValueError("invalid study scope")
    required = (cohort.TRACKS if mode == "matrix" else
                {"compounds"} if known else set(_LEXICAL) | set(tracks))
    by_track, limits = {}, {}
    total = presentations = outcomes = prompts = decisions = 0
    for track in sorted(required):
        axes = _LEXICAL.get(track, ("choice",))
        # One synonym case supplies both axes and two independently reviewed contexts.
        cases = MINIMUM * (4 if track == "compounds" else 1)
        single = 3 * MINIMUM if track == "compounds" else 0
        items = 2 * cases - single if track in _LEXICAL else cases
        by_track[track] = {"minimum_cases": cases, "outcomes": list(axes),
                           "minimum_presentations": 2 * cases - single}
        limits[track] = {"min_test_cases": cases, "min_test_families": MINIMUM}
        total += cases
        presentations += 2 * cases - single
        prompts += items
        decisions += items * (2 if track == "synonyms" else 1)
        outcomes += len(axes)
    return {
        "schema": "evalshot.svstudy001-design.v1", "mode": mode,
        "slots": slots, "replicates": replicates, "minimum_families": MINIMUM,
        "minimum_cases": total, "minimum_requests": slots * replicates * presentations,
        "items_per_reviewer": prompts, "decisions_per_reviewer": decisions,
        "minimum_reviewers_per_case": 2, "gradeable_coverage_warning_below": MIN_COVERAGE,
        "comparisons": outcomes * comb(slots, 2), "by_track": by_track,
        "policy": {"root_policy": root_policy, "max_component_cases": MAX_COMPONENT, "tracks": limits},
        "authorization_granted": False,
    }


def _returns(originals, cases, recorded):
    if type(originals) is not tuple or len(originals) > len(cases):
        raise ValueError("invalid review coverage")
    expected = {digest(row): key for key, row in cases.items()}
    seen = set()
    decisions = agreement = queued = 0
    for files in originals:
        batch = files.batch
        result = editorial.reconcile(
            files.directory, control_sha256=files.control_sha256, returns=files.returns,
            return_sha256=files.return_sha256, reviewers=files.reviewers,
            cohort_raw=batch.cohort_raw, expected_sha256=batch.expected_sha256,
            policy_sha256=batch.policy_sha256, materials=batch.materials,
        )
        for row in result["bindings"]:
            key = row["task_digest"]
            if key not in expected or key in seen:
                raise ValueError("changed or repeated review")
            assigned = set(files.reviewers)
            actual = {r["reviewer"] for r in recorded[expected[key]]}
            if not (assigned <= actual or actual <= assigned):
                raise ValueError("reviewers changed")
            seen.add(key)
        decisions += result["decisions"]
        agreement += result["agreement"]
        queued += len(result["queue"])
    return {
        "cases_with_returns": len(seen), "cases_without_returns": len(cases) - len(seen),
        "decisions": decisions, "agreement": agreement if decisions else None,
        "disagreements": decisions - agreement if decisions else None,
        "queued_decisions": queued if decisions else None, "identity_verified": False,
    }


def _exclusions(data, groups):
    sizes = Counter(groups)
    splits = defaultdict(set)
    train = set()
    for case, group in zip(data["cases"], groups, strict=True):
        splits[group].add(case["split"])
        if case["split"] == "TRAIN":
            train.update(case["roots"])
    unverified = set()
    for key, source in data["sources"].items():
        blockers = Counter()
        cohort._check_sources({key: source}, {key}, blockers)
        if blockers:
            unverified.add(key)
    policy = data["policy"]
    excluded, families = {}, {}
    for case, group in zip(data["cases"], groups, strict=True):
        if case["split"] != "TEST":
            continue
        key = case["id"]
        reasons = Counter()
        cohort._check_reviews(case, data["reviews"][key], reasons)
        for reason, blocked in (
            ("source_unverified", case["source"] in unverified),
            ("exposure", case["exposure"] != "unseen"),
            ("cross_split", len(splits[group]) > 1),
            ("oversized", sizes[group] > min(MAX_COMPONENT, policy["max_component_cases"])),
            ("unobserved_root", policy["root_policy"] == KNOWN and not train.issuperset(case["roots"])),
        ):
            if blocked:
                reasons[reason] += 1
        excluded[key] = reasons
        families[key] = group
    return excluded, families


def _track(plan, ids, axes, excluded, families, reviews):
    supported = {k for k in ids if not excluded[k]}
    reasons = Counter()
    for key in ids:
        reasons.update(excluded[key])
    outcomes = {}
    for axis in plan["outcomes"]:
        present = {k for k in ids if axis in axes[k]}
        kept = present & supported
        n = len({families[k] for k in kept})
        outcomes[axis] = {
            "planned_cases": len(present), "cases": len(kept), "families": n,
            "missing_families": max(0, MINIMUM - n),
        }
    return {
        "cases": len(ids), "excluded_cases": len(ids - supported), "exclusion_reasons": dict(reasons),
        "supported_cases": len(supported), "families": len({families[k] for k in supported}),
        "reviewed_cases": sum(len(reviews[k]) >= 2 for k in ids),
        "decision_conflicts": sum(len({r["decision"] for r in reviews[k]}) > 1 for k in ids),
        "unresolved_cases": sum(any(r["decision"] != "unique" for r in reviews[k]) for k in ids),
        "by_outcome": outcomes,
    }


def _assess(candidate, mode, slots, replicates, reviews):
    raw = candidate.cohort_raw
    audit, _ = cohort.audit(raw, expected_sha256=candidate.expected_sha256,
                            policy_sha256=candidate.policy_sha256)
    data = _strict_object(raw, limit=cohort.MAX_BYTES)
    policy = data["policy"]
    target = design(mode, slots=slots, replicates=replicates, root_policy=policy["root_policy"],
                    tracks=tuple(policy["tracks"]))
    cases = {row["id"]: row for row in data["cases"] if row["split"] == "TEST"}
    cohort._fields(candidate.materials, set(cases))
    groups = cohort._components(data["cases"], policy["root_policy"] == KNOWN)
    excluded, families = _exclusions(data, groups)
    axes = {}
    for key, case in cases.items():
        record = candidate.materials[key]
        kind = hidden._material(case, record)
        if kind == "boundary":
            kind = "boundary_" + _strict_object(record["rubric"], limit=1_024)["stratum"]
        axes[key] = _LEXICAL["synonyms"] if kind == "synonym" else (kind,)
    tracks = {
        track: _track(plan, {k for k in cases if cases[k]["track"] == track}, axes,
                      excluded, families, data["reviews"])
        for track, plan in target["by_track"].items()
    }
    blocked = bool(audit["blockers"]) or audit["largest_component_cases"] > MAX_COMPONENT or any(
        item["excluded_cases"] or any(v["missing_families"] for v in item["by_outcome"].values())
        for item in tracks.values()
    )
    summary = {
        "schema": "evalshot.svstudy001-cohort.v1", "design": target,
        "status": "BLOCKED" if blocked else "STRUCTURE_ONLY",
        "cohort_blockers": audit["blocker_counts"], "by_track": tracks,
        "candidate_cases": len(cases), "excluded_cases": sum(bool(r) for r in excluded.values()),
        "largest_component_cases": audit["largest_component_cases"],
        "cases_by_split": audit["cases_by_split"], "editorial": _returns(reviews, cases, data["reviews"]),
        "campaign_qualification": "UNQUALIFIED", "publication_authorized": False,
        "test_admitted": False, "training_exposure": "unknown", "independence_verified": False,
    }
    return summary, families, cases, axes


def assess(candidate: Batch, *, mode="matrix", slots=2, replicates=1, reviews=()):
    """Assess one private batch without retaining any records in the aggregate."""
    try:
        return _assess(candidate, mode, slots, replicates, reviews)[0]
    except _INVALID:
        pass
    raise ValueError("Swedish study inventory rejected")


def run(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", choices=("matrix", "tokenizer"))
    parser.add_argument("--root-policy", choices=("unseen-root", KNOWN), default="unseen-root")
    parser.add_argument("--slots", type=int, default=2)
    parser.add_argument("--replicates", type=int, default=1)
    args = parser.parse_args(argv)
    try:
        result = design(args.mode, slots=args.slots, replicates=args.replicates, root_policy=args.root_policy)
    except ValueError:
        parser.error("unsupported scope, slot or replicate count")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
