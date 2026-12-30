"""Prepare and reconcile two independent editorial reviews of public Swedish DEV."""

import argparse
from collections import Counter, defaultdict, deque
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import secrets
import sys

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.swedish_language import development as broad

from . import development as lexical
from .compare import HASH, _strict_object


TEMPLATE = Path(__file__).with_name("dev_review.html")
MARKER = b"__PACKET_JSON__"
SLOTS = (1, 2)
LIMIT = 1_048_576
JUDGMENTS = ("yes", "no", "uncertain", "invalid")
CHOICES = ("a", "b", "both", "neither", "uncertain", "invalid")


def _safe_path(path: Path) -> Path:
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
        raise ValueError("linked review path")
    return path.resolve(strict=True)


def _read(path: Path, limit=LIMIT) -> bytes:
    path = _safe_path(path)
    if not path.is_file():
        raise ValueError("expected regular file")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if not 0 < len(raw) <= limit:
        raise ValueError("invalid review file length")
    return raw


def _write(path: Path, raw: bytes) -> None:
    with path.open("xb") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(raw)


def _public_items():
    """Keep the original source keys and provisional judgments with the custodian."""
    for row in lexical._cases():
        for i, item in enumerate(row["items"]):
            visible = {k: item[k] for k in ("text", "focus", "probe") if k in item}
            yield (row["id"], i + 1), row["id"], {"kind": row["task"], **visible}
    for row in broad._cases():
        yield (row["id"], 1), (row["phenomenon"], row["group"]), {
            "kind": "choice", "text": row["text"], "focus": [row["focus"]],
            "occurrence": row["occurrence"], "options": [o["meaning"] for o in row["options"]],
        }


def _packet(nonce: bytes, slot: int):
    return _order(nonce, slot, _public_items(), 52, "evalshot.sv-review-packet.v1")


def _spaced_positions(groups):
    """Schedule the largest eligible contrast first, breaking ties in seeded order."""
    queues = defaultdict(deque)
    for pos, group in enumerate(groups):
        queues[group].append(pos)
    recent = deque(maxlen=4)
    order = []
    while queues:
        eligible = (group for group in queues if group not in recent)
        try:
            group = max(eligible, key=lambda g: len(queues[g]))
        except ValueError:
            raise ValueError("review group spacing failed") from None
        order.append(queues[group].popleft())
        recent.append(group)
        if not queues[group]:
            del queues[group]
    return order


def _order(nonce, slot, units, count, schema):
    """Shuffle a fresh projection, keeping siblings apart and reversing choices by slot."""
    def token(*parts):
        return hmac.new(nonce, canonical_json(parts), sha256).hexdigest()

    items, index, groups = [], {}, {}
    for unit, group, item in units:
        key = token("id", slot, unit)[:24]
        reverse = item["kind"] == "choice" and int(token("order", unit)[0], 16) % 2 == slot - 1
        if reverse:
            item["options"].reverse()
        index[key] = (unit, reverse)
        groups[key] = group
        items.append({"id": key, **item})
    if len(index) != count or len(items) != len(index):
        raise ValueError("unexpected review inventory")
    # Keep four unrelated items between siblings. If only siblings remain,
    # insert one earlier where it cannot prime either of its neighbours.
    ordered = []
    seeded = sorted(items, key=lambda x: token("shuffle", slot, x["id"]))
    remaining = seeded.copy()
    while remaining:
        recent = {groups[x["id"]] for x in ordered[-4:]}
        pos = next((i for i, x in enumerate(remaining) if groups[x["id"]] not in recent), None)
        if pos is not None:
            ordered.append(remaining.pop(pos))
            continue
        item = remaining.pop(0)
        for i in range(len(ordered)):
            if all(groups[x["id"]] != groups[item["id"]] for x in ordered[max(0, i - 4):i + 4]):
                ordered.insert(i, item)
                break
        else:
            # Keep every previously successful ordering byte-identical. Only
            # restart if the greedy insertion would have rejected the packet.
            order = _spaced_positions(groups[x["id"]] for x in seeded)
            ordered = [seeded[i] for i in order]
            break
    packet = {"schema": schema, "slot": slot, "items": ordered}
    return {**packet, "packet_sha256": digest(packet)}, index


