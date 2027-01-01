"""Reproduce frozen native observation-economics recipes, without model inference.

Run only selected, trusted public Hashmarks source installations. The output is
an owner-only local controller receipt, never a native agent trial receipt.
"""
from __future__ import annotations

import argparse
import os
import tempfile
import time
from pathlib import Path
from typing import Any

from benchmarks.adapters.hashmarks import HashmarksSubject
from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.model import TrialContext
from benchmarks.harness.native_observation_economics import (
    ARMS, CAPTURE_SCHEMA, MAX_PAYLOAD, planned_attempts, process_capture,
    recipe_sha256, report, strict_json, token_counter, validate_recipe,
)
from benchmarks.harness.native_observation_history import verify_history_index
from benchmarks.harness.native_observation_transport import (
    run_cli_sequence, run_mcp_sequence, validate_hashmarks_calls,
)
from benchmarks.harness.receipt import is_complete_receipt, write_receipt
from benchmarks.harness.runtime_authority import HashmarksSourceBinding
from benchmarks.harness.workspace import (
    WorkspaceError, _run_git, diff_snapshots, isolated_environment, materialize_git, snapshot,
)
from scripts.agent_economics.bounded_process import ProcessLimits

LIMITS = ProcessLimits(timeout_seconds=120, max_stdout_bytes=MAX_PAYLOAD, max_stderr_bytes=1_000_000)


def _read_json(path: Path, maximum: int) -> Any:
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("unavailable or oversized input file")
    return strict_json(path.read_bytes())


def _binding(recipe: dict[str, Any], arm: str, launcher_sha: str) -> HashmarksSourceBinding:
    result = HashmarksSourceBinding.from_subject({
        "id": arm, "adapter": "hashmarks",
        "configuration": {"source_binding": {"role": arm, **recipe["subjects"][arm], "executable_sha256": launcher_sha}},
    })
    assert result is not None
    return result


def _attempt(
    *, recipe: dict[str, Any], case: dict[str, Any], replicate: int, arm: str,
    source: Path, installation: Path, binding: HashmarksSourceBinding,
    scratch: Path,
) -> dict[str, Any]:
    row: dict[str, Any] = {"case": case["id"], "replicate": replicate, "arm": arm,
                           "status": "INCOMPLETE", "setup_ms": None, "processes": []}
    try:
        with tempfile.TemporaryDirectory(prefix="native-observation-", dir=scratch) as temporary:
            root = Path(temporary)
            workspace, control = root / "workspace", root / "control"
            control.mkdir()
            materialize_git(source=source, commit=recipe["source"]["commit"], expected_tree=recipe["source"]["tree"], destination=workspace, history="commit-only")
            before = snapshot(workspace)
            environment = isolated_environment(control)
            environment.update(HASHMARKS_BENCH_SOURCE=str(installation), HASHMARKS_NO_UPDATE_CHECK="1")
            context = TrialContext(workspace, control, environment)
            subject = HashmarksSubject(source_binding=binding)
            started = time.monotonic()
            prepared = subject.prepare(context, sync=recipe["cache"] == "warm")
            row["setup_ms"] = round((time.monotonic() - started) * 1000, 3)
            row["setup"] = prepared.payload
            if not prepared.payload.get("available"):
                row["reason"] = "subject-preparation-unavailable"
                return row
            executable = str(installation / ".venv/bin/hashmarks")
            state = control / "hashmarks-state"
            state.mkdir(exist_ok=True)
            calls = case["arms"][arm]
            if case["transport"] == "cli":
                processes = run_cli_sequence(executable=executable, workspace=workspace, state=state,
                                             environment=environment, calls=calls, limits=LIMITS)
            else:
                processes = [run_mcp_sequence(executable=executable, workspace=workspace, state=state,
                                              environment=environment, calls=calls, limits=LIMITS)]
            row["processes"] = [process_capture(p) for p in processes]
            delta = diff_snapshots(before, snapshot(workspace))
            row["workspace_delta"] = delta
            final_head = _run_git(workspace, ("git", "rev-parse", "HEAD")).decode().strip()
            final_tree = _run_git(workspace, ("git", "rev-parse", "HEAD^{tree}")).decode().strip()
            if any(delta.values()) or final_head != recipe["source"]["commit"] or final_tree != recipe["source"]["tree"]:
                row["status"] = "CONTAMINATED"
                row["reason"] = "source workspace changed"
            else:
                subject.verify_binding(context)
                row["status"] = "COMPLETE"
    except (ValueError, OSError, WorkspaceError) as exc:
        # Keep the attempt and any process captures, but not private exception
        # details in the exported summary. No substitute attempt or retry.
        row["reason"] = type(exc).__name__
    return row


