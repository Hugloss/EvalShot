"""Path exclusions used by Git history and allowed-mutation filters."""

from __future__ import annotations

import fnmatch

DEFAULT_EXCLUDE_PATTERNS: tuple[str, ...] = (
    "**/.git/**",
    "**/.agent-artifacts/**",
    "**/.venv/**",
    "**/venv/**",
    "**/__pycache__/**",
    "**/node_modules/**",
    "**/.pytest_cache/**",
    "**/.ruff_cache/**",
    "**/.mypy_cache/**",
    "**/.hypothesis/**",
    "**/.tox/**",
    "**/.nox/**",
    "**/.eggs/**",
    "**/build/**",
    "**/dist/**",
    "**/htmlcov/**",
    "**/coverage/**",
    "**/.ipynb_checkpoints/**",
    "docs/_build/**",
    "**/.idea/**",
    "**/.vscode/**",
)


class PathPatternError(ValueError):
    pass


def normalize_exclude_patterns(
    patterns: tuple[str, ...] | list[str],
) -> tuple[str, ...]:
    normalized: set[str] = set()
    for raw in patterns:
        pattern = str(raw).replace("\\", "/").strip()
        while pattern.startswith("./"):
            pattern = pattern[2:]
        if pattern.startswith("/"):
            raise PathPatternError(
                f"exclusion pattern must be repository-relative: {raw!r}"
            )
        parts = pattern.split("/")
        if not pattern or any(part in {"", ".", ".."} for part in parts):
            raise PathPatternError(
                f"invalid repository-relative exclusion pattern: {raw!r}"
            )
        normalized.add(pattern)
    return tuple(sorted(normalized))


def _glob_parts_match(
    path_parts: tuple[str, ...], pattern_parts: tuple[str, ...]
) -> bool:
    if not pattern_parts:
        return not path_parts
    head = pattern_parts[0]
    if head == "**":
        if _glob_parts_match(path_parts, pattern_parts[1:]):
            return True
        return bool(path_parts) and _glob_parts_match(path_parts[1:], pattern_parts)
    if not path_parts or not fnmatch.fnmatchcase(path_parts[0], head):
        return False
    return _glob_parts_match(path_parts[1:], pattern_parts[1:])


def is_excluded_repo_path(relative_path: str, patterns: tuple[str, ...]) -> bool:
    normalized = relative_path.replace("\\", "/").strip("/")
    if not normalized:
        return False
    path_parts = tuple(normalized.split("/"))
    return any(
        _glob_parts_match(path_parts, tuple(pattern.split("/"))) for pattern in patterns
    )


def normalize_suffixes(suffixes: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    normalized: set[str] = set()
    for raw in suffixes:
        suffix = str(raw).strip().lower()
        if not suffix:
            raise PathPatternError("file suffix must not be empty")
        if "/" in suffix or "\\" in suffix:
            raise PathPatternError(
                f"file suffix must not contain path separators: {raw!r}"
            )
        if not suffix.startswith("."):
            suffix = f".{suffix}"
        if suffix == ".":
            raise PathPatternError(f"invalid file suffix: {raw!r}")
        normalized.add(suffix)
    if not normalized:
        raise PathPatternError("at least one file suffix is required")
    return tuple(sorted(normalized))
