"""Diagnostic score for the reviewed AC04 draft batch (UNDER004, FLOW006).

Generic report projection over verified receipts, reusing
``build_report`` and ``select_scoring_definitions``. Unlike the
headroom-v2 score, this pilot mixes command oracles with an
expected-json oracle, so it does not aggregate answer-shape rubric
fields; those remain visible per receipt in the report diagnostics.
The review digest must match campaign admission. Development batch only: no family qualification, no release authority.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from benchmarks.harness.agent_confusion import build_agent_confusion_report
from benchmarks.harness.oracle_reviews import admitted_review_digest
from benchmarks.harness.report import ReportError, build_report
from benchmarks.harness.selection import (
    SelectionError,
    parse_agent_arguments,
    select_scoring_definitions,
)
from benchmarks.harness.suite import load_suite


def score(
    *,
    suite_root: Path,
    results: Path,
    agents: tuple[str, ...],
    definition_ids: tuple[str, ...] = (),
) -> dict[str, Any]:
    suite = load_suite(suite_root)
    if not agents:
        raise ValueError("select at least one frozen native agent")
    unknown = sorted(set(agents) - set(suite.agents))
    if unknown:
        raise ValueError("unknown benchmark agent(s): " + ", ".join(unknown))
    try:
        selected_rows = select_scoring_definitions(
            suite,
            agents=agents,
            definition_ids=definition_ids,
        )
    except SelectionError as exc:
        raise ValueError(str(exc)) from exc
    selected = {str(row["definition_id"]) for row in selected_rows}
    review_digest = admitted_review_digest(suite)
    if not review_digest:
        raise ReportError("pilot campaign does not bind the approved case reviews")
    confusion = build_agent_confusion_report(results, selected_definitions=selected)
    report = build_report(
        suite=suite,
        results_root=results,
        expected_review_digest=review_digest,
        expected_receipt_digests={
            row["trial_id"]: row["receipt_sha256"] for row in confusion["trials"]
        },
        selected_definitions=selected,
        require_complete=True,
        selection={
            "tasks": [],
            "agents": sorted(agents),
            "subjects": [],
            "condition": None,
            "bare_control_included": True,
        },
    )
    return {
        "schema": "evalshot.agent-confusion-draft-report.v1",
        "agent_confusion": confusion,
        "diagnostic_only": True,
        "oracle_review_sha256": review_digest,
        "selection": {
            "agents": sorted(agents),
            "definition_count": len(selected),
            "definition_ids": sorted(selected),
        },
        "expected_trials": report["expected_trials"],
        "observed_trials": report["observed_trials"],
        "status_counts": report["status_counts"],
        "campaign_qualification": report["campaign_qualification"],
        "conditions": report["conditions"],
        "paired_assistance_summary": report["paired_assistance_summary"],
        "paired_assistance_usage_summary": report.get(
            "paired_assistance_usage_summary", []
        ),
        "paired_assistance_exclusions": report["paired_assistance_exclusions"],
        "task_assistance_evidence": report.get("task_assistance_evidence", []),
        "subject_adoption": report["subject_adoption"],
        "agent_profiles": report["agent_profiles"],
        "diagnostics": report["diagnostics"],
        "authority": {
            "release_authority": False,
            "frozen": True,
            "overall_winner": None,
            "comparison": "within-agent paired diagnostic only",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--agent", action="append", required=True)
    parser.add_argument("--definition-id", action="append", default=[])
    args = parser.parse_args()
    try:
        agents = parse_agent_arguments(args.agent)
        payload = score(
            suite_root=Path(__file__).resolve().parent,
            results=args.results,
            agents=agents,
            definition_ids=tuple(args.definition_id),
        )
    except (SelectionError, ValueError, ReportError) as exc:
        parser.exit(2, f"ERROR: {exc}\n")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=f".{args.output.name}.",
        dir=args.output.parent,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, args.output)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
