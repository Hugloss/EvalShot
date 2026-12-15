"""SWLANGDEV001 model-neutral comparison: 2..12 LLMs, same 40 Swedish cases.

All grading derives from the frozen EvalShot Swedish development source.
Original LINGCMP001 source/strict manifest/path/paired arithmetic are reused.
Model identity and prompt digests are NOT host-attested by a JSON manifest.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from benchmarks.linguistic_meaning import compare as original_cmp
from benchmarks.linguistic_meaning import score as linguistic
from . import score as swedish

SCHEMA = "evalshot-swedish-language-multimodel.v1"
INPUT_SCHEMA = original_cmp.INPUT_SCHEMA
SUITE = swedish.SUITE
MAX_REPORT_BYTES = 262_144


def template() -> dict:
    cases, source = swedish.read_cases()
    digest = linguistic._hash(swedish.model_inputs(cases))
    return {
        "schema": INPUT_SCHEMA,
        "suite": SUITE,
        "source_sha256": source["source_sha256"],
        "models": [
            {
                "id": name,
                "revision": "<40-hex-git-revision-or-64-hex-model-hash>",
                "predictions_file": file,
                "model_input_sha256": digest,
                "prompt_sha256": "<sha256-of-same-frozen-prompt>",
                "decoding_sha256": "<sha256-of-same-decoding-config>",
            }
            for name, file in (
                ("model-a", "model-a.jsonl"),
                ("model-b", "model-b.jsonl"),
            )
        ],
    }


def _comparison(cases: tuple[dict, ...], first: dict, second: dict,
                left: dict, right: dict) -> dict:
    overall = original_cmp._counts(cases, first, second)
    groups = {
        dimension: original_cmp._counts(
            tuple(row for row in cases if row["phenomenon"] == dimension),
            first, second,
        )
        for dimension in swedish.PHENOMENA
    }
    settings_match = (
        left["prompt_sha256"] == right["prompt_sha256"]
        and left["decoding_sha256"] == right["decoding_sha256"]
    )
    return {
        "first_model": left["id"],
        "second_model": right["id"],
        "overall": overall,
        "by_phenomenon": groups,
        "exact_paired_test": original_cmp._exact_p(
            overall["first_only_correct"],
            overall["second_only_correct"],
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
    cases, source = swedish.read_cases()
    inputs_digest = linguistic._hash(swedish.model_inputs(cases))
    _manifest, declared = original_cmp._validated_manifest(
        manifest_raw,
        source_sha256=source["source_sha256"],
        input_sha256=inputs_digest,
        expected_suite=SUITE,
    )
    choices: dict[str, dict] = {}
    models: list[dict] = []
    for row in declared:
        path = original_cmp._relative_file(
            manifest_directory, row["predictions_file"],
        )
        raw = path.read_bytes()
        predictions = swedish.load_predictions(raw, cases)
        metrics = swedish.score(cases, predictions, source=source)
        if (metrics["complete_predictions"] != swedish.FROZEN_MODEL_INPUTS
                or metrics["model_input_manifest_sha256"] != inputs_digest):
            raise ValueError("incomplete or altered Swedish model evidence")
        choices[row["id"]] = predictions
        models.append({
            "model_id": row["id"],
            "revision": row["revision"],
            "identity_attestation": "caller_declared_unverified",
            "model_input_manifest_sha256": row["model_input_sha256"],
            "prompt_sha256": row["prompt_sha256"],
            "decoding_sha256": row["decoding_sha256"],
            "prediction_bytes_sha256": sha256(raw).hexdigest(),
            "normalized_decisions_sha256": metrics["prediction_digest_sha256"],
            "metrics": metrics["overall"],
            "by_phenomenon": metrics["by_phenomenon"],
            "contrast_groups_exact": metrics["contrast_groups_exact"],
        })
    comparisons = []
    for i, first in enumerate(declared):
        for other in declared[i+1:]:
            comparisons.append(_comparison(
                cases, choices[first["id"]], choices[other["id"]],
                first, other,
            ))
    result = {
        "schema": SCHEMA,
        "status": "MODEL_FREE_MODEL_COMPARISON",
        "suite": SUITE,
        "source": source,
        "model_input_manifest_sha256": inputs_digest,
        "comparison_manifest_sha256": sha256(manifest_raw).hexdigest(),
        "models": models,
        "comparisons": comparisons,
        "model_count": len(models),
        "paired_comparisons": len(comparisons),
        "test_case_denominator": len(cases),
        "prediction_rows_per_model": swedish.FROZEN_MODEL_INPUTS,
        "all_five_language_dimensions_scored": True,
        "model_inference_verified": False,
        "model_identity_attested": False,
        "independent_gold_review_completed": False,
        "campaign_qualification": "UNQUALIFIED",
        "winner": None,
        "source_leakage_or_pretraining_excluded": False,
        "causal_tokenizer_effect_established": False,
        "general_swedish_proficiency_established": False,
        "real_model_score_observed_by_evalshot": False,
        "reason": (
            "Public, provisional first-party Swedish DEV labels and "
            "operator-declared host/model identity: no independent heldout "
            "language competence comparison qualified"
        ),
    }
    encoded = json.dumps(
        result, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    if len(encoded) > MAX_REPORT_BYTES:
        raise ValueError("bounded model comparison report exceeded limit")
    return result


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
                    or not 0 < args.manifest.stat().st_size <=
                    original_cmp.MAX_MANIFEST_BYTES):
                raise ValueError("missing or oversized comparison manifest")
            result = compare(
                args.manifest.read_bytes(),
                manifest_directory=args.manifest.parent,
            )
        encoded = json.dumps(
            result, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ) + "\n"
        if args.output is None:
            sys.stdout.write(encoded)
        else:
            descriptor = os.open(
                args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600,
            )
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                    file.write(encoded)
            except BaseException:
                args.output.unlink(missing_ok=True)
                raise
        return 0
    except (OSError, ValueError, TypeError, UnicodeError) as exc:
        # Never disclose submitted model answers or operator file paths.
        print("SWLANGDEV001 comparison rejected: " + type(exc).__name__,
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
