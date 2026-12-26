"""Protocol controls can be replayed offline. No external runtime is started."""

import contextlib
import io
import json
import tempfile
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.receipt import is_complete_receipt
from benchmarks.sustained_coding.__main__ import main
from benchmarks.sustained_coding.examples import example, examples
from benchmarks.sustained_coding.execution import inspect_execution, read_pinned
from benchmarks.sustained_coding.protocol import POLICY, assignments, plan, public_task
from benchmarks.sustained_coding.score import report, score


def select(cohort="uninterrupted"):
    return next(row for row in assignments() if row["cohort"] == cohort)


class FrozenPilotTests(unittest.TestCase):
    def test_population_and_public_handoff(self):
        rows = assignments()
        self.assertEqual(len({r["trial_id"] for r in rows}), 56)
        self.assertEqual(len({r["definition_id"] for r in rows}), 56)
        self.assertEqual(POLICY["maximum_spend_usd"], 0)
        self.assertEqual(POLICY["schema"], "evalshot.sustained-coding/v2")
        self.assertIs(POLICY["live_authorized"], False)
        self.assertEqual(len(rows) * 90 * 60 * 1000, POLICY["maximum_total_ms"])
        counts = Counter((r["arm"], r["cohort"]) for r in rows)
        for arm in POLICY["arms"]:
            self.assertEqual(counts[arm, "control"], 1)
            for cohort in POLICY["cohorts"]:
                self.assertEqual(counts[arm, cohort], 9)
        for i in range(0, len(rows), 2):
            a, b = rows[i : i + 2]
            self.assertNotEqual(a["arm"], b["arm"])
            if i:
                self.assertEqual(rows[i - 1]["arm"], a["arm"])
            for name in (
                "replicate",
                "task",
                "cohort",
                "agent",
                "baseline_sha256",
                "prompt_sha256",
                "scope_sha256",
                "injection",
            ):
                self.assertEqual(a[name], b[name])
            public = public_task(a["task"])
            self.assertEqual(set(public), {"prompt", "write_roots", "fixture"})
            public["fixture"].clear()
        plan()["policy"]["minimum_span_ms"] = 0
        self.assertEqual(assignments(), rows)
        self.assertEqual(POLICY["minimum_span_ms"], 3_600_000)

    def test_all_planned_assignments_and_fixed_controls(self):
        expected = {
            "control": "EARLY_COMPLETION",
            "uninterrupted": "SUSTAINED",
            "recovery": "RECOVERED",
            "failover": "SWITCHED",
        }
        for row in assignments():
            with self.subTest(id=row["ordinal"]):
                result = score(row["trial_id"], *example(row))
                self.assertEqual(result["evidence_level"], "SCENARIO_ONLY")
                self.assertEqual(result["status"], expected[row["cohort"]])
        self.assertEqual(
            {k: v["status"] for k, v in examples()["controls"].items()},
            {
                **expected,
                "failed": "FAILED",
                "incomplete": "INCOMPLETE",
                "unknown": "UNVERIFIED",
                "tampered": "CONTAMINATED",
                "missing": "MISSING_EVIDENCE",
                "idle": "UNVERIFIED",
                "assisted": "INTERVENED",
            },
        )

    def test_cohort_keeps_missing_and_rejects_reuse(self):
        row = select()
        execution, observer = example(row)
        record = {"trial_id": row["trial_id"], "execution": execution, "observer": observer}
        outstanding = [
            r
            for r in assignments()
            if r["cohort"] == "uninterrupted"
            and r["arm"] == row["arm"]
            and r["trial_id"] != row["trial_id"]
        ]
        missing = {"trial_id": outstanding[0]["trial_id"]}
        result = report([record, missing])
        self.assertEqual(len(result["trials"]), 56)
        cohort = next(
            c
            for c in result["cohorts"]
            if c["cohort"] == "uninterrupted" and c["arm"] == row["arm"]
        )
        self.assertEqual(cohort["planned"], 9)
        self.assertEqual(cohort["supplied"], 2)
        self.assertEqual(cohort["distinct_tasks_supplied"], 2)
        self.assertEqual(cohort["statuses"], {"SUSTAINED": 1, "MISSING_EVIDENCE": 8})
        self.assertEqual(cohort["sustained_per_supplied"], 0.5)
        self.assertEqual(cohort["largest_gap_ms"], 1_200_000)
        self.assertTrue(
            all(
                c["sustained_per_supplied"] is None
                for c in result["cohorts"]
                if c["cohort"] != "uninterrupted"
            )
        )
        with self.assertRaises(ValueError):
            report([record, record])
        with self.assertRaises(ValueError):
            report([record, dict(record, trial_id=missing["trial_id"])])

    def test_cli_inspects_without_grading_and_writes_one_sealed_receipt(self):
        row = select()
        execution, observer = example(row)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            source, witness, report = (
                folder / "execution.json",
                folder / "observer.json",
                folder / "score",
            )
            source.write_bytes(canonical_json(execution))
            witness.write_bytes(canonical_json(observer))
            args = [
                "replay",
                "--execution",
                str(source),
                "--observer",
                str(witness),
                "--trial-id",
                row["trial_id"],
                "--observer-sha256",
                digest(observer),
                "--output",
                str(report),
            ]
            with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())) as output:
                self.assertEqual(
                    main(["inspect", "--execution", str(source), "--sha256", digest(execution)]), 0
                )
                self.assertNotIn("SUSTAINED", output.buffer.getvalue().decode())
                self.assertEqual(main(args), 0)
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(main(args), 2)
                    source.write_bytes(source.read_bytes() + b" ")
                    self.assertEqual(main(args[:-1] + [str(folder / "other")]), 2)
                    self.assertFalse((folder / "other").exists())
            self.assertTrue(is_complete_receipt(report))
            saved = json.loads((report / "result.json").read_bytes())
            self.assertEqual(saved, score(row["trial_id"], execution, observer))
            self.assertNotIn("outputs", json.dumps(saved))
            with self.assertRaises(ValueError):
                read_pinned(witness, digest(observer), limit=5)

    def test_rejects_duplicate_keys_and_invalid_lineage(self):
        import hashlib

        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "receipt"
            raw = b'{"value":1,"value":2}\n'
            path.write_bytes(raw)
            with self.assertRaises(ValueError):
                read_pinned(path, hashlib.sha256(raw).hexdigest())
        execution, _ = example(select("failover"))
        execution["runs"][-1]["previous_run_sha256"] = None
        with self.assertRaises(ValueError):
            inspect_execution(execution)


