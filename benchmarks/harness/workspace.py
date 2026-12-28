"""Fresh-workspace materialization and bounded contamination evidence."""

from __future__ import annotations

import hashlib
import os
import stat
from collections.abc import Mapping
from pathlib import Path

from benchmarks.harness.runtime_authority import PROCESS_SUBSTRATE_ENV_KEYS
from scripts.agent_economics.bounded_process import ProcessLimits, run_bounded


class WorkspaceError(RuntimeError):
    pass


def git_materialization_environment(history: str) -> dict[str, str] | None:
    """Keep commit-only source selection independent of an enclosing Git session."""
    if history not in ("full", "commit-only"):
        raise WorkspaceError(f"unsupported repository history: {history!r}")
    if history == "full":
        return None
    environment = dict(os.environ)
    repository_overrides = {
        "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_OBJECT_DIRECTORY",
        "GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE",
        "GIT_INDEX_FILE", "GIT_SHALLOW_FILE", "GIT_GRAFT_FILE",
        "GIT_NAMESPACE", "GIT_REPLACE_REF_BASE", "GIT_PREFIX",
        "GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT",
    }
    present = sorted(
        name for name in environment
        if name in repository_overrides
        or name.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))
    )
    if present:
        # Report names only: injected configuration values may contain credentials.
        raise WorkspaceError(
            "commit-only materialization requires an independent Git context; "
            "unset these repository/configuration overrides: " + ", ".join(present)
        )
    return environment


def _hash_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _record_symlink(
    out: dict[str, dict[str, object]],
    *,
    root: Path,
    path: Path,
) -> None:
    relative = path.relative_to(root).as_posix()
    payload = os.readlink(path).encode()
    out[relative] = {
        "kind": "symlink",
        "size": len(payload),
        "sha256": _hash_bytes(payload),
    }


def snapshot(
    root: Path,
    *,
    max_paths: int = 200_000,
    max_file_bytes: int = 100_000_000,
    max_total_bytes: int = 2_000_000_000,
    regular_files_with_modes: bool = False,
) -> dict[str, dict[str, object]]:
    root = root.resolve()
    out: dict[str, dict[str, object]] = {}
    total = 0

    def scan_failure(error: OSError) -> None:
        raise WorkspaceError(f"workspace enumeration failed: {error}") from error

    for current, directories, files in os.walk(
        root, onerror=scan_failure, followlinks=False
    ):
        current_path = Path(current)
        if current_path == root:
            directories[:] = [name for name in directories if name != ".git"]

        retained_directories: list[str] = []
        for name in sorted(directories):
            path = current_path / name
            if path.is_symlink():
                if regular_files_with_modes:
                    raise WorkspaceError("expected a regular-file workspace without symlinks")
                _record_symlink(out, root=root, path=path)
            else:
                retained_directories.append(name)
        directories[:] = retained_directories

        for name in sorted(files):
            path = current_path / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                if regular_files_with_modes:
                    raise WorkspaceError("expected a regular-file workspace without symlinks")
                _record_symlink(out, root=root, path=path)
            else:
                metadata = path.stat()
                if regular_files_with_modes and not stat.S_ISREG(metadata.st_mode):
                    raise WorkspaceError(f"unsupported special file: {relative}")
                size = metadata.st_size
                if size > max_file_bytes:
                    raise WorkspaceError(
                        f"workspace file exceeds configured bound: {relative}"
                    )
                total += size
                if total > max_total_bytes:
                    raise WorkspaceError(
                        "workspace exceeds configured cumulative byte bound"
                    )
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                out[relative] = {
                    "kind": "file",
                    "size": size,
                    "sha256": digest.hexdigest(),
                }
                if regular_files_with_modes:
                    out[relative]["mode"] = stat.S_IMODE(metadata.st_mode)

            if len(out) > max_paths:
                raise WorkspaceError("workspace path count exceeds configured bound")

        if len(out) > max_paths:
            raise WorkspaceError("workspace path count exceeds configured bound")

    return dict(sorted(out.items()))


def _run_git(
    repository_root: Path,
    argv: tuple[str, ...],
    *,
    timeout: float = 120.0,
    environment: Mapping[str, str] | None = None,
) -> bytes:
    result = run_bounded(
        repository_root=repository_root,
        argv=argv,
        environment=environment,
        inherit_environment=environment is None,
        limits=ProcessLimits(
            timeout_seconds=timeout,
            max_stdout_bytes=2_000_000,
            max_stderr_bytes=2_000_000,
        ),
    )
    if result.executable_missing:
        raise WorkspaceError("git executable unavailable")
    if result.timed_out or result.stdout_truncated or result.stderr_truncated:
        raise WorkspaceError(
            f"bounded git command did not complete cleanly: {' '.join(argv)}"
        )
    if result.return_code != 0:
        raise WorkspaceError(
            f"git command failed ({result.return_code}): {' '.join(argv)}: "
            + result.stderr.decode(errors="replace")
        )
    return result.stdout


