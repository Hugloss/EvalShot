"""Offline, source-bound documentation questions and per-claim grading.

The evaluator owns the freeze and receives responses from a separate controller.
This module does not run a model or execute the repository under evaluation.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from pathlib import Path, PurePosixPath
import re
from typing import Any

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.native_observation_economics import strict_json
from benchmarks.harness.receipt import write_receipt
from benchmarks.harness.workspace import _run_git

SCHEMA = "evalshot.documentation.v1"
LABELS = ("yes", "no", "unknown")
MAX_LINES = 12
INSTRUCTION = (
    "Use the supplied repository documentation. Judge each claim in order. "
    "Use yes for supported, no for contradicted and unknown when the stated facts "
    "and documented limits leave the claim undecided. Cite the passage that "
    "justifies each judgment, including uncertainty. Return a JSON array with "
    "one object per claim. Each object has answer, path, start and end. Use "
    "a repository-relative path and inclusive 1-based physical lines, at most "
    "12 consecutive lines per claim."
)


def _require(ok: object, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def _fields(row: object, *keys: str) -> None:
    _require(isinstance(row, dict) and set(row) == set(keys), "unexpected fields")


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value.strip() == value


def _path(value: object) -> bool:
    if not _text(value) or any(c in value for c in ("\x00", "\n", "\r", "\\", ":")):
        return False
    path = PurePosixPath(value)
    return value != "." and not path.is_absolute() and ".." not in path.parts and str(path) == value


def _span(row: dict) -> bool:
    return (_path(row["path"]) and type(row["start"]) is int and type(row["end"]) is int
            and 1 <= row["start"] <= row["end"] < row["start"] + MAX_LINES)


def prompt(case: dict) -> dict:
    """Only these fields cross the reader boundary. The controller retains the ID."""
    return {"instruction": INSTRUCTION, "question": case["question"],
            "claims": [claim["text"] for claim in case["claims"]]}


def _check_anchor(anchor: dict, split: str, source: Path, commit: str,
                  blobs: dict[str, list[bytes]], sections: dict[tuple[str, int], str]) -> str:
    _fields(anchor, "path", "start", "end", "sha256")
    _require(_span(anchor), "invalid supporting span")
    path = anchor["path"]
    if path not in blobs:
        raw = _run_git(source, ("git", "--no-replace-objects", "cat-file",
                                "blob", f"{commit}:{path}"))
        raw.decode("utf-8")
        blobs[path] = raw.removesuffix(b"\n").split(b"\n")
    lines = blobs[path]
    start, end = anchor["start"], anchor["end"]
    excerpt = b"\n".join(lines[start - 1:end])
    _require(end <= len(lines) and excerpt.strip() and
             hashlib.sha256(excerpt).hexdigest() == anchor["sha256"],
             "support differs from source")
    # A conservative ATX boundary check complements the manual rule review.
    section = next((i for i in range(start, 0, -1)
                    if re.match(rb"^ {0,3}#{1,6}[ \t]", lines[i - 1])), 0)
    for i in range(start, end + 1):
        if re.match(rb"^ {0,3}#{1,6}[ \t]", lines[i - 1]):
            section = i
        _require(sections.setdefault((path, section), split) == split,
                 "development and holdout share a source section")
    return path


def _check_definition(freeze: dict, splits: dict, source: Path, expected_digest: str) -> None:
    _fields(freeze, "schema", "subject", "commit", "tree", "splits", "instruction_sha256")
    _require(digest(freeze) == expected_digest and freeze["schema"] == SCHEMA
             and freeze["instruction_sha256"] == digest(INSTRUCTION), "freeze mismatch")
    _require(_text(freeze["subject"]) and all(
        isinstance(freeze[k], str) and re.fullmatch("[0-9a-f]{40}", freeze[k])
        for k in ("commit", "tree")), "invalid Git pin")
    _fields(freeze["splits"], "dev", "holdout")
    _require("dev" in splits and set(splits) <= set(freeze["splits"]), "invalid splits")
    for name, spec in freeze["splits"].items():
        _fields(spec, "digest", "families")
        _require(isinstance(spec["digest"], str) and re.fullmatch("[0-9a-f]{64}", spec["digest"])
                 and isinstance(spec["families"], dict) and spec["families"]
                 and all(_text(k) and type(n) is int and n > 0
                         for k, n in spec["families"].items()), "invalid split definition")
        if name in splits:
            _require(isinstance(splits[name], list) and digest(splits[name]) == spec["digest"],
                     "question or answer key differs from freeze")
    _require(set(freeze["splits"]["dev"]["families"]) == set(freeze["splits"]["holdout"]["families"]),
             "family mismatch")
    commit = freeze["commit"]
    kind = _run_git(source, ("git", "--no-replace-objects", "cat-file", "-t", commit))
    _require(kind.strip() == b"commit", "source must be a Git commit")
    tree = _run_git(source, ("git", "--no-replace-objects", "rev-parse", f"{commit}^{{tree}}"))
    _require(tree.decode().strip() == freeze["tree"], "source tree mismatch")


def verify(
    freeze: dict, splits: dict[str, list], source: Path, *, expected_digest: str,
) -> tuple[dict, dict[str, int]]:
    """Verify development alone or development and the sealed confirmation set."""
    _check_definition(freeze, splits, source, expected_digest)
    commit = freeze["commit"]
    blobs: dict[str, list[bytes]] = {}
    sections: dict[tuple[str, int], str] = {}
    ids, questions = set(), set()
    counts = {}
    for split, cases in splits.items():
        families = Counter()
        answers = Counter()
        for case in cases:
            _fields(case, "id", "family", "question", "claims")
            _require(all(_text(case[k]) for k in ("id", "family", "question"))
                     and case["id"] not in ids and case["question"] not in questions,
                     "invalid or repeated question")
            ids.add(case["id"])
            questions.add(case["question"])
            families[case["family"]] += 1
            _require(isinstance(case["claims"], list) and len(case["claims"]) >= 2,
                     "need multiple judgments")
            paths, claims = [], set()
            for claim in case["claims"]:
                _fields(claim, "text", "answer", "support")
                _require(_text(claim["text"]) and claim["text"] not in claims
                         and claim["answer"] in LABELS, "invalid or duplicate claim")
                claims.add(claim["text"])
                answers[claim["answer"]] += 1
                _require(isinstance(claim["support"], list) and claim["support"],
                         "missing support")
                claim_paths = set()
                for anchor in claim["support"]:
                    claim_paths.add(_check_anchor(anchor, split, source, commit, blobs, sections))
                paths.append(claim_paths)
            _require(not set.intersection(*paths), "one document suffices")
        _require(dict(families) == freeze["splits"][split]["families"], "family counts differ")
        counts[split] = {"cases": len(cases), "labels": dict(answers)}
    summary = {"freeze": expected_digest, "verified": counts, "documents": len(blobs)}
    return summary, {path: len(lines) for path, lines in blobs.items()}


def question_key(case: dict, freeze: str, split: str) -> str:
    return digest({"freeze": freeze, "split": split, "prompt": prompt(case)})


def _outcome(claim: dict, response: object, lengths: dict[str, int]) -> dict:
    row = response if isinstance(response, dict) else {}
    label = row.get("answer")
    good_shape = (set(row) == {"answer", "path", "start", "end"}
                  and label in LABELS and _span(row))
    cited = ({"path", "start", "end"} <= set(row) and _span(row)
             and row["end"] <= lengths.get(row["path"], 0)
             and any(row["path"] == a["path"] and row["start"] <= a["start"]
                     and a["end"] <= row["end"] for a in claim["support"]))
    correct = label == claim["answer"] if label in LABELS else None
    return {"decision_correct": correct, "support_cited": cited if response is not None else None,
            "format_valid": good_shape,
            "wrong_despite_citation": cited and label in LABELS and not correct,
            "false_certainty": claim["answer"] == "unknown" and label in ("yes", "no"),
            "strict": good_shape and correct and cited}


def grade(cases: list[dict], submissions: dict, lengths: dict[str, int], *,
          freeze: str, split: str) -> dict:
    """Preserve the complete scheduled denominator, including missing answers."""
    tasks = {question_key(c, freeze, split): c for c in cases}
    _require(isinstance(submissions, dict) and set(submissions) <= set(tasks),
             "unknown question binding")
    results = []
    for key, case in tasks.items():
        raw = submissions.get(key)
        rows = raw if isinstance(raw, list) else []
        claims = [_outcome(c, rows[i] if i < len(rows) else None, lengths)
                  for i, c in enumerate(case["claims"])]
        if key not in submissions:
            state = "INCOMPLETE"
        elif len(rows) != len(claims) or not all(c["format_valid"] for c in claims):
            state = "INVALID"
        else:
            state = "PASS" if all(c["strict"] for c in claims) else "FAIL"
        results.append({"question": key, "status": state, "claims": claims})
    observed = [c for row in results for c in row["claims"]]
    valid = [c for c in observed if c["decision_correct"] is not None]
    diagnostics = {"scheduled_claims": len(observed), "readable_decisions": len(valid),
                   "correct_decisions": sum(c["decision_correct"] for c in valid),
                   "cited_decisions": sum(c["support_cited"] is True for c in valid),
                   "wrong_despite_citation": sum(c["wrong_despite_citation"] for c in valid),
                   "false_certainty": sum(c["false_certainty"] for c in valid)}
    return {"scheduled": len(results), "counts": dict(Counter(x["status"] for x in results)),
            "diagnostics": diagnostics,
            "results": results, "submissions_sha256": digest(submissions)}


def screen(cases: list[dict], source: Path, commit: str) -> dict:
    """Check exact text shortcuts over tracked Markdown, without grading an agent."""
    git = ("git", "--no-replace-objects")
    listing = _run_git(source, (*git, "ls-tree", "-r", "-z", "--name-only", commit))
    paths = [p.decode("utf-8") for p in listing.split(b"\0") if p.lower().endswith(b".md")]
    _require(paths, "no Markdown corpus")

    def normalize(text: str) -> str:
        return " ".join(text.casefold().split())

    anchors = [a for case in cases for claim in case["claims"] for a in claim["support"]]
    _require({a["path"] for a in anchors} <= set(paths), "support outside Markdown screen")
    cited = {a["path"] for a in anchors}
    sources, documents, headings = {}, {}, []
    for path in paths:
        raw = _run_git(source, (*git, "cat-file", "blob", f"{commit}:{path}")).decode("utf-8")
        documents[path] = normalize(raw)
        lines = raw.split("\n")
        if path in cited:
            sources[path] = lines
        headings.extend(normalize(line) for line in lines if re.match(r"^ {0,3}#{1,6}[ \t]", line))
    single = verbatim = heading = 0
    for case in cases:
        possible = set(paths)
        for claim in case["claims"]:
            spans = [normalize("\n".join(sources[a["path"]][a["start"] - 1:a["end"]]))
                     for a in claim["support"]]
            possible &= {p for p in possible if any(span in documents[p] for span in spans)}
            verbatim += any(normalize(claim["text"]) in doc for doc in documents.values())
            heading += any(span in h for h in headings for span in spans)
        single += bool(possible)
    return {"markdown_files": len(paths), "cases": len(cases),
            "claims": sum(len(c["claims"]) for c in cases),
            "single_document_cases": single, "claims_copied_verbatim": verbatim,
            "claims_with_support_in_heading": heading}


def _load(path: Path) -> Any:
    return strict_json(path.read_bytes())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["verify", "screen", "questions", "score"])
    parser.add_argument("--suite", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--digest", required=True)
    parser.add_argument("--holdout", type=Path, help="private input, selects holdout instead of dev")
    parser.add_argument("--responses", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    if args.command == "score" and not (args.responses and args.receipt):
        parser.error("score requires --responses and a fresh --receipt directory")
    freeze = _load(args.suite / "freeze.json")
    splits = {"dev": _load(args.suite / "dev.json")}
    if args.holdout:
        splits["holdout"] = _load(args.holdout)
    verified, lengths = verify(freeze, splits, args.source, expected_digest=args.digest)
    split = "holdout" if args.holdout else "dev"
    cases = splits[split]
    result = verified
    if args.command == "screen":
        result = {"freeze": args.digest, "split": split,
                  **screen(cases, args.source, freeze["commit"])}
    elif args.command == "questions":
        result = {question_key(c, args.digest, split): prompt(c) for c in cases}
    elif args.command == "score":
        result = {"schema": SCHEMA, "freeze": args.digest, "split": split,
                  **grade(cases, _load(args.responses), lengths, freeze=args.digest, split=split)}
        target = args.receipt.resolve()
        if any(target.is_relative_to(p.resolve()) for p in (args.source, args.suite)):
            parser.error("keep receipts outside the subject and suite")
        write_receipt(target, result)
    print(canonical_json(result).decode().rstrip())


if __name__ == "__main__":
    main()
