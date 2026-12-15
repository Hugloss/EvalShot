"""SVTEACH001. Check opaque teaching relations on stdin and emit only counts."""

from collections import Counter, defaultdict
import json
import sys


SCHEMA = "evalshot.sv-teaching.v1"
MAX_BYTES = 4 * 1024 * 1024
MAX_ROWS = 10_000


class Mismatch(ValueError):
    """The supplied projections disagree."""


def _require(ok):
    if not ok:
        raise Mismatch("teaching relation mismatch")


def _object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def _numbers(row, width):
    if (type(row) is not list or len(row) != width
            or any(type(v) is not int or not 0 <= v < 2**53 for v in row)):
        raise ValueError("invalid row")


def _inventory(data, name, width):
    rows = data[name]
    if type(rows) is not list or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("invalid inventory")
    items = {}
    for row in rows:
        _numbers(row, width)
        key = row[0]
        if not key or key in items:
            raise ValueError("missing or duplicate identity")
        items[key] = row[1:]
    return items


def _evaluate(data):
    if (type(data) is not dict or set(data) != {"schema", "counts", "words", "expected", "observed"}
            or data["schema"] != SCHEMA):
        raise ValueError("invalid scope")
    _numbers(data["counts"], 6)
    words = _inventory(data, "words", 4)
    expected = _inventory(data, "expected", 6)
    observed = _inventory(data, "observed", 5)
    _require(expected.keys() == observed.keys())
    roles = set()
    for values in words.values():
        _require(0 not in values and len(set(values)) == 3)
        roles.update(values)

    counts = [0] * 6
    distribution = defaultdict(Counter)
    pairs = defaultdict(set)
    for item, (kind, word, why, group, difference) in expected.items():
        if kind >= len(counts):
            raise ValueError("unknown exercise")
        counts[kind] += 1
        if kind == 0:
            _require(not (word or why or group or difference) and not any(observed[item]))
            continue
        _require(word in words and why > 0)
        distribution[word][kind] += 1
        example, contrast, practice = words[word]
        roles.add(why)
        if kind == 5:
            _require(group > 0 and difference > 0 and difference != contrast)
            pairs[group].add(word)
            contrast = difference
            roles.add(difference)
        else:
            _require(group == difference == 0)
        wanted = [why, example, contrast, practice]
        _require(len(set(wanted)) == 4 and observed[item] == wanted)

    _require(counts == data["counts"] and distribution.keys() == words.keys())
    for uses in distribution.values():
        _require(uses[1] == uses[2] == 1 and uses[3] >= 1)
    _require(all(len(pair) == 2 for pair in pairs.values()))
    identifiers = [*words, *expected, *pairs]
    _require(len(identifiers) == len(set(identifiers)) and roles.isdisjoint(identifiers))
    return {"schema": SCHEMA, "status": "PASS", "checked": len(expected),
            "supported": len(expected) - counts[0], "words": len(words), "groups": len(pairs),
            "by_type": counts}


def check(raw: bytes) -> dict:
    """Fail closed without propagating decoder details or input fragments."""
    try:
        if type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES:
            raise ValueError("invalid input size")
        return _evaluate(json.loads(raw.decode("utf-8"), object_pairs_hook=_object))
    except Mismatch:
        return {"schema": SCHEMA, "status": "FAIL"}
    except (ValueError, TypeError, RecursionError, OverflowError):
        return {"schema": SCHEMA, "status": "INVALID"}


def run():
    try:
        result = check(sys.stdin.buffer.read(MAX_BYTES + 1) if len(sys.argv) == 1 else b"")
    except OSError:
        result = {"schema": SCHEMA, "status": "INVALID"}
    print(json.dumps(result, separators=(",", ":")))
    return {"PASS": 0, "FAIL": 1, "INVALID": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(run())
