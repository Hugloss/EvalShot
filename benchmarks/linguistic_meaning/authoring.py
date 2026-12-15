"""Compile private first-party Swedish submissions for independent editorial review."""

import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
import re
import sys

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.swedish_language import hidden_oracle

from . import cohort, editorial, public_exposure
from .compare import _strict_object
from .prior_exposure import Batch


SCHEMA = "evalshot.sv-author.v1"
MAX_BYTES = 4 * 1024 * 1024
_CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_FIELDS = {
    "reference", "revision", "track", "source_family", "document", "contrast",
    "lemmas", "roots", "expressions", "exposure", "rubric", "original", "provisional", "reason",
}
_INVALID = (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, OverflowError)


@dataclass(frozen=True, slots=True, repr=False)
class Submission:
    """Raw author evidence and separate custodian pins. Never log the submission."""

    raw: bytes
    expected_sha256: str
    author_sha256: str
    permission_sha256: str | None = None
    verified_unseen: dict[str, str] | None = None


def _analyses(word, proposed):
    cohort._fields(proposed, {"analyses"})
    variants = proposed["analyses"]
    if type(variants) is not list or not 1 <= len(variants) <= 16:
        raise ValueError("invalid analyses")
    references = []
    for line in variants:
        parts = hidden_oracle._text(line, 500).split("|")
        if not all(parts) or "".join(parts) != word:
            raise ValueError("segmentation changed the word")
        gaps = []
        codepoints = octets = 0
        for part in parts[:-1]:
            codepoints += len(part)
            octets += len(part.encode("utf-8"))
            gaps.append([codepoints, octets])
        references.append(gaps)
    return {"references": references}


def _material(row):
    original, gold, rule = row["original"], row["provisional"], row["rubric"]
    inputs = {"original": canonical_json(original)}
    if rule["kind"] == "boundary":
        gold = _analyses(original["word"], gold)
    else:
        if rule["kind"] == "choice":
            cohort._fields(original, {"text", "options"})
            if (type(original["options"]) is not list or len(original["options"]) != 2
                    or len({public_exposure._normalize(v) for v in original["options"]}) != 2):
                raise ValueError("two distinct interpretations required")
            key = "options"
        else:
            key = "items"
        inputs["swapped"] = canonical_json({**original, key: original[key][::-1]})
    record = dict(inputs=inputs, gold=canonical_json(gold), rubric=canonical_json(rule))
    # The editorial projection verifies the complete native format, including
    # swapped bytes, exact focus positions, typed answers and editor limits.
    material_pins = {
        "inputs": {arm: sha256(value).hexdigest() for arm, value in inputs.items()},
        "gold_sha256": digest(gold), "rubric_sha256": digest(rule),
    }
    projected = list(editorial._project({"track": row["track"], **material_pins}, record))
    return record, material_pins, len(projected), sum(len(refs) for _, refs in projected)


def _families(row):
    keys = {}
    for axis in cohort.MULTI_KEYS:
        values = row[axis]
        if type(values) is not list or len(values) > 32:
            raise ValueError("invalid linguistic keys")
        keys[axis] = {public_exposure.match_key(axis, hidden_oracle._text(v, 128)) for v in values}
        if len(keys[axis]) != len(values):
            raise ValueError("repeated linguistic key")
    if (not row["lemmas"] or (row["track"] == "compounds" and not row["roots"])
            or (row["track"] == "figurative" and not row["expressions"])):
        raise ValueError("missing linguistic keys")
    original = row["original"]
    if "word" in original:
        word = original["word"]
        keys["lemmas"].add(public_exposure.match_key("lemmas", word))
    elif "text" in original:
        word = original["text"]
    else:
        word = min(row["lemmas"], key=public_exposure._normalize)
        for item in original["items"]:
            keys["lemmas"].add(public_exposure.match_key("lemmas", " ".join(item["focus"])))
    return {
        "word": public_exposure.match_key("word", word),
        **{axis: sorted(refs) for axis, refs in keys.items()},
        **{axis: digest([SCHEMA, axis, row[axis].lower()])
           for axis in ("source_family", "document", "contrast")},
    }