def initialize_git_subdirectory(
    *,
    workspace: Path,
    subdirectory: str,
    control_root: Path,
    environment: Mapping[str, str],
) -> Path:
    """Materialize an explicit actor Git root before the source snapshot.

    Native Git owns the repository representation. Its metadata remains in the
    enclosing benchmark snapshot and contamination accounting; it is not an
    additional ignored/generated allowance.
    """
    root = workspace.resolve(strict=True)
    relative = Path(subdirectory)
    if relative.is_absolute() or ".." in relative.parts or relative == Path("."):
        raise WorkspaceError(
            "actor Git directory must be an explicit contained subdirectory"
        )
    candidate = root / relative
    resolved = candidate.resolve(strict=True)
    if resolved != candidate or not resolved.is_dir():
        raise WorkspaceError(
            "actor Git directory redirects outside its declared source"
        )
    metadata = candidate / ".git"
    if metadata.exists() or metadata.is_symlink():
        raise WorkspaceError("actor fixture already contains Git metadata")
    control = control_root.resolve(strict=True)
    if control.is_relative_to(root):
        raise WorkspaceError("Git template must remain outside actor source")
    template = control / "actor-git-template"
    template.mkdir()
    _run_git(
        candidate,
        (
            "git",
            "init",
            "--quiet",
            "--initial-branch=evalshot",
            "--template=" + str(template),
        ),
        environment=environment,
    )
    observed = _run_git(
        candidate, ("git", "rev-parse", "--show-toplevel"), environment=environment
    )
    if Path(os.fsdecode(observed).removesuffix("\n")).resolve(strict=True) != candidate:
        raise WorkspaceError("native Git did not establish the declared actor root")
    return candidate


def materialize_git(
    *,
    source: Path,
    commit: str,
    destination: Path,
    expected_tree: str | None = None,
    history: str = "full",
) -> str:
    environment = git_materialization_environment(history)
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if history == "commit-only":
        # A detached checkout from a full clone still exposes later commits
        # and oracle bytes through .git. Fetch only the selected commit into
        # an independent object store, without templates, remotes, or refs.
        _run_git(
            destination.parent,
            ("git", "init", "--template=", destination.name),
            environment=environment,
        )
        _run_git(
            destination,
            (
                "git", "fetch", "--depth=1", "--no-tags",
                "--no-write-fetch-head", "--no-recurse-submodules",
                str(source.resolve()), commit,
            ),
            environment=environment,
        )
    else:
        _run_git(
            destination.parent,
            ("git", "clone", "--no-hardlinks", str(source.resolve()), destination.name),
        )
    _run_git(destination, ("git", "checkout", "--detach", commit), environment=environment)
    actual = _run_git(
        destination, ("git", "rev-parse", "HEAD"), environment=environment
    ).decode().strip()
    if actual != commit:
        raise WorkspaceError(
            f"workspace authority mismatch: expected {commit}, got {actual}"
        )
    if expected_tree is not None:
        actual_tree = (
            _run_git(
                destination, ("git", "rev-parse", "HEAD^{tree}"), environment=environment
            ).decode().strip()
        )
        if actual_tree != expected_tree:
            raise WorkspaceError(
                f"workspace tree mismatch: expected {expected_tree}, got {actual_tree}"
            )
    return actual


def isolated_environment(
    root: Path,
    *,
    source: Mapping[str, str] | None = None,
    temporary_root: Path | None = None,
) -> dict[str, str]:
    source = os.environ if source is None else source
    root = root.resolve()
    home = root / "_environment" / "home"
    tmp = (
        root / "_environment" / "tmp"
        if temporary_root is None
        else temporary_root / "t"
    )
    config = root / "_environment" / "xdg-config"
    cache = root / "_environment" / "xdg-cache"
    data = root / "_environment" / "xdg-data"
    state = root / "_environment" / "xdg-state"
    codex_home = root / "_environment" / "codex-home"
    for directory in (home, tmp, config, cache, data, state, codex_home):
        directory.mkdir(parents=True, exist_ok=False)
    environment = {
        "HOME": str(home),
        "TMPDIR": str(tmp),
        "TMP": str(tmp),
        "TEMP": str(tmp),
        "XDG_CONFIG_HOME": str(config),
        "XDG_CACHE_HOME": str(cache),
        "XDG_DATA_HOME": str(data),
        "XDG_STATE_HOME": str(state),
        "CODEX_HOME": str(codex_home),
        "ENOLA_NO_UPDATE_CHECK": "1",
    }
    for name in PROCESS_SUBSTRATE_ENV_KEYS:
        value = source.get(name)
        if value:
            environment[name] = value
    return environment


def diff_snapshots(
    before: dict[str, dict[str, object]],
    after: dict[str, dict[str, object]],
) -> dict[str, list[str]]:
    before_paths = set(before)
    after_paths = set(after)
    return {
        "added": sorted(after_paths - before_paths),
        "removed": sorted(before_paths - after_paths),
        "changed": sorted(
            path for path in before_paths & after_paths if before[path] != after[path]
        ),
    }
