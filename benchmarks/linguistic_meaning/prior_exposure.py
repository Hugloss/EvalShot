"""Private, exclusion-only Swedish overlap checks. No file or provider access."""

from dataclasses import dataclass
from hashlib import sha256
import json
import unicodedata

from benchmarks.harness.identity import canonical_json
from benchmarks.swedish_language import hidden

from . import cohort, prior_controls, public_exposure as public
from .compare import _strict_object


RECEIPT_SHA256 = "1078055509aae5fb44692f2239a6de21f903a7034098a9c8d760ded5fe3df343"
_ROWS = {"train": 4486, "dev": 500, "test": 1000}
_INVALID = (ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError,
            RecursionError, RuntimeError, OSError)


@dataclass(frozen=True, slots=True, repr=False)
class Batch:
    """Custodian inputs for one immutable draft. Do not log or persist the object."""

    cohort_raw: bytes
    expected_sha256: str
    policy_sha256: str
    materials: dict


def _receipt(raw):
    if type(raw) is not bytes or len(raw) > 65_536 or sha256(raw).hexdigest() != RECEIPT_SHA256:
        raise ValueError("unrecognized WSD005 evidence")
    observed = _strict_object(raw, limit=65_536)["observed"]
    if observed["rows"] != _ROWS:
        raise ValueError("unexpected source population")
    members = observed["member_sha256"]
    cohort._fields(members, set(_ROWS))
    for pin in members.values():
        cohort._pin(pin)
    return members


def _mention(focus):
    text, mention = focus.document.text, focus.mention
    start, end = mention.start, mention.end
    if (type(text) is not str or not 1 <= len(text) <= 24_000
            or not unicodedata.is_normalized("NFKC", text)
            or type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
            or mention.surface != text[start:end]):
        raise ValueError("invalid occurrence")
    return text, start, end


def _surface_keys(texts, forms):
    # Keep whole contexts separate from targets, including in two-context tasks.
    return ({("text", public.match_key("word", text)) for text in texts}
            | {("lemmas", public.match_key("lemmas", form)) for form in forms})


def _swewic(members, splits):
    """Check all three ReadSplit projections, without inspecting labels or predictions."""
    cohort._fields(splits, set(_ROWS))
    rows, seen = [], {}
    stream = sha256()
    for name, count in _ROWS.items():
        split = splits[name]
        if (split.name != name or split.source_sha256 != members[name]
                or type(split.cases) is not tuple or len(split.cases) != count):
            raise ValueError("split drift")
        for i, pair in enumerate(split.cases, 1):
            if pair.case_id != f"{name}:{i}":
                raise ValueError("incorrect pair order")
            spans = sorted((_mention(pair.first), _mention(pair.second)))
            # WSD005 uses compact JSON without a newline for symmetric pair identity.
            raw = json.dumps(spans, ensure_ascii=False, separators=(",", ":")).encode()
            key = sha256(raw).hexdigest()
            expected = ("dev", 4) if (name, i) == ("test", 455) else None
            if seen.get(key) != expected:
                raise ValueError("unexpected pair repetition")
            seen[key] = (name, i)
            stream.update(canonical_json([name, i, key]))
            rows.append(_surface_keys([t for t, _, _ in spans], [t[a:b] for t, a, b in spans]))
    return stream.hexdigest(), rows


def swewic_pin(receipt: bytes, swewic: dict) -> str:
    """Compute a private projection pin for independent verification by the source owner."""
    try:
        return _swewic(_receipt(receipt), swewic)[0]
    except _INVALID:
        pass
    raise ValueError("Swedish source evidence rejected")


def _families(case, known):
    return {("case", case["id"]), *cohort._families(case, known)}


def _original(case, record):
    kind = hidden._material(case, record)
    row = _strict_object(record["inputs"]["original"], limit=131_072)
    if kind == "boundary":
        return [row["word"]], [row["word"]]
    if kind == "choice":
        return [row["text"]], [row["focus"]] if "focus" in row else []
    return ([x["text"] for x in row["items"]],
            [" ".join(x["focus"]) for x in row["items"]])


