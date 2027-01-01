"""Run selected, model-free benchmark regression controls. No campaign admission."""

from hashlib import sha256
from pathlib import Path

from benchmarks.harness.identity import canonical_json, digest

SCHEMA = "evalshot.offline-qualification.v1"

# Reviewed in-process checks only. The command accepts claim names, never
# arbitrary tests, executables, participant answers or asserted pass flags.
CHECKS = {
    "discovery": (154, "blinded_discovery.BlindedDiscoveryTests",
                        "missing_drifted_or_unusable_evidence_refuses_the_assisted_arm"),
    "paging": (154, "blinded_discovery.BlindedDiscoveryTests",
                     "paging_preserves_every_byte_including_a_split_character"),
    "tool_error": (164, "subject_tool_measurements.SubjectToolMeasurementTests",
                         "completed_mcp_error_counts_the_call_without_awarding_treatment"),
    "pending": (164, "codex_trace_integrity.CodexTraceIntegrityTests",
                      "incomplete_or_conflicting_streams_cannot_prove_non_use"),
    "final": (164, "codex_trace_integrity.CodexTraceIntegrityTests",
                    "an_earlier_answer_cannot_grade_a_second_turn"),
    "builds": (165, "decision_qualification.InputTests",
                     "distinct_builds"),
    "transition": (166, "caller_transition.CallerTransitionTests",
                         "equal_counts_replace_a_real_file_only_between_turns"),
    "first_read": (166, "caller_transition.CallerTransitionTests",
                         "an_answer_or_bad_read_cannot_open_the_barrier"),
    "shared_location": (168, "caller_pairs.GenericPairedReviewTests",
                              "target_identity_does_not_conflate_same_line_or_wrong_target"),
    "rubric": (178, "decision_qualification.InputTests",
                     "archived_rubrics"),
    "grouping": (180, "decision_packets.PacketTests",
                       "flat_splits_focal_group_even_when_distractors_are_unsorted"),
    "freeze": (180, "decision_packets.PacketTests",
                     "edited_suite_or_source_cannot_pass_freeze"),
    "uncertainty": (182, "decision_scoring.DecisionScoringTests",
                          "closed_absence_and_excessive_abstention"),
    "guess": (182, "decision_exploratory.ExploratoryTests",
                    "missing_duplicate_json_and_unsupported_guess"),
    "perfect": (186, "decision_factorial.FactorialTests",
                      "perfect_reader_and_length_confound"),
    "reversal": (186, "decision_factorial.FactorialTests",
                       "reversed_effects_and_case_sensitivity"),
    "missing_repeat": (186, "decision_factorial.FactorialTests",
                             "unavailable_slots_cannot_be_ties"),
    "order": (187, "decision_exploratory.ExploratoryTests",
                    "citation_order_alone_cannot_change_the_strict_result"),
    "shortcut": (188, "decision_source_pairs.ShortcutTests",
                       "strict_control_denominators"),
    "changed": (189, "decision_source_pairs.SourcePairTests",
                      "frozen_edits_and_citation_sets"),
    "stable": (190, "decision_source_pairs.SourcePairTests",
                     "blind_switch_and_repetition_fail_different_controls"),
    "savings": (191, "caller_pairs.GenericPairedReviewTests",
                      "usage_reduction_cannot_hide_failed_answers"),
    "missing_cost": (191, "caller_pairs.GenericPairedReviewTests",
                           "incomplete_costs_ungraded_attempts_zero_and_regressions"),
    "fields": (192, "decision_interpretation.DecisionInterpretationTests",
                     "duplicate_order_target_visibility_and_unknown_action"),
    "baseline": (193, "pilot_sensitivity.SensitivityTests",
                       "only_raising_both_limits_reveals_the_late_registrations"),
    "clipping": (193, "pilot_sensitivity.SensitivityTests",
                       "no_savings_for_truncated_or_clipped_content"),
    "adoption": (193, "pilot_sensitivity.SensitivityTests",
                       "offers_do_not_establish_adoption_or_provider_cost"),
    "judgments": (194, "decision_cues.CueTests",
                        "independent_minimum_support_and_actions"),
    "cues": (194, "decision_cues.CueTests",
                   "known_layout_and_exposure_cues"),
    "decoys": (194, "decision_cues.CueTests",
                     "same_file_and_tag_decoy_removes_count_cue"),
    "overlap": (194, "decision_cues.CueTests",
                      "splits_and_no_training_rows"),
    "same_facts": (197, "decision_layouts.LayoutTests",
                         "paired_controls_retain_all_visible_data_and_no_new_answer_cue"),
    "hints": (197, "decision_layouts.LayoutTests",
                    "reject_hints_missing_or_substituted_evidence_and_unexpected_order"),
    "repeat_noise": (198, "layout_analysis.LayoutAnalysisTests",
                           "paired_units_corrections_regressions_and_identical_layout_variation"),
    "bounds": (198, "layout_analysis.LayoutAnalysisTests",
                     "unknowns_keep_strict_and_action_diagnostics_and_identification_bounds"),
}

