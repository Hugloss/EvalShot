"""LING001: an EvalShot-owned, model-free Swedish meaning-choice oracle.

This scorer accepts externally produced A/B/abstain predictions and never
executes a model or imports tokenizer-engine. Authored gold is PUBLIC and
provisional; even a complete score is not independent heldout accuracy.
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
import unicodedata
from typing import Any

SOURCE = Path(__file__).with_name("cases_LING001.jsonl")
# Original Git blob pinned after Amendment 01, before scorer implementation.
SOURCE_GIT_BLOB_SHA1 = "ab6a4081b3c7b7e7d0e84cb7c3c2119af840fcd0"
SCHEMA = "evalshot-linguistic-meaning.v1"
PHENOMENA = ("compound_meaning", "figurative_language", "synonym_sense")
ARMS = ("original", "swapped")
REVIEW_STATUS = "author_provisional"
MAX_SOURCE_BYTES = 100_000
MAX_PREDICTIONS_BYTES = 100_000
MAX_LINE_BYTES = 8_192
CASE_FIELDS = frozenset({
    "id", "group", "phenomenon", "language", "text", "focus",
    "occurrence", "options", "gold_choice", "rationale", "review_state",
})
PRED_FIELDS = frozenset({"id", "arm", "choice_id"})
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
SOURCE_ID = re.compile(r"ling001-[a-z0-9]{4}\Z")
SUBJECT_REPO = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+\Z")


def _hash(value: object) -> str:
    return sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")).hexdigest()


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON object key")
        value[key] = item
    return value


def _forbid_constant(value: str) -> object:
    raise ValueError("nonfinite JSON value is forbidden")


def _text(value: object, *, ceiling: int) -> str:
    if (type(value) is not str or not value or len(value) > ceiling
            or value != value.strip()):
        raise ValueError("invalid bounded string")
    try:
        value.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise ValueError("invalid Unicode scalar") from exc
    if (any(ord(char) < 32 or ord(char) == 127 for char in value)
            or unicodedata.normalize("NFC", value) != value):
        raise ValueError("control or non-NFC Unicode source")
    return value


def _jsonl(raw: bytes, *, max_bytes: int, max_rows: int) -> tuple[dict, ...]:
    if (type(raw) is not bytes or not 1 <= len(raw) <= max_bytes
            or not raw.endswith(b"\n")):
        raise ValueError("invalid or oversized JSONL source")
    try:
        content = raw.decode("utf-8", "strict")
    except UnicodeDecodeError as exc:
        raise ValueError("invalid UTF-8 bytes") from exc
    result: list[dict] = []
    for line in content.splitlines(keepends=True):
        if (not line.endswith("\n") or not line.strip()
                or len(line.encode("utf-8")) > MAX_LINE_BYTES
                or len(result) >= max_rows):
            raise ValueError("blank/oversized/excess source record")
        try:
            item = json.loads(line, object_pairs_hook=_unique_pairs,
                              parse_constant=_forbid_constant)
        except (json.JSONDecodeError, ValueError, TypeError) as exc:
            raise ValueError("invalid strict JSONL record") from exc
        if type(item) is not dict:
            raise ValueError("JSONL rows must be objects")
        result.append(item)
    return tuple(result)


def _check_case(row: dict, *, allowed_phenomena: tuple[str, ...] = PHENOMENA, allowed_id_pattern: re.Pattern[str] = SOURCE_ID) -> tuple[int, int]:
    if set(row) != CASE_FIELDS:
        raise ValueError("unexpected frozen case schema")
    case_id = _text(row["id"], ceiling=64)
    if not allowed_id_pattern.fullmatch(case_id):
        raise ValueError("case ID must have opaque LING001 form")
    _text(row["group"], ceiling=64)
    if row["phenomenon"] not in allowed_phenomena or row["language"] != "sv":
        raise ValueError("unexpected benchmark phenomenon or language")
    source = _text(row["text"], ceiling=2000)
    focus = _text(row["focus"], ceiling=128)
    if any(not (c.isalnum() or c == "_") for c in focus):
        raise ValueError("focus must be one Unicode word")
    occurrence = row["occurrence"]
    if type(occurrence) is not int or not 0 <= occurrence < 32:
        raise ValueError("invalid focus ordinal")
    # Casefold locates a case-insensitive occurrence but all offsets and
    # original bytes remain unchanged; never normalize the source text.
    pattern = r"(?<!\w)" + re.escape(focus) + r"(?!\w)"
    hits = tuple(match for match in re.finditer(
        pattern, source, flags=re.IGNORECASE | re.UNICODE,
    ) if match.group().casefold() == focus.casefold())
    if occurrence >= len(hits):
        raise ValueError("focus occurrence is absent or not a whole word")
    chosen = hits[occurrence]
    if (source[chosen.start():chosen.end()].casefold() != focus.casefold()
            or len(source[:chosen.start()].encode("utf-8")) >=
            len(source[:chosen.end()].encode("utf-8"))):
        raise ValueError("forged original source offsets")
    options = row["options"]
    if (type(options) is not list or len(options) != 2 or any(
        type(item) is not dict or set(item) != {"id", "meaning"}
        for item in options
    ) or [item["id"] for item in options] != ["a", "b"]):
        raise ValueError("exactly two ordered meaning options are required")
    meanings = [_text(item["meaning"], ceiling=256) for item in options]
    if meanings[0].casefold() == meanings[1].casefold():
        raise ValueError("meaning alternatives are identical")
    if row["gold_choice"] is not None and row["gold_choice"] not in ("a", "b"):
        raise ValueError("invalid authored gold choice")
    if row["review_state"] != REVIEW_STATUS:
        raise ValueError("independent adjudication has not occurred")
    _text(row["rationale"], ceiling=512)
    return chosen.start(), chosen.end()


def read_cases(*, raw: bytes | None = None) -> tuple[tuple[dict, ...], dict]:
    """Source-pinned public first-party cohort; no arbitrary corpus files."""
    if raw is None:
        if SOURCE.is_symlink() or not SOURCE.is_file():
            raise ValueError("frozen public cases are unavailable")
        raw = SOURCE.read_bytes()
    blob = sha1(b"blob " + str(len(raw)).encode() + b"\x00" + raw).hexdigest()
    if blob != SOURCE_GIT_BLOB_SHA1:
        raise ValueError("frozen LING001 source identity drift")
    rows = _jsonl(raw, max_bytes=MAX_SOURCE_BYTES, max_rows=24)
    if len(rows) != 24:
        raise ValueError("frozen public case count changed")
    ids: set[str] = set()
    targets: set[tuple[str, str, int]] = set()
    counts: dict[str, Counter] = defaultdict(Counter)
    groups: dict[tuple[str, str], set[str | None]] = defaultdict(set)
    for row in rows:
        _check_case(row)
        ident = row["id"]
        target = (row["text"], row["focus"].casefold(), row["occurrence"])
        if ident in ids or target in targets:
            raise ValueError("duplicate case ID or source mention")
        ids.add(ident)
        targets.add(target)
        counts[row["phenomenon"]][row["gold_choice"]] += 1
        groups[(row["phenomenon"], row["group"])].add(row["gold_choice"])
    if (set(counts) != set(PHENOMENA) or any(
        counts[p]["a"] != 3 or counts[p]["b"] != 3 or counts[p][None] != 2
        for p in PHENOMENA
    ) or len(groups) != 9 or any(not {"a", "b"} <= gold for gold in groups.values())):
        raise ValueError("frozen category balance/contrast groups changed")
    return rows, {
        "source_git_blob_sha1": blob,
        "source_sha256": sha256(raw).hexdigest(),
        "cases": len(rows),
        "phenomena": {p: {"total": 8, "answerable": 6, "abstain": 2}
                      for p in PHENOMENA},
        "contrast_groups": len(groups),
        "review_status": REVIEW_STATUS,
        "blindness": "PUBLIC_NONBLIND",
        "model_inference_performed": False,
    }


def _swapped(choice: str | None) -> str | None:
    return None if choice is None else ("b" if choice == "a" else "a")


def _require_frozen_source(cases: tuple[dict, ...], source: dict | None = None) -> None:
    """Independent grading must not trust a subject-supplied gold cohort."""
    canonical, provenance = read_cases()
    if type(cases) is not tuple or cases != canonical:
        raise ValueError("unapproved externally supplied evaluation cases")
    if source is not None and (type(source) is not dict or source != provenance):
        raise ValueError("unapproved caller-supplied source provenance")


def model_inputs(cases: tuple[dict, ...]) -> tuple[dict, ...]:
    """Only public task/question/options; strips all gold/editorial hints."""
    _require_frozen_source(cases)
    ordered = sorted(cases, key=lambda row: sha256(
        ("LING001-input-v1|" + row["id"]).encode("utf-8")).hexdigest())
    inputs = []
    for i, row in enumerate(ordered):
        arms = ARMS if i % 2 == 0 else tuple(reversed(ARMS))
        for arm in arms:
            options = [{"id": item["id"], "meaning": item["meaning"]}
                       for item in row["options"]]
            if arm == "swapped":
                options = [
                    {"id": "a", "meaning": row["options"][1]["meaning"]},
                    {"id": "b", "meaning": row["options"][0]["meaning"]},
                ]
            inputs.append({
                "id": row["id"], "arm": arm, "text": row["text"],
                "focus": row["focus"], "occurrence": row["occurrence"],
                "options": options,
            })
    return tuple(inputs)


def load_predictions(raw: bytes, cases: tuple[dict, ...], *, max_rows: int = 48) -> dict[tuple[str, str], str | None]:
    if type(max_rows) is not int or not 1 <= max_rows <= 128:
        raise ValueError("invalid bounded model-choice cohort size")
    entries = _jsonl(raw, max_bytes=MAX_PREDICTIONS_BYTES, max_rows=max_rows)
    authorized = {(row["id"], arm) for row in cases for arm in ARMS}
    predicted: dict[tuple[str, str], str | None] = {}
    for entry in entries:
        if set(entry) != PRED_FIELDS:
            raise ValueError("prediction contains disallowed fields")
        key = (entry["id"], entry["arm"])
        if (type(entry["id"]) is not str or type(entry["arm"]) is not str
                or key not in authorized or key in predicted):
            raise ValueError("extra, unknown or duplicate prediction")
        choice = entry["choice_id"]
        if choice is not None and (type(choice) is not str or choice not in ("a", "b")):
            raise ValueError("invalid model choice")
        predicted[key] = choice
    if set(predicted) != authorized:
        raise ValueError("all 48 paired predictions are required")
    return predicted


def _part(rows: tuple[dict, ...],
          predictions: dict[tuple[str, str], str | None]) -> dict:
    n = len(rows)
    original_correct = swapped_correct = both_correct = consistent = 0
    clear = selected_both = selected_both_correct = 0
    ambiguous = abstain_both = unsafe_ambiguous = 0
    partial_clear_abstain = 0
    for row in rows:
        key = row["id"]
        first = predictions[(key, "original")]
        other = predictions[(key, "swapped")]
        gold = row["gold_choice"]
        a_ok, b_ok = first == gold, other == _swapped(gold)
        original_correct += a_ok
        swapped_correct += b_ok
        both_correct += a_ok and b_ok
        consistent += first == _swapped(other)
        if gold is None:
            ambiguous += 1
            abstain_both += first is None and other is None
            unsafe_ambiguous += first is not None or other is not None
        else:
            clear += 1
            if first is not None and other is not None:
                selected_both += 1
                selected_both_correct += a_ok and b_ok
            else:
                partial_clear_abstain += 1
    return {
        "n": n,
        "original_correct": original_correct,
        "swapped_correct": swapped_correct,
        "paired_both_correct": both_correct,
        "paired_exact_accuracy": both_correct / n,
        "semantic_consistency": consistent,
        "semantic_consistency_rate": consistent / n,
        "answerable_n": clear,
        "answerable_both_selected": selected_both,
        "answerable_both_selected_coverage": selected_both / clear if clear else None,
        "selected_both_exact_accuracy": (
            selected_both_correct / selected_both if selected_both else None
        ),
        "false_abstention_answerable_n": partial_clear_abstain,
        "ambiguous_n": ambiguous,
        "ambiguous_correctly_abstained_both": abstain_both,
        "unsafe_ambiguous_case_n": unsafe_ambiguous,
    }


def score(cases: tuple[dict, ...],
          predictions: dict[tuple[str, str], str | None], *,
          source: dict, subject: dict | None = None) -> dict:
    _require_frozen_source(cases, source)
    if type(predictions) is not dict:
        raise TypeError("expected exact external prediction index")
    ids = {row["id"] for row in cases}
    if set(predictions) != {(id_, arm) for id_ in ids for arm in ARMS}:
        raise ValueError("incomplete or altered paired prediction cohort")
    if any(value is not None and (type(value) is not str or value not in ("a", "b"))
           for value in predictions.values()):
        raise ValueError("invalid paired prediction value")
    by_type = {
        name: _part(tuple(row for row in cases if row["phenomenon"] == name), predictions)
        for name in PHENOMENA
    }
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in cases:
        groups[(row["phenomenon"], row["group"])].append(row)
    contrast_exact = sum(all(
        predictions[(row["id"], "original")] == row["gold_choice"] and
        predictions[(row["id"], "swapped")] == _swapped(row["gold_choice"])
        for row in rows
    ) for rows in groups.values())
    observation_digest = _hash([
        {"id": key[0], "arm": key[1], "choice_id": choice}
        for key, choice in sorted(predictions.items())
    ])
    report = {
        "schema": SCHEMA,
        "status": "DIAGNOSTIC_SCORED",
        "source": source,
        "model_input_manifest_sha256": _hash(model_inputs(cases)),
        "prediction_digest_sha256": observation_digest,
        "complete_prediction_count": len(predictions),
        "overall": _part(cases, predictions),
        "by_phenomenon": by_type,
        "contrast_groups": len(groups),
        "contrast_groups_exact": contrast_exact,
        "model_inference_verified": False,
        "campaign_qualification": "UNQUALIFIED",
        "reason": "public authored nonblind and external prediction origin unverified",
        "independent_source_review": False,
        "generalization_claim": False,
        "semantic_rewrite_authorized": False,
    }
    if subject is not None:
        if type(subject) is not dict:
            raise ValueError("subject identity must be a typed manifest")
        repo = subject.get("repository")
        commit = subject.get("commit")
        if (type(repo) is not str or SUBJECT_REPO.fullmatch(repo) is None or
                type(commit) is not str or HEX40.fullmatch(commit) is None):
            raise ValueError("explicit exact subject repository and commit are required")
        report["subject"] = {
            "repository": repo,
            "commit": commit,
            "identity_attestation": "caller_declared_unverified",
        }
    return report


def _baselines(cases: tuple[dict, ...], source: dict) -> dict:
    decisions = {
        name: score(
            cases, {(row["id"], arm): value
                    for row in cases for arm in ARMS},
            source=source,
        )["overall"]
        for name, value in (("always_a", "a"), ("always_b", "b"),
                            ("abstain_all", None))
    }
    return {
        "schema": SCHEMA, "status": "MODEL_FREE_CONTROLS",
        "source_sha256": source["source_sha256"],
        "models": decisions,
        "model_inference_verified": False,
    }


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("validate", "inputs", "baselines", "score"))
    parser.add_argument("--predictions", type=Path)
    parser.add_argument("--subject-repo")
    parser.add_argument("--subject-commit")
    parser.add_argument("--output", type=Path,
                        help="create-only JSON report, mode=score only")
    args = parser.parse_args(argv)
    if ((args.mode == "score") !=
            bool(args.predictions and args.subject_repo and args.subject_commit)):
        parser.error("score requires predictions, subject-repo and exact subject-commit")
    if args.mode != "score" and any((args.predictions, args.subject_repo,
                                    args.subject_commit, args.output)):
        parser.error("model/receipt flags are only supported for score")
    try:
        cases, provenance = read_cases()
        if args.mode == "validate":
            result: dict = {"schema": SCHEMA, "status": "SOURCE_VALID",
                            **provenance}
        elif args.mode == "inputs":
            # Cases are validated and source-pinned before emitting ANY text.
            for row in model_inputs(cases):
                print(json.dumps(row, ensure_ascii=False, sort_keys=True,
                                 separators=(",", ":"), allow_nan=False))
            return 0
        elif args.mode == "baselines":
            result = _baselines(cases, provenance)
        else:
            assert args.predictions is not None
            if args.predictions.is_symlink() or not args.predictions.is_file():
                raise ValueError("prediction file unavailable")
            submitted = load_predictions(args.predictions.read_bytes(), cases)
            result = score(cases, submitted, source=provenance, subject={
                "repository": args.subject_repo,
                "commit": args.subject_commit,
            })
        serialized = json.dumps(result, ensure_ascii=False, sort_keys=True,
                                separators=(",", ":"), allow_nan=False) + "\n"
        if args.output is None:
            sys.stdout.write(serialized)
        else:
            # This is only an offline report; do not overwrite prior receipts.
            name = args.output
            descriptor = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                    file.write(serialized)
            except BaseException:
                name.unlink(missing_ok=True)
                raise
        return 0
    except (OSError, ValueError, UnicodeError, TypeError) as exc:
        # Never echo supplied prediction bytes, public sentences, private paths
        # or purported model secrets on failure.
        print("LING001 rejected input: " + type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
