"""LINGCMP001: offline, model-neutral same-case Swedish LLM comparison.

Reuses the original EvalShot-owned LING001 oracle; never calls a model or
imports a tokenizer. All external identities are caller-declared and
unverified, and every result is a PUBLIC_NONBLIND diagnostic.
"""

from __future__ import annotations

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import sys
from typing import Any

from . import score as linguistic

SCHEMA = "evalshot-linguistic-model-comparison.v1"
INPUT_SCHEMA = "evalshot-linguistic-model-comparison-input.v1"
SUITE = "LING001"
MIN_MODELS = 2
MAX_MODELS = 12
MAX_MANIFEST_BYTES = 16_384
MAX_REPORT_BYTES = 262_144
MANIFEST_KEYS = frozenset({"schema", "suite", "source_sha256", "models"})
MODEL_KEYS = frozenset({
    "id", "revision", "predictions_file", "model_input_sha256",
    "prompt_sha256", "decoding_sha256",
})
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
REVISION = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")
HASH = re.compile(r"[a-f0-9]{64}\Z")


def _digest(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def _strict_object(raw: bytes, *, limit: int) -> dict:
    if type(raw) is not bytes or not 1 <= len(raw) <= limit:
        raise ValueError("empty or oversized manifest")
    try:
        text = raw.decode("utf-8", "strict")
        data = json.loads(
            text, object_pairs_hook=linguistic._unique_pairs,
            parse_constant=linguistic._forbid_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
        raise ValueError("invalid strict model-comparison manifest") from exc
    if type(data) is not dict:
        raise ValueError("model-comparison manifest must be a JSON object")
    return data


def _relative_file(directory: Path, name: object) -> Path:
    """Reject paths that could escape the explicitly selected manifest dir."""
    if type(name) is not str or not 1 <= len(name) <= 256:
        raise ValueError("invalid bounded predictions filename")
    if ("\\" in name or ":" in name or any(ord(c) < 33 for c in name)
            or name.startswith("/") or name.startswith("~")):
        raise ValueError("unsafe predictions filename")
    parts = name.split("/")
    if any(part in ("", ".", "..") or part.startswith(".") for part in parts):
        raise ValueError("noncanonical relative predictions filename")
    posix = PurePosixPath(name)
    if posix.is_absolute() or str(posix) != name:
        raise ValueError("predictions file must be a canonical relative path")
    base = directory.resolve(strict=True)
    file = base.joinpath(*parts)
    probe = base
    for part in parts:
        probe = probe / part
        if probe.is_symlink():
            raise ValueError("symlinked predictions source is forbidden")
    if not file.is_file() or not file.resolve(strict=True).is_relative_to(base):
        raise ValueError("predictions are unavailable or outside manifest directory")
    if not 0 < file.stat().st_size <= linguistic.MAX_PREDICTIONS_BYTES:
        raise ValueError("predictions file is empty or oversized")
    return file


def _validated_manifest(
    raw: bytes, *, source_sha256: str, input_sha256: str,
    expected_suite: str = SUITE,
) -> tuple[dict, tuple[dict, ...]]:
    data = _strict_object(raw, limit=MAX_MANIFEST_BYTES)
    if (set(data) != MANIFEST_KEYS or data["schema"] != INPUT_SCHEMA
            or data["suite"] != expected_suite
            or data["source_sha256"] != source_sha256):
        raise ValueError("wrong frozen evaluation suite or source identity")
    members = data["models"]
    if (type(members) is not list
            or not MIN_MODELS <= len(members) <= MAX_MODELS):
        raise ValueError("comparison requires 2..12 complete named models")
    seen_ids: set[str] = set()
    seen_files: set[str] = set()
    canonical = []
    for row in members:
        if type(row) is not dict or set(row) != MODEL_KEYS:
            raise ValueError("wrong model run identity fields")
        ident, revision, filename = (
            row["id"], row["revision"], row["predictions_file"]
        )
        if (type(ident) is not str or not MODEL_ID.fullmatch(ident)
                or ident in seen_ids
                or type(revision) is not str or not REVISION.fullmatch(revision)
                or type(filename) is not str or filename in seen_files):
            raise ValueError("invalid/duplicate model ID, revision or predictions file")
        if (any(type(row[key]) is not str or not HASH.fullmatch(row[key])
                for key in ("model_input_sha256", "prompt_sha256",
                            "decoding_sha256"))
                or row["model_input_sha256"] != input_sha256):
            raise ValueError("model input/prompt/decoding source identity mismatch")
        seen_ids.add(ident)
        seen_files.add(filename)
        canonical.append(row)
    return data, tuple(sorted(canonical, key=lambda x: x["id"]))


def _case_is_correct(row: dict, predictions: dict) -> bool:
    gold = row["gold_choice"]
    return (predictions[(row["id"], "original")] == gold and
            predictions[(row["id"], "swapped")] == linguistic._swapped(gold))


def _counts(rows: tuple[dict, ...], first: dict, second: dict) -> dict:
    """One same-case full-denominator comparison, no selected-only filter."""
    both = first_only = second_only = neither = 0
    for row in rows:
        a, b = _case_is_correct(row, first), _case_is_correct(row, second)
        if a and b:
            both += 1
        elif a:
            first_only += 1
        elif b:
            second_only += 1
        else:
            neither += 1
    n = len(rows)
    if both + first_only + second_only + neither != n:
        raise AssertionError("case accounting error")
    return {
        "n": n,
        "both_correct": both,
        "first_only_correct": first_only,
        "second_only_correct": second_only,
        "both_wrong": neither,
        "first_correct_total": both + first_only,
        "second_correct_total": both + second_only,
        "second_minus_first_correct": second_only - first_only,
    }


def _exact_p(first_only: int, second_only: int) -> dict:
    """Exact two-sided paired/binomial null for correct-only discordance."""
    discordant = first_only + second_only
    if discordant == 0:
        fraction = Fraction(1, 1)
    else:
        smaller = min(first_only, second_only)
        denominator = 1 << discordant
        numerator = min(
            2 * sum(math.comb(discordant, i) for i in range(smaller + 1)),
            denominator,
        )
        fraction = Fraction(numerator, denominator)
    return {
        "discordant_pairs": discordant,
        "two_sided_exact_p": float(fraction),
        "exact_p_numerator": str(fraction.numerator),
        "exact_p_denominator": str(fraction.denominator),
        "interpretation": "exploratory_unadjusted_nonblind",
    }


def _comparison(cases: tuple[dict, ...],
                first: dict, second: dict, first_manifest: dict,
                second_manifest: dict) -> dict:
    summary = _counts(cases, first, second)
    by_type = {
        group: _counts(
            tuple(row for row in cases if row["phenomenon"] == group),
            first, second,
        )
        for group in linguistic.PHENOMENA
    }
    settings_match = (
        first_manifest["prompt_sha256"] == second_manifest["prompt_sha256"]
        and first_manifest["decoding_sha256"] == second_manifest["decoding_sha256"]
    )
    return {
        "first_model": first_manifest["id"],
        "second_model": second_manifest["id"],
        "overall": summary,
        "by_phenomenon": by_type,
        "exact_paired_test": _exact_p(
            summary["first_only_correct"], summary["second_only_correct"]
        ),
        "declared_conditions_match": settings_match,
        "declared_conditions_status": (
            "SAME_DECLARED_SETTINGS_UNATTESTED" if settings_match
            else "DIFFERENT_DECLARED_SETTINGS"
        ),
        "model_pair_comparable_as_host_attested": False,
        "causal_tokenizer_or_model_superiority_claim": False,
    }


def compare(manifest_raw: bytes, *, manifest_directory: Path) -> dict:
    """Consume exact LING001 predictions for 2..12 models and score all pairs.

    This does NOT establish that an external model was actually invoked.
    """
    cases, source = linguistic.read_cases()
    input_digest = linguistic._hash(linguistic.model_inputs(cases))
    _manifest, declared = _validated_manifest(
        manifest_raw,
        source_sha256=source["source_sha256"],
        input_sha256=input_digest,
    )
    predictions: dict[str, dict] = {}
    subjects: list[dict] = []
    for row in declared:
        path = _relative_file(manifest_directory, row["predictions_file"])
        raw = path.read_bytes()
        choices = linguistic.load_predictions(raw, cases)
        source_scored = linguistic.score(cases, choices, source=source)
        if (source_scored["complete_prediction_count"] != 48
                or source_scored["model_input_manifest_sha256"] != input_digest):
            raise ValueError("incomplete or mismatched scored evidence")
        predictions[row["id"]] = choices
        subjects.append({
            "model_id": row["id"],
            "revision": row["revision"],
            "identity_attestation": "caller_declared_unverified",
            "model_input_manifest_sha256": row["model_input_sha256"],
            "prompt_sha256": row["prompt_sha256"],
            "decoding_sha256": row["decoding_sha256"],
            "prediction_bytes_sha256": _digest(raw),
            "normalized_decisions_sha256": source_scored["prediction_digest_sha256"],
            "metrics": source_scored["overall"],
            "by_phenomenon": source_scored["by_phenomenon"],
            "contrast_groups_exact": source_scored["contrast_groups_exact"],
        })
    comparisons = []
    for i, first in enumerate(declared):
        for second in declared[i+1:]:
            comparisons.append(_comparison(
                cases, predictions[first["id"]], predictions[second["id"]],
                first, second,
            ))
    report = {
        "schema": SCHEMA,
        "status": "MODEL_FREE_MODEL_COMPARISON",
        "suite": SUITE,
        "source": source,
        "input_manifest_sha256": input_digest,
        "comparison_manifest_sha256": _digest(manifest_raw),
        "models": subjects,
        "comparisons": comparisons,
        "model_count": len(subjects),
        "paired_comparisons": len(comparisons),
        "test_case_denominator": 24,
        "prediction_rows_per_model": 48,
        "model_inference_verified": False,
        "model_identity_attested": False,
        "independent_gold_review_completed": False,
        "campaign_qualification": "UNQUALIFIED",
        "winner": None,
        "reason": (
            "PUBLIC_NONBLIND authored gold and caller-declared external model "
            "identity; matching declarations are not observed host evidence"
        ),
        "source_leakage_or_pretraining_excluded": False,
        "causal_tokenizer_effect_established": False,
        "general_swedish_proficiency_established": False,
        "real_model_score_observed_by_evalshot": False,
    }
    encoded = json.dumps(
        report, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    if len(encoded) > MAX_REPORT_BYTES:
        raise ValueError("comparison report exceeds output budget")
    return report


def template() -> dict:
    cases, source = linguistic.read_cases()
    digest = linguistic._hash(linguistic.model_inputs(cases))
    return {
        "schema": INPUT_SCHEMA,
        "suite": SUITE,
        "source_sha256": source["source_sha256"],
        "models": [
            {
                "id": label,
                "revision": "<40-hex-git-revision-or-64-hex-model-hash>",
                "predictions_file": filename,
                "model_input_sha256": digest,
                "prompt_sha256": "<sha256-of-same-frozen-prompt>",
                "decoding_sha256": "<sha256-of-same-decoding-config>",
            }
            for label, filename in (
                ("model-a", "model-a.jsonl"),
                ("model-b", "model-b.jsonl"),
            )
        ],
    }


def run(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("template", "compare"))
    cli.add_argument("--manifest", type=Path)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args(argv)
    if args.mode == "template":
        if args.manifest is not None or args.output is not None:
            cli.error("template does not accept a manifest or output path")
    elif args.manifest is None:
        cli.error("compare requires a frozen manifest")
    try:
        if args.mode == "template":
            result = template()
        else:
            assert args.manifest is not None
            if (args.manifest.is_symlink() or not args.manifest.is_file()
                    or args.manifest.stat().st_size > MAX_MANIFEST_BYTES):
                raise ValueError("manifest is unavailable or oversized")
            result = compare(
                args.manifest.read_bytes(),
                manifest_directory=args.manifest.parent,
            )
        serialized = json.dumps(
            result, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ) + "\n"
        if args.output is None:
            sys.stdout.write(serialized)
        else:
            descriptor = os.open(
                args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
            )
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                    file.write(serialized)
            except BaseException:
                args.output.unlink(missing_ok=True)
                raise
        return 0
    except (OSError, ValueError, TypeError, UnicodeError) as exc:
        # Never echo model output/prediction lines, local filenames, or secrets.
        print("LINGCMP001 rejected input: " + type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
