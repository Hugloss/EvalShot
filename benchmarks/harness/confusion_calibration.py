"""Blinded reviewer calibration tooling for agent confusion (AC01).

Builds reviewer packets from verified result bundles and scores
two-reviewer agreement on signal episodes. This module never
fabricates verdicts: packets hide treatment (condition/subject),
agent and semantic outcome, and agreement is computed only from
strictly validated adjudication records (see
``agent_confusion.validate_adjudications``).

Calibration agreement on a bounded sample is a gate before any
metric threshold is frozen; it does not itself establish a confusion
rate.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

from .agent_confusion import (
    CATEGORIES,
    RUBRIC_VERSION,
    AgentConfusionError,
    build_agent_confusion_report,
    check_episode,
    validate_adjudications,
)

SCHEMA = "evalshot.agent-confusion-calibration.v2"
SCORE_SCHEMA = "evalshot.agent-confusion-calibration-score.v2"
DEFAULT_REVIEWERS = ("reviewer-1", "reviewer-2")

# Fields deliberately withheld from reviewer packets: treatment,
# agent and outcome must not influence a blinded verdict.
HIDDEN_FIELDS = (
    "condition_id",
    "subject_id",
    "agent_id",
    "semantic_success",
    "trace_sha256",
    "status",
    "reason",
)


def _select_episodes(report: dict[str, Any], max_episodes: int) -> list[dict[str, Any]]:
    """Deterministically select signal episodes, round-robin by category."""
    by_category: dict[str, list[dict[str, Any]]] = {
        category: [] for category in CATEGORIES
    }
    for trial in report["trials"]:
        for entry in trial["categories"]:
            if entry["status"] == "signal_observed":
                # Only expose review coordinates. Post-subject counts and
                # candidate metadata could identify the treatment arm.
                by_category[entry["category"]].append(
                    {
                        "episode": entry["episode"],
                        "evidence_ordinals": entry["evidence_ordinals"],
                    }
                )
    for episodes in by_category.values():
        episodes.sort(key=lambda item: item["episode"]["trial_id"])
    selected: list[dict[str, Any]] = []
    index = 0
    while len(selected) < max_episodes:
        progressed = False
        for category in CATEGORIES:
            if index < len(by_category[category]):
                selected.append(by_category[category][index])
                progressed = True
                if len(selected) >= max_episodes:
                    break
        if not progressed:
            break
        index += 1
    return selected


def _valid_reviewers(reviewers: object) -> bool:
    return (
        isinstance(reviewers, (tuple, list))
        and len(reviewers) == 2
        and all(isinstance(r, str) and r and r.strip() == r for r in reviewers)
        and reviewers[0] != reviewers[1]
    )


def build_calibration_packets(
    results_root: Path,
    *,
    max_episodes: int = 12,
    reviewers: tuple[str, ...] = DEFAULT_REVIEWERS,
) -> dict[str, Any]:
    """Build blinded packets: identical episodes, reviewer-specific order."""
    if not results_root.is_dir():
        raise AgentConfusionError(f"results directory is missing: {results_root}")
    if max_episodes < 1:
        raise AgentConfusionError("max_episodes must be at least 1")
    if not _valid_reviewers(reviewers):
        raise AgentConfusionError("calibration requires exactly two distinct reviewers")
    report = build_agent_confusion_report(results_root)
    episodes = _select_episodes(report, max_episodes)
    packets: dict[str, list[dict[str, Any]]] = {}
    for position, reviewer in enumerate(reviewers):
        ordered = episodes if position % 2 == 0 else list(reversed(episodes))
        packets[reviewer] = [deepcopy(episode) for episode in ordered]
    return {
        "schema": SCHEMA,
        "rubric_version": RUBRIC_VERSION,
        "authority": {
            "derived_only": True,
            "source": "verified-result-bundles",
            "trace_diagnostics_schema": report["authority"]["trace_diagnostics_schema"],
        },
        "blinding": {
            "hidden_fields": list(HIDDEN_FIELDS),
            "note": (
                "Packets hide treatment, agent and outcome. Reviewers "
                "adjudicate the same episodes independently; order is "
                "reversed per reviewer to avoid copying sequence."
            ),
        },
        "reviewers": list(reviewers),
        "episodes": len(episodes),
        "packets": packets,
    }


def score_calibration(
    packets: dict[str, Any], adjudications: list[dict[str, Any]]
) -> dict[str, Any]:
    """Score two-reviewer agreement on the packet episodes."""
    validated = validate_adjudications(adjudications)
    reviewers = packets.get("reviewers")
    packet_sets = packets.get("packets")
    if (
        packets.get("schema") != SCHEMA
        or packets.get("rubric_version") != RUBRIC_VERSION
        or not _valid_reviewers(reviewers)
        or not isinstance(packet_sets, dict)
        or set(packet_sets) != set(reviewers)
    ):
        raise AgentConfusionError(
            "calibration packets must define exactly two reviewers"
        )
    first, second = (packet_sets[reviewer] for reviewer in reviewers)
    if (
        not isinstance(first, list)
        or not isinstance(second, list)
        or len(first) != packets.get("episodes")
        or first != second[::-1]
    ):
        raise AgentConfusionError("reviewers must receive the same complete sample")
    expected = {}
    for item in first:
        episode = item["episode"]
        key = (episode["trial_id"], episode["category"])
        if key in expected:
            raise AgentConfusionError("duplicate calibration episode")
        expected[key] = item
    by_episode: dict[tuple[str, str], dict[str, str]] = {}
    for record in validated:
        key = (record["episode"]["trial_id"], record["episode"]["category"])
        if key not in expected:
            raise AgentConfusionError("adjudication outside the calibration packets")
        check_episode(record, expected[key])
        by_episode.setdefault(key, {})[record["reviewer_id"]] = record["verdict"]
    if set(record["reviewer_id"] for record in validated) - set(reviewers):
        raise AgentConfusionError(
            "adjudications must come from the packet reviewers only"
        )

    def outcome(verdicts: dict[str, str]) -> str:
        values = [verdicts.get(reviewer) for reviewer in reviewers]
        if any(value is None for value in values):
            return "incomplete"
        if any(value == "ambiguous" for value in values):
            return "ambiguous_involved"
        if values[0] == values[1]:
            return (
                "agree_confusion" if values[0] == "confusion" else "agree_not_confusion"
            )
        return "disagree"

    per_episode = []
    for trial_id, category in sorted(expected):
        verdicts = by_episode.get((trial_id, category), {})
        per_episode.append(
            {
                **expected[(trial_id, category)],
                "verdicts": {
                    reviewer: verdicts.get(reviewer) for reviewer in reviewers
                },
                "outcome": outcome(verdicts),
            }
        )
    overall = Counter(item["outcome"] for item in per_episode)
    per_category: dict[str, Any] = {}
    for category in CATEGORIES:
        rows = [item for item in per_episode if item["episode"]["category"] == category]
        if rows:
            per_category[category] = dict(
                sorted(Counter(item["outcome"] for item in rows).items())
            )
    return {
        "schema": SCORE_SCHEMA,
        "episodes": len(per_episode),
        "complete": bool(per_episode) and not overall.get("incomplete", 0),
        "overall": dict(sorted(overall.items())),
        "per_category": per_category,
        "per_episode": per_episode,
        "interpretation": (
            "agreement only; no confusion rate or threshold is established "
            "by calibration scoring"
        ),
    }


def build_calibration(
    results_root: Path,
    adjudications: list[dict[str, Any]] | None = None,
    *,
    max_episodes: int = 12,
    reviewers: tuple[str, ...] = DEFAULT_REVIEWERS,
) -> dict[str, Any]:
    packets = build_calibration_packets(
        results_root, max_episodes=max_episodes, reviewers=reviewers
    )
    if adjudications is not None:
        packets["agreement"] = score_calibration(packets, adjudications)
    return packets
