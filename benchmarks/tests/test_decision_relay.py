"""Small synthetic controls for the pinned public relay replay."""

from itertools import product
from pathlib import Path
import tempfile
import unittest

from benchmarks.decision_replay.relay_control import _summarize, relay_report


def ledger():
    rows = []
    for case, effort, comparator, rep in product(
        ("review751", "mixed"), ("low", "high"), ("bare", "baseline"), (85101, 85102)
    ):
        for arm in (comparator, "candidate"):
            warm = case == "mixed"
            rows.append({
                "id": f"job{len(rows)}", "case": case, "effort": effort,
                "interface": "MCP" if warm else "CLI", "cache": "warm" if warm else "cold",
                "comparator": comparator, "role": arm, "replicate": rep, "passed": True,
                "job_before_partner": arm == comparator, "handoff": "standard",
                "handoff_bytes": 100, "answer_bytes": 10, "answer_sha256": "a" * 64,
                "sync_ms": 3.124 if warm and arm != "bare" else None,
                "job_to_first_ms": 2.0, "first_to_last_ms": 7.0,
                "observations": [{"op": "search", "bytes": 50, "ms": 0.125}],
            })
    return rows


class RelayControlTests(unittest.TestCase):
    def test_strata_declines_and_regression(self):
        rows = ledger()
        rows[1]["observations"].append({"op": "search", "bytes": 20, "ms": 1.25})
        rows[1]["handoff"] = "clarified"
        result = _summarize(rows)
        self.assertEqual((result["offered"], result["unused"], result["used"]), (24, 24, 0))
        self.assertEqual((result["pairs"], result["standard_pairs"]), (16, 15))
        self.assertEqual(len(result["groups"]), 8)
        first = result["groups"][0]
        self.assertEqual([r["delta"] for r in first["replicates"]], [1, 0])
        self.assertIsNone(first["metrics"]["follow_ups"]["saved_percent"])
        self.assertEqual(first["metrics"]["relay_bytes"]["saved_percent"], -20)
        self.assertEqual(result["totals"]["repeated_kinds"], 1)
        self.assertEqual(result["totals"]["service_us"], 32 * 125 + 1250)
        self.assertEqual(result["totals"]["sync_us"], 12 * 3124)
        self.assertEqual(result["syncs"], 12)
        self.assertIsNone(first["metrics"]["sync_us"]["saved_percent"])

    def test_failures_preserved(self):
        rows = ledger()
        rows[1]["passed"] = False
        report = _summarize(rows)
        self.assertEqual(report["passed"], 31)
        first = report["groups"][0]
        self.assertFalse(first["replicates"][0]["after_passed"])
        self.assertIsNone(first["metrics"]["relay_bytes"]["saved_percent"])

    def test_missing_reused_mismatched_and_invented_usage(self):
        rows = ledger()
        for partial in (rows[:-1], rows[2:]):
            with self.assertRaisesRegex(ValueError, "missing relay"):
                _summarize(partial)
        for mutation, reason in [
            ({"id": rows[1]["id"]}, "reused"), ({"role": "candidate"}, "reused"),
            ({"cache": "warm"}, "unplanned"), ({"input_tokens": 1}, "unexpected"),
        ]:
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, reason):
                _summarize([dict(rows[0], **mutation), *rows[1:]])

    def test_reject_unpinned_plan(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "PLAN.md.txt").write_bytes(b"other revision")
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                relay_report(Path(root))
