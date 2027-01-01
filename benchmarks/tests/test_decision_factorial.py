"""Model-free factorial controls. Run as a module for the full scripted campaign."""

import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.adapters.completion import CompletionHost
from benchmarks.decision_replay.factorial import _aggregate, analysis_digest, collect, factorial_report
from benchmarks.decision_replay.packets import verify_replay
from benchmarks.decision_replay.pilot import PLAN, REPEATS, cases, schedule
from benchmarks.decision_replay.pilot_analysis import GROUPS, freeze, readback
from benchmarks.decision_replay.scoring import _diagnose
from benchmarks.harness.campaign_authority import admit_campaign
from benchmarks.harness.identity import digest
from benchmarks.harness.suite import load_suite
from benchmarks.tests.test_model_completion import KEY, fixture_repository, signed_capture


def _script(case, slot, *, errors):
    key, cell = case.case_id, slot.packet.cell
    decision, citations = (case.uncertain, case.uncertainty_support) if cell in "AB" else (
        case.answer, case.support)
    if errors:
        if (key, cell) in {("H1", "C"), ("T1", "D")}:
            decision, citations = case.uncertain, case.uncertainty_support
        elif slot.replicate_id == REPEATS[0]:
            decision = {("H2", "A"): case.answer, ("T2", "B"): "absent",
                        ("T3", "B"): "direct"}.get((key, cell), decision)
    return dict(target=case.target, decision=decision, citations=list(citations))


def _population(errors=False):
    index = {c.case_id: c for c in cases()}
    rows = []
    for slot in schedule():
        key = slot.packet.case_id
        response = _script(index[key], slot, errors=errors)
        fields = _diagnose(index[key], slot, response)
        rows.append(dict(case=key, cell=slot.packet.cell, replicate_id=slot.replicate_id,
                         status="FAIL" if fields["errors"] else "PASS",
                         delivery={"packet": slot.packet.summary()},
                         costs={"packet_bytes": slot.packet.summary()["bytes"]}, **fields))
    return rows


def _report(rows):
    return _aggregate(rows, GROUPS, REPEATS)


class FactorialTests(unittest.TestCase):
    def test_perfect_reader_and_length_confound(self):
        report = _report(_population())
        self.assertEqual(report["scheduled"], 96)
        self.assertEqual(analysis_digest(PLAN, GROUPS),
                         "44c8c43b994b24cc83514481408e1b28f31f50324415617c89c17a03669613c9")
        for name, effect in report["contrasts"].items():
            self.assertEqual(effect["justified"]["overall"]["ties"], 12)
            self.assertEqual(effect["resolved"]["overall"]["difference"],
                             1 if name.startswith("coverage") else 0)
            self.assertEqual(effect["packet_bytes"]["overall"]["difference"],
                             -28.25 if name.startswith("coverage") else 0)
            self.assertIsNone(effect["total_tokens"]["overall"]["difference"])

    def test_reversed_effects_and_case_sensitivity(self):
        report = _report(_population(errors=True))
        effect = report["contrasts"]["grouping_present"]["resolved"]
        self.assertEqual(effect["overall"], dict(cases=12, complete=12, wins=1, losses=1,
                                                ties=10, difference=0))
        self.assertEqual(effect["repositories"]["Hashmarks"]["difference"], 1/6)
        self.assertEqual(effect["repositories"]["tokenizer-engine"]["difference"], -1/6)
        self.assertEqual(effect["leave_one_out"]["H1"], -1/11)
        self.assertEqual(effect["leave_one_out"]["T1"], 1/11)
        interaction = report["contrasts"]["interaction"]["justified"]
        self.assertEqual(interaction["cases"]["H2"]["difference"], -0.5)
        self.assertEqual(interaction["cases"]["T2"]["difference"], 0.5)
        self.assertEqual(report["by_cell"]["A"]["counts"]["unsupported_claim"], 1)
        self.assertEqual(report["by_cell"]["B"]["counts"]["unsupported_claim"], 2)
        self.assertEqual(report["by_cell"]["B"]["counts"]["false_confirmation"], 1)
        self.assertEqual(report["by_cell"]["B"]["counts"]["unsupported_absence"], 1)

    def test_partial_usage_and_failures_stay_separate(self):
        rows = _population()
        for row in rows:
            row["costs"]["total_tokens"] = 20 if row["cell"] in "AC" else 30
            row["costs"]["cached_tokens"] = 1 if row["cell"] in "AC" else 2
        rows[0]["costs"]["total_tokens"] = None
        report = _report(rows)
        withheld = report["contrasts"]["grouping_withheld"]
        self.assertIsNone(withheld["total_tokens"]["overall"]["difference"])
        self.assertEqual(withheld["justified"]["overall"]["ties"], 12)
        self.assertEqual(withheld["cached_tokens"]["overall"]["positive"], 12)
        self.assertNotIn("wins", withheld["cached_tokens"]["overall"])
        self.assertEqual(report["contrasts"]["grouping_present"]["total_tokens"]
                         ["overall"]["difference"], 10)
        rows[0].update(status="FAIL", gradeable=False, errors=["malformed_answer"])
        self.assertIsNone(_report(rows)["contrasts"]["coverage_flat"]["resolved"]
                          ["overall"]["difference"])

    def test_regrouping_cannot_override_the_analysis(self):
        changed = dict(GROUPS, H1="another repository")
        with self.assertRaisesRegex(ValueError, "analysis differs"):
            factorial_report(None, cases(), repositories=changed, expected_digest=PLAN,
                             expected_analysis=analysis_digest(PLAN, GROUPS), results_root=None)

    def test_unavailable_slots_cannot_be_ties(self):
        rows = _population()
        for bad in (rows[1:], rows + [rows[0]]):
            with self.assertRaisesRegex(ValueError, "slot"):
                _report(bad)
        self.assertEqual(rows[0]["cell"], "A")
        rows[0].update(status="INTERRUPTED", gradeable=False, delivery=None, costs={})
        effects = _report(rows)["contrasts"]
        for name in ("interaction", "coverage_flat", "grouping_withheld"):
            x = effects[name]["justified"]
            self.assertIsNone(x["overall"]["difference"])
            self.assertEqual(x["overall"]["ties"], 11)
            self.assertEqual(x["cases"]["H1"]["matched_repeats"], 1)
            self.assertEqual(x["leave_one_out"]["H1"], 0)
            self.assertIsNone(x["leave_one_out"]["T1"])
        self.assertEqual(effects["grouping_present"]["resolved"]["overall"]["ties"], 12)
        for row in rows:
            row.update(status="UNLAUNCHED", gradeable=False, delivery=None, costs={})
        cells = _report(rows)["by_cell"]
        self.assertIsNone(cells["B"]["resolved_per_gradeable"])
        self.assertEqual(cells["B"]["unknown"], 24)


