"""Public development controls. Never use as held-out model evaluation."""

from hashlib import sha256
import sys

from benchmarks.harness.identity import canonical_json, digest
from .manifest import resolve_case
from .pilot import cases, inputs
from .shortcuts import RULES, caller, predict
from .source_pairs import SourcePair, compare

# One existing source location per edit. No row additions or menu changes.
# Keep the four audited shortcuts first. Each pair has a distinct source case.
EDITS = (
    ("H3", "client.py", 302, "def setup(registry): return rows(registry)", "direct"),
    ("T3", "client.py", 175, "def mount(registry): return gate(registry)", "direct"),
    ("H4", "prior.py", 2, "def output_frame(value): return encode_field(value)", "direct"),
    ("T4", "prior.py", 2, "def online(tok, value): return snapshot(tok, value)", "direct"),
    ("H1", "client.py", 2, "def send(registry): registry.add(pack)", "registration"),
    ("T1", "client.py", 2, "def clean(idx, x): return repair(idx, x)", "direct"),
    ("H2", "client.py", 2, "def scan(coords, value): return coords.validated_position(value)", "absent"),
    ("T2", "client.py", 2, "def rank(value): return sets.compile_context_sets(value)", "direct"),
    ("H5", "auxiliary.py", 2, "def validated_range(*args): return transform(args)", "direct"),
    ("T5", "auxiliary.py", 2, "def correct_text(*args): return tuple(args)", "reference"),
    ("H6", "catalog.py", 1, "from hashmarks.codemap.manifest_family import manifest_family as separate", "absent"),
    ("T6", "auxiliary.py", 1, "def transform(value): return value", "absent"),
)
PIN = "3c2a358b4a90e87b4da471eb8bba9eb8625083c8eb1563db1ee81c7fd74379ca"


def variants():
    for key, path, number, replacement, answer in EDITS:
        record, files = inputs(key)
        lines = files[path].decode().splitlines()
        lines[number - 1] = replacement
        files[path] = ("\n".join(lines) + "\n").encode()
        record["sources"][path] = sha256(files[path]).hexdigest()
        record["answer"] = answer
        record["revision"] += "/paired-control-v1"
        record["case_id"] += "-variation"
        yield record, files, tuple(f["id"] for f in record["facts"]
                                   if (f["path"], f["line"]) == (path, number))


def pairs():
    base = {case.case_id: (i, case) for i, case in enumerate(cases())}
    items = list(variants())
    pins = [digest(m) for m, _, _ in items]
    if digest(pins) != PIN:
        raise ValueError("unreviewed paired controls")
    result = []
    for (key, *_), (manifest, sources, ids), pin in zip(EDITS, items, pins, strict=True):
        index, left = base[key]
        right = resolve_case(manifest, sources, expected_digest=pin)
        result.append(SourcePair(key, left, right, ids, left.answer != right.answer, bool(index % 2)))
    return tuple(result)


def report():
    controls = pairs()
    return {name: {cell: compare(controls, cell, lambda p: predict(p, fields, caller))
                   for cell in "ABCD"} for name, fields in RULES.items()}


if __name__ == "__main__":
    sys.stdout.buffer.write(canonical_json(report()))
