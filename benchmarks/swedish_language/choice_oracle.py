"""Independent structured command oracle for SWLANG001DEV001 only."""

import json
import os
from pathlib import Path
import sys

if __name__ == "__main__" and not __package__:
    # The command runs under -I -S from the trial workspace. Import only
    # from this evaluator's source tree and the isolated standard library.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from benchmarks.harness.identity import digest
from benchmarks.linguistic_meaning import compare, score as ling
from benchmarks.swedish_language import development as dev


def _expected(case_id: str, arm: str) -> str | None:
    if arm not in ling.ARMS:
        raise ValueError("invalid presentation")
    for row in dev._cases():
        if digest(row["id"]) == case_id:
            gold = row["gold_choice"]
            return gold if arm == "original" else ling._swapped(gold)
    raise ValueError("unknown choice task")


def decision(case_id: str, arm: str, answer: str) -> dict:
    """Resolve the public key independently of any host or model observations."""
    gold = _expected(case_id, arm)
    if type(answer) is not str:
        raise ValueError("missing assistant text")
    value = answer.strip()
    gradeable = value in ("a", "b", "null")
    choice = None if value == "null" else value
    success = (choice == gold) if gradeable else None
    status = "CORRECT" if success else "INCORRECT" if gradeable else "UNSCORABLE"
    return {
        "schema": "evalshot-structured-semantic-oracle.v1",
        "passed": success is True, "reason": status,
        "answer_shape": "choice" if gradeable else "unscorable",
        "format_compliant": gradeable, "semantic_gradeable": gradeable,
        "semantic_success": success, "semantic_status": status,
        "normalized_actual": {"choice_id": choice} if gradeable else None,
        "rubric": {"suite": dev.SUITE, "source_sha256": dev.SOURCE_SHA256,
                   "blindness": "PUBLIC_NONBLIND", "campaign_qualification": "UNQUALIFIED"},
    }


def run(argv: list[str]) -> int:
    try:
        mode, case_id, arm = argv
        if mode == "health":
            _expected(case_id, arm)
            return 0
        if mode != "grade":
            return 2
        path = Path(os.environ["BENCHMARK_OBSERVATION_PATH"])
        if path.is_symlink() or not path.is_file():
            return 2
        # Allow room for the JSON envelope and escaping of the 2 MiB response.
        limit = 16 * 1024 * 1024
        with path.open("rb") as stream:
            observed = compare._strict_object(stream.read(limit + 1), limit=limit)
        result = decision(case_id, arm, observed["payload"]["final_message"])
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
