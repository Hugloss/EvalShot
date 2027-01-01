"""Lossless presentation controls operating only on a visible JSONL packet.

The controller owns source selection and admission. No case object, evidence
key, decision, grade or condition name enters a participant prompt here.
"""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
from operator import itemgetter

from benchmarks.adapters.completion import request_binding, validate_model
from benchmarks.harness.identity import canonical_json
from benchmarks.harness.native_observation_economics import strict_json

from .packets import INSTRUCTION

SCHEMA = "evalshot.neutral-layouts.v1"
LAYOUTS = ("flat", "source", "order", "aligned")
_COLUMNS = ("id", "line", "path", "target", "text")


def _parse(prompt):
    if type(prompt) is not str or not prompt.endswith("\n"):
        raise ValueError("expected a complete visible JSONL packet")
    head, *lines = prompt[:-1].split("\n")
    header = strict_json(head)
    if (type(header) is not dict or set(header) != {"actions", "question", "target"}
            or type(header["question"]) is not str or type(header["target"]) is not str
            or type(header["actions"]) is not list or not header["actions"]
            or not all(type(a) is str for a in header["actions"]) or not lines):
        raise ValueError("invalid visible question")
    rows = [strict_json(line) for line in lines]
    for row in rows:
        if (type(row) is not dict or set(row) != set(_COLUMNS)
                or type(row["line"]) is not int or row["line"] < 1
                or any(type(row[k]) is not str or not row[k] for k in _COLUMNS if k != "line")):
            raise ValueError("invalid visible fact")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("repeated citation handle")
    return head, rows


def _aligned(rows):
    # Insert whitespace outside string values. Widths depend on public
    # metadata alone. Never wrap or pad a source excerpt within its string.
    values = [[canonical_json(r[k]).decode()[:-1] for k in _COLUMNS] for r in rows]
    widths = [max(len(v[i]) for v in values) for i in range(len(_COLUMNS) - 1)] + [0]
    for row in values:
        fields = [f'"{key}": {value.ljust(width)}'
                  for key, value, width in zip(_COLUMNS, row, widths, strict=True)]
        yield "{" + ", ".join(fields) + "}\n"


def _render(head, rows, name, reverse):
    if name not in LAYOUTS or type(reverse) is not bool:
        raise ValueError("unknown layout or direction")
    if name != "flat":
        key = itemgetter("path", "line") if name == "source" else itemgetter("line", "path")
        rows = sorted(rows, key=key)
    if reverse:
        rows = rows[::-1]
    lines = _aligned(rows) if name == "aligned" else (canonical_json(r).decode() for r in rows)
    return head + "\n" + "".join(lines)


def verify_layout(original, rendered, name, *, reverse=False, max_bytes=None, clipped=None):
    """Check a candidate against a separately frozen original. Never infer host exposure."""
    if clipped is not None and clipped is not False:
        raise ValueError("clipped or invalid delivery")
    head, rows = _parse(original)
    new_head, new_rows = _parse(rendered)
    if head != new_head or Counter(map(canonical_json, rows)) != Counter(map(canonical_json, new_rows)):
        raise ValueError("question or visible evidence changed")
    if rendered != _render(head, rows, name, reverse):
        raise ValueError("unexpected presentation")
    before, after = original.encode(), rendered.encode()
    if max_bytes is not None and (type(max_bytes) is not int or max(len(before), len(after)) > max_bytes):
        raise ValueError("prompt exceeds shared byte limit")
    return {
        "schema": SCHEMA, "layout": name, "reverse": reverse,
        "original_sha256": sha256(before).hexdigest(), "rendered_sha256": sha256(after).hexdigest(),
        "original_bytes": len(before), "rendered_bytes": len(after),
        "delta_bytes": len(after) - len(before), "max_bytes": max_bytes, "clipped": clipped,
        "visible": [r["id"] for r in new_rows],
    }


def variants(prompt, *, reverse=False, max_bytes=None, layouts=LAYOUTS):
    """Build a matched block. Mirror whole blocks across cases, independent of answers."""
    names = tuple(layouts)
    if len(names) < 2 or len(set(names)) != len(names):
        raise ValueError("expected at least two distinct layouts")
    head, rows = _parse(prompt)
    outputs = {}
    for name in names:
        rendered = _render(head, rows, name, reverse)
        verify_layout(prompt, rendered, name, reverse=reverse, max_bytes=max_bytes)
        if rendered in outputs.values():
            raise ValueError("identical presentations within block")
        outputs[name] = rendered
    return outputs


def verify_block(prompt, requests, *, model, reverse=False, max_bytes=None, layouts=LAYOUTS):
    """Check exact tool-free request bytes against one frozen setting and instruction."""
    validate_model(model)
    outputs = variants(prompt, reverse=reverse, max_bytes=max_bytes, layouts=layouts)
    if requests.keys() != outputs.keys():
        raise ValueError("layout request membership differs")
    report = {}
    for name, rendered in outputs.items():
        binding, raw = request_binding(model, INSTRUCTION, rendered)
        if type(requests[name]) is not bytes or requests[name] != raw:
            raise ValueError("layout request differs from the frozen messages or settings")
        report[name] = {
            **verify_layout(prompt, rendered, name, reverse=reverse, max_bytes=max_bytes),
            "binding": binding, "request_bytes": len(raw), "max_tokens": model["max_tokens"],
        }
    return report
