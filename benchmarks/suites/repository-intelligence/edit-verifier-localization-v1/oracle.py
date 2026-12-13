"""Independent localization oracle for the frozen migration cases.

This command owns no agent execution, repository indexing, or test runner.
It compares declared locations with source-audited case truth only.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
CASES = DATA["cases"]
FIELDS = {"first_edit_target", "verification_target"}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _nonfinite(value: str) -> None:
    raise ValueError("non-finite JSON value: " + value)


def healthcheck(case_id: str, workspace: Path) -> list[str]:
    """Require the entire closed case, including negative-evidence scope."""
    case = CASES[case_id]
    root = workspace.resolve()
    case_root = root / case["case_root"]
    try:
        if case_root.resolve(strict=True) != case_root:
            return [case["case_root"]]
    except (OSError, RuntimeError):
        return [case["case_root"]]
    failures: list[str] = []
    for relative in case["fixture_paths"]:
        path = root / relative
        try:
            if path.resolve(strict=True) != path or not path.is_file():
                failures.append(relative)
            elif hashlib.sha256(path.read_bytes()).hexdigest() != DATA["fixtures"][relative]["sha256"]:
                failures.append(relative)
        except (OSError, RuntimeError):
            failures.append(relative)
    # A null verifier needs a complete inventory. Path.rglob can silently
    # skip unreadable directories, and directory symlinks are extra entries.
    expected = set(case["fixture_paths"])
    pending = [case_root]
    while pending:
        directory = pending.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    path = directory / entry.name
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(path)
                    elif (relative := path.relative_to(root).as_posix()) not in expected:
                        failures.append(relative)
        except OSError:
            failures.append(directory.relative_to(root).as_posix())
    return sorted(set(failures))


def _location(value: object, *, nullable: bool) -> str | None:
    if value is None and nullable:
        return None
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("location must be a nonempty repository-relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or path == PurePosixPath("."):
        raise ValueError("location must remain inside the repository")
    return path.as_posix()


def grade_answer(case_id: str, message: object) -> dict[str, Any]:
    """Keep malformed answers separate from demonstrated wrong locations."""
    actual = None
    answer_shape = "unscorable"
    compliant = False
    reason = "answer is not one complete JSON object with the declared fields"
    try:
        if not isinstance(message, str):
            raise ValueError("missing final answer")
        text = message.strip()
        fenced = text.startswith("```json\n") and text.endswith("\n```") and text.count("```") == 2
        if fenced:
            text = text[len("```json\n"):-len("\n```")]
        value = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_nonfinite)
        if not isinstance(value, dict) or set(value) != FIELDS:
            raise ValueError("incorrect answer fields")
        actual = {
            "first_edit_target": _location(value["first_edit_target"], nullable=False),
            "verification_target": _location(value["verification_target"], nullable=True),
        }
        answer_shape = "single-json-fence" if fenced else "bare-json-object"
        compliant = not fenced
    except (ValueError, TypeError):
        pass
    expected = CASES[case_id]["expected"]
    gradeable = actual is not None
    edit_correct = actual["first_edit_target"] == expected["first_edit_target"] if gradeable else None
    verification_correct = actual["verification_target"] == expected["verification_target"] if gradeable else None
    success = bool(edit_correct and verification_correct) if gradeable else None
    if gradeable:
        reason = "both frozen locations match" if success else "one or both declared locations differ from the frozen case"
    semantics = {
        "answer_shape": answer_shape,
        "format_compliant": compliant,
        "semantic_gradeable": gradeable,
        "semantic_success": success,
        "semantic_status": (
            "CORRECT" if success else "INCORRECT"
        ) if gradeable else "UNSCORABLE",
        "normalized_actual": actual,
    }
    return {
        "schema": "evalshot-structured-semantic-oracle.v1",
        "passed": success is True,
        "reason": reason,
        "expected": expected,
        **semantics,
        "rubric": {
            **semantics,
            "first_edit_localization_correct": edit_correct,
            "related_verification_localization_correct": verification_correct,
            "actual": actual,
            "expected": expected,
            "verification_relationship": CASES[case_id]["verification_relationship"],
            "claim_scope": "proposed-file-localization-only",
            "actual_edit_observed": False,
            "test_adequacy_established": False,
        },
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or args[0] not in {"health", "grade"} or args[1] not in CASES:
        print("usage: oracle.py {health|grade} CASE", file=sys.stderr)
        return 2
    if failures := healthcheck(args[1], Path.cwd()):
        print("frozen case mismatch: " + ", ".join(failures), file=sys.stderr)
        return 2
    if args[0] == "health":
        return 0
    try:
        observation = json.loads(Path(os.environ["BENCHMARK_OBSERVATION_PATH"]).read_text(encoding="utf-8"))
        message = observation["payload"].get("final_message")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print("observation envelope is unavailable", file=sys.stderr)
        return 2
    result = grade_answer(args[1], message)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
