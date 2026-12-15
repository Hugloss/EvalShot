"""Private, descriptive breakdowns of matched SVTEST001 grades."""

from collections import Counter, defaultdict
from hashlib import sha256

from benchmarks.linguistic_meaning import cohort, development as lexical
from benchmarks.linguistic_meaning.compare import _strict_object

from . import hidden, hidden_oracle, hidden_report, study_outcomes


_FIELDS = {
    "boundary": {"complex_form"},
    "compound_meaning": {"head_relation", "polysemy", "negation", "reversal"},
    "figurative": {"literal_decoy", "discontinuous", "negation", "reversal"},
    "synonym": {"related", "broader", "derivational", "polysemy", "negation", "reversal"},
    "choice": {"polysemy", "negation", "reversal", "regional", "register", "long_reading", "paraphrase"},
}
_INVALID = (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, OverflowError)


def _template(suite):
    hidden.validate_suite(suite, for_report=True)
    records, tasks = {}, {}
    for task in suite.tasks.values():
        ref = task["oracle"]["configuration"]
        if ref["arm"] != "original":
            continue
        key = ref["case_id"]
        identity = task["oracle"]["identity"]
        width = 1 if ref["kind"] in ("choice", "boundary") else 2
        records[key] = {"task_digest": identity["task_sha256"], "contexts": [None] * width}
        if ref["kind"] == "boundary" and hidden.stratum(suite, task) == "compound":
            records[key]["linkers"] = None
        tasks[key] = task
    first = next(iter(tasks.values()))
    return {
        "schema": "evalshot.svstudy001-annotations.v1",
        "cohort_sha256": first["oracle"]["identity"]["cohort_sha256"],
        "cases": records,
    }, tasks


def template(suite: hidden.HiddenSuite) -> dict:
    """Return a private, unreviewed form. Nulls signify unknown membership."""
    try:
        return _template(suite)[0]
    except _INVALID:
        pass
    raise ValueError("SVSTUDY001 annotation suite rejected")


def _interior(gaps):
    offsets = [tuple(gap) for gap in gaps]
    return set(zip(offsets, offsets[1:]))


def _spans(spans, references):
    if type(spans) is not list:
        raise ValueError("invalid span list")
    # SVTEST001 already verified both coordinates of every reference gap.
    # Require the exact adjacent pair in every alternative, in original order.
    acceptable = set.intersection(*(_interior(ref) for ref in references))
    previous = 0
    for span in spans:
        if (type(span) is not list or len(span) != 2 or any(
                type(g) is not list or len(g) != 2 or any(type(x) is not int for x in g)
                for g in span) or span[0][0] < previous
                or tuple(map(tuple, span)) not in acceptable):
            raise ValueError("invalid linker")
        previous = span[1][0]


def _contexts(tags, ref, gold, width):
    if type(tags) is not list or len(tags) != width:
        raise ValueError("invalid context inventory")
    for pos, group in enumerate(tags):
        if group is None:
            continue
        if (type(group) is not list or len(group) != len(set(group))
                or not set(group) <= _FIELDS[ref["kind"]]
                or (ref["track"] != "reading" and set(group) & {"long_reading", "paraphrase"})
                or ("literal_decoy" in group and gold["answers"][pos] is not False)):
            raise ValueError("invalid annotation")


def _group(axis, entries, slots, grades):
    boundary = axis.startswith("boundary_")
    arms = ("original",) if boundary else ("original", "swapped")
    models = []
    for i, (slot, replicates) in enumerate(slots):
        counts = Counter()
        for case, pos, gold in entries:
            for rep in replicates:
                rows = [grades.get((slot, case, rep, arm)) for arm in arms]
                if None in rows:
                    continue
                if boundary:
                    counts["gradeable"] += 1
                    counts["correct"] += rows[0]["passed"]
                    continue
                kind = rows[0]["kind"]
                target = study_outcomes._aligned(kind, axis, gold, "original")[pos]
                actual = [study_outcomes._aligned(kind, axis, row["normalized_actual"], arm)[pos]
                          for arm, row in zip(arms, rows)]
                study_outcomes._observe(counts, target, actual, all(a == target for a in actual))
        n = len(entries) * len(replicates)
        result = {
            "slot": i, "planned": n, "gradeable": counts["gradeable"], "missing": n - counts["gradeable"],
            "jointly_correct": counts["correct"], "joint_accuracy": lexical._ratio(counts["correct"], counts["gradeable"]),
        }
        if axis in study_outcomes._BINARY:
            result.update({k: counts[k] for k in ("positives", "negatives", "false_positives")})
            result["misses"] = counts["positives"] - counts["true_positives"]
        models.append(result)
    return {"contexts": len(entries), "cases": len({e[0] for e in entries}), "by_model": models}


