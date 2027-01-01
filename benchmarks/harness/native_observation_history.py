"""Verify historical public Hashmarks evidence pointers, without grading them."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path, PurePosixPath
from typing import Any

from benchmarks.harness.workspace import _run_git


def verify_history_index(index: dict[str, Any], source: Path) -> dict[str, Any]:
    if not isinstance(index, dict) or set(index) != {"schema", "source", "entries"} or index["schema"] != "evalshot.hashmarks-observation-history-index.v1":
        raise ValueError("invalid historical evidence index")
    pin = index["source"]
    if not isinstance(pin, dict) or set(pin) != {"commit", "tree"} or any(
        not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{40}", value) for value in pin.values()
    ):
        raise ValueError("invalid historical Git pin")
    commit = pin["commit"]
    tree = _run_git(source, ("git", "rev-parse", f"{commit}^{{tree}}")).decode().strip()
    if tree != pin["tree"]:
        raise ValueError("historical source tree differs")
    entries = index["entries"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= 256:
        raise ValueError("invalid historical evidence population")
    seen_ids, seen_paths = set(), set()
    rows = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"id", "files", "replay_recipes"}:
            raise ValueError("invalid historical entry")
        name, files, replay = entry["id"], entry["files"], entry["replay_recipes"]
        if (not isinstance(name, str) or not re.fullmatch(r"[a-z0-9-]+", name)
                or name in seen_ids or not isinstance(files, list) or not 1 <= len(files) <= 4
                or not isinstance(replay, list) or any(not isinstance(x, str) or not re.fullmatch(r"[a-z0-9-]+", x) for x in replay)
                or len(set(replay)) != len(replay)):
            raise ValueError("invalid historical entry identity")
        seen_ids.add(name)
        for file in files:
            if not isinstance(file, dict) or set(file) != {"path", "sha256"}:
                raise ValueError("invalid historical file")
            path, expected = file["path"], file["sha256"]
            if not isinstance(path, str) or not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
                raise ValueError("invalid historical file identity")
            member = PurePosixPath(path)
            if (member.parent.as_posix() != f"docs/qualification/evidence/{name}"
                    or member.as_posix() != path or path in seen_paths
                    or not (member.name.endswith("REPORT.md.txt") or member.name == "receipt-manifest.json")):
                raise ValueError("historical evidence path is outside admitted report location")
            seen_paths.add(path)
            actual = hashlib.sha256(_run_git(source, ("git", "show", f"{commit}:{path}"))).hexdigest()
            rows.append({"path": path, "matched": actual == expected})
    return {"schema": "evalshot.hashmarks-observation-history-verification.v1", "source": pin,
            "entries": len(entries), "files": rows,
            "all_matched": all(row["matched"] for row in rows),
            "historical_measurements_regraded": False, "model_calls": 0}
