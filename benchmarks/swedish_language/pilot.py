"""Plan or prepare a two-model public DEV pilot. Never launch a trial."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import sys

from benchmarks.harness import campaign_authority, run_store
from benchmarks.harness.admission import _git_value
from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.identity import canonical_json, digest
from benchmarks.linguistic_meaning.compare import HASH, MAX_MANIFEST_BYTES, _strict_object
from benchmarks.linguistic_meaning.score import HEX40

from . import development, trials


CHECKOUT = Path(__file__).resolve().parents[2]
SLOTS = ("first", "second")
PROFILES = ("smoke", "full")


def _selection(profile):
    if profile not in PROFILES:
        raise ValueError("unknown profile")
    cases = development._cases()
    if profile == "smoke":
        cases = tuple(row for row in cases
                      if row["phenomenon"] == "syntax" and row["group"] == "agreement")
    if len(cases) != (3 if profile == "smoke" else 30):
        raise ValueError("pilot inventory drift")
    return cases


def template(profile: str) -> dict:
    rows = development._present(_selection(profile))
    meta = development.validate()
    return {
        "schema": "evalshot.swlang001-pilot.v1", "profile": profile,
        "source_sha256": meta["source_sha256"],
        "instruction_sha256": meta["instruction_sha256"],
        "model_input_manifest_sha256": meta["model_input_manifest_sha256"],
        "selected_inputs_sha256": sha256(development._jsonl(rows)).hexdigest(),
        "checkout": {"commit": None, "tree": None},
        "fixture": {"url": None, "commit": None, "tree": None},
        "models": {slot: {
            "model": None, "weights_sha256": None, "temperature": 0, "max_tokens": 16,
            "provider": {"host_build_sha256": None, "runtime_sha256": None},
        } for slot in SLOTS},
        "observer_sha256": dict.fromkeys(SLOTS),
        "timeout_seconds": 30, "request_cap": len(SLOTS) * len(rows),
        "currency": None, "budget_cap_micros": None, "max_charge_micros": dict.fromkeys(SLOTS),
    }


def _check_shape(value, reference, missing, prefix=""):
    """Only field names from the public template may appear in blocker messages."""
    if type(value) is not dict or value.keys() != reference.keys():
        raise ValueError("unexpected pilot fields")
    for field, default in reference.items():
        actual = value[field]
        name = prefix + field
        if type(default) is dict:
            _check_shape(actual, default, missing, name + ".")
        elif actual is None and (default is None or field == "request_cap"):
            missing.append(name)
        elif field in ("max_tokens", "timeout_seconds", "request_cap", "budget_cap_micros") \
                or prefix == "max_charge_micros.":
            minimum = 1 if field in ("max_tokens", "timeout_seconds") else 0
            maximum = 300 if field == "timeout_seconds" else 2**63 - 1
            if type(actual) is not int or not minimum <= actual <= maximum:
                raise ValueError("invalid pilot limit")
        elif field == "temperature":
            if type(actual) not in (int, float) or not math.isfinite(actual) or actual < 0:
                raise ValueError("invalid decoding setting")
        elif type(actual) is not str:
            raise ValueError("invalid pilot reference")
        elif default is not None:
            if actual != default:
                raise ValueError("pilot source or profile mismatch")
        elif field == "url":
            if (not actual.startswith("file:///") or not actual.isascii()
                    or not actual.isprintable() or "?" in actual or "#" in actual):
                raise ValueError("expected local fixture URI")
        elif field == "model":
            if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,127}", actual):
                raise ValueError("invalid model selector")
        elif field == "currency":
            if not re.fullmatch("[A-Z]{3}", actual):
                raise ValueError("invalid currency")
        elif not (HEX40 if field in ("commit", "tree") else HASH).fullmatch(actual):
            raise ValueError("invalid pin")


def _plan(raw: bytes, profile: str, expected_sha256: str):
    form = _strict_object(raw, limit=MAX_MANIFEST_BYTES)
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("changed operator plan")
    blockers = []
    _check_shape(form, template(profile), blockers)
    models = form["models"]
    first, second = (models[slot] for slot in SLOTS)
    if any(canonical(first[k]) != canonical(second[k]) for k in ("temperature", "max_tokens")):
        raise ValueError("unmatched decoding")
    if (first["model"] is not None and first["weights_sha256"] is not None
            and all(first[k] == second[k] for k in ("model", "weights_sha256"))):
        raise ValueError("duplicate model selection")
    cases = _selection(profile)
    per_slot = len(development._present(cases))
    requests = len(SLOTS) * per_slot
    if form["request_cap"] is not None and requests > form["request_cap"]:
        blockers.append("request_cap_exceeded")
    charges = form["max_charge_micros"].values()
    upper_charge = None
    if None not in charges and form["currency"] is not None:
        upper_charge = per_slot * sum(charges)
        if form["budget_cap_micros"] is not None and upper_charge > form["budget_cap_micros"]:
            blockers.append("budget_cap_exceeded")
    suite = definitions_sha256 = None
    if not blockers:
        suite = trials.build_suite(
            repository=form["fixture"], models=models,
            case_ids=tuple(row["id"] for row in cases), replicate_ids=(0,),
            timeout_seconds=form["timeout_seconds"],
        )
        trials.validate_suite(suite)
        definitions = sorted(row["definition_id"] for row in suite.trial_definitions())
        if len(set(definitions)) != requests or len(definitions) != requests:
            raise ValueError("assignment mismatch")
        definitions_sha256 = digest(definitions)
    report = {
        "schema": "evalshot.swlang001-pilot-report.v1", "profile": profile,
        "form_sha256": expected_sha256, "selected_inputs_sha256": form["selected_inputs_sha256"],
        "suite_sha256": campaign_authority.campaign_suite_identity(suite) if suite else None,
        "definitions_sha256": definitions_sha256,
        "status": "BLOCKED" if blockers else "PLANNED_UNVERIFIED",
        "blockers": sorted(blockers), "cases": len(cases),
        "cases_by_track": dict(Counter(c["phenomenon"] for c in cases)),
        "requests_per_slot": per_slot, "requests": requests, "recovery_requests": 0,
        "max_generated_tokens": requests * first["max_tokens"],
        "currency": form["currency"], "upper_charge_micros": upper_charge,
        "budget_cap_micros": form["budget_cap_micros"],
        "inference_authorized": False, "model_inference_verified": False,
        "campaign_qualification": "UNQUALIFIED", "blindness": "PUBLIC_NONBLIND",
    }
    return form, suite, report


def _require_checkout(path, pin):
    # Reject a dirty directory before the general harness fingerprint reads
    # any untracked files. Require the exact repository, not a subdirectory.
    if (Path(_git_value(path, ("git", "rev-parse", "--show-toplevel"))).resolve() != path
            or _git_value(path, ("git", "rev-parse", "HEAD")) != pin["commit"]
            or _git_value(path, ("git", "rev-parse", "HEAD^{tree}")) != pin["tree"]
            or _git_value(path, ("git", "status", "--porcelain", "--untracked-files=normal"))):
        raise ValueError("dirty or changed checkout")


def _write_once(path, payload):
    with path.open("xb") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def private_store(store: Path, fixture: Path) -> Path:
    """Validate the operator's store before acquiring a lock or reading any run."""
    fixture = fixture.resolve(strict=True)
    checkout = CHECKOUT.resolve(strict=True)
    if (fixture.is_relative_to(checkout) or checkout.is_relative_to(fixture)
            or store.is_symlink() or not store.is_dir()):
        raise ValueError("separate local paths required")
    store = store.resolve(strict=True)
    if (store.stat().st_uid != os.getuid() or store.stat().st_mode & 0o077
            or (store / ".run.lock").is_symlink()
            or any(store.is_relative_to(root) or root.is_relative_to(store)
                   for root in (checkout, fixture))):
        raise ValueError("private external store required")
    return store


