"""SVTEST001 v1. Validate and grade one resolved private case in memory."""

import re

from benchmarks.harness.identity import canonical_json
from benchmarks.linguistic_meaning import compare, development as lexical, score as ling

from . import development as broad


_INSTRUCTIONS = {
    "choice": (
        "Välj det alternativ som stöds av texten. Svara a för det första eller b för det andra. "
        "Svara null om texten inte räcker för att avgöra vilket alternativ som stämmer."
    ),
    "boundary": (
        "Ange alla morfemgränser i ordet i stigande ordning. Svara med ett JSON-objekt där "
        "gaps är en lista med par [antal kodpunkter, antal UTF-8-byte] före varje gräns. "
        'Svara {"gaps":[]} för ett odelat ord eller null om du avstår.'
    ),
    "compound_meaning": (
        "Avgör om påståendet i probe stämmer med det markerade ordets betydelse i varje "
        "sammanhang. Svara med ett JSON-objekt där answers är en lista med två svar i "
        "samma ordning. Använd true, false eller null vid otillräckligt underlag."
    ),
    "figurative": (
        "Avgör om det markerade uttrycket används bildligt i varje sammanhang. Svara med "
        "ett JSON-objekt där answers är en lista med två svar i samma ordning. Använd true "
        "för bildligt, false för bokstavligt eller null vid otillräckligt underlag."
    ),
    "synonym": (
        "Bedöm om ersättningen i probe har samma betydelse (equivalent) och om den passar "
        "grammatiskt utan ändring (grammatical). Svara med ett JSON-objekt där answers är "
        "en lista med två objekt i samma ordning. Ge båda fälten i varje objekt värdet "
        "true, false eller null vid otillräckligt underlag."
    ),
}
_SYNONYM_AXES = ("equivalent", "grammatical")
_MAX_ANSWER = 65_536


def instruction(kind: str) -> str:
    if type(kind) is not str or kind not in _INSTRUCTIONS:
        raise ValueError("unknown SVTEST001 task")
    return _INSTRUCTIONS[kind]


def _require(condition):
    if not condition:
        raise ValueError("invalid SVTEST001 field")


def _decode(raw, limit):
    data = compare._strict_object(raw, limit=limit)
    _require(canonical_json(data) == raw)
    return data


def _text(value, limit):
    value = ling._text(value, ceiling=limit)
    _require(value.isprintable())
    return value


def _choice(row, gold):
    _require(set(row) in ({"text", "options"}, {"text", "options", "focus", "occurrence"}))
    text = _text(row["text"], 24_000)
    options = row["options"]
    _require(type(options) is list and len(options) == 2)
    _require(len({_text(option, 2_000).casefold() for option in options}) == 2)
    if "focus" in row:
        focus = _text(row["focus"], 128)
        index = row["occurrence"]
        _require(type(index) is int and 0 <= index and re.fullmatch(r"\w+", focus))
        matches = re.finditer(r"(?<!\w)" + re.escape(focus) + r"(?!\w)", text, re.I)
        _require(index < sum(m.group().casefold() == focus.casefold() for m in matches))
    _choice_id(gold)
    return {**row, "options": options[::-1]}


def _choice_id(obj):
    _require(type(obj) is dict and set(obj) == {"choice_id"} and obj["choice_id"] in ("a", "b", None))


def _boundary(row, gold, rubric):
    _require(set(row) == {"word"} and set(gold) == {"references"})
    word = _text(row["word"], 512)
    _require(word.isalpha() and rubric["stratum"] in ("stem", "compound", "derivation"))
    refs = gold["references"]
    _require(type(refs) is list and 1 <= len(refs) <= 16)
    seen = set()
    for ref in refs:
        gaps = frozenset(lexical._gaps(word, ref))
        _require(gaps not in seen and (not gaps) == (rubric["stratum"] == "stem"))
        seen.add(gaps)


def _answers(kind, obj):
    _require(type(obj) is dict and set(obj) == {"answers"})
    answers = obj["answers"]
    _require(type(answers) is list and len(answers) == 2)
    for value in answers:
        if kind == "synonym":
            _require(type(value) is dict and value.keys() == set(_SYNONYM_AXES))
            _require(all(v is None or type(v) is bool for v in value.values()))
        else:
            _require(value is None or type(value) is bool)
    return answers


def _contexts(kind, row, gold):
    _require(set(row) == {"items"})
    items = row["items"]
    _require(type(items) is list and len(items) == 2)
    fields = {"text", "focus"} if kind == "figurative" else {"text", "focus", "probe"}
    for item in items:
        _require(type(item) is dict and set(item) == fields)
        text = _text(item["text"], 8_000)
        if "probe" in item:
            _text(item["probe"], 2_000)
        spans = item["focus"]
        _require(type(spans) is list and 1 <= len(spans) <= 16)
        end = 0
        for span in spans:
            span = _text(span, 256)
            _require(span[0].isalnum() and span[-1].isalnum())
            pattern = re.compile(r"(?<!\w)" + re.escape(span) + r"(?!\w)")
            match = pattern.search(text, end)
            _require(match is not None)
            end = match.end()
    _require(items[0]["text"] != items[1]["text"])
    _answers(kind, gold)
    return {"items": items[::-1]}


