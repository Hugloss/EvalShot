"""SWLANGDEV001: source-bound broader Swedish language understanding diagnostic.

Public, first-party, author-provisional gold. Reuses the independent
LING001 source parser and paired semantic oracle, not the tokenizer or
an externally supplied grader. No model is started or trained here.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

from benchmarks.linguistic_meaning import score as ling

SCHEMA = "evalshot-swedish-language-development.v1"
SUITE = "SWLANGDEV001"
SOURCE = Path(__file__).with_name("cases_SWLANGDEV001.jsonl")
SOURCE_GIT_BLOB_SHA1 = "6393bba08abf2371989df4362f114eb51d2dd7ff"
PHENOMENA = (
    "negation_quantifiers",
    "grammar_morphology",
    "reference_discourse",
    "pragmatics_register",
    "reading_comprehension",
)
ARMS = ling.ARMS
FROZEN_CASES = 40
FROZEN_MODEL_INPUTS = 80
FROZEN_GROUPS = 15
MAX_SOURCE_BYTES = 100_000
ID_FORMAT = re.compile(r"swdev1-[a-z0-9]{4}\Z")
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
REVISION = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")


def read_cases(*, raw: bytes | None = None) -> tuple[tuple[dict, ...], dict]:
    """Only original first-party source, pinned by its pre-scorer Git blob."""
    if raw is None:
        if SOURCE.is_symlink() or not SOURCE.is_file():
            raise ValueError("frozen Swedish development corpus is unavailable")
        raw = SOURCE.read_bytes()
    if type(raw) is not bytes:
        raise ValueError("invalid frozen source")
    blob = sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()
    if blob != SOURCE_GIT_BLOB_SHA1:
        raise ValueError("SWLANGDEV001 frozen source identity drift")
    rows = ling._jsonl(
        raw, max_bytes=MAX_SOURCE_BYTES, max_rows=FROZEN_CASES,
    )
    if len(rows) != FROZEN_CASES:
        raise ValueError("SWLANGDEV001 exact source size changed")
    by_type: dict[str, Counter] = defaultdict(Counter)
    groups: dict[tuple[str, str], set[str | None]] = defaultdict(set)
    ids: set[str] = set()
    targets: set[tuple[str, str, int]] = set()
    for row in rows:
        ling._check_case(row, allowed_phenomena=PHENOMENA, allowed_id_pattern=ID_FORMAT)
        ident = row["id"]
        target = (row["text"], row["focus"].casefold(), row["occurrence"])
        if not ID_FORMAT.fullmatch(ident) or ident in ids or target in targets:
            raise ValueError("unapproved source ID or repeated exact target")
        ids.add(ident)
        targets.add(target)
        by_type[row["phenomenon"]][row["gold_choice"]] += 1
        groups[(row["phenomenon"], row["group"])].add(row["gold_choice"])
    if (
        set(by_type) != set(PHENOMENA)
        or any(by_type[name]["a"] != 3 or by_type[name]["b"] != 3
               or by_type[name][None] != 2 for name in PHENOMENA)
        or len(groups) != FROZEN_GROUPS
        or any(not {"a", "b"} <= gold for gold in groups.values())
    ):
        raise ValueError("SWLANGDEV001 frozen label or contrast support changed")
    return rows, {
        "suite": SUITE,
        "source_git_blob_sha1": blob,
        "source_sha256": sha256(raw).hexdigest(),
        "cases": FROZEN_CASES,
        "paired_presentations": FROZEN_MODEL_INPUTS,
        "phenomena": {
            name: {"total": 8, "answerable": 6, "ambiguous": 2}
            for name in PHENOMENA
        },
        "contrast_groups": FROZEN_GROUPS,
        "review_status": "author_provisional",
        "blindness": "PUBLIC_NONBLIND",
        "model_inference_performed": False,
        "independent_gold_adjudication": False,
    }


def _require_source(cases: tuple[dict, ...], source: dict | None = None) -> None:
    canonical, provenance = read_cases()
    if type(cases) is not tuple or cases != canonical:
        raise ValueError("unapproved model-supplied cases or gold")
    if source is not None and (type(source) is not dict or source != provenance):
        raise ValueError("unapproved source metadata")


def model_inputs(cases: tuple[dict, ...]) -> tuple[dict, ...]:
    """Return original sentence and choices only; never model-facing gold."""
    _require_source(cases)
    ordered = sorted(cases, key=lambda row: sha256(
        ("SWLANGDEV001-input-v1|" + row["id"]).encode("utf-8")
    ).hexdigest())
    inputs = []
    for i, row in enumerate(ordered):
        arm_order = ARMS if i % 2 == 0 else tuple(reversed(ARMS))
        for arm in arm_order:
            options = (
                [{"id": item["id"], "meaning": item["meaning"]}
                 for item in row["options"]]
                if arm == "original"
                else [
                    {"id": "a", "meaning": row["options"][1]["meaning"]},
                    {"id": "b", "meaning": row["options"][0]["meaning"]},
                ]
            )
            inputs.append({
                "id": row["id"], "arm": arm, "text": row["text"],
                "focus": row["focus"], "occurrence": row["occurrence"],
                "options": options,
            })
    if len(inputs) != FROZEN_MODEL_INPUTS:
        raise AssertionError("incorrect paired input manifest")
    return tuple(inputs)


def load_predictions(raw: bytes, cases: tuple[dict, ...]) -> dict:
    _require_source(cases)
    return ling.load_predictions(raw, cases, max_rows=FROZEN_MODEL_INPUTS)


def score(cases: tuple[dict, ...], predictions: dict, *,
          source: dict, model: dict | None = None) -> dict:
    """Reuse the original, independent LING001 paired-choice oracle."""
    _require_source(cases, source)
    authorized = {(row["id"], arm) for row in cases for arm in ARMS}
    if type(predictions) is not dict or set(predictions) != authorized:
        raise ValueError("source-complete 80 predictions are mandatory")
    if any(v is not None and (type(v) is not str or v not in ("a", "b"))
           for v in predictions.values()):
        raise ValueError("invalid externally submitted meaning decision")
    by_type = {
        name: ling._part(tuple(row for row in cases if row["phenomenon"] == name),
                         predictions)
        for name in PHENOMENA
    }
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in cases:
        groups[(row["phenomenon"], row["group"])].append(row)
    exact_groups = sum(all(
        predictions[(row["id"], "original")] == row["gold_choice"]
        and predictions[(row["id"], "swapped")] ==
            ling._swapped(row["gold_choice"])
        for row in group
    ) for group in groups.values())
    digest = ling._hash([
        {"id": key[0], "arm": key[1], "choice_id": prediction}
        for key, prediction in sorted(predictions.items())
    ])
    report = {
        "schema": SCHEMA,
        "status": "PUBLIC_DEVELOPMENT_DIAGNOSTIC_SCORED",
        "source": source,
        "model_input_manifest_sha256": ling._hash(model_inputs(cases)),
        "prediction_digest_sha256": digest,
        "complete_predictions": FROZEN_MODEL_INPUTS,
        "overall": ling._part(cases, predictions),
        "by_phenomenon": by_type,
        "contrast_groups": FROZEN_GROUPS,
        "contrast_groups_exact": exact_groups,
        "campaign_qualification": "UNQUALIFIED",
        "model_inference_verified": False,
        "model_identity_attested": False,
        "general_swedish_proficiency_established": False,
        "independently_reviewed_gold": False,
        "winner": None,
        "reason": "public authored development gold and unverified external inference",
    }
    if model is not None:
        if type(model) is not dict or set(model) != {"id", "revision"}:
            raise ValueError("invalid externally declared model identity")
        ident, rev = model["id"], model["revision"]
        if (type(ident) is not str or not MODEL_ID.fullmatch(ident)
                or type(rev) is not str or not REVISION.fullmatch(rev)):
            raise ValueError("unverifiable model revision declaration")
        report["model"] = {
            "id": ident, "revision": rev,
            "identity_attestation": "caller_declared_unverified",
        }
    return report


def baselines(cases: tuple[dict, ...], source: dict) -> dict:
    controls = {
        kind: score(
            cases, {(row["id"], arm): value
                    for row in cases for arm in ARMS},
            source=source,
        )["overall"]
        for kind, value in (("always_a", "a"), ("always_b", "b"),
                            ("abstain_all", None))
    }
    return {
        "schema": SCHEMA, "status": "MODEL_FREE_CONTROLS",
        "source_sha256": source["source_sha256"],
        "cases": FROZEN_CASES,
        "models": controls,
        "model_inference_verified": False,
    }


def run(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("validate", "inputs", "baselines", "score"))
    cli.add_argument("--predictions", type=Path)
    cli.add_argument("--model-id")
    cli.add_argument("--model-revision")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args(argv)
    if args.mode == "score":
        if not (args.predictions and args.model_id and args.model_revision):
            cli.error("score requires predictions and an explicit model/revision")
    elif any((args.predictions, args.model_id, args.model_revision, args.output)):
        cli.error("score-only model/receipt options")
    try:
        cases, provenance = read_cases()
        if args.mode == "validate":
            result: dict = {"schema": SCHEMA, "status": "SOURCE_VALID",
                            **provenance}
        elif args.mode == "inputs":
            for entry in model_inputs(cases):
                print(json.dumps(entry, ensure_ascii=False, sort_keys=True,
                                 separators=(",", ":"), allow_nan=False))
            return 0
        elif args.mode == "baselines":
            result = baselines(cases, provenance)
        else:
            assert args.predictions is not None
            if (args.predictions.is_symlink() or not args.predictions.is_file()
                    or not 0 < args.predictions.stat().st_size <= 100_000):
                raise ValueError("unavailable source-complete prediction file")
            predictions = load_predictions(args.predictions.read_bytes(), cases)
            result = score(
                cases, predictions, source=provenance,
                model={"id": args.model_id, "revision": args.model_revision},
            )
        encoded = json.dumps(result, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False) + "\n"
        if args.output is None:
            sys.stdout.write(encoded)
        else:
            descriptor = os.open(
                args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
            )
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                    file.write(encoded)
            except BaseException:
                args.output.unlink(missing_ok=True)
                raise
        return 0
    except (OSError, ValueError, TypeError, UnicodeError) as exc:
        # Never disclose provided inputs, model text or private file paths.
        print("SWLANGDEV001 rejected input: "+type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
