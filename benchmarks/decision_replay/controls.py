"""Two public development controls. Never use as an unseen confirmation set."""

from hashlib import sha256

from .manifest import SCHEMA, resolve_case

# Source of the crowded_alias fixture and probe, plus an EvalShot-authored
# direct call, neutral replacements and distractor excerpts.
SOURCE = "12d5868fbcf0214e8be287f94829d4a387627d05"
PINS = {
    "late": "d8dc3473b1cc6f9542b9c8fd08be7545ffa04ac6fa265ddd8fb3c777d9fd52df",
    "easy": "4f0f0fd701dbd39057d225ac74c00063c139e3aa6500c54b126d876377a21077",
}


def inputs(name):
    """Expand the public source recipe without a subject install or network access."""
    if name not in PINS:
        raise ValueError("unknown control")
    late = name == "late"
    lines = ["from core import render as draw"]
    if late:
        lines.extend(f"item{i} = draw" for i in range(300))
    lines.append("def demo(registry): registry.add(draw)" if late else "def demo(): return draw(1)")
    sources = {
        "core.py": b"def render(x): return x\n",
        "use.py": ("\n".join(lines) + "\n").encode(),
        "other.py": b"from helper import format_row as fmt\ndef show(): return fmt(1)\n",
        "ref.py": (b"from core import render as report_viewer\n" if late else
                   b"from core import render as r\n"),
    }

    def fact(key, target, path, line):
        return dict(id=key, target=target, path=path, line=line)

    target = "core.render"
    key = "a951fc08" if late else "127aa9d3"
    neutral = "e67a23bc" if late else "b017982b"
    manifest = {
        "schema": SCHEMA, "case_id": name, "revision": SOURCE + "/development-v1/" + name,
        "question": (
            "How does demo in use.py use core.render? The excerpts are partial. "
            "In this fixture the import is never rebound or shadowed. "
            "Choose direct for a static call, registration for passing it to a registry, "
            "absent for proven absence or insufficient to request more evidence. "
            "Do not infer runtime execution. Cite the binding in use.py and, if shown, the use in demo."
        ),
        "target": target, "closed_scope": False,
        "actions": {"direct": "confirm", "registration": "possible",
                    "absent": "absent", "insufficient": "uncertain"},
        "sources": {p: sha256(data).hexdigest() for p, data in sources.items()},
        "facts": [
            fact("871011ac", target, "core.py", 1),
            fact("f101bf98", "helper.format_row", "other.py", 1),
            fact("39acdbd1", target, "use.py", 1),
            fact("17bbfd30", "helper.format_row", "other.py", 2),
            fact(key, target, "use.py", len(lines)),
            fact(neutral, target, "ref.py", 1),
        ],
        "decisive": key, "substitute": neutral,
        "answer": "registration" if late else "direct",
        "support": ["39acdbd1", key], "uncertainty_support": ["39acdbd1"],
    }
    return manifest, sources


def controls():
    return tuple(resolve_case(*inputs(name), expected_digest=pin) for name, pin in PINS.items())
