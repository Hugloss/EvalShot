"""Scripted, sealed completion controls. Running the module prints sanitized counts."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.adapters.completion import CompletionHost
from benchmarks.decision_replay.controls import controls, inputs
from benchmarks.decision_replay.manifest import resolve_case
from benchmarks.decision_replay.packets import Assignment, packets, verify_replay, write_replay
from benchmarks.decision_replay.scoring import _diagnose, _observation, decision_report
from benchmarks.harness.campaign_authority import admit_campaign, read_launch_lineage
from benchmarks.harness.identity import digest
from benchmarks.harness.runner import run_trial
from benchmarks.harness.suite import load_suite
from benchmarks.tests.test_decision_manifest import inventory_case
from benchmarks.tests.test_model_completion import KEY, fixture_repository, signed_capture


def answer(decision, *ids, target="core.render"):
    return {"target": target, "decision": decision, "citations": sorted(ids)}


def scripted_answers():
    # Deliberately independent of the generated oracle. Index by case, cell and repeat.
    binding, late, easy = "39acdbd1", "a951fc08", "127aa9d3"
    return {
        ("late", "A", 13): answer("insufficient", binding),
        ("late", "B", 13): answer("absent", binding),
        ("late", "C", 13): answer("registration", binding, late),
        ("late", "D", 13): answer("direct", binding, late),
        ("late", "D", 29): answer("registration", binding, "e67a23bc"),
        ("late", "C", 29): answer("registration", binding, "17bbfd30"),
        ("late", "B", 29): answer("registration", binding),
        ("late", "A", 29): '{"target":"core.render","decision":"absent","decision":"insufficient",'
                           '"citations":["39acdbd1"]}',
        ("easy", "B", 13): answer("insufficient", binding),
        ("easy", "C", 13): answer("direct", binding, easy),
        ("easy", "D", 13): answer("direct", binding, "deadbeef"),
        ("easy", "A", 13): None,
        ("easy", "A", 29): answer("direct", binding, easy),
        ("easy", "D", 29): answer("direct", binding, easy),
        ("easy", "C", 29): answer("direct", binding, easy),
        ("easy", "B", 29): answer("insufficient", binding),
    }


def exercise(root, usage=None):
    cases = controls()
    repo = root / "inert"
    suite_root = root / "suite"
    model = dict(model="offline/control", weights_sha256=digest("weights"),
                 provider=dict(host_build_sha256=digest("build"), runtime_sha256=digest("runtime")),
                 temperature=0, max_tokens=96)
    pin = write_replay(suite_root, cases, model=model, repository=fixture_repository(repo),
                       replicate_ids=(13, 29), timeout_seconds=30)
    suite = load_suite(suite_root)
    results = root / "results"
    options = dict(suite=suite, harness_root=repo, local_source=repo, cache_root=root / "cache",
                   work_root=root / "work", results_root=results)
    rows = suite.trial_definitions()
    assignments = verify_replay(suite, cases, expected_digest=pin)
    campaign = admit_campaign(rows=rows, **options)
    scripts = scripted_answers()
    selected = {s.definition_id: (s.packet.case_id, s.packet.cell, s.replicate_id) for s in assignments}

    def exchange(expected, request, timeout):
        value = scripts.pop(selected[expected.definition_id])
        if value is None:
            raise TimeoutError("synthetic interruption")
        raw = value if isinstance(value, str) else json.dumps(value)
        return signed_capture(expected, request, raw, KEY,
                              usage=usage(selected[expected.definition_id]) if usage else None)

    def report():
        return decision_report(suite, cases, expected_digest=pin, results_root=results)

    host = CompletionHost(campaign["campaign_id"], "reader", KEY, exchange)
    initial = report()
    for i, row in enumerate(rows):
        result = run_trial(**options, campaign=campaign, task_id=row["task_id"],
                           condition_id=row["condition_id"], trial_index=row["trial"],
                           completion_host=host)
        if i == len(rows) - 2:
            held = root / "temporary-unavailable"
            result.result_dir.rename(held)
            try:
                partial = report()
            finally:
                held.rename(result.result_dir)
    if scripts:
        raise AssertionError("scripted assignments were skipped")
    return initial, partial, report(), report, suite, assignments, campaign


class DecisionScoringTests(unittest.TestCase):
    def test_verified_denominators_and_negative_controls(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        initial, partial, full, reread, suite, slots, campaign = exercise(root)
        self.assertEqual(initial["summary"]["statuses"], {"UNLAUNCHED": 16})
        self.assertIsNone(initial["summary"]["resolved_per_gradeable"])
        self.assertEqual(partial["summary"]["observed"], 14)
        self.assertEqual(partial["summary"]["statuses"]["MISSING"], 1)
        self.assertEqual(partial["summary"]["statuses"]["UNLAUNCHED"], 1)
        self.assertEqual(full, reread())
        summary = full["summary"]
        self.assertEqual(summary["statuses"], {"PASS": 7, "FAIL": 8, "INCOMPLETE": 1})
        self.assertEqual((summary["scheduled"], summary["observed"], summary["oracle_graded"],
                          summary["gradeable_decisions"], summary["unknown_decisions"]),
                         (16, 16, 15, 14, 2))
        self.assertEqual((summary["resolved"], summary["warranted_uncertainty"]), (4, 3))
        self.assertEqual(summary["resolved_per_scheduled"], 4/16)
        self.assertEqual(summary["resolved_per_gradeable"], 4/14)
        self.assertEqual(summary["errors"]["malformed_answer"], 1)
        self.assertEqual(summary["errors"]["false_confirmation"], 1)
        self.assertEqual(summary["errors"]["unsupported_absence"], 1)
        self.assertEqual(summary["errors"]["hidden_citation"], 2)
        self.assertEqual(summary["errors"]["unknown_citation"], 1)
        self.assertEqual(summary["errors"]["wrong_target"], 1)
        self.assertEqual(summary["errors"]["unsupported_correct_answer"], 5)
        self.assertEqual(full["by_cell"]["A"]["resolved"], 0)
        self.assertEqual(full["by_cell"]["C"]["resolved"], 3)
        self.assertNotIn("core.render", json.dumps(full))
        self.assertNotIn(str(root), json.dumps(full))

        claims, _ = read_launch_lineage(root / "results", campaign)
        first, second = slots[:2]
        saved = root / "results" / claims[first.definition_id]["trial_id"] / "result.json"
        receipt = json.loads(saved.read_bytes())
        with self.assertRaisesRegex(ValueError, "unbound"):
            _observation(suite, controls()[0], second, receipt)
        receipt["scoring"]["oracle_grade"]["passed"] = False
        with self.assertRaisesRegex(ValueError, "frozen oracle"):
            _observation(suite, controls()[0], first, receipt)
        reused = deepcopy(claims)
        reused[second.definition_id]["trial_id"] = reused[first.definition_id]["trial_id"]
        with patch("benchmarks.decision_replay.scoring.read_launch_lineage", return_value=(reused, {})):
            with self.assertRaisesRegex(ValueError, "reused"):
                reread()
        # Trial identities must also be checked without a receipt to compare.
        first_key, second_key = first.definition_id, second.definition_id
        others = deepcopy(claims)
        first_claim = others.pop(first_key)
        second_claim = others.pop(second_key)
        (root / "results" / first_claim["trial_id"]).rename(root / "held-one")
        (root / "results" / second_claim["trial_id"]).rename(root / "held-two")
        try:
            lineage = "benchmarks.decision_replay.scoring.read_launch_lineage"
            with patch(lineage, return_value=(others, {first_key: [first_claim]})):
                interrupted = reread()["rows"][0]
                self.assertEqual(interrupted["status"], "INTERRUPTED")
                self.assertEqual(interrupted["trial_id"], first_claim["trial_id"])
            with patch(lineage, return_value=(others, {first_key: [second_claim]})):
                with self.assertRaisesRegex(ValueError, "admitted assignment"):
                    reread()
            swapped = {**others, first_key: second_claim, second_key: first_claim}
            with patch(lineage, return_value=(swapped, {})):
                with self.assertRaisesRegex(ValueError, "admitted assignment"):
                    reread()
            with patch(lineage, return_value=(others, {first_key: [next(iter(others.values()))]})):
                with self.assertRaisesRegex(ValueError, "reused"):
                    reread()
        finally:
            (root / "held-one").rename(root / "results" / first_claim["trial_id"])
            (root / "held-two").rename(root / "results" / second_claim["trial_id"])
        saved.write_bytes(saved.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "invalid replay bundle"):
            reread()

    def test_closed_absence_and_excessive_abstention(self):
        manifest, sources = inventory_case()
        case = resolve_case(manifest, sources, expected_digest=digest(manifest))
        a, _, c, _ = packets(case, last=True)
        for packet, expected in ((a, False), (c, True)):
            slot = Assignment("x", 1, packet)
            absent = _diagnose(case, slot, answer("empty", *case.support, target="one"))
            self.assertEqual(absent["resolved"], expected)
            self.assertEqual("unsupported_absence" in absent["errors"], not expected)
            inspect = _diagnose(case, slot, answer("inspect", *case.uncertainty_support, target="one"))
            self.assertEqual(inspect["warranted_uncertainty"], not expected)
            wrong = _diagnose(case, slot, answer("empty", *case.support, target="two"))
            self.assertIn("wrong_target", wrong["errors"])
            self.assertFalse(wrong["resolved"])

    def test_shadowed_spelling_is_not_a_call_to_the_import(self):
        from hashlib import sha256
        manifest, sources = inputs("easy")
        sources["use.py"] = b"from core import render as draw\ndef demo(draw): return draw(1)\n"
        manifest["sources"]["use.py"] = sha256(sources["use.py"]).hexdigest()
        manifest.update(case_id="shadow", revision="shadow-v1", closed_scope=True, answer="absent",
                        question="Does demo contain a statically bound call to the import? "
                                 "The entire function is given on its definition line if present.")
        case = resolve_case(manifest, sources, expected_digest=digest(manifest))
        slot = Assignment("x", 1, packets(case, last=True)[2])
        result = _diagnose(case, slot, answer("direct", *case.support))
        self.assertTrue(result["citations_valid"])
        self.assertFalse(result["resolved"])
        self.assertIn("false_confirmation", result["errors"])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        before, partial, full, *_ = exercise(Path(temp))
    print(json.dumps({"scope": "scripted-controls", "before": before["summary"],
                      "partial": partial["summary"], "complete": full["summary"]},
                     sort_keys=True, indent=2))
