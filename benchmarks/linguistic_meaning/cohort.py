"""Audit a pinned, reference-only Swedish cohort without exposing review data."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import sys

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.oracle_reviews import validate_task_reviews

from . import readiness
from .compare import HASH, _strict_object

MAX_BYTES = 16 * 1024 * 1024
MAX_CASES = 5_000
TRACKS = frozenset({
    "compounds", "synonyms", "figurative", "syntax", "reference",
    "logic", "pragmatics", "reading",
})
SINGLE_KEYS = ("source_family", "document", "word", "contrast")
MULTI_KEYS = ("lemmas", "roots", "expressions")
CASE_FIELDS = {
    "id", "track", "split", "exposure", "source", "author", "inputs",
    "gold_sha256", "rubric_sha256", *SINGLE_KEYS, *MULTI_KEYS,
}


def _fields(value: object, expected: set[str]) -> None:
    if type(value) is not dict or value.keys() != expected:
        raise ValueError("unexpected fields")


def _pin(value: object) -> None:
    if type(value) is not str or not HASH.fullmatch(value):
        raise ValueError("invalid digest")


def _validate_policy(policy: dict, expected: str) -> None:
    _fields(policy, {"root_policy", "max_component_cases", "tracks"})
    tracks = policy["tracks"]
    if (type(tracks) is not dict or not tracks or not tracks.keys() <= TRACKS
            or policy["root_policy"] not in ("unseen-root", "known-root-unseen-word")
            or (policy["root_policy"] == "known-root-unseen-word"
                and tracks.keys() != {"compounds"})):
        raise ValueError("invalid track or root policy")
    bounds = [policy["max_component_cases"]]
    for limits in tracks.values():
        _fields(limits, {"min_test_cases", "min_test_families"})
        bounds.extend(limits.values())
    if (any(type(n) is not int or not 1 <= n <= MAX_CASES for n in bounds)
            or digest(policy) != expected):
        raise ValueError("invalid or changed policy")


def _check_sources(sources: dict, used: set[str], blockers: Counter) -> None:
    _fields(sources, used)
    for key, source in sources.items():
        if type(source) is not dict or digest(source) != key:
            raise ValueError("unbound source")
        if source.get("kind") == "first-party":
            _fields(source, {"kind", "origin_sha256", "permission_sha256"})
            _pin(source["origin_sha256"])
            if source["permission_sha256"] is None:
                blockers["missing_first_party_permission"] += 1
            else:
                _pin(source["permission_sha256"])
        else:
            _fields(source, {"kind", "form"})
            if type(source["kind"]) is not str:
                raise ValueError("invalid edition")
            form = canonical_json(source["form"])
            result = readiness.check(form, source=source["kind"], use="evaluation",
                                     expected_sha256=sha256(form).hexdigest())
            if result["blockers"]:
                blockers["incomplete_publisher_references"] += 1


def _validate_case(case: dict, tracks: dict) -> None:
    _fields(case, CASE_FIELDS)
    if (type(case["track"]) is not str or case["track"] not in tracks
            or case["split"] not in ("TRAIN", "DEV", "TEST")
            or case["exposure"] not in ("unseen", "viewed", "unknown")):
        raise ValueError("invalid case scope")
    for key in ("id", "source", "author", *SINGLE_KEYS):
        _pin(case[key])
    for key in ("gold_sha256", "rubric_sha256"):
        if case["split"] == "TEST" or case[key] is not None:
            _pin(case[key])
    for key in MULTI_KEYS:
        refs = case[key]
        if type(refs) is not list or len(refs) > 64:
            raise ValueError("invalid family list")
        for ref in refs:
            _pin(ref)
        if len(set(refs)) != len(refs):
            raise ValueError("duplicate family")
    if (not case["lemmas"] or (case["track"] == "compounds" and not case["roots"])
            or (case["track"] == "figurative" and not case["expressions"])):
        raise ValueError("missing linguistic families")
    inputs = case["inputs"]
    if type(inputs) is not dict or inputs.keys() != {"original", "swapped"}:
        if case["track"] != "compounds":
            raise ValueError("missing paired input")
        _fields(inputs, {"original"})
    for value in inputs.values():
        _pin(value)
    if len(set(inputs.values())) != len(inputs):
        raise ValueError("identical presentations")


def _check_reviews(case: dict, reviews: list, blockers: Counter) -> None:
    if type(reviews) is not list or len(reviews) > 16:
        raise ValueError("invalid reviews")
    for review in reviews:
        _fields(review, {"reviewer", "task_digest", "decision", "reason", "alternatives_sha256"})
        for key in ("reviewer", "reason", "alternatives_sha256"):
            _pin(review[key])
    reviewers = validate_task_reviews(reviews, task_digest=digest(case), task_id="private")
    if case["author"] in reviewers:
        raise ValueError("self-review")
    if len(reviewers) < 2:
        blockers["missing_reviews"] += 1
    if any(review["decision"] != "unique" for review in reviews):
        blockers["unresolved_review"] += 1


def _families(case: dict, known_roots: bool):
    for key in SINGLE_KEYS:
        yield key, case[key]
    for key in MULTI_KEYS:
        # Within-split root sharing still reduces independent support.
        axis = ("roots", case["split"]) if known_roots and key == "roots" else key
        for value in case[key]:
            yield axis, value
    for value in case["inputs"].values():
        yield "input", value


def _components(cases: list[dict], known_roots: bool) -> list[int]:
    return _connected(len(cases), (_families(case, known_roots) for case in cases))


def _connected(count: int, families) -> list[int]:
    """Join typed keys across one inventory without materializing pairwise edges."""
    parent = list(range(count))
    size = [1] * count

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first = {}
    for i, keys in zip(range(count), families, strict=True):
        for key in keys:
            j = first.setdefault(key, i)
            if j != i:
                a, b = find(i), find(j)
                if a != b:
                    if size[a] < size[b]:
                        a, b = b, a
                    parent[b] = a
                    size[a] += size[b]
    return [find(i) for i in range(count)]


def audit(raw: bytes, *, expected_sha256: str, policy_sha256: str) -> tuple[dict, list]:
    data = _strict_object(raw, limit=MAX_BYTES)
    _fields(data, {"schema", "policy", "sources", "cases", "reviews"})
    if (data["schema"] != "evalshot.ling002-cohort.v1"
            or sha256(raw).hexdigest() != expected_sha256):
        raise ValueError("unexpected cohort")
    cases, policy = data["cases"], data["policy"]
    _validate_policy(policy, policy_sha256)
    if type(cases) is not list or not 1 <= len(cases) <= MAX_CASES:
        raise ValueError("invalid inventory")
    for case in cases:
        _validate_case(case, policy["tracks"])
    if len({c["id"] for c in cases}) != len(cases):
        raise ValueError("duplicate case")

    blockers = Counter()
    _check_sources(data["sources"], {c["source"] for c in cases}, blockers)
    tests = [c for c in cases if c["split"] == "TEST"]
    _fields(data["reviews"], {c["id"] for c in tests})
    reference_tracks = {c["track"] for c in cases if c["split"] != "TEST"}
    for track in policy["tracks"]:
        if track not in reference_tracks:
            blockers["missing_reference_split"] += 1
    known = policy["root_policy"] == "known-root-unseen-word"
    train_roots = {r for c in cases if c["split"] == "TRAIN" for r in c["roots"]}
    for case in tests:
        _check_reviews(case, data["reviews"][case["id"]], blockers)
        if case["exposure"] != "unseen":
            blockers["prior_or_unknown_exposure"] += 1
        if known and not train_roots.issuperset(case["roots"]):
            blockers["unobserved_training_root"] += 1

    groups = _components(cases, known)
    sizes = Counter(groups)
    splits = defaultdict(set)
    support = defaultdict(list)
    for case, group in zip(cases, groups):
        splits[group].add(case["split"])
        if case["split"] == "TEST":
            support[case["track"]].append(group)
    for group, size in sizes.items():
        if len(splits[group]) > 1:
            blockers["cross_split_component"] += 1
        if size > policy["max_component_cases"]:
            blockers["oversized_component"] += 1
    by_track = {}
    for track, limits in policy["tracks"].items():
        counts = {"test_cases": len(support[track]), "test_families": len(set(support[track]))}
        by_track[track] = counts
        for field, value in counts.items():
            if value < limits["min_" + field]:
                blockers["insufficient_" + field] += 1

    inputs = []
    if not blockers:
        inputs = sorted(
            ({"id": c["id"], "arm": arm, "input_sha256": value}
             for c in tests for arm, value in c["inputs"].items()),
            key=lambda row: digest([row["id"], row["arm"]]),
        )
    return {
        "schema": "evalshot.ling002-cohort-audit.v1",
        "manifest_sha256": expected_sha256, "policy_sha256": policy_sha256,
        "input_index_sha256": sha256(b"".join(map(canonical_json, inputs))).hexdigest()
        if inputs else None,
        "status": "BLOCKED" if blockers else "CHECKED_UNVERIFIED",
        "blockers": sorted(blockers), "blocker_counts": dict(blockers),
        "by_track": by_track, "components": len(sizes),
        "largest_component_cases": max(sizes.values()),
        "cases_by_split": dict(Counter(c["split"] for c in cases)),
        "campaign_qualification": "UNQUALIFIED", "source_admitted": False,
        "reviewer_identity_verified": False, "training_exposure": "unknown",
    }, inputs


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", choices=("audit", "inputs"))
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--policy-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        report, inputs = audit(sys.stdin.buffer.read(MAX_BYTES + 1),
                               expected_sha256=args.sha256, policy_sha256=args.policy_sha256)
    except (ValueError, RecursionError, OSError):
        print("LING002 rejected cohort or policy", file=sys.stderr)
        return 2
    if args.mode == "audit":
        print(json.dumps(report, sort_keys=True))
    else:
        for row in inputs:
            sys.stdout.write(canonical_json(row).decode("utf-8"))
    return int(bool(report["blockers"]))


if __name__ == "__main__":
    raise SystemExit(run())
