"""In-memory projection of six pinned, public tokenizer-engine controls."""

from hashlib import sha1

from . import public_exposure
from .compare import _strict_object


OWNER_COMMIT = "29e67a8e5a05f0bbc8752497099277d8148f1832"
_BOUNDARY_CONTROLS = "experiments/source_disjoint_cues/cases_013.jsonl"
# Owner path -> (Git blob, original rows, passage field). Preserve inventory order.
_SOURCES = {
    "benchmarks/context_challenges/cases.jsonl":
        ("b9c96cd03bb62bb39bfebcc0175d7f2f40ac361f", 56, "text"),
    "benchmarks/context_challenges/meaning_choice_cases.jsonl":
        ("7d17226797868b3952dfcd0d1ee351cabdc645fe", 65, "text"),
    "benchmarks/semantic_choices/cases.jsonl":
        ("d82748b4943ced5b2e1e89539e09d836afc27c3d", 36, "text"),
    "experiments/anchored_cue_evidence/cases_050.jsonl":
        ("8e2910bb05cf77641ed6cf8e9044f1ebb0cff5dc", 44, "text"),
    _BOUNDARY_CONTROLS:
        ("6c8c74a34a29b0043c203ea84216aa9b0465faa3", 38, "text"),
    "experiments/mention_local_frames/cases.jsonl":
        ("8adc7e2595784b84df3fd01b7c8bd953b7afc19c", 36, "source"),
}
PATHS = tuple(_SOURCES)


def _rows(path, raw):
    blob, count, field = _SOURCES[path]
    if type(raw) is not bytes or not 1 <= len(raw) <= 32_768:
        raise ValueError("invalid file")
    identity = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if identity != blob:
        raise ValueError("control drift")
    # Split bytes first. Some intentional Unicode separators are inside strings.
    lines = raw.splitlines()
    if len(lines) != count:
        raise ValueError("incomplete controls")
    for line in lines:
        row = _strict_object(line, limit=1_024)
        passage, focus = row[field], row["focus"]
        if type(passage) is not str or type(focus) is not str or focus.casefold() not in passage.casefold():
            raise ValueError("invalid control")
        texts = (passage,)
        if path == _BOUNDARY_CONTROLS and "\0" in passage:
            # One deliberate separator, two possible visible renderings, one row.
            texts = (passage.replace("\0", " "), passage.replace("\0", ""))
        for value in (*texts, focus):
            public_exposure._normalize(value)
        yield texts, (focus,)


def project(files: dict[str, bytes]) -> list[tuple[tuple[str, ...], tuple[str, ...]]]:
    """Return passages and focal spellings for local screening only, in owner order."""
    try:
        if type(files) is dict and files.keys() == _SOURCES.keys():
            return [row for path in PATHS for row in _rows(path, files[path])]
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        pass
    raise ValueError("Swedish prior controls rejected")
