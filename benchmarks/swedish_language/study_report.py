"""SVSTUDY001. A private analysis of one preselected, sealed Swedish campaign."""

from hashlib import sha256
from pathlib import Path

from benchmarks.harness.campaign_authority import campaign_suite_identity
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.linguistic_meaning import cohort
from benchmarks.linguistic_meaning.compare import _strict_object
from benchmarks.linguistic_meaning.prior_exposure import Batch
from benchmarks.linguistic_meaning.score import HEX40

from . import (hidden, hidden_report, study_annotations, study_design, study_outcomes,
               study_stats, study_tokenizer)


def _batch(suite, cohort_raw):
    hidden.validate_suite(suite, for_report=True)
    identity = next(iter(suite.tasks.values()))["oracle"]["identity"]
    materials = {}
    for task in suite.tasks.values():
        ref = task["oracle"]["configuration"]
        if ref["arm"] == "original":
            materials[ref["case_id"]] = hidden._resolve(suite, task)[1]
    return Batch(cohort_raw, identity["cohort_sha256"], identity["policy_sha256"], materials)


def _review_pin(reviews):
    return digest([[r.batch.expected_sha256, r.batch.policy_sha256, r.control_sha256,
                    r.return_sha256, r.reviewers] for r in reviews])


def _plan(suite, cohort_raw, *, mode, campaign_id, evalshot_commit, evalshot_dirty,
          tokenizer_sha256, annotations_sha256, reviews):
    cohort._pin(campaign_id)
    if not HEX40.fullmatch(evalshot_commit) or evalshot_dirty is not False:
        raise ValueError("unbound harness")
    if mode == "tokenizer":
        cohort._pin(tokenizer_sha256)
    elif tokenizer_sha256 is not None:
        raise ValueError("unexpected intervention")
    if annotations_sha256 is not None:
        cohort._pin(annotations_sha256)
    batch = _batch(suite, cohort_raw)
    conditions = suite.experiment["conditions"]
    replicates = conditions[0]["replicate_ids"]
    assessment, families, cases, axes = study_design._assess(
        batch, mode, len(conditions), len(replicates), reviews)
    plan = {
        "schema": "evalshot.svstudy001-plan.v1", "campaign_id": campaign_id,
        "evalshot_commit": evalshot_commit, "evalshot_dirty": False,
        "suite_sha256": campaign_suite_identity(suite),
        "cohort_sha256": batch.expected_sha256, "policy_sha256": batch.policy_sha256,
        "slots_sha256": digest(sorted(suite.agents)), "replicate_ids": list(replicates),
        "planned_requests": len(suite.tasks) * len(conditions) * len(replicates),
        "design": assessment["design"], "tokenizer_sha256": tokenizer_sha256,
        "annotations_sha256": annotations_sha256, "reviews_sha256": _review_pin(reviews),
    }
    return plan, batch, assessment, families, cases, axes


def plan(*, suite, cohort_raw: bytes, mode: str, campaign_id: str, evalshot_commit: str,
         evalshot_dirty: bool, tokenizer_sha256=None, annotations_sha256=None, reviews=()) -> dict:
    """Freeze this private record before observing responses. This launches nothing."""
    try:
        return _plan(suite, cohort_raw, mode=mode, campaign_id=campaign_id,
                     evalshot_commit=evalshot_commit, evalshot_dirty=evalshot_dirty,
                     tokenizer_sha256=tokenizer_sha256, annotations_sha256=annotations_sha256,
                     reviews=reviews)[0]
    except study_design._INVALID:
        pass
    raise ValueError("SVSTUDY001 plan rejected")


def _supplements(suite, plan, tokenizer_raw, annotations_raw, grades):
    costs = tags = None
    if plan["tokenizer_sha256"] is not None or tokenizer_raw is not None:
        costs = study_tokenizer.compare(suite, tokenizer_raw, expected_sha256=plan["tokenizer_sha256"],
                                        evalshot_commit=plan["evalshot_commit"])
    if plan["annotations_sha256"] is not None or annotations_raw is not None:
        tags = study_annotations.compare(suite, annotations_raw, expected_sha256=plan["annotations_sha256"],
                                         grades=grades)
    return costs, tags


def _axis(axis, units, slots, observations, grades, gold, contrasts, families):
    # Reuse the native counts for aligned decisions. Preserve each planned
    # comparison, including absent strata, before applying multiplicity correction.
    native = hidden_report._summary(axis, units, slots, observations)
    ids = {case for case, _ in units}
    groups = {case: families[case] for case in ids}
    models, vectors = [], []
    for i, slot in enumerate(slots):
        selected = {(case, rep, arm): grades[slot, case, rep, arm]
                    for case, rep in units for arm in ("original", "swapped")
                    if (slot, case, rep, arm) in grades}
        summary, outcomes = study_outcomes.summary_and_vectors(
            axis=axis, units=units, grades=selected, gold=gold, contrasts=contrasts)
        if summary["gradeable"] != native["by_model"][i]["gradeable"]:
            raise ValueError("inconsistent observation support")
        coverage = summary["gradeable_coverage"]
        models.append({
            **summary, "slot": i, "coverage_warning": coverage is None or coverage < study_design.MIN_COVERAGE,
            "presentations": {name: native["by_model"][i][name] for name in (
                "planned_presentations", "matched_presentations", "ungraded_presentations",
                *hidden_report._GAPS)},
        })
        vectors.append(outcomes)
    for pair in native["pairs"]:
        pair["family"] = study_stats.summarize(
            groups, vectors[pair["first_slot"]], vectors[pair["second_slot"]],
            minimum=study_design.MINIMUM,
        )
    return {"by_model": models, "pairs": native["pairs"]}