def _batch(batch, *, archive_known=None):
    audit, _ = cohort.audit(batch.cohort_raw, expected_sha256=batch.expected_sha256,
                            policy_sha256=batch.policy_sha256)
    data = _strict_object(batch.cohort_raw, limit=cohort.MAX_BYTES)
    # Validate old evidence against its original policy, then compare every row
    # under the new study's root policy so the key domains agree.
    archive = archive_known is not None
    known = archive_known if archive else data["policy"]["root_policy"] == "known-root-unseen-word"
    keys = {c["id"] for c in data["cases"] if c["split"] == "TEST"}
    cohort._fields(batch.materials, keys)
    if not keys:
        raise ValueError("no draft cases")
    candidates, reference, units = [], [], 0
    for case in data["cases"]:
        if case["split"] != "TEST":
            if not archive:
                reference.append(_families(case, known))
            continue
        if archive and case["exposure"] != "viewed":
            raise ValueError("unconfirmed archive")
        texts, forms = _original(case, batch.materials[case["id"]])
        units += len(texts)
        families = _families({**case, "split": "DEV"} if archive else case, known)
        candidates.append(families | _surface_keys(texts, forms))
    return candidates, reference, units, audit["blocker_counts"], known


def _public(known):
    originals = (case for _, _, cases in public._inventories() for case in cases)
    return [_families(row, known) | _surface_keys(public._units(case), ())
            for row, case in zip(public.reference_rows(), originals, strict=True)]


def _counts(candidates, sources):
    all_rows = list(candidates)
    direct, counts = set(), {}
    for name, rows in sources.items():
        if rows is None:
            counts[name] = dict(status="MISSING", rows=None, text_hits=None,
                                form_hits=None, direct_cases=None)
            continue
        all_rows.extend(rows)
        union = set().union(*rows)
        text_hits = form_hits = hits = 0
        for i, keys in enumerate(candidates):
            shared = keys & union
            if shared:
                direct.add(i)
                hits += 1
                axes = {axis for axis, _ in shared}
                text_hits += "text" in axes
                form_hits += "lemmas" in axes
        counts[name] = dict(status="CHECKED", rows=len(rows), text_hits=text_hits,
                            form_hits=form_hits, direct_cases=hits)
    groups = cohort._connected(len(all_rows), all_rows)
    touched = set(groups[len(candidates):])
    connected = sum(g in touched for g in groups[:len(candidates)])
    return {"by_source": counts, "direct_cases": len(direct), "connected_cases": connected,
            "indirect_only_cases": connected - len(direct)}


def _screen(candidate, controls, receipt, archived, swewic, swewic_sha256):
    members = _receipt(receipt)
    if (type(archived) is not tuple or len(archived) > 16
            or len({a.expected_sha256 for a in archived}) != len(archived)):
        raise ValueError("invalid archive inventory")
    candidates, reference, units, blockers, known = _batch(candidate)
    prior = []
    for batch in archived:
        cases, _, _, _, _ = _batch(batch, archive_known=known)
        if len(prior) + len(cases) > cohort.MAX_CASES:
            raise ValueError("oversized rehearsal archive")
        prior.extend(cases)
    historical = None
    if swewic is not None or swewic_sha256 is not None:
        cohort._pin(swewic_sha256)
        pin, historical = _swewic(members, swewic)
        if swewic_sha256 != pin:
            raise ValueError("projection drift")
    sources = {
        "reference": reference, "evalshot": _public(known),
        "tokenizer": [_surface_keys(*pair) for pair in prior_controls.project(controls)],
        "archived": prior if archived else None, "swewic": historical,
    }
    return {
        "schema": "evalshot.sv-prior-exposure.v1",
        "status": "BLOCKED", "campaign_qualification": "UNQUALIFIED", "test_admitted": False,
        "candidate_cases": len(candidates), "candidate_units": units,
        "swewic_expected_pairs": dict(_ROWS), "cohort_blockers": blockers,
        "pending": ["family_review", "source_verification", "permissions", "other_exposures",
                    "independent_review"],
        **_counts(candidates, sources),
    }


def screen(*, candidate: Batch, controls: dict, receipt: bytes, archived: tuple[Batch, ...] = (),
           swewic=None, swewic_sha256=None) -> dict:
    """Inspect private overlap, preserving unknowns and returning no identifiers or prose."""
    try:
        return _screen(candidate, controls, receipt, archived, swewic, swewic_sha256)
    except _INVALID:
        pass
    raise ValueError("Swedish prior exposure check rejected")
