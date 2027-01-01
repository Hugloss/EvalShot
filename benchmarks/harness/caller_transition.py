"""One observed caller review, with an optional controller-owned edit barrier.

Only a trusted host observer can supply the records below. The worker gets
one string at a time. Neither model answers nor concatenated single-turn
traces can authorize an edit. Evidence is private and requires the ordinary
campaign, runtime and independent oracle checks before any empirical use.
"""

from __future__ import annotations

import hashlib
import os
import time
from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.model import Observation, TrialContext
from benchmarks.harness.workspace import WorkspaceError, snapshot


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, kw_only=True)
class ToolEvidence:
    """One completed request. A source line is independently observed output."""

    request_id: str
    channel: str
    kind: str
    name: str
    duration_ms: int
    error: str | None = None
    path: str | None = None
    line: int | None = None
    text: str | None = None


@dataclass(frozen=True, kw_only=True)
class TurnEvidence:
    """Per-turn deltas from a complete host trace, including failed tools."""

    attempt_id: str
    session_id: str
    state_id: str
    request_id: str
    prompt_sha256: str
    tools: tuple[ToolEvidence, ...]
    input_tokens: int
    output_tokens: int
    duration_ms: int
    includes_tool_definitions: bool
    final_message: str | None
    complete: bool
    error: str | None = None


class CallerSession(Protocol):
    def turn(self, text: str) -> TurnEvidence:
        """Observe one turn, then pause the same worker until the next input."""
        ...


@dataclass(frozen=True, kw_only=True)
class CallerTransition:
    """Private, externally committed input for a flat synthetic replacement."""

    prompt: str
    transition: str
    before_sha256: dict[str, str]
    after_sha256: dict[str, str]
    after: dict[str, str]
    witness_path: str
    witness_line: int

    @property
    def digest(self) -> str:
        return digest({"contract": "evalshot.caller-edit.v1", **asdict(self)})


class _Rejected(ValueError):
    pass


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise _Rejected(reason)


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _count(value: object) -> bool:
    return type(value) is int and value >= 0


def _check_turn(
    turn: TurnEvidence, first: TurnEvidence, attempt_id: str, prompt: str, ids: set[str],
) -> None:
    _require(turn.attempt_id == attempt_id and turn.prompt_sha256 == _sha(prompt),
             "turn does not match assignment")
    _require(_text(turn.session_id) and _text(turn.state_id)
             and (turn.session_id, turn.state_id) == (first.session_id, first.state_id),
             "worker session or state changed")
    _require(turn.complete is True and turn.error is None, "incomplete turn")
    _require(turn.includes_tool_definitions is True and isinstance(turn.tools, tuple)
             and all(_count(n) for n in (turn.input_tokens, turn.output_tokens, turn.duration_ms)),
             "incomplete turn accounting")
    for record in (turn, *turn.tools):
        _require(_text(record.request_id) and record.request_id not in ids, "invalid request ID")
        ids.add(record.request_id)
    for tool in turn.tools:
        _require(isinstance(tool, ToolEvidence) and _count(tool.duration_ms)
                 and all(_text(v) for v in (tool.name, tool.kind, tool.channel))
                 and (tool.error is None or _text(tool.error)), "invalid tool record")
        if (tool.path, tool.line, tool.text) != (None, None, None):
            source_tool = (
                (tool.channel == "repository" and tool.name in ("read", "search"))
                or (tool.channel == "CLI" and tool.name == "hashmarks")
                or (tool.channel == "MCP" and tool.name.startswith("hashmarks_"))
            )
            _require(source_tool and _text(tool.path) and _count(tool.line) and tool.line > 0
                     and isinstance(tool.text, str) and tool.error is None, "invalid source read")


def _image(workspace: Path, expected: dict[str, str] | None) -> dict:
    git = workspace / ".git"
    _require(not git.exists() and not git.is_symlink(), "unexpected repository history")
    if expected is not None:
        # This version accepts only closed, flat fixture images. Include even
        # empty directories and .git in the inventory before snapshotting.
        _require(workspace.resolve(strict=True) == workspace and bool(expected)
                 and {p.name for p in workspace.iterdir()} == set(expected)
                 and all(not p.is_symlink() and p.is_file() and p.stat().st_nlink == 1
                         for p in workspace.iterdir()), "unexpected fixture entry")
    observed = snapshot(workspace, regular_files_with_modes=True)
    if expected is not None:
        _require({k: v["sha256"] for k, v in observed.items()} == expected,
                 "fixture image mismatch")
    return observed


def _witness(workspace: Path, plan: CallerTransition) -> str:
    _require(_text(plan.transition) and _count(plan.witness_line) and plan.witness_line > 0
             and plan.witness_path in plan.before_sha256
             and plan.before_sha256.get(plan.witness_path) != plan.after_sha256.get(plan.witness_path),
             "invalid replacement witness")
    for name in plan.before_sha256.keys() | plan.after.keys():
        _require(_text(name) and name == Path(name).name and name not in (".git", ".", "..")
                 and "\\" not in name and "\0" not in name, "unsafe fixture name")
    _require(bool(plan.after) and {k: _sha(v) for k, v in plan.after.items()} == plan.after_sha256,
             "after image does not match commitment")
    lines = (workspace / plan.witness_path).read_text(encoding="utf-8").splitlines()
    _require(plan.witness_line <= len(lines) and _text(lines[plan.witness_line - 1]),
             "source witness unavailable")
    return lines[plan.witness_line - 1]


