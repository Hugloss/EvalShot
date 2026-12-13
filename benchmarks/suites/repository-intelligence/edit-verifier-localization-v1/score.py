"""Display oracle localization rubrics alongside the canonical harness report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from benchmarks.harness.report import ReportError, _receipts, build_report
from benchmarks.harness.selection import parse_agent_arguments, select_scoring_definitions
from benchmarks.harness.suite import load_suite


def score(*, suite_root: Path, results: Path, agents: tuple[str, ...], definition_ids: tuple[str, ...] = ()) -> dict[str, Any]:
    suite = load_suite(suite_root)
    definitions = select_scoring_definitions(suite, agents=agents, definition_ids=definition_ids)
    selected = {row["definition_id"] for row in definitions}
    report = build_report(
        suite=suite,
        results_root=results,
        selected_definitions=selected,
        require_complete=False,
    )
    receipts = _receipts(results)
    by_definition = {row["definition_id"]: row for row in receipts}
    rows = []
    for definition in definitions:
        receipt = by_definition.get(definition["definition_id"], {})
        status = receipt.get("status", "UNKNOWN")
        rubric = receipt.get("scoring", {}).get("oracle_grade", {}).get("rubric")
        # Infrastructure or missing execution is not a wrong location. The
        # canonical report still retains its original status and diagnostics.
        eligible = status in {"PASS", "FAIL"}
        if eligible and not isinstance(rubric, dict):
            raise ReportError("completed localization result is missing its oracle rubric")
        rows.append({
            "definition_id": definition["definition_id"],
            "task_id": definition["task_id"],
            "condition_id": definition["condition_id"],
            "replicate_id": definition["replicate_id"],
            "status": status,
            "oracle_rubric": rubric if eligible else None,
        })
    report["localization_outcomes"] = rows
    report["localization_claim"] = {
        "schema": "evalshot-edit-verifier-localization-report.v2",
        "semantic_projection": "structured-semantic-v1",
        "diagnostic_only": True,
        "scope": "proposed-file-localization-only",
        "oracle_rubrics_are_copied_not_regraded": True,
        "ungradeable_answers_are_not_wrong_location_observations": True,
        "test_adequacy_established": False,
        "historical_hashmarks_runs_comparable": False,
        "model_ranking_performed": False,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--agent", action="append", required=True)
    parser.add_argument("--definition-id", action="append", default=[])
    args = parser.parse_args()
    try:
        if args.output.resolve().is_relative_to(args.results.resolve()):
            raise ValueError("derived report must be outside immutable trial results")
        payload = score(
            suite_root=Path(__file__).resolve().parent,
            results=args.results,
            agents=parse_agent_arguments(args.agent),
            definition_ids=tuple(args.definition_id),
        )
    except (ValueError, ReportError) as exc:
        parser.exit(2, f"ERROR: {exc}\n")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
