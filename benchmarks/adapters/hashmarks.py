"""Concrete Hashmarks repository-intelligence adapter."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from benchmarks.adapters.runtime import _sha256_file, observe_executable
from benchmarks.harness.model import (
    McpExposure,
    Observation,
    ParticipantIdentity,
    TrialContext,
)
from benchmarks.harness.runtime_authority import HashmarksSourceBinding
from benchmarks.harness.workspace import WorkspaceError, _run_git
from scripts.agent_economics.bounded_process import ProcessLimits, run_bounded
from scripts.agent_economics.hashmarks_cli import hashmarks_argv, hashmarks_base


_LAUNCHER = Path(".venv/bin/hashmarks")


@dataclass(frozen=True)
class HashmarksSubject:
    timeout_seconds: int = 120
    source_binding: HashmarksSourceBinding | None = None
    expose_mcp: bool = True

    def _source_root(self, context: TrialContext) -> Path | None:
        source = context.environment.get("HASHMARKS_BENCH_SOURCE")
        return Path(source).expanduser().resolve() if source else None

    def _executable(self, context: TrialContext) -> str:
        root = self._source_root(context)
        if root is None:
            raise ValueError(
                "HASHMARKS_BENCH_SOURCE is required; PATH lookup is not benchmark authority"
            )
        # Check before even the version probe or a native MCP exposure.
        self.verify_binding(context)
        return str((root / _LAUNCHER).resolve())

    def verify_binding(self, context: TrialContext) -> None:
        if self.source_binding:
            _, error = self.source_identity(context)
            if error:
                raise ValueError(error)

    def source_identity(
        self, context: TrialContext
    ) -> tuple[dict[str, object] | None, str | None]:
        root = self._source_root(context)
        if root is None:
            return None, "HASHMARKS_BENCH_SOURCE is required for scored native runs"
        expected = root / _LAUNCHER
        binding = self.source_binding
        if not expected.is_file():
            if binding:
                return None, "pinned Hashmarks launcher is unavailable"
            return None, f"Hashmarks benchmark executable does not exist: {expected}"

        def git(*args: str) -> bytes:
            return _run_git(root, ("git", *args), timeout=30)

        try:
            start_head_raw = git("rev-parse", "HEAD")
            start_head = start_head_raw.decode().strip()

            tree_raw = git("rev-parse", f"{start_head}^{{tree}}")
            if binding:
                if Path(git("rev-parse", "--show-toplevel").decode().strip()) != root:
                    return None, "pinned Hashmarks source must be the checkout root"
                if start_head != binding.commit or tree_raw.decode().strip() != binding.tree:
                    return None, "Hashmarks commit or tree differs from the selected binding"
                if git("diff", "--cached", "--name-only", start_head):
                    return None, "pinned Hashmarks index must be clean"
            diff = git("diff", "--binary", start_head)
            untracked_raw = git("ls-files", "--others", "--exclude-standard", "-z")

            untracked = [path for path in untracked_raw.split(b"\0") if path]
            if diff or untracked:
                return None, "Hashmarks benchmark source must be a clean committed checkout"

            end_head_raw = git("rev-parse", "HEAD")
            if end_head_raw.decode().strip() != start_head:
                return None, "Hashmarks benchmark source changed during identity observation"
            final_diff = git("diff", "--binary", start_head)
            final_untracked = git("ls-files", "--others", "--exclude-standard", "-z")
            if final_diff != diff or final_untracked != untracked_raw:
                return None, "Hashmarks benchmark source changed during identity observation"
            if binding and (
                expected.resolve() != expected
                or not os.access(expected, os.X_OK)
                or _sha256_file(expected) != binding.executable_sha256
            ):
                return None, "Hashmarks launcher differs from the selected binding"
        except (OSError, WorkspaceError, UnicodeDecodeError):
            return None, "cannot fingerprint Hashmarks source checkout"

        fingerprint = hashlib.sha256(diff)
        return {
            "root": str(root),
            "commit": start_head,
            "tree": tree_raw.decode().strip(),
            "working_copy_sha256": fingerprint.hexdigest(),
            "working_copy_clean": True,
            **({"executable_sha256": binding.executable_sha256} if binding else {}),
        }, None

    def identity(self) -> ParticipantIdentity:
        return ParticipantIdentity(
            "hashmarks",
            "repository_intelligence",
            "runtime-observed",
            {"surface": "cli+mcp", "state": "explicit-isolated"},
        )

    def _state_dir(self, context: TrialContext) -> Path:
        path = context.control_root / "hashmarks-state"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _base(self, context: TrialContext) -> tuple[str, ...]:
        return hashmarks_base(self._executable(context), self._state_dir(context))

    def _run(self, context: TrialContext, argv: tuple[str, ...]):
        return run_bounded(
            repository_root=context.workspace,
            argv=argv,
            environment=context.environment,
            limits=ProcessLimits(
                timeout_seconds=self.timeout_seconds,
                max_stdout_bytes=10_000_000,
                max_stderr_bytes=2_000_000,
            ),
            inherit_environment=False,
        )

    def prepare(self, context: TrialContext, *, sync: bool = True) -> Observation:
        try:
            command = self._executable(context)
        except ValueError as exc:
            return Observation({"available": False, "reason": str(exc)}, "")
        executable = observe_executable(
            context,
            command,
            version_args=("version",),
        )
        if not executable.payload["available"]:
            return executable
        if (
            self.source_binding
            and executable.payload.get("executable_sha256") != self.source_binding.executable_sha256
        ):
            return Observation({"available": False, "reason": "Hashmarks launcher mismatch"}, "")
        source_identity, source_error = self.source_identity(context)
        if source_error:
            return Observation({"available": False, "reason": source_error}, "")
        observed = {
            "version": executable.payload["version"],
            "executable_sha256": executable.payload["executable_sha256"],
            "source": source_identity,
        }
        if not sync:
            return Observation({"available": True, "observed_identity": observed}, "")
        sync = self._run(context, (*self._base(context), "map", "sync"))
        available = (
            not sync.executable_missing
            and not sync.timed_out
            and sync.return_code == 0
            and not sync.stdout_truncated
            and not sync.stderr_truncated
        )
        stderr = sync.stderr.decode("utf-8", errors="replace")
        detail = stderr.strip().splitlines()[-1] if stderr.strip() else ""
        reason = (
            None
            if available
            else (
                f"Hashmarks map sync failed (exit {sync.return_code})"
                + (f": {detail[:300]}" if detail else "")
            )
        )
        return Observation(
            {
                "available": available,
                "reason": reason,
                "observed_identity": observed,
                "sync": sync.metrics(),
                "stderr": stderr,
            },
            sync.stdout.decode("utf-8", errors="replace"),
            {"duration_ms": sync.elapsed_ms},
        )

    def query(self, context: TrialContext, prompt: str) -> Observation:
        result = self._run(context, hashmarks_argv(self._base(context), "find", operand=prompt))
        return Observation(
            {
                "available": not result.executable_missing,
                "invoked": True,
                "process": result.metrics(),
                "stderr": result.stderr.decode("utf-8", errors="replace"),
            },
            result.stdout.decode("utf-8", errors="replace"),
            {"duration_ms": result.elapsed_ms, "response_bytes": len(result.stdout)},
        )

    def direct_task_evidence(self, context: TrialContext, task: str) -> Observation:
        """Native structured task evidence for model-free corpus probes."""
        result = self._run(
            context,
            hashmarks_argv(self._base(context), "task-evidence", "--limit", "20", operand=task),
        )
        return Observation(
            {
                "available": not result.executable_missing,
                "invoked": True,
                "query_semantics": "task-evidence",
                "process": result.metrics(),
                "stderr": result.stderr.decode("utf-8", errors="replace"),
            },
            result.stdout.decode("utf-8", errors="replace"),
            {"duration_ms": result.elapsed_ms, "response_bytes": len(result.stdout)},
        )

    def post_change(
        self,
        context: TrialContext,
        changed_paths: tuple[str, ...],
    ) -> Observation:
        result = self._run(context, (*self._base(context), "map", "sync"))
        return Observation(
            {
                "changed_paths": list(changed_paths),
                "process": result.metrics(),
            },
            result.stdout.decode("utf-8", errors="replace"),
            {"duration_ms": result.elapsed_ms},
        )

    def cleanup(self, context: TrialContext) -> Observation:
        self.verify_binding(context)
        return Observation({}, "")

    def mcp_exposure(self, context: TrialContext) -> McpExposure | None:
        if not self.expose_mcp:
            return None
        return McpExposure(
            name="hashmarks",
            command=self._executable(context),
            args=(
                "--workspace",
                ".",
                "--state-dir",
                str(self._state_dir(context)),
                "mcp",
            ),
            cwd=context.workspace,
            semantic_identity={
                "name": "hashmarks",
                "transport": "stdio",
                "workspace": "trial-workspace",
                "state": "isolated-explicit-state-dir",
            },
        )

    def generated_globs(self) -> tuple[str, ...]:
        return ()