def _case(track, inputs, gold, rubric):
    try:
        rule = _decode(rubric, 1_024)
        kind = rule["kind"]
        _require(type(kind) is str and type(track) is str and type(inputs) is dict)
        _require(track in broad.TRACKS if kind == "choice" else lexical.TASK_TRACKS.get(kind) == track)
        single = kind == "boundary"
        _require(set(rule) == ({"kind", "stratum"} if single else {"kind"}))
        _require(set(inputs) == ({"original"} if single else set(ling.ARMS)))
        key = _decode(gold, 65_536)
        row = _decode(inputs["original"], 131_072)
        if single:
            _boundary(row, key, rule)
        else:
            swapped = _choice(row, key) if kind == "choice" else _contexts(kind, row, key)
            _require(type(inputs["swapped"]) is bytes and canonical_json(swapped) == inputs["swapped"])
        return kind, row, key, rule
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        pass
    raise ValueError("invalid SVTEST001 case")


def validate_case(track: str, inputs: dict[str, bytes], gold: bytes, rubric: bytes) -> str:
    return _case(track, inputs, gold, rubric)[0]


def _normalize(kind, row, arm, answer):
    _require(type(answer) is str and len(answer) <= _MAX_ANSWER)
    _require(len(answer.encode("utf-8")) <= _MAX_ANSWER)
    token = answer.strip()
    if kind == "choice":
        _require(token in ("a", "b", "null"))
        return {"choice_id": None if token == "null" else token}
    if kind == "boundary" and token == "null":
        return {"gaps": None}
    obj = compare._strict_object(token.encode("utf-8"), limit=_MAX_ANSWER)
    if kind == "boundary":
        _require(set(obj) == {"gaps"})
        lexical._gaps(row["word"], obj["gaps"])
        return obj
    answers = _answers(kind, obj)
    return {"answers": answers if arm == "original" else answers[::-1]}


def _axes(kind, gold, actual, arm):
    if kind == "choice":
        correct = gold["choice_id"]
        yield kind, [(correct if arm == "original" else ling._swapped(correct), actual["choice_id"])]
    elif kind == "synonym":
        for axis in _SYNONYM_AXES:
            yield axis, [(k[axis], a[axis]) for k, a in zip(gold["answers"], actual["answers"])]
    else:
        yield kind, list(zip(gold["answers"], actual["answers"]))


def axis_outcomes(kind: str, gold: bytes, normalized_actual: dict, arm: str) -> dict[str, list[bool]]:
    """Private per-decision correctness for already validated semantic presentations."""
    try:
        _require(arm in ling.ARMS and kind in _INSTRUCTIONS and kind != "boundary")
        key = _decode(gold, 65_536)
        for obj in (key, normalized_actual):
            if kind == "choice":
                _choice_id(obj)
            else:
                _answers(kind, obj)
        return {axis: [k == a for k, a in pairs]
                for axis, pairs in _axes(kind, key, normalized_actual, arm)}
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        pass
    raise ValueError("invalid SVTEST001 decision")


def _counts(axis, pairs):
    counts = {
        "decisions": len(pairs), "correct": sum(k == a for k, a in pairs),
        "abstentions": sum(a is None for _, a in pairs),
        "answerable": sum(k is not None for k, _ in pairs),
        "covered": sum(k is not None and a is not None for k, a in pairs),
        "ambiguous": sum(k is None for k, _ in pairs),
        "unsafe_guesses": sum(k is None and a is not None for k, a in pairs),
    }
    if axis != "choice":
        counts.update(
            positives=sum(k is True for k, _ in pairs), negatives=sum(k is False for k, _ in pairs),
            true_positives=sum(k is True and a is True for k, a in pairs),
            false_positives=sum(k is False and a is True for k, a in pairs),
            misses=sum(k is True and a is not True for k, a in pairs),
        )
    return counts


def _boundary_metrics(row, key, rule, actual):
    if rule["stratum"] == "stem":
        gaps = actual["gaps"]
        return {
            "stratum": "stem", "words": 1, "exact_words": int(gaps == []),
            "abstentions": int(gaps is None), "matched_gaps": 0, "reference_gaps": 0,
            "predicted_gaps": len(gaps or []), "precision": 0.0 if gaps else None,
            "recall": None, "f1": 0.0 if gaps else None,
        }
    case = {"id": "item", "items": [{"text": row["word"]}], "gold": key["references"]}
    metrics, _ = lexical._boundaries([case], {("item", "original"): [actual["gaps"]]})
    return {"stratum": rule["stratum"], **metrics}


def grade(track: str, inputs: dict[str, bytes], gold: bytes, rubric: bytes,
          arm: str, answer: str) -> dict:
    """Grade one private presentation. Invalid references are never model failures."""
    kind, row, key, rule = _case(track, inputs, gold, rubric)
    if type(arm) is not str or arm not in inputs:
        raise ValueError("unassigned SVTEST001 presentation")
    try:
        actual = _normalize(kind, row, arm, answer)
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        actual = None
    metrics = {}
    success = None
    if actual is not None:
        if kind == "boundary":
            metrics[kind] = _boundary_metrics(row, key, rule, actual)
            success = bool(metrics[kind]["exact_words"])
        else:
            metrics = {axis: _counts(axis, pairs) for axis, pairs in _axes(kind, key, actual, arm)}
            success = all(m["correct"] == m["decisions"] for m in metrics.values())
    status = "CORRECT" if success else "INCORRECT" if actual is not None else "UNSCORABLE"
    return {
        "schema": "evalshot.svtest001-grade.v1", "kind": kind, "valid": True,
        "passed": success is True, "reason": status, "format_compliant": actual is not None,
        "answer_shape": kind if actual is not None else "unscorable",
        "semantic_success": success, "semantic_gradeable": actual is not None,
        "semantic_status": status, "normalized_actual": actual, "metrics": metrics,
        "rubric": {"suite": "SVTEST001", "campaign_qualification": "UNQUALIFIED"},
    }
