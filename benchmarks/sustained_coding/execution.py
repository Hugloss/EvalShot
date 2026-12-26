"""Read the public Oh-Goon receipt without a checkout, service or runtime imports."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from benchmarks.harness.identity import canonical_json

SCHEMA = "oh-goon.trial-evidence/v1"
LIMIT = 1024 * 1024


def fingerprint(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def require_digest(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("invalid digest")
    return value


def read_pinned(path: Path, sha256: str, limit: int = LIMIT) -> dict:
    """Check exact bytes before decoding. Canonical encoding excludes duplicate keys."""
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a regular receipt")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit or hashlib.sha256(raw).hexdigest() != require_digest(sha256):
        raise ValueError("oversized or unpinned receipt")
    value = json.loads(raw, parse_constant=lambda _: None)
    if not isinstance(value, dict) or canonical_json(value) != raw:
        raise ValueError("noncanonical receipt")
    return value


def timestamp(value: str) -> datetime:
    time = datetime.fromisoformat(value)
    if time.utcoffset() is None:
        raise ValueError("expected offset-aware timestamp")
    return time


def inspect_execution(receipt: dict) -> dict:
    """Validate the join keys. A readable receipt alone earns no credit."""
    if (
        receipt["schema"] != SCHEMA
        or type(receipt["journal_revision"]) is not int
        or receipt["journal_revision"] < 1
    ):
        raise ValueError("unknown execution contract")
    runs = receipt["runs"]
    campaign = receipt["campaign"]
    if not isinstance(runs, list) or not 1 <= len(runs) <= 160:
        raise ValueError("invalid run count")
    ids = [require_digest(r["run_sha256"]) for r in runs]
    if len(set(ids)) != len(ids) or (campaign is None and len(ids) != 1):
        raise ValueError("duplicate or unrelated runs")
    if campaign is not None:
        require_digest(campaign["campaign_sha256"])
    for i, run in enumerate(runs):
        require_digest(run["execution_sha256"])
        if run["previous_run_sha256"] != (ids[i - 1] if i else None):
            raise ValueError("inconsistent run lineage")
        admitted = timestamp(run["accepted_at"])
        if run["finished_at"] and timestamp(run["finished_at"]) < admitted:
            raise ValueError("invalid run chronology")
        if not isinstance(run["steps"], list):
            raise TypeError("missing step membership")
    return {
        "trial_id": require_digest(receipt["trial_id"]),
        "journal_revision": receipt["journal_revision"],
        "run_sha256s": ids,
        "step_count": sum(len(r["steps"]) for r in runs),
        "campaign": campaign is not None,
    }
