"""One independently graded format observation must bind the entire frozen export."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks.adapters.registry import build_oracle
from benchmarks.harness.model import Observation, TrialContext
from benchmarks.harness.suite import SuiteError, load_suite
from benchmarks.tests.test_command_semantic_oracle import semantic_result
from benchmarks.tests.test_edit_verifier_localization import SUITE

SOURCE = "hashmarks.task-change-impact.v1"
QUERY = "hashmarks.repository-intelligence-query.v1"
ENVELOPE = "hashmarks.evidence-presentation-envelope.v1"


def projection(fmt="compact"):
    return {
        "schema": "hashmarks.evidence-presentation.v1",
        "source_schema": SOURCE,
        "format": fmt,
        "supported": True,
        "coverage": "projection-only",
        "groups": [],
        **({"text": "résumé"} if fmt == "text" else {}),
    }


def encoded_projection(variant):
    if variant == "grouped-text":
        metadata = projection()
        del metadata["groups"]
        return (
            "Metadata: "
            + json.dumps(metadata)
            + "\nNo displayed findings in this projection\nUnprojected sections: []"
        )
    options = {"indent": 2} if variant == "typed-json" else {"separators": (",", ":")}
    return json.dumps(projection(), sort_keys=True, ensure_ascii=False, **options)


def production(variant, *, query=False):
    packet = {"schema": SOURCE, "changed": [], "surfaces": {}}
    response = (
        {
            "schema": QUERY,
            "surface": "impact",
            "producer_schema": SOURCE,
            "result": packet,
            "query_identity": "sha256:" + "a" * 64,
        }
        if query
        else packet
    )
    if variant == "native-json":
        return response
    if not query:
        response = {
            "schema": ENVELOPE,
            "operation": "change_impact",
            "result_mode": "default",
            "result": packet,
        }
    fmt = {
        "typed-json": "structured",
        "compact-json": "compact",
        "grouped-text": "text",
    }[variant]
    return {**response, "presentation": projection(fmt)}


def export(prompt: str, **changes) -> dict:
    row = {
        "prompt": prompt,
        "case_id": "case",
        "variant": "grouped-text",
        "study_axis": "encoding-only",
        "source_schema": SOURCE,
        "tool_response": encoded_projection("grouped-text"),
        "mcp_projection": {
            "schema": "hashmarks.mcp-projection.v1",
            "tools": ["find"],
            "source_contract_identity": "sha256:" + "a" * 64,
            "projection_identity": "sha256:" + "b" * 64,
            "instructions": "fixture",
        },
        **changes,
    }
    raw = json.dumps(
        row, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    response = row["tool_response"]
    if not isinstance(response, str):
        response = json.dumps(
            response, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        )
    return dict(
        row,
        trial_identity="sha256:" + hashlib.sha256(raw).hexdigest(),
        exported_response_utf8_bytes=len(response.encode()),
    )


class FormatTrialTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "suite"
        shutil.copytree(SUITE, self.root)
        self.task_file = self.root / "tasks/py-config.json"
        self.task = json.loads(self.task_file.read_text())
        self.row = export(self.task["prompt"])
        self.config = self.task["oracle"]["configuration"]
        self.config["format_trial_identity"] = self.row["trial_identity"]
        self.task["family"] = "evidence-format"

    def freeze(self):
        fixture = self.root / "arm.json"
        payload = json.dumps(self.row).encode()
        fixture.write_bytes(payload)
        self.task["fixtures"] = [
            {
                "target": "response.json",
                "artifact": "arm.json",
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        ]
        self.task_file.write_text(json.dumps(self.task))

    def repin(self, **changes):
        # Both hashes and the selected identity are regenerated. Old digests cannot
        # accidentally supply the rejection under test.
        self.row = export(self.task["prompt"], **changes)
        self.config["format_trial_identity"] = self.row["trial_identity"]
        self.freeze()

    def test_supported_axes_and_variants_with_native_and_query_envelopes(self):
        for query in (False, True):
            schema = QUERY if query else SOURCE
            for variant in (
                "native-json",
                "typed-json",
                "compact-json",
                "grouped-text",
            ):
                with self.subTest(query=query, variant=variant):
                    self.repin(
                        study_axis="production-response",
                        variant=variant,
                        source_schema=schema,
                        tool_response=production(variant, query=query),
                    )
                    load_suite(self.root)
                    if variant != "native-json":
                        self.repin(
                            variant=variant,
                            source_schema=schema,
                            tool_response=encoded_projection(variant),
                        )
                        load_suite(self.root)

    def test_freshly_rehashed_invalid_arms_never_reach_a_grader(self):
        for changes in (
            {"case_id": "  "},
            {"source_schema": None},
            {"study_axis": "unknown"},
            {"variant": "unknown"},
            {"variant": []},
            {"study_axis": {}},
            {"variant": "native-json", "tool_response": production("native-json")},
            {"tool_response": {}},
            {"tool_response": "  "},
            {"variant": "compact-json", "tool_response": "not JSON"},
            {"variant": "compact-json", "tool_response": '{"schema":1,"schema":1}'},
            {
                "variant": "compact-json",
                "tool_response": encoded_projection("typed-json"),
            },
            {
                "variant": "typed-json",
                "tool_response": encoded_projection("compact-json"),
            },
            {
                "variant": "grouped-text",
                "tool_response": encoded_projection("compact-json"),
            },
            {"study_axis": "production-response", "tool_response": "text"},
            {
                "study_axis": "production-response",
                "variant": "native-json",
                "tool_response": [],
            },
            {
                "study_axis": "production-response",
                "variant": "native-json",
                "tool_response": {"schema": "other"},
            },
            {
                "study_axis": "production-response",
                "variant": "typed-json",
                "tool_response": production("compact-json"),
            },
            {
                "study_axis": "production-response",
                "variant": "typed-json",
                "tool_response": production("native-json"),
            },
            {
                "study_axis": "production-response",
                "variant": "native-json",
                "source_schema": QUERY,
                "tool_response": production("typed-json", query=True),
            },
            {
                "study_axis": "production-response",
                "variant": "compact-json",
                "source_schema": QUERY,
                "tool_response": {
                    **production("compact-json", query=True),
                    "producer_schema": "other",
                },
            },
            {"mcp_projection": "not an object"},
            {"mcp_projection": {"tools": []}},
        ):
            with self.subTest(changes=changes):
                self.repin(**changes)
                with self.assertRaises(SuiteError):
                    load_suite(self.root)

    def test_format_family_cannot_omit_trial_binding(self):
        del self.config["format_trial_identity"]
        self.freeze()
        with self.assertRaisesRegex(SuiteError, "format trials require"):
            load_suite(self.root)

    def test_old_grade_cannot_follow_new_prompt(self):
        old = self.row
        self.task["prompt"] = "New prompt for same case and variant"
        self.row = export(self.task["prompt"])
        self.freeze()
        with self.assertRaisesRegex(SuiteError, "identity mismatch"):
            load_suite(self.root)
        self.config["format_trial_identity"] = self.row["trial_identity"]
        for trial in (old, self.row, None):
            with self.subTest(trial=trial):
                result = semantic_result(success=True)
                if trial is not None:
                    result["rubric"]["trial_identity"] = trial["trial_identity"]
                self.config["grade_argv"] = [
                    "{python}",
                    "-c",
                    "import sys; print(sys.argv[1])",
                    json.dumps(result),
                ]
                self.freeze()
                frozen = load_suite(self.root).tasks["py-config"]["oracle"]
                oracle = build_oracle(frozen, timeout_seconds=5, suite_root=self.root)
                context = TrialContext(self.root, self.root, {"TMPDIR": str(self.root)})
                grade = oracle.grade(
                    context, Observation({"final_message": "test"}, "")
                )
                self.assertEqual(grade.payload["valid"], trial is self.row)
                self.assertEqual(grade.payload["passed"], trial is self.row)

    def test_fixture_digest_alone_does_not_bind_trial(self):
        for key, value in (
            ("tool_response", "edited"),
            ("mcp_projection", {}),
            ("study_axis", "production-response"),
            ("exported_response_utf8_bytes", 0),
        ):
            with self.subTest(field=key), self.assertRaises(SuiteError):
                self.row = {**export(self.task["prompt"]), key: value}
                self.freeze()
                load_suite(self.root)
        self.row = export(self.task["prompt"])
        self.task["prompt"] = "different prompt"
        self.freeze()
        with self.assertRaisesRegex(SuiteError, "prompt mismatch"):
            load_suite(self.root)
