"""Task-bound independent oracle review evidence for held-out campaigns."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .identity import digest

if TYPE_CHECKING:
    from .suite import SuiteDefinition


class OracleReviewError(ValueError):
    pass


def requires_case_reviews(suite: SuiteDefinition) -> bool:
    """A suite requiring two reviews cannot lower that requirement in the review file."""
    return suite.experiment.get("id") in (
        "repository-intelligence-agent-confusion-pilot-v1",
        "repository-intelligence-agent-confusion-draft-v1",
        "repository-intelligence-agent-confusion-repair-v1",
        "repository-intelligence-agent-confusion-boundary-v1",
    )


def case_digest(suite: SuiteDefinition, task: dict) -> str:
    """Task identity includes the fixture, mutation and expected-JSON answer.

    Command tasks also depend on separately stored case data and grading code.
    """
    inputs = {"experiment": suite.experiment, "task": task}
    if task["oracle"]["adapter"] == "command":
        try:
            for name in ("cases.json", "oracle.py"):
                inputs[name] = hashlib.sha256((suite.root / name).read_bytes()).hexdigest()
        except OSError as exc:
            raise OracleReviewError("case or oracle input unavailable") from exc
    return digest(inputs)


def _unique_review_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate JSON keys at every depth of canonical oracle evidence."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise OracleReviewError("duplicate oracle review evidence JSON key")
        result[key] = value
    return result


def _reject_nonfinite_review_number(value: str) -> Any:
    raise OracleReviewError("non-finite oracle review evidence JSON number")


def read_oracle_review_evidence(path: Path) -> tuple[Any, str]:
    """One strict JSON interpretation shared by validation and review guidance."""
    try:
        raw = path.read_bytes()
        data = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_review_object,
            parse_constant=_reject_nonfinite_review_number,
        )
        return data, hashlib.sha256(raw).hexdigest()
    except OracleReviewError:
        raise
    except (OSError, ValueError, UnicodeError, RecursionError) as exc:
        raise OracleReviewError("oracle review evidence cannot be read") from exc



_FINDING_VERDICTS = frozenset({"FINDING", "CLEAN", "LEAVE ALONE", "INSUFFICIENT EVIDENCE"})
_FINDING_FIELDS = frozenset({
    "schema", "verdict", "requirement", "trigger", "causal_owner",
    "supported_path", "consequence", "source_references",
    "evidence_qualifier", "unresolved_scope",
})


def _validate_finding_quality_record(record: Any, task_id: str) -> None:
    """Validate optional reviewer-proposed finding shape, never adjudicate truth.

    An agent/reviewer-authored record is not an independent finding-quality
    score or a substitute for the existing task-bound oracle review gate.
    """
    if not isinstance(record, dict) or set(record) != _FINDING_FIELDS:
        raise OracleReviewError(f"invalid finding-quality record for {task_id}")
    if record["schema"] != "evalshot-finding-quality.v1":
        raise OracleReviewError(f"unknown finding-quality schema for {task_id}")
    if not isinstance(record["verdict"], str) or record["verdict"] not in _FINDING_VERDICTS:
        raise OracleReviewError(f"invalid finding-quality verdict for {task_id}")
    for key in (
        "requirement", "trigger", "causal_owner", "supported_path",
        "consequence", "evidence_qualifier", "unresolved_scope",
    ):
        value = record[key]
        if not isinstance(value, str) or not value.strip():
            raise OracleReviewError(f"invalid finding-quality {key} for {task_id}")
    references = record["source_references"]
    if not isinstance(references, list):
        raise OracleReviewError(f"invalid finding-quality source references for {task_id}")
    for ref in references:
        if (
            not isinstance(ref, dict)
            or set(ref) != {"path", "line", "quote"}
            or not isinstance(ref["path"], str)
            or not ref["path"].strip()
            or type(ref["line"]) is not int
            or ref["line"] < 1
            or not isinstance(ref["quote"], str)
            or not ref["quote"].strip()
        ):
            raise OracleReviewError(f"invalid finding-quality source reference for {task_id}")
    if record["verdict"] == "FINDING" and not references:
        raise OracleReviewError(f"finding-quality FINDING lacks source references for {task_id}")


def oracle_review_path(suite: SuiteDefinition) -> Path:
    """Return the configured review path, including the legacy fallback."""
    configured = suite.experiment.get("oracle_reviews")
    if requires_case_reviews(suite) and not configured:
        raise OracleReviewError("confusion pilot requires declared oracle reviews")
    candidate = (
        suite.root / str(configured)
        if configured
        else suite.root / "qualification" / "oracle-reviews.json"
    ).resolve()
    try:
        candidate.relative_to(suite.root.resolve())
    except ValueError as exc:
        raise OracleReviewError("oracle review path escapes suite root") from exc
    return candidate


def oracle_reviews_declared(suite: SuiteDefinition) -> bool:
    path = oracle_review_path(suite)
    return "oracle_reviews" in suite.experiment or path.is_file()


def validate_task_reviews(
    reviews: object, *, task_digest: str, task_id: str, case_pin: str | None = None,
) -> set[str]:
    """Check individual decisions and return distinct reviewer identities."""
    if not isinstance(reviews, list):
        raise OracleReviewError(f"oracle reviews malformed for {task_id}")
    reviewers = set()
    for review in reviews:
        if (
            not isinstance(review, dict)
            or not isinstance(review.get("reviewer"), str)
            or not review["reviewer"].strip()
            or review.get("task_digest") != task_digest
        ):
            raise OracleReviewError(f"invalid review record for {task_id}")
        reviewer = review["reviewer"]
        if case_pin is not None:
            if (
                set(review) != {
                    "reviewer", "task_digest", "case_digest", "decision",
                    "blinded", "checks", "return_sha256",
                }
                or review["case_digest"] != case_pin
                or review["decision"] not in ("approve", "reject", "revise")
                or review["blinded"] is not True
                or not isinstance(review["return_sha256"], str)
                or not re.fullmatch(r"[a-f0-9]{64}", review["return_sha256"])
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", reviewer)
            ):
                raise OracleReviewError(f"invalid case review for {task_id}")
            checks = review["checks"]
            if (
                not isinstance(checks, dict)
                or set(checks) != {"ambiguity", "feasibility", "answer_isolation", "oracle"}
                or any(type(v) is not bool for v in checks.values())
                or (review["decision"] == "approve" and not all(checks.values()))
            ):
                raise OracleReviewError(f"invalid case checks for {task_id}")
            reviewer = reviewer.casefold()
        elif (
            review.get("decision") not in ("unique", "ambiguous", "invalid")
            or not isinstance(review.get("reason"), str)
            or not review["reason"].strip()
        ):
            raise OracleReviewError(f"invalid review record for {task_id}")
        if reviewer in reviewers:
            raise OracleReviewError(f"duplicate reviewer for {task_id}")
        reviewers.add(reviewer)
    return reviewers


def _owner_review_requirement(row: dict, task_id: str) -> int:
    if (
        not isinstance(row.get("alternatives"), list)
        or not isinstance(row.get("evidence"), str)
        or not row["evidence"].strip()
    ):
        raise OracleReviewError(f"oracle review rationale missing for {task_id}")
    requirement = row.get("review_requirement")
    if not isinstance(requirement, dict):
        raise OracleReviewError(f"oracle review requirement missing for {task_id}")
    minimum_reviews = requirement.get("minimum_independent_reviews")
    escalation_reason = requirement.get("escalation_reason")
    if type(minimum_reviews) is not int or minimum_reviews not in (1, 2):
        raise OracleReviewError(
            f"invalid oracle review requirement for {task_id}"
        )
    if minimum_reviews == 2:
        if not isinstance(escalation_reason, str) or not escalation_reason.strip():
            raise OracleReviewError(
                f"escalated oracle review reason missing for {task_id}"
            )
    elif escalation_reason is not None:
        raise OracleReviewError(
            f"non-escalated oracle review cannot carry escalation reason for {task_id}"
        )

    if "finding_quality" in row:
        _validate_finding_quality_record(row["finding_quality"], task_id)
    return minimum_reviews


def validate_oracle_reviews(
    suite: SuiteDefinition,
    *,
    require_complete: bool,
) -> dict[str, Any]:
    path = oracle_review_path(suite)
    if not path.is_file():
        if require_complete or "oracle_reviews" in suite.experiment:
            raise OracleReviewError("oracle review evidence is missing")
        return {
            "present": False,
            "first_reviewed_tasks": 0,
            "approved_tasks": 0,
            "pending_tasks": list(suite.experiment["tasks"]),
            "missing_review_tasks": list(suite.experiment["tasks"]),
            "non_unique_tasks": [],
            "escalated_tasks": [],
            "complete": False,
        }
    case_review = requires_case_reviews(suite)
    evidence, review_sha256 = read_oracle_review_evidence(path)
    schema = "evalshot.case-reviews.v1" if case_review else "agents-cookbook-oracle-reviews.v1"
    if not isinstance(evidence, dict) or evidence.get("schema") != schema:
        raise OracleReviewError("unknown oracle review evidence schema")
    rows = evidence.get("tasks")
    if not isinstance(rows, dict):
        raise OracleReviewError("oracle review task map is missing")
    if case_review and (
        set(evidence) != {"schema", "tasks"} or set(rows) != set(suite.experiment["tasks"])
    ):
        raise OracleReviewError("case reviews must cover exactly the pilot tasks")
    returns: set[str] = set()
    pending = []
    escalated = []
    missing_review = []
    non_unique = []
    first_reviewed = 0
    for task_id in suite.experiment["tasks"]:
        task = suite.tasks[task_id]
        row = rows.get(task_id)
        if not isinstance(row, dict):
            raise OracleReviewError(f"oracle review missing for {task_id}")
        task_digest = digest(task)
        if (
            row.get("task_digest") != task_digest
            or row.get("repository") != task["repository"]
        ):
            raise OracleReviewError(f"stale oracle review for {task_id}")
        case_pin = case_digest(suite, task) if case_review else None
        if case_review and row.get("case_digest") != case_pin:
            raise OracleReviewError(f"stale case review for {task_id}")
        if case_review:
            if set(row) != {"task_digest", "case_digest", "repository", "reviews"}:
                raise OracleReviewError(f"invalid case review fields for {task_id}")
        elif task["oracle"]["adapter"] == "repository-location-json":
            expected = task["oracle"]["configuration"]["expected"]
            if row.get("owner") != expected:
                raise OracleReviewError(f"oracle review owner differs for {task_id}")
        minimum_reviews = 2 if case_review else _owner_review_requirement(row, task_id)

        reviews = row.get("reviews")
        reviewers = validate_task_reviews(
            reviews, task_digest=task_digest, task_id=task_id, case_pin=case_pin,
        )
        if case_review:
            for review in reviews:
                if review["return_sha256"] in returns:
                    raise OracleReviewError(f"reused case review return for {task_id}")
                returns.add(review["return_sha256"])
        if reviewers:
            first_reviewed += 1
        if minimum_reviews == 2:
            escalated.append(task_id)
        approval = "approve" if case_review else "unique"
        has_non_unique = any(review["decision"] != approval for review in reviews)
        # A finding-quality assertion is a higher-impact semantic claim. A
        # candidate-supplied optional record cannot lower review authority.
        # Require two distinct independent reviewers before approving its row.
        required_reviews = max(minimum_reviews, 2 if "finding_quality" in row else 1)
        lacks_required_review = len(reviewers) < required_reviews
        if has_non_unique:
            non_unique.append(task_id)
        elif lacks_required_review:
            missing_review.append(task_id)
        if has_non_unique or lacks_required_review:
            pending.append(task_id)
    approved = len(suite.experiment["tasks"]) - len(pending)
    if require_complete and pending:
        if case_review:
            raise OracleReviewError(
                f"pilot case reviews incomplete: {approved}/{len(rows)} tasks approved; "
                "two independent approvals required per task, revise or retire rejected cases"
            )
        if non_unique:
            raise OracleReviewError(
                "independent oracle review blocked by non-unique evidence for: "
                + ", ".join(non_unique)
                + "\nDo not add another reviewer to outvote this result. "
                "Repair or retire the task. If this evidence was produced by a "
                "reviewer tooling defect, update the tooling and restore the "
                "review evidence from source before rerunning that review."
            )
        detail = (
            f"{len(pending)} task(s) still need independent review."
        )
        if pending == escalated:
            detail = (
                f"{len(pending)} evidence-escalated task(s) still need the required "
                "additional independent review."
            )
        raise OracleReviewError(
            "independent oracle review incomplete: "
            f"{approved}/{len(suite.experiment['tasks'])} tasks approved; "
            f"{detail}\n"
            "Next: make benchmark-oracle-review\n"
            "Then: make benchmark-oracle-review-check"
        )
    result = {
        "present": True,
        "review_sha256": review_sha256,
        "first_reviewed_tasks": first_reviewed,
        "approved_tasks": approved,
        "pending_tasks": pending,
        "missing_review_tasks": missing_review,
        "non_unique_tasks": non_unique,
        "escalated_tasks": escalated,
        "complete": not pending,
    }
    if case_review:
        provenance, _ = read_oracle_review_evidence(suite.root / "provenance.json")
        if not isinstance(provenance, dict):
            raise OracleReviewError("invalid pilot provenance")
        result["frozen"] = (
            result["complete"]
            and provenance.get("frozen") is True
            and provenance.get("status") == "frozen"
            and provenance.get("oracle_review_sha256") == review_sha256
        )
        result["admission_approved"] = (
            result["frozen"]
            and provenance.get("admission") == "approved"
            and provenance.get("gates_pending") == []
        )
    return result


def admitted_review_digest(suite: SuiteDefinition) -> str | None:
    """Bind admission to the exact evidence that satisfied the review policy."""
    if not oracle_reviews_declared(suite):
        return None
    result = validate_oracle_reviews(suite, require_complete=True)
    if result.get("frozen", True) is not True:
        raise OracleReviewError("suite is not frozen with the approved review evidence")
    if result.get("admission_approved", True) is not True:
        raise OracleReviewError("campaign admission is still pending")
    return result["review_sha256"]


def oracle_review_guide(suite: SuiteDefinition) -> str:
    """Return the next-action packet without granting review authority."""
    result = validate_oracle_reviews(suite, require_complete=False)
    total = len(suite.experiment["tasks"])
    approved = int(result["approved_tasks"])
    pending = list(result["pending_tasks"])
    path = oracle_review_path(suite)
    if not result["present"]:
        return (
            f"Oracle review BLOCKED: 0/{total} tasks approved. "
            "No review evidence is configured. Declare a task-bound review file first."
        )
    if requires_case_reviews(suite):
        state = "READY" if result["complete"] else "BLOCKED"
        lines = [
            f"Oracle review {state}: {approved}/{total} pilot tasks approved.",
            "Two independent blinded approvals per case are required.",
            "Review validity, ambiguity, feasibility without Hashmarks and answer isolation.",
        ]
        for task_id in pending:
            state = "revise or retire" if task_id in result["non_unique_tasks"] else "pending"
            lines.append(f"{task_id} ({suite.tasks[task_id]['oracle']['adapter']}): {state}")
        if pending and not result["non_unique_tasks"]:
            lines.append("Use oracle-review --suite PATH --prepare NEW_PRIVATE_DIRECTORY.")
        lines.append("Suite frozen." if result["frozen"] else "Suite freeze pending.")
        if not result["admission_approved"]:
            lines.append("Campaign admission is still pending.")
        return "\n".join(lines)
    if not pending:
        return (
            f"Oracle review READY: {approved}/{total} tasks approved.\n"
            "Next: make benchmark-oracle-review-check\n"
            "Then: make benchmark"
        )

    # Keep the operator guide on the same strict JSON decoding contract as
    # canonical validation; it must never silently reinterpret duplicate keys.
    evidence, review_sha256 = read_oracle_review_evidence(path)
    if review_sha256 != result["review_sha256"]:
        raise OracleReviewError("oracle reviews changed while building the guide")
    rows = evidence["tasks"]
    escalated = set(result.get("escalated_tasks", []))
    lines = [
        f"Oracle review BLOCKED: {approved}/{total} tasks approved; "
        f"{len(pending)} task(s) still require review.",
        "",
        "One independent source review is the default.",
        "A second review is required only for evidence-escalated tasks.",
        "This command does not self-approve benchmark truth.",
        "Give only the pending packet below to a distinct independent reviewer.",
        f"Record accepted decisions in: {path.relative_to(suite.root)}",
        "",
    ]
    for task_id in pending:
        task = suite.tasks[task_id]
        row = rows[task_id]
        owner = row.get("owner")
        owner_text = (
            f"{owner['path']}::{owner['symbol']}"
            if isinstance(owner, dict)
            else "repair oracle / no repository-location owner"
        )
        requirement = row["review_requirement"]
        lines.extend(
            [
                f"- {task_id}",
                f"  repository: {task['repository']['url']}",
                f"  commit: {task['repository']['commit']}",
                f"  expected owner: {owner_text}",
                f"  required independent reviews: "
                f"{requirement['minimum_independent_reviews']}",
                f"  existing independent reviews: {len(row.get('reviews', []))}",
                *(
                    [
                        f"  escalation reason: "
                        f"{requirement['escalation_reason']}"
                    ]
                    if task_id in escalated
                    else []
                ),
            ]
        )
    lines.extend(
        [
            "",
            "Reviewer requirement: inspect the pinned source independently; "
            "do not copy the existing rationale.",
            "If any task has more than one defensible owner, mark it ambiguous "
            "and repair or retire the task instead of weakening grading.",
            "",
            "After recording the required independent review(s):",
            "  make benchmark-oracle-review-check",
            "  make benchmark",
        ]
    )
    return "\n".join(lines)
