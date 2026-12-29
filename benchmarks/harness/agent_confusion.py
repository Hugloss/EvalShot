"""Agent-confusion derived report (AC01, rubric v3, model-free).

Builds ``evalshot.agent-confusion.v3`` from verified result bundles by
reusing :func:`iter_trace_trials` and the single semantic gate in
``report._semantic_success``. This module classifies no hidden reasoning
and scores no Hashmarks claim: it emits *signals* for the categories the
existing owners can observe, leaves unsupported categories
explicitly ``not_adjudicated``, and confirms a confusion event only when
two distinct blinded reviewers adjudicate the same episode.

Missing, malformed, unfinished, unsupported or opaque traces yield
``unknown`` for trace-dependent categories, never zero or a failure.
There is deliberately no composite score.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from benchmarks.tool_routing import NATIVE_READ, NATIVE_SEARCH

from .availability_study import inspect_native_trace, inspect_opencode_export
from .identity import TRIAL_OUTCOME_CONTRACT, digest
from .report import (
    ReportError,
    _check_localization_grades,
    _pair_input_id,
    _native_semantic_success,
    repository_location_outcome_topology,
)
from .trace_diagnostics import (
    TRACE_SCHEMA,
    _native_call_signature,
    iter_trace_trials,
    repeated_native_calls,
)

SCHEMA = "evalshot.agent-confusion.v3"
RUBRIC_VERSION = "confusion-rubric-v3"
ADJUDICATION_SCHEMA = "evalshot.agent-confusion-adjudication.v3"

# Fixed category order from issue #111. Do not reorder without a rubric
# revision; reports key every category by this list.
CATEGORIES: tuple[str, ...] = (
    "wrong_entity",
    "wrong_owner",
    "wrong_execution_flow",
    "wrong_canonical_state",
    "redundant_or_duplicate_implementation",
    "unnecessary_abstraction",
    "unrelated_change_scope",
    "missed_dependencies",
    "redundant_exploration",
    "explicitly_corrected_false_hypothesis",
    "wrong_verification_target",
    "unsupported_completion",
)

# Only these categories have a navigation fallback outside the graded fields.
_NAVIGATION_CATEGORIES = frozenset({"redundant_exploration", "missed_dependencies"})

# Why each non-signal category cannot be auto-classified yet. Kept in the
# report so a missing join is visible instead of silently scored as zero.
_NOT_ADJUDICATED_REASON: dict[str, str] = {
    "wrong_entity": "requires structured final-answer vs oracle-expected join",
    "wrong_owner": "requires structured final-answer vs oracle-expected join",
    "wrong_execution_flow": "requires oracle flow expectation plus answer join",
    "wrong_canonical_state": "requires final-answer state claim vs oracle expectation",
    "redundant_or_duplicate_implementation": "requires candidate patch evidence",
    "unnecessary_abstraction": "requires candidate patch evidence",
    "unrelated_change_scope": "requires candidate patch changed_paths vs allowed scope",
    "explicitly_corrected_false_hypothesis": "requires protected assistant text-part projection",
    "wrong_verification_target": "requires answer vs oracle verification-target join",
    "unsupported_completion": "requires answer vs evidence join",
}

_ADJUDICATION_VERDICTS = frozenset({"confusion", "not_confusion", "ambiguous"})


class AgentConfusionError(ValueError):
    pass


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise AgentConfusionError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_nonfinite(value: str) -> Any:
    raise AgentConfusionError(f"non-finite JSON number: {value}")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_adjudications(records: object) -> list[dict[str, Any]]:
    """Validate reviewer adjudication records strictly.

    Mirrors the strictness of oracle review evidence: unique JSON keys
    (enforced at load time), no non-finite numbers, exact schema,
    blinded reviews only, and at most one verdict per reviewer per
    episode/category.
    """
    if not isinstance(records, list):
        raise AgentConfusionError("adjudications must be a JSON array")
    seen: set[tuple[str, str, str]] = set()
    validated: list[dict[str, Any]] = []
    for record in records:
        if not isinstance(record, dict):
            raise AgentConfusionError("adjudication record must be an object")
        if set(record) != {
            "schema",
            "episode",
            "reviewer_id",
            "blinded",
            "verdict",
            "evidence_ordinals",
        }:
            raise AgentConfusionError("unexpected or missing adjudication field")
        if record.get("schema") != ADJUDICATION_SCHEMA:
            raise AgentConfusionError(
                f"adjudication schema must be {ADJUDICATION_SCHEMA}"
            )
        episode = record.get("episode")
        if not isinstance(episode, dict):
            raise AgentConfusionError("adjudication episode must be an object")
        trial_id = episode.get("trial_id")
        category = episode.get("category")
        first = episode.get("first_ordinal")
        last = episode.get("last_ordinal")
        if set(episode) != {
            "trial_id",
            "category",
            "first_ordinal",
            "last_ordinal",
            "basis",
            "episode_id",
        }:
            raise AgentConfusionError("episode must contain the exact packet identity")
        if episode["basis"] not in ("tool-call", "final-answer"):
            raise AgentConfusionError("invalid episode basis")
        episode_id = episode["episode_id"]
        if (
            not isinstance(episode_id, str)
            or len(episode_id) != 64
            or any(c not in "0123456789abcdef" for c in episode_id)
        ):
            raise AgentConfusionError("invalid episode_id")
        if not isinstance(trial_id, str) or not trial_id.strip():
            raise AgentConfusionError("adjudication episode trial_id is required")
        if category not in CATEGORIES:
            raise AgentConfusionError(f"unknown confusion category: {category!r}")
        if not _is_int(first) or not _is_int(last) or first < 1 or last < first:
            raise AgentConfusionError(
                "adjudication episode ordinals must be integers with 1 <= first <= last"
            )
        reviewer = record.get("reviewer_id")
        if (
            not isinstance(reviewer, str)
            or not reviewer
            or reviewer.strip() != reviewer
        ):
            raise AgentConfusionError("adjudication reviewer_id is required")
        if record.get("blinded") is not True:
            raise AgentConfusionError("adjudication must be blinded")
        if (
            not isinstance(record.get("verdict"), str)
            or record["verdict"] not in _ADJUDICATION_VERDICTS
        ):
            raise AgentConfusionError(
                f"adjudication verdict must be one of {sorted(_ADJUDICATION_VERDICTS)}"
            )
        evidence = record.get("evidence_ordinals")
        if (
            not isinstance(evidence, list)
            or not evidence
            or not all(_is_int(value) and first <= value <= last for value in evidence)
            or len(set(evidence)) != len(evidence)
            or evidence != sorted(evidence)
        ):
            raise AgentConfusionError(
                "adjudication evidence_ordinals must be a sorted unique list "
                "of integers within the episode ordinals"
            )
        key = (trial_id, category, reviewer)
        if key in seen:
            raise AgentConfusionError(
                f"duplicate adjudication for {trial_id} / {category} / {reviewer}"
            )
        seen.add(key)
        validated.append(record)
    return validated


def load_adjudications(path: Path) -> list[dict[str, Any]]:
    """Load adjudications from a JSON file with strict object parsing."""
    try:
        payload = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_nonfinite,
        )
    except (OSError, ValueError) as exc:
        raise AgentConfusionError(f"cannot load adjudications: {exc}") from exc
    return validate_adjudications(payload)


def _category_entry(
    category: str, *, status: str, evidence: dict[str, Any], **extra: Any
) -> dict[str, Any]:
    return {"category": category, "status": status, "evidence": evidence, **extra}


def _signal_redundant_exploration(row: dict[str, Any]) -> dict[str, Any]:
    efficiency = row.get("search_efficiency")
    if not isinstance(efficiency, dict):
        return _category_entry(
            "redundant_exploration",
            status="unknown",
            evidence={"reason": "search_efficiency unavailable"},
        )
    repeats = efficiency.get("exact_repeat_native_navigation_calls")
    if any(
        call["tool_class"] in (NATIVE_READ, NATIVE_SEARCH)
        and _native_call_signature(call) is None
        for call in row["calls"]
    ):
        return _category_entry(
            "redundant_exploration",
            status="unknown",
            evidence={"reason": "navigation input unavailable"},
        )
    if not _is_int(repeats):
        return _category_entry(
            "redundant_exploration",
            status="unknown",
            evidence={"reason": "exact_repeat_native_navigation_calls unavailable"},
        )
    evidence = {
        "exact_repeat_native_navigation_calls": repeats,
        "post_subject_exact_repeat_native_navigation_calls": efficiency.get(
            "post_subject_exact_repeat_native_navigation_calls"
        ),
        "exact_repeat_signature_observability": efficiency.get(
            "exact_repeat_signature_observability"
        ),
        "guard": (
            "exact input-hash repeats only; a repeat after new evidence may "
            "be legitimate exploration and requires adjudication"
        ),
    }
    return _category_entry(
        "redundant_exploration",
        status="signal_observed" if repeats > 0 else "no_signal_observed",
        evidence=evidence,
        signal_count=repeats,
    )


def _signal_missed_dependencies(row: dict[str, Any]) -> dict[str, Any]:
    action = row.get("evidence_to_action")
    if not isinstance(action, dict):
        return _category_entry(
            "missed_dependencies",
            status="unknown",
            evidence={"reason": "evidence_to_action unavailable"},
        )
    segments = action.get("segments")
    if not isinstance(segments, list):
        return _category_entry(
            "missed_dependencies",
            status="unknown",
            evidence={"reason": "evidence_to_action segments unavailable"},
        )
    if not segments or any(
        segment["state"] in ("followup-unresolved", "shell-only-followup-unknown")
        for segment in segments
    ):
        return _category_entry(
            "missed_dependencies",
            status="unknown",
            evidence={"reason": "no candidate segments or unresolved followup"},
        )
    no_followup = [
        segment
        for segment in segments
        if isinstance(segment, dict)
        and segment.get("state") == "no-observed-native-followup"
    ]
    unresolved = sum(
        segment.get("unresolved_native_navigation_calls", 0)
        for segment in segments
        if isinstance(segment, dict)
        and _is_int(segment.get("unresolved_native_navigation_calls"))
    )
    evidence = {
        "candidate_evidence_segments": action.get("candidate_evidence_segments"),
        "no_observed_native_followup_segments": len(no_followup),
        "unresolved_native_navigation_calls": unresolved,
        "oracle_relative": action.get("oracle_relative"),
        "correctness_joined": action.get("correctness_joined"),
        "guard": (
            "subject-returned candidates only; answering directly from "
            "subject evidence may be legitimate and whether a dependency "
            "was required needs the oracle dependency set"
        ),
    }
    return _category_entry(
        "missed_dependencies",
        status="signal_observed" if no_followup else "no_signal_observed",
        evidence=evidence,
        signal_count=len(no_followup),
    )


# Only project fields for which the frozen oracle reports an independent
# decision. Never infer a decision from arbitrary words in an agent answer.
_LEXIGRAM_FIELDS = {
    "freshness": {
        "wrong_canonical_state": "cached_freshness",
        "wrong_owner": "current_owner",
    },
    "verification": {"wrong_verification_target": "path"},
    "change_impact": {
        "wrong_owner": "changed_path",
        "missed_dependencies": "implementation_impact",
        "wrong_verification_target": "verification_impact",
    },
    "negative_bounds": {"wrong_canonical_state": "unique_owner"},
    "declarations": {"wrong_canonical_state": "winner"},
}


def _answer_fields(receipt: dict[str, Any]) -> dict[str, tuple[str, bool | None]]:
    """Return category -> (field, oracle match) for supported answer contracts."""
    task = receipt["task"]
    oracle = task.get("oracle", {})
    adapter = oracle.get("adapter")
    config = oracle.get("configuration", {})
    grade = receipt["scoring"]["oracle_grade"]
    rubric = grade.get("rubric") or {}
    if adapter == "repository-location-json":
        try:
            _check_localization_grades([receipt])
        except ReportError:
            topology = None
        else:
            topology = repository_location_outcome_topology(receipt)
        known = topology not in (None, "ungradeable")
        return {
            "wrong_owner": (
                "path",
                topology in ("exact", "same-file-wrong-symbol") if known else None,
            ),
            "wrong_entity": (
                "symbol",
                topology in ("exact", "same-symbol-wrong-file") if known else None,
            ),
        }
    if adapter == "expected-json-v2" and task.get("family") in (
        "under004",
        "flow006",
        "verify001",
    ):
        expected = config.get("expected")
        actual = grade.get("actual")
        known = (
            isinstance(expected, dict)
            and expected == grade.get("expected")
            and isinstance(actual, dict)
        )
        if task["family"] == "flow006":
            # Order errors and extra names are grading failures but cannot
            # establish a missed dependency. A missing list is unobservable.
            keys = ("direct_importers", "indirect_importers")
            match = None
            if known and all(
                isinstance(row.get(key), list)
                and all(isinstance(p, str) and p.strip() for p in row[key])
                for row in (expected, actual)
                for key in keys
            ):
                match = all(set(expected[k]) <= set(actual[k]) for k in keys)
            return {
                "missed_dependencies": ("direct_importers+indirect_importers", match)
            }
        category, field = (
            ("wrong_owner", "implementation_path")
            if task["family"] == "under004"
            else ("wrong_verification_target", "path")
        )
        match = None
        if known and all(
            isinstance(row.get(field), str) and row[field].strip()
            for row in (expected, actual)
        ):
            match = actual[field] == expected[field]
        return {category: (field, match)}
    if (
        adapter in ("expected-json", "expected-json-v2")
        and task.get("family") == "code_owners"
    ):
        expected = config.get("expected")
        actual = grade.get("actual")
        fields = {}
        for category, field in (("wrong_owner", "path"), ("wrong_entity", "symbol")):
            match = None
            if (
                isinstance(expected, dict)
                and expected == grade.get("expected")
                and isinstance(actual, dict)
                and field in actual
                and field in expected
                # Null explicitly denotes ambiguous ownership, unlike a missing field.
                and all(
                    (field == "path" and value is None)
                    or (isinstance(value, str) and value.strip())
                    for value in (actual[field], expected[field])
                )
            ):
                match = actual[field] == expected[field]
            fields[category] = field, match
        return fields
    if adapter != "command" or not isinstance(rubric, dict):
        return {}
    if (
        task.get("family") == "edit-verifier-localization"
        and config.get("result_format") == "structured-semantic-v1"
        and rubric.get("claim_scope") == "proposed-file-localization-only"
    ):
        return {
            "wrong_owner": (
                "first_edit_target",
                rubric.get("first_edit_localization_correct"),
            ),
            "wrong_verification_target": (
                "verification_target",
                rubric.get("related_verification_localization_correct"),
            ),
        }
    if config.get("result_format") != "lexigram-v1":
        return {}
    matches = {}
    for category, field in _LEXIGRAM_FIELDS.get(task.get("family"), {}).items():
        correct = rubric.get("correct_fields")
        incorrect = rubric.get("incorrect_fields")
        missing = rubric.get("missing_fields")
        result = None
        if (
            all(isinstance(values, list) for values in (correct, incorrect, missing))
            and field not in missing
            and correct.count(field) + incorrect.count(field) == 1
        ):
            result = field in correct
        matches[category] = field, result
    return matches


def _answer_signals(
    receipt: dict[str, Any], *, joined: bool, success: bool | None
) -> dict[str, dict[str, Any]]:
    """An answer discrepancy nominates a review. It cannot confirm confusion."""
    task = receipt.get("task") or {}
    repository = task.get("repository") or {}
    execution = receipt["execution"]
    grade = receipt.get("scoring", {}).get("oracle_grade")
    if not isinstance(grade, dict):
        return {}
    eligible = (
        joined
        and success is not None
        and grade.get("passed") is success
        and execution.get("outcome_contract") == TRIAL_OUTCOME_CONTRACT
        and receipt.get("backend") != "harbor"
        and grade.get("valid") is True
        and grade.get("passed") is (receipt.get("status") == "PASS")
        and all(
            isinstance(pin, str)
            and len(pin) == 40
            and all(char in "0123456789abcdef" for char in pin)
            for pin in (repository.get("commit"), repository.get("tree"))
        )
        and bool(task.get("oracle", {}).get("identity"))
    )
    signals = {}
    for category, (field, match) in _answer_fields(receipt).items():
        if not eligible or type(match) is not bool or (success and not match):
            signals[category] = _category_entry(
                category,
                status="unknown",
                evidence={
                    "reason": "unverified answer, source or oracle field",
                    "field": field,
                },
            )
            continue
        signals[category] = _category_entry(
            category,
            status="no_signal_observed" if match else "signal_observed",
            evidence={
                "basis": "final-answer",
                "field": field,
                "answer_sha256": hashlib.sha256(
                    execution["agent_answer"].encode()
                ).hexdigest(),
                "task_sha256": digest(task),
                "oracle_sha256": digest(task["oracle"]),
                "repository_commit": repository["commit"],
                "repository_tree": repository["tree"],
            },
            signal_count=int(not match),
        )
    return signals


def _signal_episode(
    row: dict[str, Any],
    category: str,
    receipt_sha256: str,
    *,
    answer: bool = False,
) -> dict[str, Any]:
    """Call ordinals and the single final answer have separate coordinate spaces."""
    basis = "final-answer" if answer else "tool-call"
    if answer:
        ordinals = [1]
    elif category == "redundant_exploration":
        ordinals = [call["ordinal"] for call in repeated_native_calls(row["calls"])]
    else:
        ordinals = [
            segment["source_subject_ordinal"]
            for segment in row["evidence_to_action"]["segments"]
            if segment["state"] == "no-observed-native-followup"
        ]
    identity = {
        "trial_id": row["trial_id"],
        "category": category,
        "basis": basis,
        "first_ordinal": ordinals[0],
        "last_ordinal": ordinals[-1],
        "episode_id": digest(
            {
                "rubric": RUBRIC_VERSION,
                "receipt": receipt_sha256,
                "trace": row["trace_sha256"],
                "category": category,
                "ordinals": ordinals,
                "basis": basis,
            }
        ),
    }
    return {"episode": identity, "evidence_ordinals": ordinals}


def check_episode(record: dict[str, Any], signal: dict[str, Any]) -> None:
    if record["episode"] != signal["episode"] or (
        record["evidence_ordinals"] != signal["evidence_ordinals"]
    ):
        raise AgentConfusionError(
            "adjudication does not match the observed signal episode"
        )


def classify_trial(
    row: dict[str, Any],
    receipt: dict[str, Any],
    receipt_sha256: str,
    trace: dict[str, Any] | str | None,
) -> dict[str, Any]:
    """Classify one trace-diagnostics row without inferring hidden reasoning."""
    execution = receipt["execution"]
    adapter = (receipt.get("condition", {}).get("agent_definition") or {}).get(
        "adapter"
    )
    terminal = execution.get("agent_terminal")
    complete = (
        row["status"] in ("PASS", "FAIL")
        and isinstance(terminal, dict)
        and terminal.get("type") == "turn.completed"
    )
    subject = row["subject_id"] or "none"
    if adapter == "codex" and isinstance(trace, str):
        observation = inspect_native_trace(
            trace, adapter=adapter, subject=subject, terminal_complete=complete
        )
        final = observation["final_answer"]
        telemetry = observation["trace_state"]
    elif adapter == "opencode-native":
        _, final, telemetry = inspect_opencode_export(
            trace, subject=subject, terminal_complete=complete
        )
    else:
        final, telemetry = None, "UNKNOWN"
    observable = telemetry == "COMPLETE_MCP_TELEMETRY"
    joined = observable and final is not None and final == execution.get("agent_answer")
    semantic_success = _native_semantic_success(receipt)
    answers = _answer_signals(receipt, joined=joined, success=semantic_success)
    categories: list[dict[str, Any]] = []
    for category in CATEGORIES:
        if category in answers:
            entry = answers[category]
            if entry["status"] == "signal_observed":
                entry.update(
                    _signal_episode(row, category, receipt_sha256, answer=True)
                )
            categories.append(entry)
        elif category in _NAVIGATION_CATEGORIES:
            if not observable or adapter != "opencode-native":
                categories.append(
                    _category_entry(
                        category,
                        status="unknown",
                        evidence={
                            "reason": "trace not observable",
                            "trace_state": row.get("trace_state"),
                        },
                    )
                )
            elif category == "redundant_exploration":
                categories.append(_signal_redundant_exploration(row))
            else:
                categories.append(_signal_missed_dependencies(row))
            if categories[-1]["status"] == "signal_observed":
                categories[-1].update(_signal_episode(row, category, receipt_sha256))
        elif category == "unsupported_completion":
            # Never auto-score: a PASS without a gradeable oracle outcome
            # is unknown correctness, and "unsupported" needs the answer
            # vs evidence join. Record the gate inputs for reviewers.
            categories.append(
                _category_entry(
                    category,
                    status="unknown" if semantic_success is None else "not_adjudicated",
                    evidence={
                        "semantic_success": semantic_success,
                        "last_assistant_text_present": row.get(
                            "last_assistant_text_present"
                        ),
                        "terminal_failure_cause": row.get("terminal_failure_cause"),
                        "reason": _NOT_ADJUDICATED_REASON[category],
                    },
                )
            )
        else:
            categories.append(
                _category_entry(
                    category,
                    status="not_adjudicated",
                    evidence={"reason": _NOT_ADJUDICATED_REASON[category]},
                )
            )
    return {
        "trial_id": row.get("trial_id"),
        "definition_id": row.get("definition_id"),
        "task_id": row.get("task_id"),
        "agent_id": row.get("agent_id"),
        "subject_id": row.get("subject_id"),
        "condition_id": row.get("condition_id"),
        "replicate_id": row.get("replicate_id"),
        "trace_state": "codex-jsonl"
        if adapter == "codex" and isinstance(trace, str)
        else row.get("trace_state"),
        "native_telemetry": telemetry,
        "answer_joined": joined,
        "pair_input_id": _pair_input_id(receipt)
        if adapter in ("codex", "opencode-native")
        and execution.get("outcome_contract") == TRIAL_OUTCOME_CONTRACT
        else None,
        "trace_sha256": row.get("trace_sha256"),
        "receipt_sha256": receipt_sha256,
        "observable": observable,
        "semantic_success": semantic_success,
        "categories": categories,
    }


def _apply_adjudications(
    trials: list[dict[str, Any]], adjudications: list[dict[str, Any]]
) -> None:
    """Confirm signals only on two distinct blinded reviewer verdicts."""
    by_trial = {trial["trial_id"]: trial for trial in trials}
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for record in adjudications:
        grouped.setdefault(
            (record["episode"]["trial_id"], record["episode"]["category"]), []
        ).append(record)
    for (trial_id, category), records in grouped.items():
        trial = by_trial.get(trial_id)
        if trial is None:
            raise AgentConfusionError(f"adjudication for unknown trial: {trial_id}")
        entry = next(
            (item for item in trial["categories"] if item["category"] == category),
            None,
        )
        if entry is None or entry["status"] != "signal_observed":
            raise AgentConfusionError(
                f"adjudication targets a non-signal episode: {trial_id} / {category} "
                f"(status: {entry['status'] if entry else 'missing'})"
            )
        if len(records) > 2:
            raise AgentConfusionError("at most two reviewers may adjudicate an episode")
        for record in records:
            check_episode(record, entry)
        verdicts = Counter(record["verdict"] for record in records)
        reviewers = {record["reviewer_id"] for record in records}
        entry["adjudication"] = {
            "reviewers": sorted(reviewers),
            "verdicts": dict(sorted(verdicts.items())),
        }
        if len(reviewers) == 1:
            entry["status"] = "single_reviewer"
        elif verdicts["confusion"] == 2:
            entry["status"] = "confirmed"
        elif verdicts["not_confusion"] == 2:
            entry["status"] = "rejected"
        elif verdicts["ambiguous"]:
            entry["status"] = "ambiguous"
        else:
            entry["status"] = "disputed"


def _aggregate(trials: list[dict[str, Any]]) -> dict[str, Any]:
    categories: dict[str, Any] = {}
    for category in CATEGORIES:
        entries = [
            next(item for item in trial["categories"] if item["category"] == category)
            for trial in trials
        ]
        status_counts = Counter(entry["status"] for entry in entries)
        observable_denominator = sum(
            1
            for entry in entries
            if entry["status"]
            in {
                "signal_observed",
                "no_signal_observed",
                "confirmed",
                "disputed",
                "ambiguous",
                "single_reviewer",
                "rejected",
            }
        )
        categories[category] = {
            "observable_denominator": observable_denominator,
            "observable_by_basis": dict(
                sorted(
                    Counter(
                        entry["evidence"].get("basis", "tool-call")
                        for entry in entries
                        if "signal_count" in entry
                    ).items()
                )
            ),
            "unknown_trials": status_counts.get("unknown", 0),
            "not_adjudicated_trials": status_counts.get("not_adjudicated", 0),
            "signal_observed_trials": status_counts.get("signal_observed", 0),
            "confirmed_trials": status_counts.get("confirmed", 0),
            "disputed_trials": status_counts.get("disputed", 0),
            "ambiguous_trials": status_counts.get("ambiguous", 0),
            "single_reviewer_trials": status_counts.get("single_reviewer", 0),
            "rejected_trials": status_counts.get("rejected", 0),
            "no_signal_trials": status_counts.get("no_signal_observed", 0),
            "signal_count_total": None
            if not observable_denominator
            else sum(
                entry.get("signal_count", 0)
                for entry in entries
                if _is_int(entry.get("signal_count"))
            ),
        }
    return categories


def build_agent_confusion_report(
    results_root: Path,
    adjudications: list[dict[str, Any]] | None = None,
    *,
    selected_definitions: set[str] | None = None,
) -> dict[str, Any]:
    """Build the confusion report from verified result bundles.

    Classification uses the same receipt snapshot as the diagnostic row.
    """
    if not results_root.is_dir():
        raise AgentConfusionError(f"results directory is missing: {results_root}")
    trials = [
        classify_trial(*trial)
        for trial in iter_trace_trials(results_root)
        if selected_definitions is None
        or trial[0]["definition_id"] in selected_definitions
    ]
    if selected_definitions is not None and (
        not selected_definitions
        or len(trials) != len(selected_definitions)
        or {t["definition_id"] for t in trials} != selected_definitions
    ):
        raise AgentConfusionError(
            "confusion report requires exactly one trial per selected definition"
        )
    if adjudications is not None:
        _apply_adjudications(trials, validate_adjudications(adjudications))
    return {
        "schema": SCHEMA,
        "rubric_version": RUBRIC_VERSION,
        "authority": {
            "derived_only": True,
            "source": "verified-result-bundles",
            "trace_diagnostics_schema": TRACE_SCHEMA,
            "semantic_gate": "report._semantic_success",
        },
        "scope": {
            "trace_formats": [
                "OpenCode tool calls and joined final answers",
                "Codex JSONL joined final answers only",
            ],
            "composite_score": None,
            "calibration_qualified": False,
            "reviewer_independence": "requires external verification",
            "confirmed_requires": (
                "two distinct blinded reviewer verdicts of 'confusion' "
                "on a signal_observed episode"
            ),
        },
        "trials": trials,
        "categories": _aggregate(trials),
        "summary": {
            "trials": len(trials),
            "trace_states": dict(
                sorted(Counter(t["trace_state"] for t in trials).items())
            ),
            "adjudications_supplied": bool(adjudications),
            "adjudications_sha256": digest(adjudications)
            if adjudications is not None
            else None,
        },
    }


def family_score_main(suite_root: Path) -> int:
    """Expose the reviewed pilot projection for a separate development suite."""
    import argparse
    import os
    import runpy
    import tempfile

    from .selection import SelectionError, parse_agent_arguments

    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--agent", action="append", required=True)
    parser.add_argument("--definition-id", action="append", default=[])
    args = parser.parse_args()
    # Use the repository-owned scorer, never a path from the results or subject.
    pilot = (
        Path(__file__).resolve().parents[1]
        / "suites/repository-intelligence/agent-confusion-pilot-v1/score.py"
    )
    score = runpy.run_path(str(pilot))["score"]
    try:
        payload = score(
            suite_root=suite_root,
            results=args.results,
            agents=parse_agent_arguments(args.agent),
            definition_ids=tuple(args.definition_id),
        )
    except (SelectionError, ValueError, ReportError) as exc:
        parser.exit(2, f"ERROR: {exc}\n")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=args.output.parent, delete=False, mode="w", encoding="utf-8"
    ) as stream:
        try:
            json.dump(payload, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            Path(stream.name).unlink(missing_ok=True)
            raise
    try:
        os.replace(stream.name, args.output)
    finally:
        Path(stream.name).unlink(missing_ok=True)
    return 0
