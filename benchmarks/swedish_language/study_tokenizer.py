"""Private SVSTUDY001 tokenizer controls and source-text workload, without execution."""

from hashlib import sha256

from benchmarks.harness.campaign_authority import campaign_suite_identity
from benchmarks.harness.identity import digest
from benchmarks.linguistic_meaning import ablation, cohort
from benchmarks.linguistic_meaning.compare import _strict_object
from benchmarks.linguistic_meaning.score import HEX40

from . import hidden


MAX_BYTES = 4 * 1024 * 1024
_INVALID = (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, OverflowError)


def _workload(suite):
    # Inspect the frozen private originals once, independently of trial order,
    # request count, model responses and the number of completed attempts.
    originals = {}
    for task in suite.tasks.values():
        ref = task["oracle"]["configuration"]
        if ref["arm"] == "original":
            originals[ref["case_id"]] = task
    stats = dict(items=0, codepoints=0, utf8_bytes=0, whitespace_words=0)
    pins = []
    for case_id, task in sorted(originals.items()):
        _, material = hidden._resolve(suite, task)
        raw = material["inputs"]["original"]
        if sha256(raw).hexdigest() != task["prompt"]:
            raise ValueError("input drift")
        row = _strict_object(raw, limit=131_072)
        if "items" in row:
            texts = [item["text"] for item in row["items"]]
        else:
            texts = [row["word"] if "word" in row else row["text"]]
        for position, text in enumerate(texts):
            pins.append(digest([case_id, position, text]))
            stats["items"] += 1
            stats["codepoints"] += len(text)
            stats["utf8_bytes"] += len(text.encode("utf-8"))
            stats["whitespace_words"] += len(text.split())
    return stats, pins


def _template(suite):
    hidden.validate_suite(suite, for_report=True)
    if len(suite.agents) != 2:
        raise ValueError("two slots required")
    stats, pins = _workload(suite)
    data = {
        "schema": "evalshot.svstudy001-tokenizer-input.v1",
        "subject_repo": ablation.IDENTITY["subject_repo"],
        "suite_sha256": campaign_suite_identity(suite),
        "evalshot_commit": None, "evalshot_dirty": None,
    }
    configs = [suite.agents[key]["configuration"] for key in sorted(suite.agents)]
    for slot, arm in enumerate(ablation.ARMS):
        data[arm] = {
            "slot": slot, "configuration_sha256": digest(configs[slot]),
            "weights_sha256": configs[slot]["weights_sha256"],
            "subject_commit": None, "dirty": None, "tokenizer_sha256": None,
            "controls": dict.fromkeys(ablation.CONTROLS),
            "tokenization": {"tokenizer_sha256": None, "counts": [[pin, None] for pin in pins]},
        }
    return data, stats, configs


def template(suite: hidden.HiddenSuite) -> dict:
    """Create the custodian's private form. Never publish its bindings."""
    try:
        return _template(suite)[0]
    except _INVALID:
        pass
    raise ValueError("SVSTUDY001 tokenizer suite rejected")


def _arm(row, expected, stats):
    cohort._fields(row, set(expected))
    if (type(row["slot"]) is not int or row["slot"] != expected["slot"]
            or row["configuration_sha256"] != expected["configuration_sha256"]
            or row["weights_sha256"] != expected["weights_sha256"]
            or not HEX40.fullmatch(row["subject_commit"]) or type(row["dirty"]) is not bool):
        raise ValueError("wrong arm")
    cohort._pin(row["tokenizer_sha256"])
    cohort._fields(row["controls"], set(ablation.CONTROLS))
    for value in row["controls"].values():
        if value is not None:
            cohort._pin(value)

    measurement = row["tokenization"]
    if measurement is None:
        return None
    cohort._fields(measurement, {"tokenizer_sha256", "counts"})
    if (measurement["tokenizer_sha256"] != row["tokenizer_sha256"]
            or type(measurement["counts"]) is not list):
        raise ValueError("wrong tokenizer measurement")
    total = 0
    for entry, (pin, _) in zip(measurement["counts"], expected["tokenization"]["counts"], strict=True):
        if (type(entry) is not list or len(entry) != 2 or entry[0] != pin
                or type(entry[1]) is not int or not 1 <= entry[1] < 2**31):
            raise ValueError("wrong text measurement")
        total += entry[1]
    return {"tokens": total, "tokens_per_whitespace_word": total / stats["whitespace_words"]}


def _compare(suite, raw, expected_sha256, evalshot_commit):
    data = _strict_object(raw, limit=MAX_BYTES)
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("declaration drift")
    expected, stats, configs = _template(suite)
    cohort._fields(data, set(expected))
    if (any(data[k] != expected[k] for k in ("schema", "subject_repo", "suite_sha256"))
            or not HEX40.fullmatch(data["evalshot_commit"]) or data["evalshot_dirty"] is not False
            or (evalshot_commit is not None and data["evalshot_commit"] != evalshot_commit)):
        raise ValueError("wrong declaration")
    costs = {name: _arm(data[name], expected[name], stats) for name in ablation.ARMS}
    if data["baseline"]["tokenizer_sha256"] == data["candidate"]["tokenizer_sha256"]:
        raise ValueError("identical tokenizer artifacts")
    costs["candidate_minus_baseline_tokens"] = (
        costs["candidate"]["tokens"] - costs["baseline"]["tokens"] if all(costs.values()) else None
    )
    alignment = ablation._alignment(data["baseline"], data["candidate"])
    for field in ("host_build_sha256", "runtime_sha256"):
        if configs[0]["provider"][field] != configs[1]["provider"][field]:
            alignment["mismatches"].append(field)
            alignment["declarations_match"] = False
    return {
        "schema": "evalshot.svstudy001-tokenizer.v1",
        "source_statistics": stats, "declared_tokenization": costs,
        "control_alignment": alignment, "assessment": "SEMANTIC_PIPELINE_QUALITY_ONLY",
        "controls_verified": False, "causal_tokenizer_effect_established": False,
        "model_inference_verified": False, "publication_authorized": False,
        "campaign_qualification": "UNQUALIFIED", "winner": None,
    }


def compare(suite: hidden.HiddenSuite, raw: bytes, *, expected_sha256: str,
            evalshot_commit: str | None = None) -> dict:
    """Check declared controls against the authorized suite and optional study commit."""
    try:
        return _compare(suite, raw, expected_sha256, evalshot_commit)
    except _INVALID:
        pass
    raise ValueError("SVSTUDY001 tokenizer declaration rejected")