# Direct inputs for each regression. The operator retains the exact checkout
# revision separately. Missing files leave only affected claims unresolved.
INPUTS = {
    154: ("blinded_discovery.py", "tests/fixtures/hashmarks-task-evidence/current-producer.json"),
    164: ("adapters/codex.py", "harness/tool_results.py", "harness/availability_study.py"),
    165: ("harness/runtime_authority.py",),
    166: ("harness/caller_transition.py",),
    168: ("harness/caller_pairs.py",),
    178: ("harness/native_observation_economics.py", "decision_replay/pilot_sensitivity.py"),
    180: ("decision_replay/packets.py",),
    182: ("decision_replay/scoring.py", "decision_replay/controls.py"),
    186: ("decision_replay/factorial.py", "decision_replay/pilot.py"),
    187: ("decision_replay/exploratory.py",),
    188: ("decision_replay/shortcuts.py", "decision_replay/pilot.py"),
    189: ("decision_replay/source_pairs.py", "decision_replay/pilot_pairs.py"),
    190: ("decision_replay/source_pairs.py", "decision_replay/pilot_pairs.py"),
    191: ("harness/caller_pairs.py", "decision_replay/costs.py"),
    192: ("decision_replay/interpretation.py",),
    193: ("decision_replay/pilot_sensitivity.py", "decision_replay/retrieval.py"),
    194: ("decision_replay/cues.py", "decision_replay/pilot_pairs.py"),
    197: ("decision_replay/layouts.py",),
    198: ("decision_replay/layout_analysis.py",),
}

DECISION = ("freeze", "uncertainty", "guess", "order", "fields")
CLAIMS = {
    "delivery": ("discovery", "paging", "tool_error", "pending", "final", "adoption"),
    "caller_change": ("builds", "transition", "first_read", "shared_location", "final"),
    "decision": DECISION,
    "presentation": DECISION + ("grouping", "perfect", "reversal", "missing_repeat",
                                "shortcut", "changed", "stable", "judgments", "cues", "decoys",
                                "overlap", "same_facts", "hints", "repeat_noise", "bounds"),
    "efficiency": ("rubric", "baseline", "clipping", "savings", "missing_cost"),
}


def _outcome(result, planned):
    """Keep assertion failures distinct from unavailable or interrupted checks."""
    if result.failures:
        return "FAIL", "regression"
    if result.errors:
        return "UNKNOWN", "check_error"
    if result.skipped or result.expectedFailures or result.unexpectedSuccesses:
        return "UNKNOWN", "no_ordinary_verdict"
    if planned == 0 or result.testsRun != planned or result.shouldStop:
        return "UNKNOWN", "incomplete"
    return "PASS", None


def _check(name):
    # Load test code only for this opt-in offline command. No discovery, network
    # or worker process. Do not copy tracebacks or local paths into the report.
    import unittest

    origin, selector, method = CHECKS[name]
    module = selector.split(".")[0]
    test = f"benchmarks.tests.test_{selector}.test_{method}"
    root = Path(__file__).resolve().parents[1]
    item = dict(origin=origin, test=test, input_sha256=None, planned=1, executed=0,
                status="UNKNOWN", reason="unavailable")
    try:
        paths = (f"tests/test_{module}.py", *INPUTS[origin])
        item["input_sha256"] = digest({p: sha256((root / p).read_bytes()).hexdigest() for p in paths})
        loader = unittest.TestLoader()
        suite = loader.loadTestsFromName(test)
        if loader.errors:
            return item
        if suite.countTestCases() != 1:
            item["reason"] = "ambiguous_selection"
            return item
        result = unittest.TestResult()
        suite.run(result)
        item["executed"] = result.testsRun
        item["status"], item["reason"] = _outcome(result, item["planned"])
    except (OSError, ImportError, AttributeError, TypeError, ValueError, SyntaxError):
        return item
    return item


def assess(required, results):
    """Classify a set of required harness checks. Missing evidence cannot pass."""
    required = tuple(required)
    if not required or len(required) != len(set(required)):
        raise ValueError("expected unique required checks")
    failed, unknown = [], []
    for key in required:
        row = results.get(key, {})
        if row.get("status") == "FAIL":
            failed.append(key)
        elif (row.get("status") != "PASS" or not row.get("input_sha256")
              or row.get("reason") is not None or type(row.get("planned")) is not int
              or row["planned"] <= 0 or type(row.get("executed")) is not int
              or row["planned"] != row["executed"]):
            unknown.append(key)
    return dict(status="REJECTED" if failed else "UNRESOLVED" if unknown else "ELIGIBLE",
                required=required, checks=len(required), passed=len(required) - len(failed) - len(unknown),
                failed=failed, unknown=unknown)


def run(claims=None):
    """Exercise each shared check once. Eligibility describes harness behavior only."""
    selected = tuple(CLAIMS if claims is None else claims)
    if not selected or len(set(selected)) != len(selected) or not set(selected) <= CLAIMS.keys():
        raise ValueError("expected distinct known claims")
    policy = {name: CLAIMS[name] for name in selected}
    controls = {name: _check(name) for name in dict.fromkeys(k for row in policy.values() for k in row)}
    pins = {k: (v["test"], v["input_sha256"]) for k, v in controls.items()}
    return {
        "schema": SCHEMA, "scope": "offline harness controls only",
        "unit": "regression check", "model_calls": 0, "exploratory_outcomes": None, "verified_participant_outcomes": None,
        "product_benefit": None, "provider_tokens": None,
        "control_revision": digest([SCHEMA, sha256(Path(__file__).read_bytes()).hexdigest(), policy, pins]),
        "checks": controls,
        "claims": {name: assess(required, controls) for name, required in policy.items()},
    }


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claim", action="append", choices=tuple(CLAIMS))
    report = run(parser.parse_args().claim)
    sys.stdout.buffer.write(canonical_json(report))
    if any(v["status"] != "ELIGIBLE" for v in report["claims"].values()):
        sys.exit(2)