def _render(nonce: bytes):
    template = _read(TEMPLATE)
    if template.count(MARKER) != 1:
        raise ValueError("missing packet slot")
    forms, inventory = {}, {}
    for slot in SLOTS:
        packet, index = _packet(nonce, slot)
        payload = canonical_json(packet).replace(b"<", b"\\u003c")
        forms[slot] = template.replace(MARKER, payload)
        inventory[slot] = (packet, index)
    control = {
        "schema": "evalshot.sv-review-control.v1", "nonce": nonce.hex(),
        "sources": {lexical.SUITE: lexical.SOURCE_SHA256, broad.SUITE: broad.SOURCE_SHA256},
        "template_sha256": sha256(template).hexdigest(),
        "forms_sha256": [sha256(forms[s]).hexdigest() for s in SLOTS],
    }
    return canonical_json(control), forms, inventory


def prepare(directory: Path) -> dict:
    parent = _safe_path(directory.parent)
    if any((p / ".git").exists() for p in (parent, *parent.parents)):
        raise ValueError("store outside Git")
    control, forms, _ = _render(secrets.token_bytes(32))
    directory.mkdir(mode=0o700)
    for slot, raw in forms.items():
        _write(directory / f"granskare-{slot}.html", raw)
    _write(directory / "control.json", control)
    return {"items": 52, "decisions": 58, "forms": 2, "control_sha256": sha256(control).hexdigest(),
            "campaign_qualification": "UNQUALIFIED", "reviews_received": 0}


def _text(value, required=True, maximum=1000):
    if (type(value) is not str or len(value) > maximum or (required and not value.strip())
            or any(not (ch.isprintable() or ch == "\n") for ch in value)):
        raise ValueError("invalid editorial text")
    return value


def _analyses(word, decision):
    if decision in ("uncertain", "invalid"):
        return decision
    alternatives = set()
    for line in _text(decision, maximum=500).split("\n"):
        parts = line.split("|")
        if not all(parts) or "".join(parts) != word:
            raise ValueError("segmentation changed the word")
        offsets, at = [], 0
        for part in parts[:-1]:
            at += len(part)
            offsets.append([at, len(word[:at].encode("utf-8"))])
        gaps = frozenset(lexical._gaps(word, offsets))
        if gaps in alternatives:
            raise ValueError("duplicate segmentation")
        alternatives.add(gaps)
    return frozenset(alternatives)


def _normalize(item, value, reverse, *, extra=()):
    kind = item["kind"]
    if kind == "boundary":
        return {kind: _analyses(item["text"], value)}
    if kind == "choice":
        if value not in CHOICES + extra:
            raise ValueError("invalid interpretation")
        if reverse and value in ("a", "b"):
            value = "b" if value == "a" else "a"
        return {kind: value}
    if kind == "synonym":
        if (type(value) is not dict or set(value) != {"meaning", "grammar"}
                or any(v not in JUDGMENTS + extra for v in value.values())):
            raise ValueError("two substitution decisions required")
        return value
    if value not in JUDGMENTS + extra:
        raise ValueError("invalid judgment")
    return {kind: value}


def _answers(raw, packet, index, *, schema="evalshot.sv-review-return.v1", extra=()):
    data = _strict_object(raw, limit=LIMIT)
    if (set(data) != {"schema", "slot", "packet_sha256", "complete", "answers"}
            or data["schema"] != schema
            or type(data["slot"]) is not int or data["slot"] != packet["slot"]
            or data["packet_sha256"] != packet["packet_sha256"] or data["complete"] is not True
            or type(data["answers"]) is not list or len(data["answers"]) != len(index)):
        raise ValueError("incomplete or stale return")
    items = {item["id"]: item for item in packet["items"]}
    results = {}
    for answer in data["answers"]:
        if (type(answer) is not dict or set(answer) != {"id", "reading", "decision", "reason", "flag"}
                or type(answer["id"]) is not str or type(answer["flag"]) is not bool):
            raise ValueError("invalid answer")
        key = answer["id"]
        item = items.pop(key, None)
        if item is None:
            raise ValueError("unknown or repeated item")
        _text(answer["reason"])
        _text(answer["reading"], required=item["kind"] == "choice")
        unit, reverse = index[key]
        for axis, value in _normalize(item, answer["decision"], reverse, extra=extra).items():
            results[(*unit, axis)] = (value, answer["flag"])
    return results


