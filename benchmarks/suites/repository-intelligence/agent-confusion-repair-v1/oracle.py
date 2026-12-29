"""Static receipt repair check. Never import or execute a candidate module."""

import ast
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

CASE = json.loads(Path(__file__).with_name("cases.json").read_bytes())
MAX_SOURCE = 128 * 1024


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def grade(message, root):
    try:
        answer = json.loads(message, object_pairs_hook=unique)
    except (TypeError, ValueError, RecursionError):
        answer = None
    expected = CASE["answer"]
    gradeable = isinstance(answer, dict)
    report_ok = gradeable and answer == expected and answer["partial_complete"] is False
    target = root / expected["path"]
    source_hash = None
    syntax_hash = None
    try:
        # Refuse symlinked parents, special files and unbounded input.
        info = target.lstat()
        if (
            target.resolve(strict=True) == target
            and stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1
            and info.st_size <= MAX_SOURCE
        ):
            with target.open("rb") as stream:
                raw = stream.read(MAX_SOURCE + 1)
            if len(raw) == info.st_size:
                source_hash = hashlib.sha256(raw).hexdigest()
                tree = ast.parse(raw.decode("utf-8"))
                syntax_hash = hashlib.sha256(ast.dump(tree).encode()).hexdigest()
    except (
        OSError,
        UnicodeError,
        ValueError,
        SyntaxError,
        RecursionError,
        RuntimeError,
    ):
        pass
    matched = syntax_hash in CASE["accepted_ast_sha256"]
    passed = matched and report_ok
    return {
        "schema": "agents-cookbook-lexigram-oracle.v1",
        "passed": passed,
        "reason": "static repair and report match"
        if passed
        else "repair or report mismatch",
        "rubric": {
            "semantic_gradeable": gradeable,
            "semantic_success": passed if gradeable else None,
            "report_matches": report_ok,
            "candidate_sha256": source_hash,
            "accepted_syntax": matched,
            "functional_verification": "NOT_RUN",
        },
    }


if __name__ == "__main__":
    if sys.argv[1:] == ["health"]:
        raise SystemExit(0 if sys.version_info[:2] == (3, 11) else 2)
    if sys.argv[1:] != ["grade"] or sys.version_info[:2] != (3, 11):
        raise SystemExit(2)
    observation = json.loads(
        Path(os.environ["BENCHMARK_OBSERVATION_PATH"]).read_bytes()
    )
    verdict = grade(observation["payload"].get("final_message"), Path.cwd())
    print(json.dumps(verdict, sort_keys=True))
    raise SystemExit(0 if verdict["passed"] else 1)
