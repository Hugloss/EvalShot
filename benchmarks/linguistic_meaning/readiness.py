"""Check Swedish source references offline. No source admission or inference."""

import argparse
from hashlib import sha256
import json
import sys

from .compare import HASH, _strict_object
from .score import HEX40


VIEWS = {
    "coderoomor-v.01": ("CodeRoomor_v01_lemgramView.csv", "CodeRoomor_v01_morphemeView.csv"),
    "swefn-2.0": ("swefn-2-0.json.zip", "swefn-2-0.tsv.zip"),
}
USES = ("evaluation", "provider-disclosure", "training", "publication")
MAX_BYTES = 16_384


def template(source: str, use: str, provider_sha256: str | None = None) -> dict:
    if source not in VIEWS or use not in USES:
        raise ValueError("unknown edition or use")
    if use == "provider-disclosure":
        if not isinstance(provider_sha256, str) or not HASH.fullmatch(provider_sha256):
            raise ValueError("provider identity required")
    elif provider_sha256 is not None:
        raise ValueError("unexpected provider")
    return {
        "schema": "evalshot.ling002-source-references.v1",
        "source": source, "use": use, "provider_sha256": provider_sha256,
        "index": {"commit": None, "selection_sha256": None},
        "rights": {"selection_sha256": None, "decision": "unknown", "decision_sha256": None},
        "acquisition": {
            "selection_sha256": None, "receipt_sha256": None, "verification_sha256": None,
            "files": dict.fromkeys(VIEWS[source]),
        },
    }


def _validate_shape(record: dict, expected: dict) -> None:
    if type(record) is not dict or record.keys() != expected.keys():
        raise ValueError("unexpected reference fields")
    for key, default in expected.items():
        value = record[key]
        if isinstance(default, dict):
            _validate_shape(value, default)
        elif key == "decision":
            if value not in ("unknown", "denied", "approved"):
                raise ValueError("invalid rights decision")
        elif default is not None or key == "provider_sha256":
            if value != default:
                raise ValueError("reference scope mismatch")
        elif value is not None:
            pattern = HEX40 if key == "commit" else HASH
            if type(value) is not str or not pattern.fullmatch(value):
                raise ValueError("invalid reference")


def check(raw: bytes, *, source: str, use: str, expected_sha256: str,
          provider_sha256: str | None = None) -> dict:
    form = _strict_object(raw, limit=MAX_BYTES)
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("changed reference form")
    _validate_shape(form, template(source, use, provider_sha256))
    index, rights, acquisition = form["index"], form["rights"], form["acquisition"]
    for reference in (rights, acquisition):
        selection = reference["selection_sha256"]
        if selection is not None and selection != index["selection_sha256"]:
            raise ValueError("conflicting selection")

    blockers = []
    for owner, section, references in (
        ("data-index", "index", index),
        ("data-index", "rights", rights),
        ("data-acquisition", "acquisition", acquisition),
        ("data-acquisition", "files", acquisition["files"]),
    ):
        for field, value in references.items():
            if value is None:
                blockers.append({"owner": owner, "missing": f"{section}.{field}"})
    if rights["decision"] != "approved":
        blockers.append({"owner": "data-index", "decision": rights["decision"]})
    first, second = acquisition["files"].values()
    if first is not None and first == second:
        raise ValueError("one original cannot stand for both views")
    return {
        "schema": "evalshot.ling002-source-readiness.v1",
        "source": source, "use": use, "form_sha256": expected_sha256,
        "status": "BLOCKED" if blockers else "REFERENCES_COMPLETE_UNVERIFIED",
        "blockers": blockers, "source_admitted": False,
        "campaign_qualification": "UNQUALIFIED",
    }


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", choices=("template", "check"))
    parser.add_argument("source", choices=tuple(VIEWS))
    parser.add_argument("use", choices=USES)
    parser.add_argument("--provider-sha256")
    parser.add_argument("--sha256", help="expected SHA-256 of the reviewed stdin form")
    args = parser.parse_args(argv)
    try:
        if args.mode == "template":
            if args.sha256 is not None:
                parser.error("--sha256 is only valid for check")
            result = template(args.source, args.use, args.provider_sha256)
        else:
            if not args.sha256 or not HASH.fullmatch(args.sha256):
                parser.error("check requires --sha256")
            result = check(sys.stdin.buffer.read(MAX_BYTES + 1), source=args.source,
                           use=args.use, expected_sha256=args.sha256,
                           provider_sha256=args.provider_sha256)
    except (OSError, ValueError, RecursionError):
        print("LING002 rejected the reference form or scope", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(result.get("status") == "BLOCKED")


if __name__ == "__main__":
    raise SystemExit(run())