def _matrix(assessment, families, cases, axes, batch, slots, units, observations, grades):
    gold = {case: record["gold"] for case, record in batch.materials.items()}
    contrasts = {case: row["contrast"] for case, row in cases.items()}
    tracks, tests = {}, []
    design = assessment["design"]
    for track, target in design["by_track"].items():
        outcomes = {}
        for axis in target["outcomes"]:
            planned = units.get((track, axis), set())
            expected = {key for key, row in cases.items() if row["track"] == track and axis in axes[key]}
            if ({case for case, _ in planned} != expected
                    or len(planned) != len(expected) * design["replicates"]):
                raise ValueError("outcome inventory drift")
            summary = _axis(axis, planned, slots, observations, grades, gold, contrasts, families)
            outcomes[axis] = summary
            tests.extend(pair["family"] for pair in summary["pairs"])
        tracks[track] = {"by_outcome": outcomes}
    if len(tests) != design["comparisons"]:
        raise ValueError("comparison selection drift")
    if assessment["largest_component_cases"] > study_design.MAX_COMPONENT:
        # A cohort admitted under a looser historical cap remains descriptive.
        # Do not silently drop the offending cases or narrow the Holm family.
        for item in tests:
            item.update(support="COMPONENT_LIMIT", interval_95=None, interval_status="COMPONENT_LIMIT",
                        p_value=None, p_value_underflow=False)
    adjusted = study_stats.holm([item["p_value"] for item in tests])
    for result, value in zip(tests, adjusted, strict=True):
        result["holm_p_value"] = value
    return tracks, {"method": "HOLM", "planned": len(tests),
                    "available": sum(v is not None for v in adjusted)}


def _evidence(snapshot, captures):
    claims, history, receipts = snapshot
    # Bind the actual snapshot, including rejected or missing captures, without
    # serializing any original responses or human review data into the report.
    captured = []
    for key, capture in sorted(captures.items()):
        pins = [sha256(raw).hexdigest() if raw is not None else None
                for raw in (capture.request, capture.response, capture.receipt)]
        captured.append([key, pins])
    return digest({
        "claims": claims, "history": history, "receipts": sorted(map(digest, receipts)),
        "captures": captured,
    })


def _compare(suite, cohort_raw, plan_raw, expected_plan_sha256, root, captures, keys,
             reviews, tokenizer_raw, annotations_raw):
    raw = _strict_object(plan_raw, limit=1_048_576)
    if sha256(plan_raw).hexdigest() != expected_plan_sha256:
        raise ValueError("plan drift")
    frozen, batch, assessment, families, cases, axes = _plan(
        suite, cohort_raw, mode=raw["design"]["mode"], campaign_id=raw["campaign_id"],
        evalshot_commit=raw["evalshot_commit"], evalshot_dirty=raw["evalshot_dirty"],
        tokenizer_sha256=raw["tokenizer_sha256"], annotations_sha256=raw["annotations_sha256"],
        reviews=reviews)
    if canonical_json(frozen) != plan_raw:
        raise ValueError("changed scope or policy")
    slots, units, observations, accounting, grades, snapshot = hidden_report._verified_data(
        suite, root, frozen["campaign_id"], captures, keys, study_commit=frozen["evalshot_commit"])
    if accounting["planned"] != frozen["planned_requests"]:
        raise ValueError("incomplete trial inventory")
    tokenizer, groups = _supplements(suite, frozen, tokenizer_raw, annotations_raw, grades)
    tracks, correction = _matrix(assessment, families, cases, axes, batch, slots,
                                  units, observations, grades)
    result = {
        "schema": "evalshot.svstudy001-report.v1", "mode": frozen["design"]["mode"],
        "collection": assessment, "accounting": accounting, "by_track": tracks,
        "multiplicity": correction, "tokenizer": tokenizer, "annotations": groups,
        "all_planned_presentations_gradeable": accounting["gradeable"] == accounting["planned"],
        "campaign_qualification": "UNQUALIFIED", "publication_authorized": False,
        "model_inference_verified": False, "causal_tokenizer_effect_established": False,
        "preregistration_verified": False, "winner": None,
        "observed_usage": None, "latency": None, "monetary_cost": None,
    }
    receipt = {
        "schema": "evalshot.svstudy001-receipt.v1", "plan_sha256": expected_plan_sha256,
        "campaign_id": frozen["campaign_id"], "evidence_sha256": _evidence(snapshot, captures),
        "report_sha256": digest(result),
    }
    return result, receipt


def compare(*, suite, cohort_raw: bytes, plan_raw: bytes, expected_plan_sha256: str,
            results_root: Path, captures: dict, keys: dict, reviews=(), tokenizer_raw=None,
            annotations_raw=None) -> tuple[dict, dict]:
    """Return private aggregate and separate private receipt from one immutable snapshot."""
    try:
        return _compare(suite, cohort_raw, plan_raw, expected_plan_sha256, results_root, captures, keys,
                        reviews, tokenizer_raw, annotations_raw)
    except study_design._INVALID:
        pass
    raise ValueError("SVSTUDY001 comparison rejected")