def _linkers(records, slots, grades):
    reviewed = {key: spans for key, spans in records.items() if spans is not None}
    if not reviewed:
        return None
    total = sum(len(spans) for spans in reviewed.values())
    models = []
    for i, (slot, replicates) in enumerate(slots):
        observed = recovered = 0
        for key, spans in reviewed.items():
            for rep in replicates:
                row = grades.get((slot, key, rep, "original"))
                if row is None:
                    continue
                predicted = _interior(row["normalized_actual"]["gaps"] or [])
                observed += len(spans)
                recovered += sum(tuple(map(tuple, span)) in predicted for span in spans)
        planned = total * len(replicates)
        models.append({"slot": i, "planned": planned, "observed": observed,
                       "missing": planned - observed, "recovered": recovered,
                       "recall": lexical._ratio(recovered, observed), "precision": None})
    return {"reviewed_words": len(reviewed), "unknown_words": len(records) - len(reviewed),
            "spans": total, "by_model": models}


def _compare(suite, raw, expected_sha256, grades):
    data = _strict_object(raw, limit=16 * 1024 * 1024)
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("changed annotations")
    blank, tasks = _template(suite)
    cohort._fields(data, set(blank))
    if data["schema"] != blank["schema"] or data["cohort_sha256"] != blank["cohort_sha256"]:
        raise ValueError("foreign cohort")
    cohort._fields(data["cases"], set(tasks))
    slots = sorted((c["id"], c["replicate_ids"]) for c in suite.experiment["conditions"])
    allowed = {slot: set(reps) for slot, reps in slots}
    if type(grades) is not dict:
        raise ValueError("invalid grades")
    for (slot, case, rep, arm), row in grades.items():
        kind = tasks[case]["oracle"]["configuration"]["kind"]
        if (type(rep) is not int or rep not in allowed[slot] or arm not in ("original", "swapped")
                or (kind == "boundary" and arm != "original") or row["kind"] != kind
                or row["valid"] is not True or row["semantic_gradeable"] is not True
                or type(row["passed"]) is not bool):
            raise ValueError("unmatched grade")
    groups, linkers = defaultdict(list), {}
    contexts = unknown = 0
    for case, task in tasks.items():
        record, expected = data["cases"][case], blank["cases"][case]
        cohort._fields(record, set(expected))
        if record["task_digest"] != expected["task_digest"]:
            raise ValueError("foreign case")
        ref = task["oracle"]["configuration"]
        gold = hidden_oracle._decode(hidden.gold_bytes(suite, task), 65_536)
        _contexts(record["contexts"], ref, gold, len(expected["contexts"]))
        if "linkers" in expected:
            linkers[case] = record["linkers"]
            if linkers[case] is not None:
                _spans(linkers[case], gold["references"])
        for pos, tags in enumerate(record["contexts"]):
            contexts += 1
            unknown += tags is None
            for tag in tags or ():
                for axis in hidden_report._outcomes(suite, task):
                    groups[ref["track"], axis, tag].append((case, pos, gold))
    by_track = {}
    for (track, axis, tag), entries in sorted(groups.items()):
        group = _group(axis, entries, slots, grades)
        by_track.setdefault(track, {}).setdefault(axis, {})[tag] = group
    return {"schema": "evalshot.svstudy001-group-report.v1", "contexts": contexts,
            "unknown_contexts": unknown, "by_track": by_track,
            "linkers": _linkers(linkers, slots, grades),
            "campaign_qualification": "UNQUALIFIED", "publication_authorized": False}


def compare(suite: hidden.HiddenSuite, raw: bytes, *, expected_sha256: str, grades: dict) -> dict:
    """In-process study helper. Only supply matched regraded native observations."""
    try:
        return _compare(suite, raw, expected_sha256, grades)
    except _INVALID:
        pass
    raise ValueError("SVSTUDY001 annotations rejected")
