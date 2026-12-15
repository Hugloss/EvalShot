"""Model-free public pilot planning and native admission on inert Git fixtures."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.harness import campaign_authority, run_store
from benchmarks.harness.admission import _git_value
from benchmarks.harness.identity import digest
from benchmarks.swedish_language import development, pilot


def form(profile="smoke"):
    data = pilot.template(profile)
    for slot in ("first", "second"):
        data["models"][slot].update(
            model="PRIVATE_CANARY/" + slot, weights_sha256=digest(["weights", slot]),
            provider={"host_build_sha256": digest("host"), "runtime_sha256": digest(slot)},
        )
        data["observer_sha256"][slot] = digest(["observer", slot])
    data.update(
        checkout={"commit": "a" * 40, "tree": "b" * 40},
        fixture={"url": "file:///PRIVATE_CANARY", "commit": "c" * 40, "tree": "d" * 40},
        request_cap=12 if profile == "smoke" else 120, currency="SEK",
        max_charge_micros={"first": 5, "second": 13},
        budget_cap_micros=108 if profile == "smoke" else 1080,
    )
    return data


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.opener = self.enterContext(patch("benchmarks.harness.trusted_http_provider.build_opener"))
        self.launch = self.enterContext(patch("benchmarks.harness.runner.claim_launch"))
        self.key = self.enterContext(patch("benchmarks.harness.host_input_attestation.load_host_key"))

    def tearDown(self):
        self.opener.assert_not_called()
        self.launch.assert_not_called()
        self.key.assert_not_called()

    def invoke(self, data, expected=0, *, mode="plan", profile="smoke",
               raw=None, pin=None, extra=()):
        raw = json.dumps(data).encode() if raw is None else raw
        args = [mode, profile]
        if mode != "template":
            args.extend(["--sha256", pin or sha256(raw).hexdigest(), *extra])
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw))), \
                redirect_stdout(out), redirect_stderr(err):
            code = pilot.run(args)
        self.assertEqual(code, expected, err.getvalue())
        self.assertNotIn("PRIVATE_CANARY", out.getvalue() + err.getvalue())
        if expected == 2:
            self.assertEqual(out.getvalue(), "")
            return
        result = json.loads(out.getvalue())
        if mode != "template":
            self.assertFalse(result["inference_authorized"])
            self.assertEqual(result["campaign_qualification"], "UNQUALIFIED")
            if expected == 1:
                self.assertEqual(result["status"], "BLOCKED")
                self.assertTrue(result["blockers"])
        return result

    def test_exact_profiles_and_empty_form_is_blocked(self):
        selected = {c["id"] for c in development._cases()
                    if c["phenomenon"] == "syntax" and c["group"] == "agreement"}
        self.assertEqual(len(selected), 3)
        for profile in ("smoke", "full"):
            empty = self.invoke(None, mode="template", profile=profile)
            self.assertEqual(empty, pilot.template(profile))
            rows = tuple(r for r in development.inputs() if profile == "full" or r["id"] in selected)
            self.assertEqual(empty["selected_inputs_sha256"], sha256(development._jsonl(rows)).hexdigest())
            if profile == "smoke":
                self.assertEqual(empty["selected_inputs_sha256"],
                                 "7a15973f21dd6cd893f08f89f88cf7f2dc659697bcf283f05a2600834acc5787")
            self.assertEqual(empty["model_input_manifest_sha256"],
                             development.validate()["model_input_manifest_sha256"])
            self.invoke(empty, 1, profile=profile)

    def test_two_distinct_slot_rates_and_token_caps(self):
        for profile, count, charge in (("smoke", 12, 108), ("full", 120, 1080)):
            data = form(profile)
            result = self.invoke(data, profile=profile)
            self.assertEqual(result["status"], "PLANNED_UNVERIFIED")
            self.assertEqual(result["requests"], count)
            self.assertEqual(result["max_generated_tokens"], count * 16)
            self.assertEqual(result["upper_charge_micros"], charge)
            self.assertEqual(result, self.invoke(data, profile=profile))
            extra = self.invoke({**data, "request_cap": count + 1}, profile=profile)
            self.assertEqual((extra["requests"], extra["upper_charge_micros"]), (count, charge))
            self.assertEqual(extra["recovery_requests"], 0)
            self.assertEqual(extra["definitions_sha256"], result["definitions_sha256"])

    def test_unknown_charge_and_explicit_zero_are_distinct(self):
        data = form()
        data["max_charge_micros"] = {"first": 0, "second": 0}
        data["budget_cap_micros"] = 0
        self.assertEqual(self.invoke(data)["upper_charge_micros"], 0)
        data["max_charge_micros"]["first"] = None
        self.assertIsNone(self.invoke(data, 1)["upper_charge_micros"])

    def test_missing_declarations_and_insufficient_caps_block(self):
        for field in ("currency", "request_cap", "budget_cap_micros"):
            self.invoke({**form(), field: None}, 1)
        self.invoke({**form(), "request_cap": 11}, 1)
        self.invoke({**form(), "budget_cap_micros": 107}, 1)
        for field in ("observer_sha256", "max_charge_micros"):
            data = form()
            data[field]["second"] = None
            self.invoke(data, 1)

    def test_scope_and_exact_hash_drift(self):
        data = form()
        raw = json.dumps(data).encode()
        self.invoke(data, 2, raw=raw + b"\n", pin=sha256(raw).hexdigest())
        self.invoke(data, 2, profile="full")
        for field in ("source_sha256", "instruction_sha256", "model_input_manifest_sha256",
                      "selected_inputs_sha256"):
            self.invoke({**data, field: digest("other")}, 2)

    def test_strict_form_and_no_input_echo(self):
        raw = json.dumps(form()).encode()
        for malformed in (b"\xff", b'{"profile":"smoke",' + raw[1:],
                          raw + b" " * (16_385 - len(raw)), b'{"x":NaN}', b"[" * 1500):
            self.invoke(None, 2, raw=malformed)
        for path, value in (
            (("api_key",), "PRIVATE_CANARY"), (("currency",), "sek"),
            (("budget_cap_micros",), False), (("request_cap",), 12.0),
            (("max_charge_micros", "first"), -1), (("max_charge_micros", "second"), 1.5),
            (("models", "second", "temperature"), 0.1),
            (("models", "first", "provider", "endpoint"), "PRIVATE_CANARY"),
            (("models", "second", "max_tokens"), False), (("observer_sha256", "first"), "bad"),
            (("fixture", "url"), "https://example.invalid/PRIVATE_CANARY"),
            (("checkout", "commit"), "main"),
        ):
            with self.subTest(path=path):
                data = form()
                table = data
                for key in path[:-1]:
                    table = table[key]
                table[path[-1]] = value
                self.invoke(data, 2)
        data = form()
        data["models"]["second"] = deepcopy(data["models"]["first"])
        self.invoke(data, 2)

    def private_plan(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        data = form()
        for name in ("checkout", "fixture"):
            repo = root / name
            repo.mkdir()
            _git_value(repo, ("git", "init", "--template=", "-q"))
            _git_value(repo, ("git", "-c", "user.name=Fixture", "-c",
                              "user.email=fixture@example.invalid", "commit", "--allow-empty",
                              "-qm", "inert " + name))
            data[name].update(commit=_git_value(repo, ("git", "rev-parse", "HEAD")),
                              tree=_git_value(repo, ("git", "rev-parse", "HEAD^{tree}")))
        fixture = root / "fixture"
        data["fixture"]["url"] = fixture.as_uri()
        self.enterContext(patch.object(pilot, "CHECKOUT", root / "checkout"))
        store = root / "PRIVATE_CANARY"
        store.mkdir(mode=0o700)
        return data, fixture, store

    def prepare(self, data, fixture, store, expected=0):
        return self.invoke(data, expected, mode="prepare",
                           extra=("--fixture", str(fixture), "--store", str(store)))

    def test_prepare_real_native_admission_no_launch_or_overwrite(self):
        data, fixture, store = self.private_plan()
        first = self.prepare(data, fixture, store)
        self.assertEqual(first["status"], "PREPARED_UNVERIFIED")
        self.assertEqual(first["run_id"], "000001")
        saved = run_store.select_saved_run(store, first["run_id"])
        self.assertEqual((saved.root / "pilot.json").read_bytes(), json.dumps(data).encode())
        preflight = json.loads((saved.root / "preflight.json").read_bytes())
        self.assertEqual(preflight, {k: v for k, v in first.items() if k != "run_id"})
        for name in ("pilot.json", "preflight.json"):
            self.assertEqual((saved.root / name).stat().st_mode & 0o777, 0o600)
        results = saved.root / "results"
        authority = campaign_authority.read_campaign(results)
        self.assertEqual(first["campaign_id"], authority["campaign_id"])
        self.assertEqual(first["definitions_sha256"], digest(authority["selected_definitions"]))
        self.assertEqual(first["suite_sha256"], authority["suite_identity"])
        self.assertEqual(len(authority["selected_definitions"]), 12)
        self.assertEqual(campaign_authority.read_launch_lineage(results, authority), ({}, {}))
        before = {p: p.read_bytes() for p in saved.root.rglob("*") if p.is_file()}
        second = self.prepare(data, fixture, store)
        self.assertEqual(second["run_id"], "000002")
        self.assertEqual(len(run_store.list_saved_runs(store)), 2)
        self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_operator_readback_checks_plan_and_campaign_separately(self):
        data, fixture, store = self.private_plan()
        receipt = self.prepare(data, fixture, store)
        options = dict(profile="smoke", fixture=fixture, store=store, run_id=receipt["run_id"],
                       expected_sha256=receipt["form_sha256"],
                       expected_campaign_id=receipt["campaign_id"])
        with run_store.exclusive_store(store):
            suite, campaign = pilot.reopen(**options)
            self.assertEqual(len(suite.trial_definitions()), 12)
            self.assertEqual(campaign["campaign_id"], receipt["campaign_id"])
            for key, changed in (("expected_sha256", digest("different form")),
                                 ("expected_campaign_id", digest("other campaign")),
                                 ("profile", "full"), ("run_id", None)):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    pilot.reopen(**{**options, key: changed})
            saved = run_store.select_saved_run(store, receipt["run_id"])
            # A larger budget leaves the trial definitions unchanged. Changing
            # the supplied form and its pin cannot rewrite the saved preflight.
            raw = json.dumps({**data, "budget_cap_micros": 5000}).encode()
            (saved.root / "pilot.json").write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "^SWLANG001 saved pilot rejected$"):
                pilot.reopen(**{**options, "expected_sha256": sha256(raw).hexdigest()})

    def test_preparation_fails_before_publication_on_drift_or_unsafe_store(self):
        data, fixture, store = self.private_plan()
        self.prepare({**data, "request_cap": 1}, fixture, store, 1)
        self.prepare(data, fixture, store / "missing", 2)
        store.chmod(0o755)
        self.prepare(data, fixture, store, 2)
        store.chmod(0o700)
        alias = store.parent / "alias"
        alias.symlink_to(store, target_is_directory=True)
        self.prepare(data, fixture, alias, 2)
        self.prepare(data, fixture, fixture, 2)
        self.prepare(data, store.parent / "checkout", store, 2)
        for key in ("fixture", "checkout"):
            changed = deepcopy(data)
            changed[key]["tree"] = "0" * 40
            self.prepare(changed, fixture, store, 2)
            untracked = store.parent / key / "untracked"
            untracked.write_text("changed", encoding="utf-8")
            self.prepare(data, fixture, store, 2)
            untracked.unlink()
        self.assertEqual(run_store.list_saved_runs(store), [])

    def test_nested_fixture_uri_cannot_reuse_parent_git_identity(self):
        data, fixture, store = self.private_plan()
        nested = fixture / "empty-subdirectory"
        nested.mkdir()
        data["fixture"]["url"] = nested.as_uri()
        self.assertEqual(_git_value(nested, ("git", "rev-parse", "HEAD")), data["fixture"]["commit"])
        self.assertEqual(_git_value(nested, ("git", "rev-parse", "HEAD^{tree}")), data["fixture"]["tree"])
        with patch.object(campaign_authority, "admit_campaign") as admit:
            self.prepare(data, nested, store, 2)
            admit.assert_not_called()
        self.assertEqual(run_store.list_saved_runs(store), [])

    def test_unsafe_store_is_rejected_before_lock_or_saved_run_reads(self):
        data, fixture, store = self.private_plan()
        (store / ".run.lock").symlink_to(fixture / "outside")
        with patch.object(run_store, "select_saved_run") as select, \
                patch.object(run_store, "exclusive_store") as lock:
            self.prepare(data, fixture, store, 2)
            with self.assertRaises(ValueError):
                pilot.reopen(profile="smoke", fixture=fixture, store=store, run_id="000001",
                             expected_sha256=digest(data), expected_campaign_id=digest("campaign"))
            select.assert_not_called()
            lock.assert_not_called()
