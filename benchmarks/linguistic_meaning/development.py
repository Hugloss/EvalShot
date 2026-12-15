"""LING002DEV001 offline graders for public, author-provisional Swedish controls."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from benchmarks.harness.identity import canonical_json

from . import score as ling

SUITE = "LING002DEV001"
SOURCE = Path(__file__).with_name("cases_LING002DEV001.jsonl")
SOURCE_SHA256 = "c1157adc80ff559ac8c0b12e1bd9a89596ad6bfa2961261f3459073dab7a5d49"
TASK_TRACKS = {
    "boundary": "compounds", "compound_meaning": "compounds",
    "figurative": "figurative", "synonym": "synonyms",
}


def _gaps(word: str, answer: list) -> set[int]:
    """Require both coordinates to encode the same strictly ordered gaps."""
    if type(answer) is not list:
        raise ValueError("expected a list of gaps")
    gaps = set()
    previous = 0
    for gap in answer:
        if (type(gap) is not list or len(gap) != 2 or any(type(n) is not int for n in gap)
                or not previous < gap[0] < len(word)
                or gap[1] != len(word[:gap[0]].encode("utf-8"))):
            raise ValueError("invalid boundary coordinates")
        previous = gap[0]
        gaps.add(previous)
    return gaps


def _check_answers(task: str, items: list, answers: list) -> None:
    if type(answers) is not list or len(answers) != len(items):
        raise ValueError("missing or extra answer")
    for item, answer in zip(items, answers):
        if answer is None:
            continue
        if task == "boundary":
            _gaps(item["text"], answer)
        elif task == "synonym":
            if (type(answer) is not dict or set(answer) != {"equivalent", "grammatical"}
                    or any(type(value) is not bool for value in answer.values())):
                raise ValueError("expected two synonym judgments")
        elif type(answer) is not bool:
            raise ValueError("expected a boolean decision")


def _cases() -> tuple[dict, ...]:
    if SOURCE.is_symlink() or not SOURCE.is_file():
        raise ValueError("unavailable source")
    with SOURCE.open("rb") as stream:
        raw = stream.read(ling.MAX_SOURCE_BYTES + 1)
    if sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("LING002DEV001 source drift")
    cases = ling._jsonl(raw, max_bytes=ling.MAX_SOURCE_BYTES, max_rows=13)
    for case in cases:
        if case["task"] == "boundary":
            for reference in case["gold"]:
                _gaps(case["items"][0]["text"], reference)
        else:
            _check_answers(case["task"], case["items"], case["gold"])
            for item in case["items"]:
                text = ling._text(item["text"], ceiling=2000)
                offset = 0
                for part in item["focus"]:
                    offset = text.index(part, offset) + len(part)
    return cases


def _present(cases: tuple[dict, ...]) -> tuple[dict, ...]:
    rows = []
    for case in cases:
        task = case["task"]
        for arm in (("original",) if task == "boundary" else ling.ARMS):
            items = case["items"]
            rows.append({"id": case["id"], "arm": arm, "task": task,
                         "items": items if arm == "original" else items[::-1]})
    return tuple(sorted(rows, key=lambda row: ling._hash([row["id"], row["arm"]])))


def inputs() -> tuple[dict, ...]:
    return _present(_cases())


def _jsonl(manifest: tuple[dict, ...]) -> bytes:
    return b"".join(map(canonical_json, manifest))


def _metadata(cases: tuple[dict, ...]) -> dict:
    manifest = _present(cases)
    return {
        "schema": "evalshot.ling002-dev.v1", "suite": SUITE,
        "source_sha256": SOURCE_SHA256,
        "model_input_manifest_sha256": ling._hash(manifest),
        "input_bytes_sha256": sha256(_jsonl(manifest)).hexdigest(),
        "presentations": len(manifest), "task_tracks": dict(TASK_TRACKS),
        "task_counts": {task: sum(len(c["items"]) for c in cases if c["task"] == task)
                        for task in TASK_TRACKS},
        "blindness": "PUBLIC_NONBLIND", "review_status": ling.REVIEW_STATUS,
        "model_inference_verified": False, "campaign_qualification": "UNQUALIFIED",
    }


def validate() -> dict:
    return _metadata(_cases())


def _decisions(raw: bytes, cases: tuple[dict, ...]) -> dict:
    """Map predictions to the original context order before any scoring."""
    expected = {(row["id"], row["arm"]): row for row in _present(cases)}
    rows = ling._jsonl(raw, max_bytes=ling.MAX_PREDICTIONS_BYTES, max_rows=len(expected))
    decisions = {}
    for row in rows:
        if (set(row) != {"id", "arm", "answers"}
                or type(row["id"]) is not str or type(row["arm"]) is not str):
            raise ValueError("invalid prediction record")
        key = (row["id"], row["arm"])
        item = expected.pop(key, None)
        if item is None:
            raise ValueError("duplicate or unknown prediction")
        answers = row["answers"]
        _check_answers(item["task"], item["items"], answers)
        decisions[key] = answers if row["arm"] == "original" else answers[::-1]
    if expected:
        raise ValueError("incomplete prediction file")
    return decisions


def _ratio(count: int, total: int) -> float | None:
    return count / total if total else None


def _boundaries(cases: list[dict], decisions: dict) -> tuple[dict, list[bool]]:
    correct = []
    abstentions = hits = predicted = gold = 0
    for case in cases:
        word = case["items"][0]["text"]
        answer = decisions[case["id"], "original"][0]
        abstentions += answer is None
        found = _gaps(word, answer or [])
        # Every frozen reference is nonempty. max keeps the first on ties.
        references = [_gaps(word, gaps) for gaps in case["gold"]]
        best = max(references, key=lambda ref: 2 * len(ref & found) / (len(ref) + len(found)))
        correct.append(found == best)
        hits += len(found & best)
        predicted += len(found)
        gold += len(best)
    return {
        "words": len(cases), "exact_words": sum(correct), "abstentions": abstentions,
        "matched_gaps": hits, "predicted_gaps": predicted, "reference_gaps": gold,
        "precision": _ratio(hits, predicted), "recall": _ratio(hits, gold),
        "f1": _ratio(2 * hits, predicted + gold),
    }, correct


def _semantic(cases: list[dict], decisions: dict, field: str | None = None) -> tuple[dict, list[bool]]:
    def decision(answer):
        return answer[field] if field and answer is not None else answer

    correct = []
    exact_pairs = original = swapped = consistent = 0
    positives = negatives = true_positive = false_positive = covered = unsafe = 0
    for case in cases:
        a, b = (decisions[case["id"], arm] for arm in ling.ARMS)
        pair_exact = True
        for values in zip(case["gold"], a, b):
            gold, first, second = map(decision, values)
            original += first == gold
            swapped += second == gold
            consistent += first == second
            correct.append(first == gold == second)
            pair_exact &= correct[-1]
            if gold is None:
                unsafe += first is not None or second is not None
                continue
            covered += first is not None and second is not None
            positives += gold
            negatives += not gold
            true_positive += gold and first is True and second is True
            false_positive += not gold and (first is True or second is True)
        exact_pairs += pair_exact

    answerable = positives + negatives
    return {
        "contexts": 2 * len(cases), "contrast_pairs": len(cases), "exact_pairs": exact_pairs,
        "original_correct": original, "swapped_correct": swapped, "jointly_correct": sum(correct),
        "consistent": consistent, "answerable": answerable, "covered": covered,
        "coverage": _ratio(covered, answerable),
        "ambiguous": 2 * len(cases) - answerable, "unsafe_guesses": unsafe,
        "positives": positives, "negatives": negatives,
        "true_positives": true_positive, "false_positives": false_positive,
        "recall": _ratio(true_positive, positives),
        "false_positive_rate": _ratio(false_positive, negatives),
        "miss_rate": _ratio(positives - true_positive, positives),
    }, correct


def score_with_outcomes(raw: bytes) -> tuple[dict, dict[str, list[bool]]]:
    """Keep the original report and exact decisions in frozen source order."""
    cases = _cases()
    decisions = _decisions(raw, cases)
    tasks, outcomes = {}, {}
    for task in TASK_TRACKS:
        group = [case for case in cases if case["task"] == task]
        if task == "boundary":
            tasks[task] = {}
            for name in ("compound", "derivation"):
                subset = [case for case in group if case["stratum"] == name]
                tasks[task][name], outcomes[f"{task}.{name}"] = _boundaries(subset, decisions)
        elif task == "synonym":
            tasks[task] = {}
            for field in ("equivalent", "grammatical"):
                tasks[task][field], outcomes[f"{task}.{field}"] = _semantic(group, decisions, field)
        else:
            tasks[task], outcomes[task] = _semantic(group, decisions)
    report = {**_metadata(cases), "prediction_sha256": sha256(raw).hexdigest(), "by_task": tasks}
    return report, outcomes


def score(raw: bytes) -> dict:
    return score_with_outcomes(raw)[0]


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("validate", "inputs", "score"))
    mode = parser.parse_args(argv).mode
    try:
        if mode == "inputs":
            sys.stdout.buffer.write(_jsonl(inputs()))
        else:
            result = validate() if mode == "validate" else score(
                sys.stdin.buffer.read(ling.MAX_PREDICTIONS_BYTES + 1))
            print(json.dumps(result, sort_keys=True, allow_nan=False))
    except (OSError, ValueError, RecursionError):
        print("LING002DEV001 rejected input", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