class SustainedReplayTests(unittest.TestCase):
    def setUp(self):
        self.row = select()
        self.execution, self.witness = example(self.row)
        self.step = self.execution["runs"][0]["steps"][0]

    def replay(self):
        return score(self.row["trial_id"], self.execution, self.witness)

    def test_exact_hour_and_twenty_minute_gap_pass_once(self):
        result = self.replay()
        self.assertEqual(
            (result["status"], result["span_ms"], result["largest_gap_ms"]),
            ("SUSTAINED", 3_600_000, 1_200_000),
        )
        self.assertEqual(len(result["gains"]), 6)
        self.assertEqual(self.replay(), result)
        self.witness["samples"][0]["settled_ms"] += 1
        self.assertEqual(self.replay()["status"], "VERIFIED_NOT_SUSTAINED")
        self.assertNotEqual(self.replay()["score_id"], result["score_id"])

    def test_no_credit_for_setup_reporting_or_slow_verification(self):
        self.witness["samples"][-2]["settled_ms"] -= 1
        self.assertEqual(self.replay()["status"], "VERIFIED_NOT_SUSTAINED")
        self.witness["samples"][-1]["captured_ms"] -= 150_000
        self.assertEqual(self.replay()["status"], "UNVERIFIED")
        self.witness["final"]["settled_ms"] = 5_400_001
        self.assertEqual(self.replay()["status"], "INCOMPLETE")

    def test_final_capture_has_the_same_inclusive_limit_in_every_cohort(self):
        for cohort, status in (
            ("control", "EARLY_COMPLETION"),
            ("uninterrupted", "SUSTAINED"),
            ("recovery", "RECOVERED"),
            ("failover", "SWITCHED"),
        ):
            row = select(cohort)
            execution, observer = example(row)
            final = observer["final"]
            for duration, expected in ((60_000, status), (60_001, "UNVERIFIED")):
                with self.subTest(cohort=cohort, duration=duration):
                    final["settled_ms"] = final["captured_ms"] + duration
                    observer["covered_until_ms"] = final["settled_ms"]
                    result = score(row["trial_id"], execution, observer)
                    self.assertEqual(result["status"], expected)

    def test_green_repeats_and_reverted_gains_do_not_count(self):
        samples = self.witness["samples"]
        samples[-2]["outputs"] = deepcopy(samples[-1]["outputs"])
        self.assertEqual(self.replay()["span_ms"], 2_400_000)
        for sample in samples[:-1]:
            sample["outputs"] = deepcopy(self.witness["baseline"]["outputs"])
        result = self.replay()
        self.assertEqual(result["span_ms"], 0)
        self.assertEqual(result["status"], "VERIFIED_NOT_SUSTAINED")

    def test_retracted_early_gain_loses_its_timestamp(self):
        samples = self.witness["samples"]
        samples[1]["outputs"] = deepcopy(self.witness["baseline"]["outputs"])
        result = self.replay()
        self.assertEqual(result["regressions"], 1)
        self.assertEqual(result["first_ms"], samples[2]["settled_ms"])
        self.assertEqual(result["status"], "VERIFIED_NOT_SUSTAINED")

    def test_literal_clean_is_no_oracle(self):
        outputs = self.witness["final"]["outputs"]
        name = list(outputs)[-1]
        outputs[name] = "CLEAN"
        self.assertEqual(self.replay()["status"], "CONTAMINATED")
        self.witness["samples"][-1]["outputs"][name] = "CLEAN"
        self.assertEqual(self.replay()["status"], "FAILED")
        del outputs[name]
        self.assertEqual(self.replay()["status"], "MISSING_EVIDENCE")

    def test_no_splicing_or_relabeling(self):
        self.witness["sessions"].append(digest("different"))
        self.assertEqual(self.replay()["status"], "UNVERIFIED")
        self.witness["sessions"].pop()
        self.witness["subject"]["dirty"] = 0
        self.assertEqual(self.replay()["status"], "CONTAMINATED")
        with self.assertRaises(ValueError):
            score("0" * 64, self.execution, self.witness)
        self.assertEqual(score(self.row["trial_id"], None, None)["status"], "MISSING_EVIDENCE")

    def test_intervention_evidence_spans_admission_through_final_verification(self):
        for kind in (
            "instruction",
            "manual_edit",
            "restart",
            "credential_repair",
            "retry",
            "approval",
        ):
            self.witness["interventions"] = [
                {
                    "kind": kind,
                    "at_ms": self.witness["covered_until_ms"],
                    "reason_sha256": digest(kind),
                }
            ]
            self.assertEqual(self.replay()["status"], "INTERVENED")
        self.witness["interventions"] = []
        self.witness["covered_until_ms"] -= 1
        self.assertEqual(self.replay()["status"], "UNVERIFIED")

    def test_shorter_step_overrides_profile(self):
        self.step.update(step_timeout_seconds=3600, effective_timeout_seconds=3600)
        self.witness["execution_sha256"] = digest(self.execution)
        self.assertEqual(self.replay()["status"], "UNVERIFIED")

    def test_one_worker_does_not_establish_native_continuity(self):
        self.witness["native_session"]["continuous"] = None
        self.assertEqual(self.replay()["status"], "UNVERIFIED")
        del self.witness["native_session"]
        self.assertEqual(self.replay()["status"], "UNVERIFIED")

    def test_early_checks_repeated_after_an_hour_cannot_extend_the_span(self):
        samples = self.witness["samples"]
        for sample in samples[:-1]:
            sample["outputs"] = deepcopy(samples[-1]["outputs"])
        result = self.replay()
        self.assertEqual(result["status"], "VERIFIED_NOT_SUSTAINED")
        self.assertEqual(result["span_ms"], 0)
        self.assertGreater(result["largest_gap_ms"], 3_600_000)

    def test_wrong_preflight_source_or_model_is_ignored_as_progress(self):
        self.step["provider_sha256"] = digest("unapproved")
        self.witness["execution_sha256"] = digest(self.execution)
        self.assertEqual(self.replay()["status"], "CONTAMINATED")
        self.execution, self.witness = example(self.row)
        self.witness["preflight"]["initial_source_sha256"] = digest("another")
        self.assertEqual(self.replay()["status"], "CONTAMINATED")

    def test_physical_attempt_and_settlement_are_required(self):
        for field, value in (
            ("forced_termination", True),
            ("duration_ms", 1),
            ("process_quiescent", None),
            ("attempt", 2),
            ("physical_sha256", digest(4)),
            ("cancelled", True),
        ):
            with self.subTest(field=field):
                execution, witness = example(self.row)
                execution["runs"][0]["steps"][0]["attempts"][0][field] = value
                witness["execution_sha256"] = digest(execution)
                self.assertNotEqual(
                    score(self.row["trial_id"], execution, witness)["status"], "SUSTAINED"
                )

    def test_injections_require_actual_transition(self):
        for cohort in ("recovery", "failover"):
            row = select(cohort)
            execution, witness = example(row)
            if cohort == "recovery":
                execution["campaign"]["recoveries"] = [{}]
            else:
                execution["runs"][0]["steps"][0]["attempts"][0]["provider_failure"] = None
            witness["execution_sha256"] = digest(execution)
            self.assertIn(
                score(row["trial_id"], execution, witness)["status"],
                {"CONTAMINATED", "MISSING_EVIDENCE"},
            )

    def test_command_history_cannot_replace_the_interrupted_or_resumed_agent(self):
        for cohort in ("recovery", "failover"):
            row = select(cohort)
            for position in (0, 1):
                for change in ("command", "no attempt"):
                    with self.subTest(cohort=cohort, position=position, change=change):
                        execution, witness = example(row)
                        step = execution["runs"][position]["steps"][0]
                        if change == "command":
                            step.update(kind="command", native_agent=None, headless=None)
                        else:
                            step["attempts"].clear()
                            witness["sessions"].pop(position)
                        witness["execution_sha256"] = digest(execution)
                        result = score(row["trial_id"], execution, witness)
                        self.assertEqual(result["status"], "UNVERIFIED")

    def test_successful_labels_cannot_hide_bad_agent_or_verifier_evidence(self):
        for cohort in ("recovery", "failover"):
            row = select(cohort)
            for position in (1, 2):
                for field, value, expected in (
                    ("observed_returncode", 1, "INCOMPLETE"),
                    ("observed_returncode", False, "INVALID"),
                    ("provider_failure", "transient_refusal", "INCOMPLETE"),
                    ("attempt", 2, "UNVERIFIED"),
                    ("reason", "FAILED_EXIT", "INCOMPLETE"),
                ):
                    with self.subTest(cohort=cohort, position=position, field=field, value=value):
                        execution, witness = example(row)
                        step = execution["runs"][position]["steps"][0]
                        evidence = step["settlement"] if field == "reason" else step["attempts"][0]
                        evidence[field] = value
                        witness["execution_sha256"] = digest(execution)
                        result = score(row["trial_id"], execution, witness)
                        self.assertEqual(result["status"], expected)

    def test_only_the_linked_failed_provider_attempt_can_justify_a_switch(self):
        row = select("failover")
        for field, value in (("status", "PASSED"), ("observed_returncode", 0)):
            with self.subTest(field=field):
                execution, witness = example(row)
                step = execution["runs"][0]["steps"][0]
                evidence = step if field == "status" else step["attempts"][0]
                evidence[field] = value
                witness["execution_sha256"] = digest(execution)
                result = score(row["trial_id"], execution, witness)
                self.assertEqual(result["status"], "CONTAMINATED")

    def test_every_final_command_needs_its_own_successful_attempt(self):
        row = select("recovery")
        execution, witness = example(row)
        steps = execution["runs"][-1]["steps"]
        second = deepcopy(steps[0])
        second["step_sha256"] = digest("second verifier")
        second["attempts"][0]["physical_sha256"] = digest("second execution")
        steps.append(second)
        witness["sessions"].append(second["attempts"][0]["physical_sha256"])
        witness["execution_sha256"] = digest(execution)
        self.assertEqual(score(row["trial_id"], execution, witness)["status"], "RECOVERED")
        for check in steps:
            check["attempts"][0]["observed_returncode"] = 1
            witness["execution_sha256"] = digest(execution)
            self.assertEqual(score(row["trial_id"], execution, witness)["status"], "INCOMPLETE")
            check["attempts"][0]["observed_returncode"] = 0

    def test_campaign_state_must_connect_observer_agent_and_read_only_verifier(self):
        for cohort in ("recovery", "failover"):
            row = select(cohort)
            for change in ("baseline", "final", "resumption", "verifier input", "verifier edit"):
                with self.subTest(cohort=cohort, change=change):
                    execution, witness = example(row)
                    attempts = [r["steps"][0]["attempts"][0] for r in execution["runs"]]
                    other = digest("different workspace")
                    if change in ("baseline", "final"):
                        witness[change]["state_sha256"] = other
                    elif change == "resumption":
                        attempts[1]["before_sha256"] = other
                    elif change == "verifier input":
                        attempts[-1]["before_sha256"] = other
                    else:
                        # Matching the final witness must not excuse a verifier edit.
                        attempts[-1]["after_sha256"] = witness["final"]["state_sha256"] = other
                    witness["execution_sha256"] = digest(execution)
                    result = score(row["trial_id"], execution, witness)
                    self.assertEqual(result["status"], "CONTAMINATED")

    def test_partial_or_malformed_clock_never_becomes_zero(self):
        self.witness["samples"][0]["settled_ms"] = False
        self.assertEqual(self.replay()["status"], "INVALID")
        del self.witness["samples"][0]["settled_ms"]
        self.assertEqual(self.replay()["status"], "MISSING_EVIDENCE")

    def test_no_candidate_identity_reuse_with_different_results(self):
        one, two = self.witness["samples"][:2]
        two["source_sha256"] = one["source_sha256"]
        self.assertEqual(self.replay()["status"], "CONTAMINATED")

    def test_no_moving_failure_injection_after_later_gains(self):
        for cohort in ("failover", "recovery"):
            row = select(cohort)
            execution, observer = example(row)
            observer["injection"]["at_ms"] = observer["samples"][2]["settled_ms"]
            self.assertEqual(score(row["trial_id"], execution, observer)["status"], "CONTAMINATED")
