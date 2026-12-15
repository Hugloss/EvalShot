"""Private first-party Swedish editorial packets. Never issue review decisions."""

from copy import deepcopy
from hashlib import sha256
import hmac
from pathlib import Path
import secrets

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.swedish_language import hidden

from . import cohort, dev_review as dev, public_exposure
from .compare import _strict_object


_PACKET = "evalshot.sv-editorial-packet.v1"
_RETURN = "evalshot.sv-editorial-return.v1"
_CONTROL = "evalshot.sv-editorial-control.v1"
_MAX_FORM = 8 * 1024 * 1024
_INVALID = (OSError, ValueError, TypeError, RecursionError, AttributeError,
            KeyError, IndexError, OverflowError, RuntimeError)


def _template():
    # Keep the frozen DEV template and every previously issued control byte-identical.
    # Derive a separate schema and a positive insufficient-evidence option for
    # semantic decisions only. A boundary always needs an actual segmentation.
    base = dev._read(dev.TEMPLATE)
    if sha256(base).hexdigest() != "ee3306b7274ffe81f33276c3588832f3b6e2be88f395534007872ddf976b2cb7":
        raise ValueError("review template drift")
    html = base.decode()
    for before, after in (
        ("evalshot.sv-review-packet.v1", _PACKET),
        ("evalshot.sv-review-return.v1", _RETURN),
        ("Svensk språkgranskning", "Privat språkgranskning"),
        ("sprakgranskning-", "privat-granskning-"),
        ('const binary = [', 'const binary = ["insufficient",'),
        ('const values = [', 'const values = ["insufficient",'),
        ('const yesNo =', 'const insufficient = ["insufficient","Underlaget räcker inte",true];\n  const yesNo ='),
        ('["no","Nej"],...unsure', '["no","Nej"],insufficient,...unsure'),
        ('["neither","Inget av dem"],...unsure', '["neither","Inget av dem"],insufficient,...unsure'),
        ('["no","Bokstavligt"],...unsure', '["no","Bokstavligt"],insufficient,...unsure'),
        ('"giu");', 'item.kind === "choice" ? "giu" : "gu");'),
        ("Utelämna personuppgifter.", "Skilj brist på underlag i texten från egen osäkerhet. Utelämna personuppgifter."),
    ):
        if before not in html:
            raise ValueError("unexpected template")
        html = html.replace(before, after)
    return html.encode()


def _decision(value):
    return "insufficient" if value is None else ("yes" if value else "no")