def _check_paths(form, fixture, store):
    store = private_store(store, fixture)
    fixture = fixture.resolve(strict=True)
    checkout = CHECKOUT.resolve(strict=True)
    if fixture.as_uri() != form["fixture"]["url"]:
        raise ValueError("fixture URI drift")
    _require_checkout(checkout, form["checkout"])
    _require_checkout(fixture, form["fixture"])
    return checkout, fixture, store


def _prepare(raw, form, suite, report, fixture, store):
    checkout, fixture, store = _check_paths(form, fixture, store)

    def admit(staged):
        campaign = campaign_authority.admit_campaign(
            suite=suite, rows=suite.trial_definitions(), local_source=fixture,
            harness_root=checkout, results_root=staged / "results",
            cache_root=staged / "cache", work_root=staged / "work",
        )
        if (campaign["suite_identity"] != report["suite_sha256"]
                or digest(campaign["selected_definitions"]) != report["definitions_sha256"]):
            raise ValueError("admission scope drift")
        for task in suite.experiment["tasks"]:
            for slot in SLOTS:
                harness = campaign["task_conditions"][task][slot]["harness"]
                if (harness["working_copy_clean"] is not True
                        or any(harness[k] != form["checkout"][k] for k in ("commit", "tree"))):
                    raise ValueError("admitted checkout differs from reviewed pin")
        _require_checkout(checkout, form["checkout"])
        _require_checkout(fixture, form["fixture"])
        prepared = {**report, "status": "PREPARED_UNVERIFIED", "campaign_id": campaign["campaign_id"]}
        _write_once(staged / "pilot.json", raw)
        _write_once(staged / "preflight.json", canonical_json(prepared))
        return prepared

    with run_store.exclusive_store(store):
        saved, result = run_store.prepare_saved_run(store, admit)
    return {**result, "run_id": saved.run_id}


