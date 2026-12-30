"""Read-only coverage audit of a frozen SWLANG001 choice campaign."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import comb
from pathlib import Path

from benchmarks.harness import campaign_authority as authority, report
from benchmarks.harness.identity import REPLICATE_EVIDENCE_CONTRACT, TRIAL_OUTCOME_CONTRACT, digest
from benchmarks.harness.suite import SuiteDefinition
from benchmarks.linguistic_meaning.compare import HASH
from benchmarks.linguistic_meaning.score import ARMS, HEX40


TRACKS = ("compounds", "synonyms", "figurative", "syntax", "reference",
          "logic", "pragmatics", "reading")
STATUSES = ("PASS", "FAIL", "INCOMPLETE", "INVALID", "CONTAMINATED")


def _controls(suite: SuiteDefinition, condition: dict) -> str:
    agent = suite.agents[condition["agent"]]
    return digest({
        "condition": {k: v for k, v in condition.items() if k not in ("id", "agent")},
        "capabilities": sorted(agent["capabilities"]),
        "settings": {k: v for k, v in agent["configuration"].items()
                     if k not in ("model", "provider", "model_revision", "weights_sha256")},
    })


def _plan(suite: SuiteDefinition) -> dict:
    conditions = suite.experiment["conditions"]
    slots = len(conditions)
    if (not 2 <= slots <= 12 or len({c["id"] for c in conditions}) != slots
            or len({c["agent"] for c in conditions}) != slots
            or len({_controls(suite, c) for c in conditions}) != 1):
        raise ValueError("invalid comparison slots")
    replicates = conditions[0]["replicate_ids"]
    if ("seed" in conditions[0] or not replicates or len(set(replicates)) != len(replicates)
            or conditions[0]["trials"] != len(replicates)
            or any(type(r) is not int or r < 0 for r in replicates)):
        raise ValueError("invalid replicates")

    planned = {}
    tracks = {}
    for row in suite.trial_definitions():
        task = suite.tasks[row["task_id"]]
        oracle = task["oracle"]
        config = oracle["configuration"]
        ref = config["swlang001"]
        case, arm, track = ref["case_id"], ref["arm"], ref["track"]
        if (row["definition_id"] in planned or task["family"] != "swlang001-choice"
                or oracle["adapter"] != "command"
                or config["result_format"] != "structured-semantic-v1"
                or set(ref) != {"case_id", "arm", "track"} or not HASH.fullmatch(case)
                or arm not in ARMS or track not in TRACKS):
            raise ValueError("invalid presentation")
        if tracks.setdefault(case, track) != track:
            raise ValueError("orders cross tracks")
        planned[row["definition_id"]] = (track, case, row["replicate_id"], row["condition_id"], arm)

    expected = len(tracks) * len(ARMS) * slots * len(replicates)
    if not expected or len(planned) != expected or len(set(planned.values())) != expected:
        raise ValueError("missing or duplicate presentation")
    return planned


def _agent_timeout(root: Path, receipt: dict) -> bool:
    # Free-text diagnostics and reason codes are outside the sealed projection.
    raw = (root / receipt["trial_id"] / "events.jsonl").read_bytes()
    if sha256(raw).hexdigest() != receipt["execution"]["events"]["events_sha256"]:
        raise ValueError("event drift")
    for line in raw.splitlines():
        event = json.loads(line)
        if event["kind"] == "agent.completed":
            process = event["payload"]["payload"].get("process")
            return isinstance(process, dict) and process.get("timed_out") is True
    raise ValueError("missing agent observation")


def _gradeable(receipt: dict) -> bool:
    if receipt["status"] not in ("PASS", "FAIL"):
        return False
    grade = receipt["scoring"]["oracle_grade"]
    passed = receipt["status"] == "PASS"
    answer = receipt["execution"]["agent_answer"]
    if (not isinstance(answer, str) or not answer.strip()
            or grade["valid"] is not True or grade["passed"] is not passed):
        raise ValueError("contradictory terminal grade")
    if grade["semantic_gradeable"] is False:
        if (passed or grade["semantic_status"] != "UNSCORABLE" or grade["semantic_success"] is not None
                or grade["normalized_actual"] is not None):
            raise ValueError("contradictory ungradeable outcome")
        return False
    actual = grade["normalized_actual"]
    if (grade["semantic_gradeable"] is not True or grade["semantic_success"] is not passed
            or grade["semantic_status"] != ("CORRECT" if passed else "INCORRECT")
            or set(actual) != {"choice_id"} or actual["choice_id"] not in ("a", "b", None)):
        raise ValueError("invalid semantic outcome")
    return True


def _native_snapshot(suite: SuiteDefinition, root: Path, expected_campaign_id: str,
                     planned: dict) -> tuple[dict, list, dict]:
    claims, _, receipts, summary = _native_evidence(suite, root, expected_campaign_id, planned)
    return claims, receipts, summary


def verify_checkout(suite: SuiteDefinition, campaign: dict, *, commit: str,
                    tree: str | None = None) -> None:
    """Bind every task and slot to one clean checkout in the saved authority."""
    tasks = set(suite.experiment["tasks"])
    slots = {condition["id"] for condition in suite.experiment["conditions"]}
    observed = campaign["task_conditions"]
    if (not tasks or not slots or not isinstance(observed, dict) or observed.keys() != tasks
            or not isinstance(commit, str) or not HEX40.fullmatch(commit)):
        raise ValueError("incomplete checkout evidence")
    for conditions in observed.values():
        if not isinstance(conditions, dict) or conditions.keys() != slots:
            raise ValueError("incomplete checkout evidence")
        for condition in conditions.values():
            harness = condition["harness"]
            if tree is None:
                tree = harness["tree"]
            if (harness["working_copy_clean"] is not True or harness["commit"] != commit
                    or not isinstance(tree, str) or not HEX40.fullmatch(tree) or harness["tree"] != tree):
                raise ValueError("admitted checkout differs from reviewed pin")


def _native_evidence(suite: SuiteDefinition, root: Path, expected_campaign_id: str,
                     planned: dict, *, study_commit=None) -> tuple[dict, dict, list, dict]:
    """Verify a complete native selection and account before any suite-specific grading."""
    campaign = authority.read_campaign(root)
    authority.verify_campaign_suite_authority(suite=suite, campaign=campaign)
    if (campaign["campaign_id"] != expected_campaign_id
            or campaign["contract"] not in ("benchmark-campaign-authority.v5",
                                            "benchmark-campaign-authority.v6")
            or campaign.get("backend", "native") != "native"
            or campaign["selected_definitions"] != sorted(planned)
            or authority.authority_epoch_projection(
                results_root=root, campaign_id=expected_campaign_id)["evidence_tainted"]):
        raise ValueError("unexpected campaign")
    if study_commit is not None:
        verify_checkout(suite, campaign, commit=study_commit)
    claims, history = authority.read_launch_lineage(root, campaign)
    receipts = report._receipts(root, launch_claims=claims)
    report.validate_comparability(receipts)
    outcomes = dict.fromkeys(STATUSES, 0)
    seen = set()
    timeouts = 0
    for receipt in receipts:
        key, execution = receipt["definition_id"], receipt["execution"]
        if (key in seen or key not in planned or key not in claims
                or receipt.get("backend", "native") != "native"
                or execution["evidence_contract"] != REPLICATE_EVIDENCE_CONTRACT
                or execution["outcome_contract"] != TRIAL_OUTCOME_CONTRACT
                or execution["campaign_id"] != expected_campaign_id):
            raise ValueError("unexpected bundle")
        seen.add(key)
        status = receipt["status"]
        outcomes[status] += 1
        if status == "INCOMPLETE":
            timeouts += _agent_timeout(root, receipt)
    missing = planned.keys() - seen
    interrupted = missing & (claims.keys() | history.keys())
    archived = sum(map(len, history.values()))
    return claims, history, receipts, {
        "planned": len(planned), "published": len(seen), "missing": len(missing),
        "unlaunched": len(missing - interrupted), "interrupted": len(interrupted),
        "launch_attempts": len(claims) + archived, "archived_interruptions": archived,
        "outcomes": outcomes, "agent_timeouts": timeouts,
    }


def _audit(suite: SuiteDefinition, root: Path, expected_campaign_id: str) -> dict:
    planned = _plan(suite)
    _, receipts, summary = _native_snapshot(suite, root, expected_campaign_id, planned)
    gradeable = Counter()
    abstentions = 0
    for receipt in receipts:
        if _gradeable(receipt):
            gradeable[planned[receipt["definition_id"]][:-1]] += 1
            abstentions += receipt["scoring"]["oracle_grade"]["normalized_actual"]["choice_id"] is None

    # Count one opportunity per unordered condition pair within a case and replicate.
    complete_slots = Counter(slot[:3] for slot, n in gradeable.items() if n == len(ARMS))
    opportunities = defaultdict(Counter)
    for track, case, replicate in {slot[:3] for slot in planned.values()}:
        opportunities[track]["planned_pairs"] += comb(len(suite.experiment["conditions"]), 2)
        opportunities[track]["gradeable_pairs"] += comb(complete_slots[track, case, replicate], 2)
    return {
        "schema": "evalshot.swlang001-accounting.v1",
        **summary, "explicit_abstentions": abstentions,
        "gradeable": gradeable.total(), "ungradeable_published": len(receipts) - gradeable.total(),
        "by_track": {k: dict(v) for k, v in sorted(opportunities.items())},
        "campaign_qualification": "UNQUALIFIED", "model_inference_verified": False,
    }


def audit(*, suite: SuiteDefinition, results_root: Path, expected_campaign_id: str) -> dict:
    """Audit an immutable, private snapshot without exposing participant data."""
    try:
        return _audit(suite, results_root, expected_campaign_id)
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError, IndexError):
        raise ValueError("SWLANG001 campaign evidence rejected") from None
