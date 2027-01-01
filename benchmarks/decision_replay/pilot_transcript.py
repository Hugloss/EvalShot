"""Re-score a separately pinned exploratory pilot transcript without model calls."""

import argparse
from hashlib import sha256
from pathlib import Path
import sys

from benchmarks.harness.identity import canonical_json
from benchmarks.harness.native_observation_economics import strict_json

from .exploratory import exploratory_report
from .factorial import analysis_digest
from .pilot import PLAN, REPEATS, cases, schedule
from .pilot_analysis import GROUPS


def read_records(path, expected_sha256):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("transcript differs from independently retained input")
    records = strict_json(raw)
    if type(records) is not list:
        raise ValueError("expected an ordered transcript")
    return records


def readback(path, expected_sha256):
    report = exploratory_report(schedule(), cases(), GROUPS, REPEATS, read_records(path, expected_sha256))
    return {**report, "transcript_sha256": expected_sha256, "plan_sha256": PLAN,
            "analysis_sha256": analysis_digest(PLAN, GROUPS)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    sys.stdout.buffer.write(canonical_json(readback(args.records, args.sha256)))
