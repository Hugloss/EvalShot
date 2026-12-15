"""Partition one complete, unreviewed first-party inventory into private review batches."""

from collections import Counter
from copy import deepcopy
from hashlib import sha256

from benchmarks.harness.identity import canonical_json

from . import cohort, dev_review, editorial
from .compare import _strict_object
from .prior_exposure import Batch


_LIMIT = 64


def _allocate(tests, widths):
    # Balance whole cases across all packets, including the last. Placing
    # twos before ones gives the minimum packet count under the item cap.
    count = (sum(widths.values()) + _LIMIT - 1) // _LIMIT
    batches = [[] for _ in range(count)]
    loads = [0] * count
    frequencies = [Counter() for _ in range(count)]
    contrasts = Counter((widths[c["id"]], c["contrast"]) for c in tests)

    def priority(case):
        width, group = widths[case["id"]], case["contrast"]
        return -width, -contrasts[width, group], group, case["id"]

    for case in sorted(tests, key=priority):
        group = case["contrast"]
        i = min(range(count), key=lambda j: (loads[j], frequencies[j][group], j))
        batches[i].append(case)
        loads[i] += widths[case["id"]]
        frequencies[i][group] += widths[case["id"]]

    for size, groups in zip(loads, frequencies):
        if not 1 <= size <= _LIMIT:
            raise ValueError("invalid review batch size")
        # A reviewer may receive either shuffle. Check that the fallback
        # can keep all contexts from the same contrast four items apart.
        dev_review._spaced_positions(groups.elements())
    return batches


def _batch(candidate, data, references, subset):
    cases = sorted(references + subset, key=lambda row: row["id"])
    sources = {c["source"] for c in cases}
    keys = sorted(c["id"] for c in subset)
    raw = canonical_json({
        "schema": data["schema"], "policy": data["policy"], "cases": cases,
        "sources": {key: data["sources"][key] for key in sources},
        "reviews": {key: [] for key in keys},
    })
    if len(raw) > cohort.MAX_BYTES:
        raise ValueError("review manifest too large")
    materials = {key: deepcopy(candidate.materials[key]) for key in keys}
    return Batch(raw, sha256(raw).hexdigest(), candidate.policy_sha256, materials)


def partition(candidate: Batch) -> tuple[Batch, ...]:
    """Validate all inputs before returning any work. Preserve the full batch for final audit."""
    try:
        cohort.audit(candidate.cohort_raw, expected_sha256=candidate.expected_sha256,
                     policy_sha256=candidate.policy_sha256)
        data = _strict_object(candidate.cohort_raw, limit=cohort.MAX_BYTES)
        tests = [row for row in data["cases"] if row["split"] == "TEST"]
        references = [row for row in data["cases"] if row["split"] != "TEST"]
        cohort._fields(candidate.materials, {c["id"] for c in tests})
        if not tests or any(data["reviews"].values()):
            raise ValueError("expected fresh drafts")
        widths = {}
        for case in tests:
            if data["sources"][case["source"]]["kind"] != "first-party":
                raise ValueError("ineligible source")
            key = case["id"]
            widths[key] = sum(1 for _ in editorial._project(case, candidate.materials[key]))
        return tuple(_batch(candidate, data, references, subset) for subset in _allocate(tests, widths))
    except editorial._INVALID:
        pass
    raise ValueError("private editorial partition rejected")
