"""Synthetic reference checks only. No original data or model outcomes."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import sys
import unittest
from unittest.mock import patch

from benchmarks.linguistic_meaning import readiness


SOURCE = "swefn-2.0"
OTHER = "coderoomor-v.01"


def complete(source=SOURCE, use="evaluation", provider=None):
    form = readiness.template(source, use, provider)
    form["index"].update(commit="1" * 40, selection_sha256="2" * 64)
    form["rights"].update(selection_sha256="2" * 64, decision="approved",
                          decision_sha256="3" * 64)
    form["acquisition"].update(selection_sha256="2" * 64, receipt_sha256="4" * 64,
                               verification_sha256="5" * 64)
    for i, view in enumerate(form["acquisition"]["files"], 6):
        form["acquisition"]["files"][view] = str(i) * 64
    return form


def inspect_form(form, source=SOURCE, use="evaluation", provider=None):
    raw = json.dumps(form).encode()
    return readiness.check(raw, source=source, use=use, provider_sha256=provider,
                           expected_sha256=sha256(raw).hexdigest())


class SourceReadinessTests(unittest.TestCase):
    def test_scopes_and_sources_are_independent_and_never_grant_permission(self):
        for source in (SOURCE, OTHER):
            for use in readiness.USES:
                with self.subTest(source=source, use=use):
                    provider = "8" * 64 if use == "provider-disclosure" else None
                    result = inspect_form(complete(source, use, provider), source, use, provider)
                    self.assertEqual(result["status"], "REFERENCES_COMPLETE_UNVERIFIED")
                    self.assertEqual(result["blockers"], [])
                    self.assertFalse(result["source_admitted"])
                    self.assertEqual(result["campaign_qualification"], "UNQUALIFIED")

    def test_missing_evidence_has_actionable_owners(self):
        for source, views in (
            (SOURCE, {"swefn-2-0.json.zip", "swefn-2-0.tsv.zip"}),
            (OTHER, {"CodeRoomor_v01_lemgramView.csv", "CodeRoomor_v01_morphemeView.csv"}),
        ):
            form = readiness.template(source, "evaluation")
            result = inspect_form(form, source)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertEqual(set(form["acquisition"]["files"]), views)
            self.assertIn({"owner": "data-index", "decision": "unknown"}, result["blockers"])
            for view in views:
                form = complete(source)
                form["acquisition"]["files"][view] = None
                result = inspect_form(form, source)
                self.assertEqual(result["blockers"], [
                    {"owner": "data-acquisition", "missing": "files." + view}])

    def test_denial_or_missing_reference_blocks_a_complete_pair(self):
        for section in ("index", "rights", "acquisition"):
            for key in complete()[section]:
                if key in ("files", "selection_sha256"):
                    continue
                with self.subTest(section=section, key=key):
                    form = complete()
                    form[section][key] = "denied" if key == "decision" else None
                    self.assertEqual(inspect_form(form)["status"], "BLOCKED")

    def test_rejects_reuse_across_editions_uses_and_providers(self):
        with self.assertRaises(ValueError):
            inspect_form(complete(OTHER))
        with self.assertRaises(ValueError):
            inspect_form(complete(), use="training")
        for provider in (None, "9" * 64):
            with self.assertRaises(ValueError):
                inspect_form(complete(SOURCE, "provider-disclosure", "8" * 64),
                             use="provider-disclosure", provider=provider)
        with self.assertRaises(ValueError):
            readiness.template(SOURCE, "evaluation", "9" * 64)

    def test_rejects_conflicting_pins_forged_fields_and_duplicate_views(self):
        for section, key, value in (
            ("index", "commit", "main"), ("index", "selection_sha256", None),
            ("rights", "selection_sha256", "9" * 64),
            ("acquisition", "selection_sha256", "9" * 64),
            ("acquisition", "verification_sha256", True),
            ("rights", "decision", "self-certified"), ("rights", "gold", "a"),
            ("acquisition", "files", dict.fromkeys(readiness.VIEWS[SOURCE], "6" * 64)),
        ):
            with self.subTest(section=section, field=key):
                form = complete()
                form[section][key] = value
                with self.assertRaises(ValueError):
                    inspect_form(form)

    def test_cli_status_and_redaction(self):
        def run(raw, digest=None):
            out, err = io.StringIO(), io.StringIO()
            with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw))), \
                    redirect_stdout(out), redirect_stderr(err):
                status = readiness.run(["check", SOURCE, "evaluation", "--sha256",
                                        digest or sha256(raw).hexdigest()])
            self.assertNotIn("PRIVATE_CANARY", out.getvalue() + err.getvalue())
            return status, out.getvalue()

        raw = json.dumps(complete()).encode()
        self.assertEqual(run(raw)[0], 0)
        self.assertEqual(run(json.dumps(readiness.template(SOURCE, "evaluation")).encode())[0], 1)
        self.assertEqual(run(raw + b"\n", sha256(raw).hexdigest()), (2, ""))
        for invalid in (
            b'{"a":"PRIVATE_CANARY"}', b'\xff', b'{"a":NaN}',
            b'{"use":"evaluation",' + raw[1:],
            raw + b" " * readiness.MAX_BYTES, b"[" * 1500 + b"]" * 1500,
        ):
            self.assertEqual(run(invalid), (2, ""))
