from __future__ import annotations

import hashlib
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

from .bounded_process import ProcessLimits, run_bounded
from .focus_evidence import count, report
from .focus_navigation import navigation

DEFAULT_RANKING = ("churn_commits", "largest_sampled_span", "source_lines")
RANKING_DIMENSIONS = {
    *DEFAULT_RANKING,
    "churn_lines",
    "distinct_authors",
    "top_author_share",
}


class HotspotFocusError(ValueError):
    pass


def _bounded_git(
    repository_root: Path,
    args: list[str],
    *,
    timeout_seconds: float,
    max_stdout_bytes: int,
) -> bytes:
    if shutil.which("git") is None:
        raise HotspotFocusError("Git is unavailable")
    result = run_bounded(
        repository_root=repository_root,
        argv=("git", "-C", str(repository_root), *args),
        limits=ProcessLimits(timeout_seconds, max_stdout_bytes, 100_000),
    )
    if result.timed_out:
        raise HotspotFocusError(
            f"Git command timed out after {timeout_seconds} seconds"
        )
    if result.stdout_truncated:
        raise HotspotFocusError(
            f"Git history output exceeded configured byte bound: {max_stdout_bytes}"
        )
    if result.executable_missing or result.return_code != 0:
        raise HotspotFocusError("Git command failed")
    return result.stdout


def _git_history(
    repository_root: Path,
    *,
    max_commits: int,
    max_bytes: int,
    timeout_seconds: float,
) -> tuple[dict[str, dict[str, object]], dict[str, object]]:
    raw = _bounded_git(
        repository_root,
        [
            "log",
            f"--max-count={max_commits}",
            "--first-parent",
            "--format=@@AE@@%ae",
            "--numstat",
            "-z",
            "--no-renames",
            "--relative",
            "--",
            ".",
        ],
        timeout_seconds=timeout_seconds,
        max_stdout_bytes=max_bytes,
    )
    # Git emits exact, unquoted names with -z. The pathspec scopes history
    # before the commit cap and --relative matches the navigation workspace.
    by_path: dict[str, dict[str, object]] = {}
    current_author = ""
    commits_seen = 0
    touched_this_commit: set[str] = set()
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        if entry.startswith(b"@@AE@@"):
            commits_seen += 1
            touched_this_commit.clear()
            current_author = hashlib.sha256(entry[6:]).hexdigest()[:16]
            continue
        try:
            # The first numstat record follows a header newline. Split only
            # the two count fields, never tabs or newlines inside a filename.
            added_raw, deleted_raw, name = entry.removeprefix(b"\n").split(b"\t", 2)
            path = name.decode("utf-8", errors="surrogateescape")
            added = int(added_raw) if added_raw != b"-" else 0
            deleted = int(deleted_raw) if deleted_raw != b"-" else 0
        except ValueError as exc:
            raise HotspotFocusError("Invalid Git numstat record") from exc
        record = by_path.setdefault(
            path,
            {"commits": 0, "additions": 0, "deletions": 0, "authors": Counter()},
        )
        if path not in touched_this_commit:
            record["commits"] = int(record["commits"]) + 1
            touched_this_commit.add(path)
        record["additions"] = int(record["additions"]) + added
        record["deletions"] = int(record["deletions"]) + deleted
        authors = record["authors"]
        assert isinstance(authors, Counter)
        authors[current_author] += 1
    return by_path, {
        "available": True,
        "bytes_read": len(raw),
        "commits_returned": commits_seen,
        "history_identity": "sha256:" + hashlib.sha256(raw).hexdigest(),
    }


def hotspot_focus_audit(
    *,
    repository_root: Path,
    source_root: Path,
    hashmarks_executable: str,
    state_dir: Path,
    limit: int | None = None,
    top_n: int = 20,
    ranking_dimensions: tuple[str, ...] = DEFAULT_RANKING,
    history_max_commits: int = 500,
    history_max_bytes: int = 8_000_000,
    git_timeout_seconds: float = 10.0,
    history_policy: str = "auto",
    timeout_seconds: float = 60.0,
    max_output_bytes: int = 2_000_000,
) -> dict[str, Any]:
    if min(count(top_n), count(history_max_commits), count(history_max_bytes)) < 1:
        raise HotspotFocusError("top_n/history bounds must be positive")
    if history_policy not in {"auto", "required", "disabled"}:
        raise HotspotFocusError("history_policy must be auto, required, or disabled")
    if not ranking_dimensions or set(ranking_dimensions) - RANKING_DIMENSIONS:
        raise HotspotFocusError(
            "choose ranking dimensions from " + ", ".join(sorted(RANKING_DIMENSIONS))
        )
    root = repository_root.resolve()
    observation, scope, candidates, uncertainty = navigation(
        root,
        source_root,
        hashmarks_executable,
        state_dir,
        limit,
        timeout_seconds,
        max_output_bytes,
    )
    history, meta = (
        {},
        {
            "available": False,
            "reason": "disabled"
            if history_policy == "disabled"
            else "provider unavailable",
        },
    )
    if observation.status == "OBSERVED" and history_policy != "disabled":
        try:
            history, meta = _git_history(
                root,
                max_commits=history_max_commits,
                max_bytes=history_max_bytes,
                timeout_seconds=git_timeout_seconds,
            )
        except HotspotFocusError as exc:
            if history_policy == "required":
                raise
            meta = {"available": False, "reason": str(exc)}
    if not meta["available"]:
        uncertainty.append(
            {
                "code": "history_unavailable",
                "message": f"Git history unavailable ({meta['reason']}).",
            }
        )
    for row in candidates:
        hist = history.get(row["target"], {})
        authors = hist.get("authors")
        row["facts"].update(
            churn_commits=hist.get("commits"),
            churn_additions=hist.get("additions"),
            churn_deletions=hist.get("deletions"),
            churn_lines=hist["additions"] + hist["deletions"] if hist else None,
            distinct_authors=len(authors) if authors else None,
            top_author_share=round(max(authors.values()) / sum(authors.values()), 6)
            if authors
            else None,
        )
        row["required_next_evidence"] = [
            {
                "kind": "read_target_and_contracts",
                "reason": "Ranking only identifies investigation priorities.",
            }
        ]

    def rank(row: dict[str, Any]) -> tuple:
        values = {**row["facts"], **row["derived"]}
        return (
            *(
                -values[key] if values[key] is not None else 1
                for key in ranking_dimensions
            ),
            row["target"],
        )

    candidates.sort(key=rank)
    deferred = [
        {"target": row["target"], "reason": "top_n"} for row in candidates[top_n:]
    ]
    return report(
        observation,
        tool="hotspot-focus",
        tool_version="1.1.0",
        evidence={"history": meta},
        configuration={
            "source_root": scope,
            "limit": limit,
            "top_n": top_n,
            "ranking_dimensions": list(ranking_dimensions),
            "history_policy": history_policy,
            "history_max_commits": history_max_commits,
            "history_max_bytes": history_max_bytes,
        },
        candidates=candidates[:top_n],
        uncertainty=uncertainty,
        deferred=deferred,
        suggestions=[],
        interpretation={
            "investigation_only": True,
            "unknown_values_sort_last": True,
            "history_scope": "workspace-scoped first-parent commits, exact paths, no rename following",
        },
    )
