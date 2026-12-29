"""Offline comparison controls with synthetic observations."""

import tempfile
import unittest
from pathlib import Path

from benchmarks.ac06_comparison import (
    UNKNOWN,
    by_host_revision,
    campaign_bound,
    capture_ruff_pin,
    check_comparability,
    contrast_isolates,
    economics,
    presentation_observation,
    readiness_blockers,
    ruff_applicability,
    validate_ruff_pin,
)

RUFF = {
    "version": "1.2.3",
    "executable_sha256": "f" * 64,
    "config": "none",
    "options": ["check"],
}
SUBJECT = {"source_commit": "a" * 40, "clean_tree": True, "executable_sha256": "e" * 64}


def cell(arm, **changes):
    return {
        "suite_revision": "v1",
        "family": "UNDER",
        "task_id": "task",
        "input_sha256": "a" * 64,
        "settings_sha256": "b" * 64,
        "native_tools_sha256": "c" * 64,
        "budget_sha256": "d" * 64,
        "replicate_id": 1,
        "host": "host",
        "engine_revision": "r1",
        "arm": arm,
        "ruff_pin": RUFF,
        "hashmarks_pin": SUBJECT,
        "ruff_present": arm in ("B", "D"),
        "hashmarks_present": arm in ("C", "D"),
        "ruff_invoked": False,
        "hashmarks_invoked": False,
        **changes,
    }