def _roots(context: TrialContext) -> dict[Path, tuple[int, int]]:
    state = context.control_root / "hashmarks-state"
    roots = {}
    for path in (context.workspace, context.control_root, state):
        if path == state and not path.exists() and not path.is_symlink():
            continue
        _require(path.is_dir() and path.absolute() == path.resolve(strict=True),
                 "invalid workspace or control root")
        info = path.stat()
        roots[path] = (info.st_dev, info.st_ino)
    return roots


def _install(workspace: Path, identity: tuple[int, int], plan: CallerTransition) -> None:
    # Only the sealed, disposable workspace is editable. Never truncate an
    # existing inode. Any partial installation stops before the next turn.
    root = os.open(workspace, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(root)
        _require((info.st_dev, info.st_ino) == identity, "workspace changed at edit")
        for name, old in plan.before_sha256.items():
            if old != plan.after_sha256.get(name):
                os.unlink(name, dir_fd=root)
        for name, text in plan.after.items():
            if plan.before_sha256.get(name) != plan.after_sha256[name]:
                fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=root)
                with os.fdopen(fd, "wb") as target:
                    os.fchmod(fd, 0o600)
                    target.write(text.encode("utf-8"))
    finally:
        os.close(root)


def run_caller_single(
    context: TrialContext, *, session: CallerSession, attempt_id: str, prompt: str,
    expected_sha256: str, setup_ms: int,
) -> Observation:
    """Observe one read-only answer against an externally pinned prompt."""
    return _run(context, session, attempt_id, prompt, expected_sha256, setup_ms, None)


def run_caller_transition(
    context: TrialContext, *, session: CallerSession, attempt_id: str, plan: CallerTransition,
    expected_sha256: str, setup_ms: int,
) -> Observation:
    """Run the pinned two-phase interaction without exposing the plan to the worker."""
    return _run(context, session, attempt_id, plan.prompt, expected_sha256, setup_ms, deepcopy(plan))


def _run(
    context: TrialContext, session: CallerSession, attempt_id: str, prompt: str,
    expected_sha256: str, setup_ms: int, plan: CallerTransition | None,
) -> Observation:
    turns: list[TurnEvidence] = []
    trace: list[bytes] = []
    request_ids: set[str] = set()
    proof = {
        "contract": "evalshot.caller-turns.v1", "attempt_id": attempt_id,
        "plan_sha256": expected_sha256, "verified": False, "edit_verified": False,
    }
    metrics = {}
    error = None
    workspace = context.workspace
    try:
        _require(_text(attempt_id) and _text(prompt) and _count(setup_ms), "invalid attempt")
        _require((plan.digest if plan else _sha(prompt)) == expected_sha256,
                 "caller input commitment mismatch")
        metrics["setup_ms"] = setup_ms
        roots = _roots(context)
        expected = plan.before_sha256 if plan else None
        image = _image(workspace, expected)
        proof["before_sha256"] = digest(image)
        witness = _witness(workspace, plan) if plan else None
        metrics["edit_ms"] = 0
        for index, message in enumerate((prompt, plan.transition) if plan else (prompt,)):
            try:
                turn = session.turn(message)
            except Exception:
                raise _Rejected("session turn unavailable") from None
            _require(isinstance(turn, TurnEvidence), "unobserved turn")
            trace.append(canonical_json(asdict(turn)))
            turns.append(turn)
            _check_turn(turn, turns[0], attempt_id, message, request_ids)
            current = _roots(context)
            _require(roots.items() <= current.items(), "worker roots changed")
            roots = current
            _require(_image(workspace, expected) == image, "unauthorized workspace change")
            if plan and index == 0:
                match = next((t for t in turn.tools if (t.path, t.line, t.text) ==
                              (plan.witness_path, plan.witness_line, witness)), None)
                _require(match is not None, "original caller read unverified")
                proof["witness_request_id"] = match.request_id
                start = time.monotonic_ns()
                _install(workspace, roots[workspace], plan)
                _require(_roots(context) == roots, "worker roots changed at edit")
                expected = plan.after_sha256
                after = _image(workspace, expected)
                for name, info in after.items():
                    unchanged = plan.before_sha256.get(name) == expected[name]
                    mode = image[name]["mode"] if unchanged else 0o600
                    _require(info["mode"] == mode, "unexpected file mode during edit")
                image = after
                # Retain this fact even if turn two fails. The controller's
                # authorized edit is distinct from a later worker mutation.
                proof.update(edit_verified=True, after_sha256=digest(image))
                metrics["edit_ms"] = (time.monotonic_ns() - start) // 1_000_000
        _require(_text(turns[-1].final_message), "missing terminal answer")
        proof.update(verified=True, after_sha256=digest(image))
        tools = [tool for item in turns for tool in item.tools]
        metrics.update(
            input_tokens=sum(t.input_tokens for t in turns),
            output_tokens=sum(t.output_tokens for t in turns),
            duration_ms=sum(t.duration_ms for t in turns),
            tool_calls=len(tools), tool_errors=sum(t.error is not None for t in tools),
            followups=max(0, len(tools) - 1),
        )
    except _Rejected as exc:
        error = str(exc)
    except (OSError, WorkspaceError, ValueError, TypeError, AttributeError):
        error = "caller evidence or fixture unavailable"
    raw = b"".join(trace).decode("utf-8")
    proof.update(turns=len(trace), trace_sha256=_sha(raw))
    return Observation({
        "caller_transition": proof,
        "terminal_complete": error is None,
        "terminal_event": {"type": "turn.completed" if error is None else "turn.failed"},
        "reason": error,
        "final_message": turns[-1].final_message if error is None else None,
    }, raw, metrics)