def capture_only(
    recipe: dict[str, Any], *, source: Path, installations: dict[str, Path],
    launcher_hashes: dict[str, str], directory: Path,
) -> dict[str, Any]:
    validate_recipe(recipe)
    affinity = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    if len(affinity) != 2:
        raise ValueError("run on exactly two CPU cores (for example taskset -c 0,1)")
    for case in recipe["cases"]:
        for arm in ARMS:
            validate_hashmarks_calls(case["transport"], case["arms"][arm])
    source = source.resolve(strict=True)
    installations = {arm: path.resolve(strict=True) for arm, path in installations.items()}
    directory = directory.resolve()
    if any(directory.is_relative_to(path) for path in (source, *installations.values(), Path(__file__).resolve().parents[1])):
        raise ValueError("capture directory must be outside all selected repositories")
    if len(set(installations.values())) != 2:
        raise ValueError("baseline and candidate require distinct installations")
    bindings = {arm: _binding(recipe, arm, launcher_hashes[arm]) for arm in ARMS}
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    cases = {case["id"]: case for case in recipe["cases"]}
    rows = []
    for index, (case_id, replicate, arm) in enumerate(planned_attempts(recipe)):
        row = _attempt(recipe=recipe, case=cases[case_id], replicate=replicate, arm=arm,
                       source=source, installation=installations[arm], binding=bindings[arm], scratch=directory)
        rows.append(row)
        write_receipt(directory / f"attempt-{index:04d}", row)
    capture = {"schema": CAPTURE_SCHEMA, "recipe_sha256": recipe_sha256(recipe), "affinity": affinity,
               "runtime_bindings": {arm: {"commit": b.commit, "tree": b.tree, "executable_sha256": b.executable_sha256} for arm, b in bindings.items()},
               "attempts": rows}
    write_receipt(directory, capture)
    return capture


def execute(
    recipe: dict[str, Any], *, source: Path, installations: dict[str, Path],
    launcher_hashes: dict[str, str], directory: Path,
) -> dict[str, Any]:
    validate_recipe(recipe)
    count = token_counter(recipe)
    capture = capture_only(recipe, source=source, installations=installations,
                           launcher_hashes=launcher_hashes, directory=directory)
    return report(recipe, capture, count)


def readback(recipe: dict[str, Any], directory: Path) -> dict[str, Any]:
    validate_recipe(recipe)
    # Read a bounded regular file before invoking the shared receipt verifier.
    # This remains a controller receipt, not independent host attestation.
    population = len(planned_attempts(recipe))
    capture = _read_json(directory / "result.json", min(256_000_000, population * LIMITS.max_stdout_bytes * 32))
    if not is_complete_receipt(directory):
        raise ValueError("incomplete or altered controller capture")
    if len(capture["attempts"]) != population:
        raise ValueError("capture differs from planned population")
    for index, row in enumerate(capture["attempts"]):
        attempt_dir = directory / f"attempt-{index:04d}"
        if _read_json(attempt_dir / "result.json", 256_000_000) != row or not is_complete_receipt(attempt_dir):
            raise ValueError("incomplete or altered per-attempt receipt")
    return report(recipe, capture, token_counter(recipe))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("run", "capture", "readback"):
        child = commands.add_parser(command)
        child.add_argument("--recipe", type=Path, required=True)
        child.add_argument("--capture", type=Path, required=True)
        if command in ("run", "capture"):
            child.add_argument("--source", type=Path, required=True)
            for arm in ARMS:
                child.add_argument(f"--{arm}-source", type=Path, required=True)
                child.add_argument(f"--{arm}-launcher-sha256", required=True)
    history = commands.add_parser("verify-history")
    history.add_argument("--index", type=Path, required=True)
    history.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "verify-history":
            verified = verify_history_index(_read_json(args.index, 1_048_576), args.source)
            print(canonical(verified).decode("utf-8"))
            return 0 if verified["all_matched"] else 2
        recipe = validate_recipe(_read_json(args.recipe, 1_048_576))
        if args.command in ("run", "capture"):
            runner = execute if args.command == "run" else capture_only
            result = runner(recipe, source=args.source,
                             installations={arm: getattr(args, f"{arm}_source") for arm in ARMS},
                             launcher_hashes={arm: getattr(args, f"{arm}_launcher_sha256") for arm in ARMS},
                             directory=args.capture)
        else:
            result = readback(recipe, args.capture)
        if args.command == "capture":
            # Never stream raw controller traces or claim any graded result here.
            print(canonical({"status": "CAPTURED", "recipe_sha256": result["recipe_sha256"],
                             "attempts": len(result["attempts"]), "graded": False}).decode("utf-8"))
            return 0
        print(canonical(result).decode("utf-8"))
        return 0 if all(pair["qualified"] for pair in result["pairs"]) else 2
    except (ValueError, OSError, KeyError, TypeError, ImportError, WorkspaceError) as exc:
        print(canonical({"status": "INCOMPLETE", "reason": type(exc).__name__}).decode("utf-8"))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