def sealed_control(root):
    """Exercise all 96 assignments with public test signatures and no inference."""
    reviewed = cases()
    index = {c.case_id: c for c in reviewed}
    repo = root / "inert"
    model = dict(model="offline/control", weights_sha256=digest("pilot-weights"),
                 provider=dict(host_build_sha256=digest("pilot-build"),
                               runtime_sha256=digest("pilot-runtime")),
                 temperature=0, max_tokens=128)
    design = freeze(root / "suite", model=model, repository=fixture_repository(repo),
                    timeout_seconds=30)
    pin = design["plan_sha256"]
    suite = load_suite(root / "suite")
    slots = verify_replay(suite, reviewed, expected_digest=pin)
    results = root / "results"
    options = dict(suite=suite, harness_root=repo, local_source=repo, cache_root=root / "cache",
                   work_root=root / "work", results_root=results)
    rows = suite.trial_definitions()
    campaign = admit_campaign(rows=rows, **options)
    history = []

    def exchange(expected, request, timeout):
        slot = slots[len(history)]
        if (expected.definition_id, expected.replicate_id) != (slot.definition_id, slot.replicate_id):
            raise AssertionError("scripted launch order changed")
        history.append(expected.definition_id)
        response = _script(index[slot.packet.case_id], slot, errors=True)
        return signed_capture(expected, request, json.dumps(response), KEY)

    def report():
        return readback(root / "suite", results, plan=pin, analysis=design["analysis_sha256"])

    host = CompletionHost(campaign["campaign_id"], "reader", KEY, exchange)
    initial = report()
    final = collect(**options, cases=reviewed, repositories=GROUPS, expected_digest=pin,
                    expected_analysis=design["analysis_sha256"], campaign=campaign,
                    completion_host=host)
    expected = _report(_population(errors=True))
    for name, effects in final["contrasts"].items():
        for metric, effect in effects.items():
            if metric not in ("answer_bytes", "exchange_us") and effect != expected["contrasts"][name][metric]:
                raise AssertionError(f"sealed control differs for {name} {metric}")
    if len(set(history)) != len(slots) or final != report():
        raise AssertionError("scripted readback changed")
    summary = final["readback"]["decisions"]["summary"]
    if summary["statuses"] != {"PASS": 89, "FAIL": 7}:
        raise AssertionError("scripted outcomes differ")
    return {"scope": "scripted control only", "model_calls": 0,
            "initial": initial["readback"]["decisions"]["summary"], "final": summary,
            "contrasts": {name: {metric: group["overall"] for metric, group in data.items()
                                 if metric != "exchange_us"}
                          for name, data in final["contrasts"].items()}}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(sealed_control(Path(temp)), sort_keys=True, indent=2))