def _project(case, record):
    """Project only one question at a time. Never include a provisional reference in it."""
    kind = hidden._material(case, record)
    row = _strict_object(record["inputs"]["original"], limit=131_072)
    gold = _strict_object(record["gold"], limit=65_536)
    if kind == "boundary":
        word = row["word"]
        refs = gold["references"]
        # The offline textarea counts UTF-16 code units, including every separator.
        if (sum(len(word.encode("utf-16-le")) // 2 + len(g) + 1 for g in refs) - 1 > 500
                or word in ("uncertain", "invalid")):
            raise ValueError("unrepresentable segmentation")
        gaps = frozenset(frozenset(pos for pos, _ in ref) for ref in refs)
        yield {"kind": kind, "text": word}, {kind: gaps}
    elif kind == "choice":
        if "focus" in row:
            row["focus"] = [row["focus"]]
        yield {"kind": kind, **row}, {kind: gold["choice_id"] or "insufficient"}
    else:
        for item, answer in zip(row["items"], gold["answers"], strict=True):
            if kind == "synonym":
                refs = {"meaning": _decision(answer["equivalent"]),
                        "grammar": _decision(answer["grammatical"])}
            else:
                refs = {kind: _decision(answer)}
            yield {"kind": kind, **item}, refs


def _render(nonce, *, cohort_raw, expected_sha256, policy_sha256, materials, reviewers):
    audit, _ = cohort.audit(cohort_raw, expected_sha256=expected_sha256, policy_sha256=policy_sha256)
    data = _strict_object(cohort_raw, limit=cohort.MAX_BYTES)
    cases = {c["id"]: c for c in data["cases"] if c["split"] == "TEST"}
    cohort._fields(materials, set(cases))
    if (type(reviewers) is not tuple or len(reviewers) != 2 or reviewers[0] == reviewers[1]
            or len(nonce) != 32 or not 1 <= len(cases) <= 64 or any(data["reviews"].values())):
        raise ValueError("invalid review inventory")
    for reviewer in reviewers:
        cohort._pin(reviewer)
    units, references = [], []
    for key, case in cases.items():
        if (data["sources"][case["source"]]["kind"] != "first-party"
                or case["author"] in reviewers):
            raise ValueError("ineligible draft or reviewer")
        for n, (item, refs) in enumerate(_project(case, materials[key]), 1):
            units.append(((key, n), case["contrast"], item))
            for axis, ref in refs.items():
                references.append(((key, n, axis), case["track"], ref))
    if len(units) > 64:
        raise ValueError("oversized batch")
    screen = public_exposure.screen(item["text"] for _, _, item in units)
    template = _template()
    # Even a repeated nonce must not let a visually identical task carry an
    # old review across a change to the rubric, source or reviewer assignment.
    scope = canonical_json([_PACKET, expected_sha256, policy_sha256, reviewers,
                            sha256(template).hexdigest()])
    seed = hmac.new(nonce, scope, sha256).digest()
    forms, inventory = {}, {}
    for slot in dev.SLOTS:
        packet, index = dev._order(seed, slot, deepcopy(units), len(units), _PACKET)
        payload = canonical_json(packet).replace(b"<", b"\\u003c")
        forms[slot] = template.replace(dev.MARKER, payload)
        if len(forms[slot]) > _MAX_FORM:
            raise ValueError("oversized form")
        inventory[slot] = packet, index
    control = canonical_json({
        "schema": _CONTROL, "nonce": nonce.hex(), "manifest_sha256": expected_sha256,
        "policy_sha256": policy_sha256, "reviewers_sha256": digest(reviewers),
        "template_sha256": sha256(template).hexdigest(),
        "forms_sha256": [sha256(forms[s]).hexdigest() for s in dev.SLOTS],
    })
    summary = {
        "items": len(units), "decisions": len(references), "public_screen": screen,
        "control_sha256": sha256(control).hexdigest(), "audit": audit,
        "campaign_qualification": "UNQUALIFIED", "reviewer_identity_verified": False,
        "gold_adjudicated": False, "test_admitted": False,
    }
    return control, forms, inventory, references, cases, summary


def prepare(directory: Path, *, cohort_raw, expected_sha256, policy_sha256,
            materials, reviewers) -> dict:
    """Create two blank offline forms and a separate control. Return private counts."""
    try:
        dev._safe_path(directory.parent)
        hidden.check_store(directory)
        control, forms, _, _, _, summary = _render(
            secrets.token_bytes(32), cohort_raw=cohort_raw, expected_sha256=expected_sha256,
            policy_sha256=policy_sha256, materials=materials, reviewers=reviewers,
        )
        directory.mkdir(mode=0o700)
        for slot, raw in forms.items():
            dev._write(directory / f"granskare-{slot}.html", raw)
        dev._write(directory / "control.json", control)
        return {**summary, "reviews_received": 0}
    except _INVALID:
        pass
    raise ValueError("private editorial preparation rejected")


def _compare(directory, control_sha256, returns, return_sha256, inputs):
    hidden.check_store(directory)
    locked = dev._read(directory / "control.json", 16_384)
    if sha256(locked).hexdigest() != control_sha256:
        raise ValueError("control drift")
    nonce = bytes.fromhex(_strict_object(locked, limit=16_384)["nonce"])
    control, forms, inventory, references, cases, summary = _render(nonce, **inputs)
    if (control != locked or type(returns) is not tuple or type(return_sha256) is not tuple
            or len(returns) != 2 or len(return_sha256) != 2):
        raise ValueError("invalid control or returns")
    results, positions, bindings = [], [], {key: [] for key in cases}
    for slot, path, pin in zip(dev.SLOTS, returns, return_sha256, strict=True):
        if dev._read(directory / f"granskare-{slot}.html", _MAX_FORM) != forms[slot]:
            raise ValueError("form drift")
        hidden.check_store(path.parent)
        raw = dev._read(path)
        if sha256(raw).hexdigest() != pin:
            raise ValueError("return drift")
        packet, index = inventory[slot]
        results.append(dev._answers(raw, packet, index, schema=_RETURN, extra=("insufficient",)))
        positions.append({index[item["id"]][0]: n for n, item in enumerate(packet["items"], 1)})
        answers = _strict_object(raw, limit=dev.LIMIT)["answers"]
        by_unit = {index[a["id"]][0]: a for a in answers}
        for key in cases:
            ordered = [by_unit[key, n] for n in (1, 2) if (key, n) in by_unit]
            bindings[key].append(digest(ordered))
    comparison = dev._compare_decisions(*results, positions, references)
    return {
        **summary, **comparison, "schema": "evalshot.sv-editorial-comparison.v1",
        "return_sha256": list(return_sha256),
        "review_assignment_sha256": digest(list(zip(inputs["reviewers"], return_sha256))),
        "bindings": [{"task_digest": digest(case), "answers_sha256": bindings[key]}
                     for key, case in cases.items()],
    }


def reconcile(directory: Path, *, control_sha256, returns, return_sha256, **inputs) -> dict:
    """Reconstruct the original batch and compare two locked returns without modifying it."""
    try:
        return _compare(directory, control_sha256, returns, return_sha256, inputs)
    except _INVALID:
        pass
    raise ValueError("private editorial comparison rejected")