def reopen(*, profile: str, fixture: Path, store: Path, run_id: str,
           expected_sha256: str, expected_campaign_id: str):
    """Reconstruct a named preparation for an operator holding the store lock."""
    try:
        if type(run_id) is not str or not re.fullmatch("[0-9]{6}", run_id):
            raise ValueError("invalid pilot run")
        store = private_store(store, fixture)
        saved = run_store.select_saved_run(store, run_id)
        path = saved.root / "pilot.json"
        if path.is_symlink() or not path.is_file():
            raise ValueError("missing form")
        with path.open("rb") as stream:
            raw = stream.read(MAX_MANIFEST_BYTES + 1)
        form, suite, report = _plan(raw, profile, expected_sha256)
        if suite is None:
            raise ValueError("blocked form")
        checkout, _, _ = _check_paths(form, fixture, store)
        campaign = campaign_authority.verify_saved_campaign(
            suite=suite, rows=suite.trial_definitions(),
            results_root=saved.root / "results", harness_root=checkout,
        )
        stamp = saved.root / "preflight.json"
        expected = canonical_json({**report, "status": "PREPARED_UNVERIFIED",
                                   "campaign_id": expected_campaign_id})
        if (campaign["campaign_id"] != expected_campaign_id or stamp.is_symlink()
                or not stamp.is_file()):
            raise ValueError("missing or changed pilot authority")
        with stamp.open("rb") as stream:
            if stream.read(len(expected) + 1) != expected:
                raise ValueError("changed preflight")
        return suite, campaign
    except (OSError, ValueError, TypeError, RuntimeError, OverflowError, KeyError):
        raise ValueError("SWLANG001 saved pilot rejected") from None


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="mode", required=True)
    for mode in ("template", "plan", "prepare"):
        command = commands.add_parser(mode, allow_abbrev=False)
        command.add_argument("profile", choices=PROFILES)
        if mode != "template":
            command.add_argument("--sha256", required=True)
        if mode == "prepare":
            command.add_argument("--fixture", type=Path, required=True)
            command.add_argument("--store", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.mode == "template":
            result = template(args.profile)
        else:
            raw = sys.stdin.buffer.read(MAX_MANIFEST_BYTES + 1)
            form, suite, result = _plan(raw, args.profile, args.sha256)
            if args.mode == "prepare" and suite is not None:
                result = _prepare(raw, form, suite, result, args.fixture, args.store)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
        return int(result.get("status") == "BLOCKED")
    except (OSError, ValueError, TypeError, RuntimeError, OverflowError, KeyError):
        print("SWLANG001 pilot preflight rejected", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
