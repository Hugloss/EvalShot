"""Offline pilot plan, execution inspection and independently pinned replay."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.receipt import ReceiptExistsError, write_receipt

from .execution import inspect_execution, read_pinned
from .protocol import plan
from .score import report, score


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("plan", help="Print frozen assignments without launching trials")
    actions.add_parser("examples", help="Classify the synthetic positive and negative controls")
    inspect = actions.add_parser("inspect", help="Check an execution receipt without grading it")
    inspect.add_argument("--execution", type=Path, required=True)
    inspect.add_argument("--sha256", required=True)
    batch = actions.add_parser(
        "report", help="Recompute a pinned offline cohort including missing slots"
    )
    batch.add_argument("--manifest", type=Path, required=True)
    batch.add_argument("--sha256", required=True)
    batch.add_argument("--output", type=Path, required=True)
    replay = actions.add_parser("replay", help="Replay one offline control into a new receipt")
    replay.add_argument("--trial-id", required=True)
    replay.add_argument("--observer", type=Path, required=True)
    replay.add_argument("--observer-sha256", required=True)
    replay.add_argument("--execution", type=Path, required=True)
    replay.add_argument("--output", type=Path, required=True)
    options = parser.parse_args(args)
    try:
        if options.action == "plan":
            result = plan()
        elif options.action == "examples":
            from .examples import examples

            result = examples()
        elif options.action == "inspect":
            result = inspect_execution(read_pinned(options.execution, options.sha256))
        elif options.action == "report":
            manifest = read_pinned(options.manifest, options.sha256, 16 * 1024 * 1024)
            result = report(manifest["records"])
        else:
            observer = read_pinned(options.observer, options.observer_sha256, 4 * 1024 * 1024)
            execution = read_pinned(options.execution, observer["execution_sha256"])
            result = score(options.trial_id, execution, observer)
        if options.action in ("replay", "report"):
            options.output.mkdir(mode=0o700, exist_ok=False)
            write_receipt(options.output, result)
            result = {
                "status": result.get("status", "REPLAYED"),
                "result_sha256": digest(result),
                "evidence_level": result["evidence_level"],
            }
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
        OverflowError,
        ReceiptExistsError,
    ):
        print("Unverified input, unavailable receipt or occupied destination.", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(canonical_json(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