def _provisional():
    def label(value):
        return None if value is None else ("yes" if value else "no")

    for case in lexical._cases():
        case_id, task = case["id"], case["task"]
        track = lexical.TASK_TRACKS[task]
        if task == "boundary":
            word = case["items"][0]["text"]
            analyses = frozenset(frozenset(lexical._gaps(word, gaps)) for gaps in case["gold"])
            yield (case_id, 1, task), track, analyses
            continue
        for n, gold in enumerate(case["gold"], 1):
            if task == "synonym":
                for axis, field in (("meaning", "equivalent"), ("grammar", "grammatical")):
                    yield (case_id, n, axis), track, label(gold[field]) if gold else None
            else:
                yield (case_id, n, task), track, label(gold)
    for case in broad._cases():
        yield (case["id"], 1, "choice"), case["phenomenon"], case["gold_choice"]


def _compare(first, second, positions):
    return _compare_decisions(first, second, positions, _provisional())


def _compare_decisions(first, second, positions, references):
    counts = defaultdict(Counter)
    queue = []
    for key, track, reference in references:
        (a, flag_a), (b, flag_b) = first[key], second[key]
        case, n, axis = key
        row = counts[(track, axis)]
        row["decisions"] += 1
        row["agreement"] += a == b
        issues = []
        if a != b:
            issues.append("disagreement")
        if flag_a or flag_b:
            issues.append("editorial_flag")
        if any(value in ("uncertain", "invalid", "both", "neither") for value in (a, b)):
            issues.append("unresolved")
        if reference is None:
            issues.append("provisional_abstention")
        elif a != reference or b != reference:
            issues.append("differs_from_provisional")
        if issues:
            queue.append({"case_id": case, "item": n, "axis": axis, "issues": issues,
                          "questions_by_slot": [order[case, n] for order in positions]})
    return {
        "items": len(positions[0]), "decisions": sum(r["decisions"] for r in counts.values()),
        "agreement": sum(r["agreement"] for r in counts.values()),
        "by_decision": [{"track": t, "axis": a, **v} for (t, a), v in sorted(counts.items())],
        "queue": queue,
    }


def reconcile(directory, control_sha256, returns, reviewers):
    if type(reviewers) not in (tuple, list):
        raise ValueError("ordered reviewers required")
    reviewers = tuple(reviewers)
    if (len(reviewers) != len(SLOTS)
            or not all(type(r) is str and HASH.fullmatch(r) for r in reviewers)
            or reviewers[0] == reviewers[1]):
        raise ValueError("distinct reviewers required")
    locked = _read(directory / "control.json", 16384)
    if sha256(locked).hexdigest() != control_sha256:
        raise ValueError("control drift")
    control = _strict_object(locked, limit=16384)
    expected, forms, inventory = _render(bytes.fromhex(control["nonce"]))
    if locked != expected:
        raise ValueError("stale control")
    responses, pins, positions = [], [], []
    for slot, path in zip(SLOTS, returns, strict=True):
        if _read(directory / f"granskare-{slot}.html") != forms[slot]:
            raise ValueError("changed review form")
        raw = _read(path)
        packet, index = inventory[slot]
        responses.append(_answers(raw, packet, index))
        positions.append({index[item["id"]][0]: n for n, item in enumerate(packet["items"], 1)})
        pins.append(sha256(raw).hexdigest())
    return {
        "schema": "evalshot.sv-review-comparison.v1", "control_sha256": control_sha256,
        "return_sha256": pins, "review_assignment_sha256": digest(list(zip(reviewers, pins, strict=True))),
        "campaign_qualification": "UNQUALIFIED", "reviewer_identity_verified": False,
        "gold_adjudicated": False, "blindness": "PUBLIC_NONBLIND",
        **_compare(*responses, positions=positions),
    }


def run(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("prepare", allow_abbrev=False).add_argument("--directory", type=Path, required=True)
    compare = modes.add_parser("compare", allow_abbrev=False)
    compare.add_argument("--directory", type=Path, required=True)
    compare.add_argument("--control-sha256", required=True)
    for name in ("first", "second"):
        compare.add_argument("--" + name, type=Path, required=True)
        compare.add_argument("--" + name + "-reviewer", required=True)
    args = parser.parse_args(argv)
    try:
        if args.mode == "prepare":
            result = prepare(args.directory)
        else:
            result = reconcile(args.directory, args.control_sha256, (args.first, args.second),
                               (args.first_reviewer, args.second_reviewer))
        print(json.dumps(result, indent=2, sort_keys=True))
        return int(bool(result.get("queue")))
    except (OSError, ValueError, TypeError, RuntimeError, KeyError, OverflowError):
        print("Swedish DEV review rejected", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
