"""Plan and read the public decision pilot. Never launch a participant."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from benchmarks.harness.identity import canonical_json
from benchmarks.harness.suite import load_suite

from .factorial import analysis_digest, factorial_report
from .packets import verify_replay, write_replay
from .pilot import PLAN, REPEATS, REPOS, REVIEW, cases, schedule

GROUPS = {key: REPOS[key[0]][0] for key in REVIEW}


def _verify_pilot(suite, pin):
    slots = verify_replay(suite, cases(), expected_digest=pin)
    if [(s.packet, s.replicate_id) for s in slots] != [(s.packet, s.replicate_id) for s in schedule()]:
        raise ValueError("expected reviewed prompts, order and repeats")
    return slots


def freeze(root, *, model, repository, timeout_seconds):
    """Bind the reviewed design to an operator-selected model and inert workspace."""
    pin = write_replay(root, cases(), model=model, repository=repository,
                       replicate_ids=REPEATS, timeout_seconds=timeout_seconds)
    return _design(_verify_pilot(load_suite(root), pin), pin)


def _design(slots, pin):
    lengths = {(s.packet.case_id, s.packet.cell): len(s.packet.prompt.encode()) for s in slots}
    order = [s.definition_id for s in slots]
    return {
        "scope": "plan only", "model_calls": 0, "plan_sha256": pin,
        "analysis_sha256": analysis_digest(pin, GROUPS), "repositories": GROUPS,
        "scheduled": len(order), "order_sha256": sha256(canonical_json(order)).hexdigest(),
        "packet_bytes": {k: {c: lengths[k, c] for c in "ABCD"} for k in GROUPS},
    }


def readback(root, results, *, plan, analysis):
    suite = load_suite(root)
    _verify_pilot(suite, plan)
    return factorial_report(suite, cases(), repositories=GROUPS, expected_digest=plan,
                            expected_analysis=analysis, results_root=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("design")
    prepare = commands.add_parser("freeze")
    prepare.add_argument("--suite", type=Path, required=True)
    prepare.add_argument("--settings", type=Path, required=True)
    check = commands.add_parser("readback")
    check.add_argument("--suite", type=Path, required=True)
    check.add_argument("--results", type=Path, required=True)
    check.add_argument("--plan", required=True)
    check.add_argument("--analysis", required=True)
    args = parser.parse_args()
    if args.command == "design":
        report = _design(schedule(), PLAN)
    elif args.command == "freeze":
        settings = json.loads(args.settings.read_bytes())
        report = freeze(args.suite, **settings)
    else:
        report = readback(args.suite, args.results, plan=args.plan, analysis=args.analysis)
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
