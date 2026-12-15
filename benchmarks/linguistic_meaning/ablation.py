"""Compare two pinned LING002DEV001 submissions. No inference or causal claims."""

import argparse
from hashlib import sha256
import json
import sys

from benchmarks.harness.identity import digest

from . import development as dev
from .compare import HASH, _strict_object
from .score import HEX40


MAX_BYTES = 512 * 1024
ARMS = ("baseline", "candidate")
CONTROLS = (
    "architecture", "initialization", "vocabulary_embedding_policy",
    "training_data", "text_exposure", "optimization", "training_budget",
    "seed_policy", "runtime", "prompt", "decoding",
)
IDENTITY = {
    "schema": "evalshot.ling002-ablation-input.v1", "suite": dev.SUITE,
    "source_sha256": dev.SOURCE_SHA256, "subject_repo": "Hugloss/tokenizer-engine",
}


def _source_stats() -> dict:
    texts = [item["text"] for case in dev._cases() for item in case["items"]]
    return {
        "texts_sha256": digest(texts), "items": len(texts),
        "codepoints": sum(map(len, texts)),
        "utf8_bytes": sum(len(t.encode("utf-8")) for t in texts),
        "whitespace_words": sum(len(t.split()) for t in texts),
    }


def template() -> dict:
    stats = _source_stats()
    inputs = dev.validate()["input_bytes_sha256"]
    return {**IDENTITY, **{name: {
        "subject_commit": None, "dirty": None, "tokenizer_sha256": None,
        "weights_sha256": None, "input_bytes_sha256": inputs,
        "controls": dict.fromkeys(CONTROLS),
        "tokenization": {"texts_sha256": stats["texts_sha256"], "counts": [None] * stats["items"]},
        "predictions_jsonl": None, "predictions_sha256": None,
    } for name in ARMS}}


def _cost(measurement: dict | None, stats: dict) -> dict | None:
    if measurement is None:
        return None
    if (type(measurement) is not dict or set(measurement) != {"texts_sha256", "counts"}
            or measurement["texts_sha256"] != stats["texts_sha256"]):
        raise ValueError("unbound tokenization counts")
    counts = measurement["counts"]
    if (type(counts) is not list or len(counts) != stats["items"]
            or any(type(n) is not int or not 1 <= n < 2**31 for n in counts)):
        raise ValueError("invalid token counts")
    total = sum(counts)
    return {"tokens": total, "tokens_per_whitespace_word": total / stats["whitespace_words"]}


def _arm(row: dict, expected: dict, stats: dict) -> tuple[dict, dict, dict | None]:
    if (type(row) is not dict or row.keys() != expected.keys()
            or type(row["subject_commit"]) is not str or not HEX40.fullmatch(row["subject_commit"])
            or type(row["dirty"]) is not bool
            or row["input_bytes_sha256"] != expected["input_bytes_sha256"]
            or type(row["controls"]) is not dict or row["controls"].keys() != set(CONTROLS)
            or type(row["predictions_jsonl"]) is not str):
        raise ValueError("invalid arm")
    pins = [row["tokenizer_sha256"], row["weights_sha256"], row["predictions_sha256"]]
    pins.extend(v for v in row["controls"].values() if v is not None)
    if any(type(value) is not str or not HASH.fullmatch(value) for value in pins):
        raise ValueError("invalid digest")
    predictions = row["predictions_jsonl"].encode("utf-8")
    if sha256(predictions).hexdigest() != row["predictions_sha256"]:
        raise ValueError("changed predictions")
    cost = _cost(row["tokenization"], stats)
    report, outcomes = dev.score_with_outcomes(predictions)
    identity = {k: row[k] for k in ("subject_commit", "dirty", "tokenizer_sha256", "weights_sha256")}
    return {**identity, "controls_sha256": digest(row["controls"]), "score": report}, outcomes, cost


def _alignment(baseline: dict, candidate: dict) -> dict:
    mismatches, unknown = [], []
    if baseline["subject_commit"] != candidate["subject_commit"]:
        mismatches.append("subject_commit")
    if baseline["dirty"] or candidate["dirty"]:
        mismatches.append("dirty_checkout")
    for key in CONTROLS:
        a, b = baseline["controls"][key], candidate["controls"][key]
        if a is None or b is None:
            unknown.append(key)
        elif a != b:
            mismatches.append(key)
    return {"declarations_match": not (mismatches or unknown),
            "mismatches": mismatches, "unknown": unknown}


def _paired(a: list[bool], b: list[bool]) -> dict:
    both = sum(x and y for x, y in zip(a, b, strict=True))
    gains, losses = sum(b) - both, sum(a) - both
    return {
        "n": len(a), "both_correct": both, "gains": gains, "losses": losses,
        "neither_correct": len(a) - both - gains - losses, "net_gain": gains - losses,
    }


def compare(raw: bytes, *, expected_sha256: str) -> dict:
    data = _strict_object(raw, limit=MAX_BYTES)
    expected = template()
    if (sha256(raw).hexdigest() != expected_sha256 or data.keys() != expected.keys()
            or any(data[k] != value for k, value in IDENTITY.items())):
        raise ValueError("wrong submission identity")
    stats = _source_stats()
    arms, outcomes, costs = {}, {}, {}
    for name in ARMS:
        arms[name], outcomes[name], costs[name] = _arm(data[name], expected[name], stats)
    if arms["baseline"]["tokenizer_sha256"] == arms["candidate"]["tokenizer_sha256"]:
        raise ValueError("two distinct tokenizers are required")
    costs["candidate_minus_baseline_tokens"] = (
        costs["candidate"]["tokens"] - costs["baseline"]["tokens"]
        if all(costs.values()) else None
    )
    return {
        "schema": "evalshot.ling002-ablation.v1", "export_sha256": expected_sha256,
        "suite": dev.SUITE, "subject_repo": IDENTITY["subject_repo"], "arms": arms,
        "control_alignment": _alignment(data["baseline"], data["candidate"]),
        "source_statistics": stats, "declared_tokenization": costs,
        "paired": {k: _paired(values, outcomes["candidate"][k])
                   for k, values in outcomes["baseline"].items()},
        "assessment": "SEMANTIC_PIPELINE_QUALITY_ONLY", "blindness": "PUBLIC_NONBLIND",
        "campaign_qualification": "UNQUALIFIED", "model_inference_verified": False,
        "controls_verified": False, "causal_tokenizer_effect_established": False,
        "winner": None,
    }


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("template")
    modes.add_parser("compare", allow_abbrev=False).add_argument("--sha256", required=True)
    args = parser.parse_args(argv)
    try:
        result = template() if args.mode == "template" else compare(
            sys.stdin.buffer.read(MAX_BYTES + 1), expected_sha256=args.sha256)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
    except (OSError, ValueError, RecursionError):
        print("LING002 rejected tokenizer comparison", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
