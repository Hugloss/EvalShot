"""Screen proposed Swedish material against all four public inventories offline."""

from collections.abc import Iterable
import unicodedata

from benchmarks.harness.identity import digest
from benchmarks.swedish_language import development as broad, score as swedish

from . import development as lexical, score as ling


SCHEMA = "evalshot.sv-exposure.v1"
_TRACKS = {
    "compound_meaning": "compounds", "figurative_language": "figurative",
    "synonym_sense": "synonyms", "grammar_morphology": "syntax",
    "negation_quantifiers": "logic", "reference_discourse": "reference",
    "pragmatics_register": "pragmatics", "reading_comprehension": "reading",
}

# Surface-to-family hints for these frozen controls only. Keep the actual
# surface too. These annotations do not change any segmentation or gold.
_LEMMAS = {
    "brandväggen": "brandvägg", "bokmärket": "bokmärke", "fiskdammen": "fiskdamm",
    "kronan": "krona", "sladden": "sladd", "isbrytaren": "isbrytare",
    "bilade": "bila", "viskade": "viska", "köpte": "köpa", "målade": "måla",
    "bollen": "få bollen i rullning", "tråden": "tappa tråden",
    "hästar": "sitta på höga hästar", "tappade tråden": "tappa tråden",
    "lade på is": "lägga på is", "bröt isen": "bryta isen",
    "paketet": "paket", "börjar": "börja", "deltog": "delta",
    "protokollet": "protokoll", "boken": "bok", "lådan": "låda",
    "filmen": "film", "bilen": "bil", "scenen": "scen", "nycklarna": "nyckel",
    "kvällskursen": "kvällskurs",
}
_ROOTS = {
    "brandvägg": ("brand", "vägg"), "bokmärke": ("bok", "märke"),
    "fiskdamm": ("fisk", "damm"), "båthus": ("båt", "hus"),
    "födelsedagskort": ("födelse", "föd", "dag", "kort"),
    "vänskap": ("vän",), "oläslig": ("läs",),
    "isbrytare": ("is", "bryt", "brytare"), "bokslut": ("bok", "slut"),
    "storkök": ("stor", "kök"), "bollplank": ("boll", "plank"),
}


def _normalize(value: str) -> str:
    if type(value) is str and 0 < len(value) <= 24_000:
        text = unicodedata.normalize("NFC", " ".join(value.split()).casefold())
        if text and text.isprintable():
            return text
    raise ValueError("invalid screening text")


def match_key(axis: str, value: str) -> str:
    """Derive a comparable key for private inventories. Keep values and keys private."""
    if type(axis) is not str or axis not in ("word", "lemmas", "roots", "expressions"):
        raise ValueError("invalid matching axis")
    return digest([SCHEMA, axis, _normalize(value)])


def _inventories():
    cases, meta = ling.read_cases()
    yield "LING001", meta["source_sha256"], cases
    yield lexical.SUITE, lexical.SOURCE_SHA256, lexical._cases()
    cases, meta = swedish.read_cases()
    yield swedish.SUITE, meta["source_sha256"], cases
    yield broad.SUITE, broad.SOURCE_SHA256, broad._cases()


def _source(origin):
    return {"kind": "first-party", "origin_sha256": origin, "permission_sha256": None}


def sources() -> dict:
    """Return all four origin pins with local permission still outstanding."""
    records = (_source(origin) for _, origin, _ in _inventories())
    return {digest(source): source for source in records}


def _units(case):
    if "items" in case:
        return [item["text"] for item in case["items"]]
    return [case["text"]]


def _payloads(case):
    if case.get("task") == "boundary":
        return {"original": digest({"word": case["items"][0]["text"]})}
    if "items" in case:
        row, key = {"items": case["items"]}, "items"
    else:
        row = {k: case[k] for k in ("text", "focus", "occurrence")}
        key = "options"
        row[key] = [option["meaning"] for option in case[key]]
    return {"original": digest(row), "swapped": digest({**row, key: row[key][::-1]})}


def _families(case, track):
    if "items" in case:
        forms = {" ".join(item["focus"]) if "focus" in item else item["text"]
                 for item in case["items"]}
    else:
        forms = {case["focus"]}
    surfaces = {_normalize(value) for value in forms}
    targets = {_LEMMAS.get(form, form) for form in surfaces}
    word = min(targets) if track in broad.SHARED_TRACKS else case["text"]
    roots = {root for target in targets for root in _ROOTS[target]} if track == "compounds" else set()
    expressions = targets if track == "figurative" else set()
    return {
        "word": match_key("word", word),
        "lemmas": sorted(match_key("lemmas", form) for form in surfaces | targets),
        "roots": sorted(match_key("roots", root) for root in roots),
        "expressions": sorted(match_key("expressions", idiom) for idiom in expressions),
    }


def reference_rows() -> list[dict]:
    """Build fresh cohort-compatible DEV references, never TEST assignments."""
    result = []
    for suite, origin, cases in _inventories():
        source = digest(_source(origin))
        for case in cases:
            if "items" in case:
                track = lexical.TASK_TRACKS[case["task"]]
                group = [suite, case["id"]]
            else:
                phenomenon = case["phenomenon"]
                track = _TRACKS.get(phenomenon, phenomenon)
                group = [suite, phenomenon, case["group"]]
            result.append({
                "id": digest([SCHEMA, origin, case["id"]]), "split": "DEV", "exposure": "viewed",
                "source": source, "author": digest([SCHEMA, "unknown-author"]),
                "track": track, "source_family": digest([SCHEMA, "family", group]),
                "document": digest([SCHEMA, "document", sorted(_units(case))]),
                "contrast": digest([SCHEMA, "contrast", group]), "inputs": _payloads(case),
                "gold_sha256": None, "rubric_sha256": None, **_families(case, track),
            })
    return result


def screen(texts: Iterable[str]) -> dict:
    """Compare individual words and passages even if the remaining payload changed."""
    public = [_units(case) for _, _, cases in _inventories() for case in cases]
    seen = {_normalize(unit) for units in public for unit in units}
    if isinstance(texts, (str, bytes, dict)) or not isinstance(texts, Iterable):
        raise ValueError("expected individual screening units")
    count = matches = 0
    for count, text in enumerate(texts, 1):
        if count > 10_000:
            raise ValueError("too many screening units")
        matches += _normalize(text) in seen
    if not count:
        raise ValueError("empty screening inventory")
    return {
        "schema": SCHEMA, "public_cases": len(public), "public_units": sum(map(len, public)),
        "candidate_units": count, "matching_units": matches,
        "pending": ["TRAIN", "WSD006", "WSD014", "other_exposures", "family_review"],
        "campaign_qualification": "UNQUALIFIED", "test_admitted": False,
    }
