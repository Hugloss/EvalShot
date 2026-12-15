"""SWLANGMATRIX001: model-neutral, two-suite Swedish understanding matrix.

Both sources and every model prediction are regraded by their original
EvalShot independent oracles. No combined score, winner or model execution.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from typing import Any

from benchmarks.linguistic_meaning import compare as original_cmp
from benchmarks.linguistic_meaning import score as original_score
from benchmarks.swedish_language import compare as broad_cmp
from benchmarks.swedish_language import score as broad_score

SCHEMA = "evalshot-swedish-language-two-suite-matrix.v1"
ORIGINAL_SUITE = "LING001"
BROAD_SUITE = "SWLANGDEV001"
MAX_REPORT_BYTES = 1_000_000
EXPECTED_SOURCES = {
    ORIGINAL_SUITE: "ab6a4081b3c7b7e7d0e84cb7c3c2119af840fcd0",
    BROAD_SUITE: "6393bba08abf2371989df4362f114eb51d2dd7ff",
}


def _model_index(report: dict, expected_suite: str) -> dict[str, dict]:
    if (report.get("suite") != expected_suite
            or report.get("status") != "MODEL_FREE_MODEL_COMPARISON"
            or report.get("campaign_qualification") != "UNQUALIFIED"
            or report.get("model_inference_verified") is not False
            or report.get("winner") is not None
            or report.get("source", {}).get("source_git_blob_sha1") !=
            EXPECTED_SOURCES[expected_suite]):
        raise ValueError("unapproved cross-suite original evaluator evidence")
    models = report.get("models")
    if type(models) is not list or not 2 <= len(models) <= 12:
        raise ValueError("wrong source-complete model population")
    indexed = {row["model_id"]: row for row in models}
    if len(indexed) != len(models):
        raise ValueError("duplicate original evaluator model identity")
    return indexed


def _dimensional(model: dict, dimensions: tuple[str, ...]) -> dict:
    by_type = model["by_phenomenon"]
    if set(by_type) != set(dimensions):
        raise ValueError("missing frozen language category")
    returned = {}
    for dimension in dimensions:
        statistics = by_type[dimension]
        if (type(statistics) is not dict or statistics.get("n") != 8
                or type(statistics.get("paired_both_correct")) is not int
                or not 0 <= statistics["paired_both_correct"] <= 8
                or statistics.get("answerable_n") != 6
                or statistics.get("ambiguous_n") != 2):
            raise ValueError("source-complete category score is invalid")
        returned[dimension] = statistics
    return returned


def _pair_index(report: dict) -> dict[tuple[str, str], dict]:
    pairs = report["comparisons"]
    population = report["model_count"]
    if (type(pairs) is not list
            or len(pairs) != population * (population - 1) // 2):
        raise ValueError("missing required same-case original pair comparison")
    indexed = {(x["first_model"], x["second_model"]): x for x in pairs}
    if len(indexed) != len(pairs):
        raise ValueError("duplicate original paired model comparison")
    return indexed


def compare(
    ling001_manifest: bytes,
    broad_manifest: bytes,
    *,
    ling001_directory: Path,
    broad_directory: Path,
) -> dict[str, Any]:
    """Reconstruct two full independent scores from raw model answers.

    Never accept model-supplied summary scores or silently combine the
    two different empirical case denominators.
    """
    primary = original_cmp.compare(
        ling001_manifest, manifest_directory=ling001_directory,
    )
    expanded = broad_cmp.compare(
        broad_manifest, manifest_directory=broad_directory,
    )
    left = _model_index(primary, ORIGINAL_SUITE)
    right = _model_index(expanded, BROAD_SUITE)
    if set(left) != set(right):
        raise ValueError("two source populations have different model IDs")
    ids = sorted(left)
    if not ids or not 2 <= len(ids) <= 12:
        raise ValueError("source-matched model population is missing")
    models = []
    for ident in ids:
        a, b = left[ident], right[ident]
        if a["revision"] != b["revision"]:
            raise ValueError("model revision mismatch between independent suites")
        same = (a["prompt_sha256"] == b["prompt_sha256"]
                and a["decoding_sha256"] == b["decoding_sha256"])
        models.append({
            "model_id": ident,
            "revision": a["revision"],
            "identity_attestation": "caller_declared_unverified",
            "declared_conditions_match_across_suites": same,
            "cross_suite_conditions": (
                "SAME_DECLARED_SETTINGS_UNATTESTED" if same
                else "DIFFERENT_DECLARED_SETTINGS"
            ),
            "declared_model_revision_attested_from_host": False,
            "by_suite": {
                ORIGINAL_SUITE: {
                    "source_sha256": primary["source"]["source_sha256"],
                    "model_input_manifest_sha256": primary["input_manifest_sha256"],
                    "normalized_decisions_sha256": a["normalized_decisions_sha256"],
                    "metrics": a["metrics"],
                    "contrast_groups_exact": a["contrast_groups_exact"],
                },
                BROAD_SUITE: {
                    "source_sha256": expanded["source"]["source_sha256"],
                    "model_input_manifest_sha256": expanded["model_input_manifest_sha256"],
                    "normalized_decisions_sha256": b["normalized_decisions_sha256"],
                    "metrics": b["metrics"],
                    "contrast_groups_exact": b["contrast_groups_exact"],
                },
            },
            "dimensions": {
                ORIGINAL_SUITE: _dimensional(a, original_score.PHENOMENA),
                BROAD_SUITE: _dimensional(b, broad_score.PHENOMENA),
            },
        })
    a_pairs = _pair_index(primary)
    b_pairs = _pair_index(expanded)
    all_keys = {(a, b) for i, a in enumerate(ids) for b in ids[i+1:]}
    if set(a_pairs) != all_keys or set(b_pairs) != all_keys:
        raise ValueError("incomparable or incomplete model-pair identities")
    pairs = [
        {
            "first_model": first,
            "second_model": second,
            "by_suite": {
                ORIGINAL_SUITE: a_pairs[(first, second)],
                BROAD_SUITE: b_pairs[(first, second)],
            },
            "both_suites_complete": True,
            "joined_accuracy_or_p_value": None,
            "comparability": "DESCRIPTIVE_SOURCE_MATCHED_ONLY",
            "winner": None,
        }
        for first, second in sorted(all_keys)
    ]
    report = {
        "schema": SCHEMA,
        "status": "TWO_SUITE_SOURCE_REGRADED_DIAGNOSTIC",
        "model_count": len(models),
        "models": models,
        "pairs": pairs,
        "paired_comparisons": len(pairs),
        "suites": {
            ORIGINAL_SUITE: {
                "original_source_blob_sha1": primary["source"]["source_git_blob_sha1"],
                "source_sha256": primary["source"]["source_sha256"],
                "manifest_sha256": sha256(ling001_manifest).hexdigest(),
                "cases": primary["test_case_denominator"],
                "presentations_per_model": primary["prediction_rows_per_model"],
                "phenomena": list(original_score.PHENOMENA),
            },
            BROAD_SUITE: {
                "original_source_blob_sha1": expanded["source"]["source_git_blob_sha1"],
                "source_sha256": expanded["source"]["source_sha256"],
                "manifest_sha256": sha256(broad_manifest).hexdigest(),
                "cases": expanded["test_case_denominator"],
                "presentations_per_model": expanded["prediction_rows_per_model"],
                "phenomena": list(broad_score.PHENOMENA),
            },
        },
        "total_distinct_public_development_cases": 64,
        "distinct_dimensions": 8,
        "total_external_model_input_presentations": 128,
        "combined_64_case_accuracy": None,
        "universal_swedish_proficiency_score": None,
        "winner": None,
        "campaign_qualification": "UNQUALIFIED",
        "model_inference_verified": False,
        "model_identity_attested": False,
        "independent_gold_review_completed": False,
        "general_swedish_proficiency_established": False,
        "causal_tokenizer_or_model_superiority_claim": False,
        "reason": (
            "Both original sources have public author-provisional gold. "
            "External predictions and model/config revision declarations "
            "are not host-attested. Cross-suite matrix is descriptive only."
        ),
    }
    encoded = json.dumps(
        report, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    if len(encoded) > MAX_REPORT_BYTES:
        raise ValueError("bounded two-suite report is oversized")
    return report


def _read_manifest(path: Path) -> bytes:
    if (path.is_symlink() or not path.is_file()
            or not 0 < path.stat().st_size <= original_cmp.MAX_MANIFEST_BYTES):
        raise ValueError("missing, unsafe or oversized source manifest")
    return path.read_bytes()


def run(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--ling001-manifest", required=True, type=Path)
    cli.add_argument("--swdev-manifest", required=True, type=Path)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args(argv)
    try:
        report = compare(
            _read_manifest(args.ling001_manifest),
            _read_manifest(args.swdev_manifest),
            ling001_directory=args.ling001_manifest.parent,
            broad_directory=args.swdev_manifest.parent,
        )
        payload = json.dumps(
            report, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ) + "\n"
        if args.output is None:
            sys.stdout.write(payload)
        else:
            descriptor = os.open(
                args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600,
            )
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                    file.write(payload)
            except BaseException:
                args.output.unlink(missing_ok=True)
                raise
        return 0
    except (OSError, ValueError, UnicodeError, TypeError) as exc:
        # Never disclose case text, gold, model output or private paths.
        print("SWLANGMATRIX001 rejected input: "+type(exc).__name__,
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
