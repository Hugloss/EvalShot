"""SWLANG001DEV001. Offline scoring of new public Swedish contrast groups."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from benchmarks.linguistic_meaning import compare, score as ling


SUITE = "SWLANG001DEV001"
SOURCE = Path(__file__).with_name("cases_SWLANG001DEV001.jsonl")
SOURCE_SHA256 = "a6e1aa6721d06278e3aecff9b9036881fe0879b579319854be8401cd18572f34"
CASE_ID = re.compile(r"sw01-[a-z0-9]{6}\Z")
TRACKS = ("syntax", "reference", "logic", "pragmatics", "reading")
SHARED_TRACKS = ("compounds", "synonyms", "figurative")
INSTRUCTION = (
    "Välj det alternativ som stöds av texten. Svara med a eller b. Svara med "
    "null om texten inte räcker för att avgöra vilket alternativ som stämmer."
)


def _cases() -> tuple[dict, ...]:
    if SOURCE.is_symlink() or not SOURCE.is_file():
        raise ValueError("unavailable source")
    with SOURCE.open("rb") as stream:
        raw = stream.read(ling.MAX_SOURCE_BYTES + 1)
    if sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("source drift")
    rows = ling._jsonl(raw, max_bytes=ling.MAX_SOURCE_BYTES, max_rows=30)
    groups = defaultdict(list)
    for row in rows:
        ling._check_case(row, allowed_phenomena=TRACKS, allowed_id_pattern=CASE_ID)
        if row["phenomenon"] == "reading" and len(row["text"]) < 250:
            raise ValueError("short reading passage")
        groups[row["phenomenon"], row["group"]].append(row)
    if len({r["id"] for r in rows}) != 30 or len({r["text"] for r in rows}) != 30:
        raise ValueError("incomplete or duplicated inventory")
    if any(sum(track == t for t, _ in groups) != 2 for track in TRACKS):
        raise ValueError("incorrect track support")
    for group in groups.values():
        if (len(group) != 3 or {r["gold_choice"] for r in group} != {"a", "b", None}
                or any(r["options"] != group[0]["options"] for r in group)):
            raise ValueError("invalid contrast group")
    return rows


def _present(rows: tuple[dict, ...]) -> tuple[dict, ...]:
    presentations = []
    for row in rows:
        for arm in ling.ARMS:
            options = row["options"] if arm == "original" else row["options"][::-1]
            presentations.append({
                "id": row["id"], "arm": arm, "text": row["text"],
                "focus": row["focus"], "occurrence": row["occurrence"],
                "options": [{"id": key, "meaning": opt["meaning"]}
                            for key, opt in zip(("a", "b"), options)],
            })
    return tuple(sorted(presentations, key=lambda p: sha256(
        f"{p['id']}|{p['arm']}".encode("ascii")
    ).digest()))


def inputs() -> tuple[dict, ...]:
    return _present(_cases())


def _jsonl(rows: tuple[dict, ...]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":")) + "\n" for row in rows).encode("utf-8")


def _metadata(rows: tuple[dict, ...]) -> dict:
    return {
        "schema": "evalshot.swlang001-development.v1", "suite": SUITE,
        "source_sha256": SOURCE_SHA256,
        "instruction_sha256": sha256(INSTRUCTION.encode("utf-8")).hexdigest(),
        "model_input_manifest_sha256": sha256(_jsonl(_present(rows))).hexdigest(),
        "cases": len(rows), "presentations": 2 * len(rows),
        "track_versions": {**dict.fromkeys(SHARED_TRACKS, "LING002DEV001"),
                           **dict.fromkeys(TRACKS, SUITE)},
        "review_status": ling.REVIEW_STATUS, "blindness": "PUBLIC_NONBLIND",
        "campaign_qualification": "UNQUALIFIED", "model_inference_verified": False,
        "model_identity_attested": False, "winner": None,
    }


def validate() -> dict:
    return _metadata(_cases())


def score(raw: bytes, *, input_sha256: str, model_id: str, model_revision: str) -> dict:
    rows = _cases()
    report = _metadata(rows)
    if (input_sha256 != report["model_input_manifest_sha256"]
            or type(model_id) is not str or not compare.MODEL_ID.fullmatch(model_id)
            or type(model_revision) is not str or not compare.REVISION.fullmatch(model_revision)):
        raise ValueError("invalid input digest or model declaration")
    decisions = ling.load_predictions(raw, rows, max_rows=report["presentations"])
    by_track = {}
    for track in TRACKS:
        subset = tuple(r for r in rows if r["phenomenon"] == track)
        groups = {r["group"] for r in subset}
        exact = sum(all(compare._case_is_correct(row, decisions)
                        for row in subset if row["group"] == group)
                    for group in groups)
        by_track[track] = {**ling._part(subset, decisions), "contrast_groups": len(groups),
                           "contrast_groups_exact": exact}
    return {
        **report, "by_track": by_track,
        "model": {"id": model_id, "revision": model_revision,
                  "identity_attestation": "caller_declared_unverified"},
        "prediction_bytes_sha256": sha256(raw).hexdigest(),
    }


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("validate")
    modes.add_parser("inputs")
    scoring = modes.add_parser("score", allow_abbrev=False)
    scoring.add_argument("--input-sha256", required=True)
    scoring.add_argument("--model-id", required=True)
    scoring.add_argument("--model-revision", required=True)
    args = parser.parse_args(argv)
    try:
        if args.mode == "inputs":
            sys.stdout.buffer.write(_jsonl(inputs()))
            return 0
        if args.mode == "validate":
            report = validate()
        else:
            report = score(sys.stdin.buffer.read(ling.MAX_PREDICTIONS_BYTES + 1),
                           input_sha256=args.input_sha256, model_id=args.model_id,
                           model_revision=args.model_revision)
        print(json.dumps(report, sort_keys=True, allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, RecursionError):
        print("SWLANG001DEV001 rejected source, declaration or decisions", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