class ComparisonTests(unittest.TestCase):
    def test_isolation_and_applicability(self):
        for a, b, tool in (
            ("A", "C", "hashmarks"),
            ("B", "D", "hashmarks"),
            ("A", "B", "ruff"),
            ("C", "D", "ruff"),
        ):
            self.assertEqual(contrast_isolates(a, b), tool)
            self.assertTrue(check_comparability([cell(a), cell(b)])["comparable"])
        for family in ("MOD", "VERIFY", "UNDER", "FLOW", "ARCH"):
            self.assertEqual(
                ruff_applicability(family, python_target=False), "non-applicable"
            )
            self.assertEqual(
                ruff_applicability(family, python_target=True),
                "applicable" if family in ("MOD", "VERIFY") else "diagnostic-only",
            )

    def test_invalid_or_incomplete_contrasts(self):
        for rows in (
            [],
            [{}],
            [cell("A")],
            [cell("A"), cell("A")],
            [cell("A"), cell("D")],
            [cell("A"), cell("Z")],
            [cell("A", host=None), cell("C", host=None)],
            [cell("A", host=" unknown "), cell("C", host=" unknown ")],
            [cell("A", hashmarks_pin={}), cell("C", hashmarks_pin={})],
            [cell("A", hashmarks_invoked=True), cell("C")],
            [cell("B", ruff_pin=None), cell("D", ruff_pin=None)],
        ):
            self.assertFalse(check_comparability(rows)["comparable"])
        for key in (
            "host",
            "task_id",
            "engine_revision",
            "replicate_id",
            "settings_sha256",
            "input_sha256",
            "native_tools_sha256",
            "budget_sha256",
            "suite_revision",
            "ruff_pin",
            "hashmarks_present",
        ):
            with self.subTest(key=key):
                self.assertFalse(
                    check_comparability([cell("A"), cell("C", **{key: None})])[
                        "comparable"
                    ]
                )
        self.assertFalse(
            check_comparability([cell("A"), cell("C", ruff_present=True)])["comparable"]
        )
        result = check_comparability([cell("A"), cell("C", hashmarks_invoked=None)])
        self.assertTrue(result["comparable"])
        self.assertEqual(result["unknowns"], ["C.hashmarks_invoked"])

    def test_missing_costs_are_not_zero_and_failures_stay_in_cost_numerator(self):
        rows = [
            cell("C", verified_success=True, tokens=4, hashmarks_invoked=True),
            cell(
                "C",
                replicate_id=2,
                verified_success=False,
                tokens=6,
                hashmarks_invoked=None,
            ),
        ]
        result = economics(rows)
        self.assertEqual(result["success_rate"], 0.5)
        self.assertEqual(result["costs"]["tokens"]["per_verified_success"], 10)
        self.assertEqual(result["costs"]["tokens"]["per_assignment"], 5)
        self.assertEqual(
            result["invocation"]["hashmarks"], {"observed": 1, "unknown": 1}
        )
        self.assertIsNone(result["costs"]["exposure_bytes"]["per_assignment"])
        self.assertIsNone(
            economics(rows[1:])["costs"]["tokens"]["per_verified_success"]
        )
        rows[1].update(verified_success=None, tokens=None)
        self.assertIsNone(economics(rows)["success_rate"])
        self.assertIsNone(economics(rows)["costs"]["tokens"]["per_verified_success"])
        self.assertFalse(result["causal"])

    def test_groups_do_not_collide_or_pool_arms(self):
        rows = [
            cell("A", host="x|y", engine_revision="z"),
            cell("A", host="x", engine_revision="y|z"),
            cell("C", host="x", engine_revision="y|z"),
            cell("C", host=None),
        ]
        result = by_host_revision(rows)
        self.assertEqual(len(result["cells"]), 3)
        self.assertEqual(result["unknown_identity"], 1)
        with self.assertRaises(ValueError):
            economics(rows)

    def test_duplicate_or_cross_family_economics_cannot_be_pooled(self):
        one = cell("C", verified_success=True, tokens=1)
        two = cell("C", family="MOD", verified_success=False, tokens=20)
        self.assertEqual(len(by_host_revision([one, two])["cells"]), 2)
        self.assertFalse(check_comparability([cell("A"), two])["comparable"])
        for rows in ([one, two], [one, one], [cell("C", replicate_id=True)]):
            with self.assertRaises(ValueError):
                economics(rows)
        self.assertEqual(
            by_host_revision([cell("A", family=None)])["unknown_identity"], 1
        )

    def test_request_requires_capture(self):
        values = {
            "catalog": True,
            "native_output": True,
            "submitted_request": True,
            "interpretation": None,
        }
        self.assertEqual(
            presentation_observation(**values)["submitted_request"], UNKNOWN
        )
        self.assertIs(
            presentation_observation(**values, independently_captured=True)[
                "submitted_request"
            ],
            True,
        )

    def test_unqualified_pilot_and_budget(self):
        pilot = {
            "stable": True,
            "successes": 3,
            "failures": 3,
            "invocations": 2,
            "returns": 1,
        }
        params = {
            "pilot": pilot,
            "qualified_families": ["AC04", "AC05"],
            "revisions": ["r1", "r2"],
            "host_eligibility": {"h": True},
            "ruff_pin": RUFF,
            "cases": 6,
            "replicates": 2,
            "authorized_assignments": 96,
        }
        self.assertEqual(
            campaign_bound(cases=6, replicates=2, revisions=2, hosts=1, arms=4), 96
        )
        self.assertEqual(readiness_blockers(**params), [])
        for change in (
            {"authorized_assignments": True},
            {"authorized_assignments": 12},
            {"host_eligibility": {"h": "UNKNOWN"}},
            {"host_eligibility": {"Unknown": True}},
            {"revisions": ["known", "unknown"]},
            {"revisions": ["r1", "r1"]},
            {"qualified_families": []},
            {"ruff_pin": {}},
            *({"pilot": {**pilot, k: 0}} for k in pilot),
        ):
            self.assertTrue(readiness_blockers(**{**params, **change}))

    def test_capture_is_not_a_complete_pin(self):
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "ruff"
            exe.write_text("#!/bin/sh\necho 'ruff 1.2.3'\n")
            exe.chmod(0o700)
            observed = capture_ruff_pin(str(exe))
            self.assertEqual(observed["version"], "1.2.3")
            with self.assertRaises(ValueError):
                validate_ruff_pin(observed)
            exe.write_text("#!/bin/sh\necho 'ruff bogus'\n")
            with self.assertRaises(ValueError):
                capture_ruff_pin(str(exe))
