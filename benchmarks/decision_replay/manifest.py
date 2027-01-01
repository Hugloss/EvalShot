"""Resolve a reviewed evidence inventory against exact source bytes.

The operator supplies the independently frozen digest. Never take that pin,
the action key, or the inventory from the system being evaluated.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re

from benchmarks.harness.identity import digest

SCHEMA = "evalshot.decision-case.v1"


@dataclass(frozen=True)
class Fact:
    id: str
    target: str
    path: str
    line: int
    text: str


@dataclass(frozen=True)
class DecisionCase:
    identity: str
    case_id: str
    revision: str
    question: str
    target: str
    actions: tuple[tuple[str, str], ...]
    facts: tuple[Fact, ...]
    decisive: str
    substitute: str
    answer: str
    support: tuple[str, ...]
    uncertainty_support: tuple[str, ...]

    @property
    def uncertain(self) -> str:
        return next(key for key, role in self.actions if role == "uncertain")


def _text(value):
    return type(value) is str and bool(value.strip()) and value == value.strip()


def _keys(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError("unexpected decision manifest fields")


def resolve_case(manifest: dict, sources: dict[str, bytes], *, expected_digest: str) -> DecisionCase:
    """Bind all citations to their source and case, without opening supplied paths."""
    _keys(manifest, ("schema", "case_id", "revision", "question", "target", "actions",
                     "sources", "facts", "decisive", "substitute", "answer", "support",
                     "uncertainty_support", "closed_scope"))
    if digest(manifest) != expected_digest or manifest["schema"] != SCHEMA:
        raise ValueError("decision case differs from freeze")
    if not all(_text(manifest[k]) for k in ("case_id", "revision", "question", "target",
                                           "answer", "decisive", "substitute")):
        raise ValueError("invalid case identity or question")
    actions = manifest["actions"]
    answer = manifest["answer"]
    if (type(actions) is not dict or any(not _text(a) for a in actions)
            or any(v not in ("confirm", "possible", "absent", "uncertain") for v in actions.values())
            or list(actions.values()).count("uncertain") != 1
            or answer not in actions or actions[answer] == "uncertain"
            or type(manifest["closed_scope"]) is not bool
            or actions[answer] == "absent" and not manifest["closed_scope"]):
        raise ValueError("invalid action key or unsupported absence")
    hashes = manifest["sources"]
    if (type(hashes) is not dict or set(hashes) != set(sources)
            or any(not _text(path) or type(data) is not bytes
                   or sha256(data).hexdigest() != hashes[path] for path, data in sources.items())):
        raise ValueError("source inventory differs from freeze")
    lines = {path: data.decode("utf-8").split("\n") for path, data in sources.items()}
    if type(manifest["facts"]) is not list:
        raise ValueError("invalid fact inventory")
    facts, locations = {}, set()
    for row in manifest["facts"]:
        _keys(row, ("id", "target", "path", "line"))
        key, target, path, line = (row[k] for k in ("id", "target", "path", "line"))
        if (not _text(key) or not re.fullmatch("[a-f0-9]{8}", key) or key in facts
                or not _text(target) or not _text(path) or path not in lines
                or type(line) is not int or not 1 <= line <= len(lines[path])
                or (target, path, line) in locations):
            raise ValueError("duplicate or unbound evidence")
        text = lines[path][line - 1].removesuffix("\r")
        if not text.strip():
            raise ValueError("empty evidence")
        facts[key] = Fact(key, target, path, line, text)
        locations.add((target, path, line))

    decisive, neutral = manifest["decisive"], manifest["substitute"]
    target = manifest["target"]
    if (decisive not in facts or neutral not in facts or decisive == neutral
            or facts[decisive].target != target or facts[neutral].target != target):
        raise ValueError("invalid replacement pair")
    # Independent review is still needed for equivalent paraphrases or other clues.
    proof = facts[decisive].text.strip()
    if (proof in manifest["question"] or any(
            proof in f.text for f in facts.values() if f.id != decisive)):
        raise ValueError("decisive excerpt survives withholding")

    def support(field):
        ids = manifest[field]
        if (type(ids) is not list or not ids or any(not _text(k) or k not in facts
                or facts[k].target != target for k in ids) or len(set(ids)) != len(ids)
                or neutral in ids or (decisive in ids) != (field == "support")):
            raise ValueError("invalid evidence support or target")
        return tuple(sorted(ids))

    return DecisionCase(expected_digest, manifest["case_id"], manifest["revision"],
                        manifest["question"], target, tuple(sorted(actions.items())),
                        tuple(facts.values()), decisive, neutral, answer,
                        support("support"), support("uncertainty_support"))
