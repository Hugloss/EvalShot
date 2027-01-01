"""Fixed-string source coverage under a shared, model-free excerpt budget."""

from collections import Counter
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from benchmarks.harness.identity import canonical_json

MATCHES = 8
BUDGET = 1024


def search(root, paths, literal, *, limit):
    """Literal line search with one adjacent line on either side of a match."""
    hits = size = 0
    rows = []
    for path in paths:
        raw = (root / path).read_bytes()
        size += len(raw)
        lines = raw.decode().splitlines()
        for i, line in enumerate(lines):
            if literal in line:
                hits += 1
                if hits <= limit:
                    rows.extend((path, j + 1, lines[j], False)
                                for j in range(max(0, i - 1), min(len(lines), i + 2)))
    return rows, {"response_bytes": len(canonical_json(rows)), "matches": hits,
                  "source_bytes": size, "truncated": hits > limit}


def excerpt(rows, *, budget=BUDGET):
    """Charge each distinct rendered line once per response, in returned order."""
    seen, lines = set(), []
    used = clipped = 0
    for path, number, text, cut in rows:
        key = path, number
        if key in seen:
            continue
        seen.add(key)
        charge = len(f"{path}:{number}:{text}\n".encode())
        if used + charge > budget:
            return lines, used, clipped, True
        used += charge
        if cut:
            clipped += 1
        else:
            lines.append((path, number, text))
    return lines, used, clipped, False


def _follow_up(symbol, module, lines):
    aliases = Counter()
    for _, _, text in lines:
        match = re.fullmatch(r"from [\w.]+ import " + re.escape(symbol) + r" as (\w+)", text)
        if match:
            aliases[match[1]] += 1
    return aliases.most_common(1)[0][0] if aliases else module


def _requests(target, root, paths, strategy, *, limit, budget):
    """Only the public target, enumerated scope and returned lines steer retrieval."""
    *_, module, symbol = target.split(".")
    query = symbol
    for _ in range(2):
        rows, metadata = strategy(root, paths, query, limit=limit)
        visible, used, clipped, overflow = excerpt(rows, budget=budget)
        yield visible, dict(metadata, query=query, excerpt_bytes=used, clipped=clipped,
                            budget_exceeded=overflow)
        query = _follow_up(symbol, module, visible)


def compare(case, sources, strategies, *, limit=MATCHES, budget=BUDGET):
    """Score only after both requests. A hit is an exact excerpt, never proof of absence."""
    if type(limit) is not int or limit <= 0 or type(budget) is not int or budget <= 0:
        raise ValueError("invalid retrieval budget")
    inventory = {f.id: (f.path, f.line, f.text) for f in case.facts}
    for path, line, text in inventory.values():
        if sources[path].decode().splitlines()[line - 1] != text:
            raise ValueError("fact differs from retrieval workspace")
    decoys = {f.id for f in case.facts if f.target != case.target}
    report = {}
    with TemporaryDirectory() as temp:
        root = Path(temp)
        for path, data in sources.items():
            dest = (root / path).resolve()
            if not dest.is_relative_to(root.resolve()):
                raise ValueError("outside comparison scope")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        paths = sorted(sources)
        for name, strategy in strategies.items():
            events = list(_requests(case.target, root, paths, strategy, limit=limit, budget=budget))
            visible = set()
            report[name] = []
            for lines, cost in events:
                visible.update(lines)
                found = {key for key, line in inventory.items() if line in visible}
                missing = set(case.support) - found
                report[name].append({
                    **cost, "decisive": case.decisive in found,
                    "support": sorted(found.intersection(case.support)),
                    "missing": sorted(missing), "decoys": sorted(found & decoys),
                    "complete": not missing,
                })
    return report