def _rows(raw, expected_sha256):
    data = _strict_object(raw, limit=MAX_BYTES)
    cohort._fields(data, {"schema", "cases"})
    if (sha256(raw).hexdigest() != expected_sha256 or data["schema"] != SCHEMA
            or type(data["cases"]) is not list or not 1 <= len(data["cases"]) <= 64):
        raise ValueError("unexpected submission")
    seen = set()
    for row in data["cases"]:
        cohort._fields(row, _FIELDS)
        if (any(not _CODE.fullmatch(row[k]) for k in ("reference", "source_family", "document", "contrast"))
                or type(row["revision"]) is not int or not 1 <= row["revision"] <= 1_000_000
                or row["exposure"] not in ("unknown", "viewed") or row["track"] not in cohort.TRACKS
                or row["reference"].lower() in seen):
            raise ValueError("invalid case metadata")
        hidden_oracle._text(row["reason"], 1_000)
        ref = row["reference"]
        seen.add(ref.lower())
        record, pins, items, decisions = _material(row)
        case = {
            "id": digest([SCHEMA, "case", ref.lower(), row["revision"]]), "split": "TEST",
            "track": row["track"], "exposure": row["exposure"], **pins, **_families(row),
        }
        yield ref, case, record, items, decisions


def check(raw: bytes, *, expected_sha256: str) -> dict:
    """Check a single author file. Return only aggregate workload and scope."""
    try:
        by_track = Counter()
        items = decisions = 0
        for _, case, _, n, d in _rows(raw, expected_sha256):
            by_track[case["track"]] += 1
            items += n
            decisions += d
        return {
            "schema": "evalshot.sv-author-check.v1", "cases": by_track.total(),
            "by_track": dict(by_track), "items": items, "decisions": decisions,
            "campaign_qualification": "UNQUALIFIED", "test_admitted": False,
        }
    except _INVALID:
        pass
    raise ValueError("Swedish author file rejected")


def _references(policy, policy_sha256, raw, pin):
    if raw is None and pin is None:
        return {"schema": "evalshot.ling002-cohort.v1", "policy": policy,
                "cases": [], "sources": {}, "reviews": {}}
    cohort.audit(raw, expected_sha256=pin, policy_sha256=policy_sha256)
    data = _strict_object(raw, limit=cohort.MAX_BYTES)
    if data["reviews"] or any(c["split"] == "TEST" for c in data["cases"]):
        raise ValueError("reference records only")
    return data


def _compile(submissions, policy_raw, policy_sha256, reference_raw, reference_sha256):
    policy = _strict_object(policy_raw, limit=16_384)
    cohort._validate_policy(policy, policy_sha256)
    if (type(submissions) is not tuple or not 1 <= len(submissions) <= cohort.MAX_CASES
            or sum(len(s.raw) for s in submissions) > 64 * 1024 * 1024):
        raise ValueError("invalid collection size")
    data = _references(policy, policy_sha256, reference_raw, reference_sha256)
    materials, seen = {}, set()
    for submission in submissions:
        cohort._pin(submission.author_sha256)
        if submission.permission_sha256 is not None:
            cohort._pin(submission.permission_sha256)
        decisions = {} if submission.verified_unseen is None else submission.verified_unseen
        if type(decisions) is not dict:
            raise ValueError("invalid exposure evidence")
        source = {
            "kind": "first-party", "origin_sha256": submission.expected_sha256,
            "permission_sha256": submission.permission_sha256,
        }
        source_id = digest(source)
        data["sources"][source_id] = source
        applied = set()
        for ref, case, record, _, _ in _rows(submission.raw, submission.expected_sha256):
            if ref.lower() in seen or len(data["cases"]) >= cohort.MAX_CASES:
                raise ValueError("duplicate or excess case")
            seen.add(ref.lower())
            if ref in decisions:
                cohort._pin(decisions[ref])
                if case["exposure"] != "unknown":
                    raise ValueError("previous exposure cannot be undone")
                # Bind the external finding as well as the declared status. A
                # revised finding must invalidate any earlier review binding.
                case["id"] = digest([SCHEMA, "exposure", case["id"], decisions[ref]])
                case["exposure"] = "unseen"
                applied.add(ref)
            case.update(source=source_id, author=submission.author_sha256)
            data["cases"].append(case)
            materials[case["id"]] = record
            data["reviews"][case["id"]] = []
        if applied != decisions.keys():
            raise ValueError("orphaned decision")
    data["cases"].sort(key=lambda case: case["id"])
    raw = canonical_json(data)
    pin = sha256(raw).hexdigest()
    cohort.audit(raw, expected_sha256=pin, policy_sha256=policy_sha256)
    return Batch(raw, pin, policy_sha256, materials)


def compile_batch(submissions: tuple[Submission, ...], *, policy_raw: bytes, policy_sha256: str,
                  reference_raw=None, reference_sha256=None) -> Batch:
    """Build the full private draft under an independently pinned canonical policy."""
    try:
        return _compile(submissions, policy_raw, policy_sha256, reference_raw, reference_sha256)
    except _INVALID:
        pass
    raise ValueError("Swedish author collection rejected")


def run(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", choices=("check",))
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        result = check(sys.stdin.buffer.read(MAX_BYTES + 1), expected_sha256=args.sha256)
    except (OSError, ValueError):
        print("Swedish author file rejected", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
