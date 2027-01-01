"""Public development overlays. Never import or execute the subject code."""

import json
from hashlib import sha256
from pathlib import Path

REPOS = {
    "H": ("Hashmarks", "297c9cac186353d9e66e5a543c8e618f96dfc797"),
    "T": ("tokenizer-engine", "f208ecf6c41d60ee034d52e2843ae0c1eb4f7109"),
}
ANCHORS = json.loads(Path(__file__).with_name("pilot_anchors.json").read_text())
FAMILIES = ("rename", "receiver", "late", "replacement", "shared", "absence")
# Binding, original endpoint, edited endpoint. The named routines in each
# overlay are closed single-line bodies. No inference about dynamic dispatch.
EDITS = {
    "H1": ("from {mod} import {fn} as pack", "def send(x): return x",
           "def send(x): return pack(x)"),
    "T1": ("from {mod} import {fn} as repair", "def clean(idx, x): return repair(idx, x)",
           "def clean(idx, x): return repair"),
    "H2": ("import {mod} as coords", "def scan(x): return coords.validated_position(x)",
           "def scan(coords, x): return coords.validated_position(x)"),
    "T2": ("import {mod} as sets", "def rank(sets, x): return sets.compile_context_sets(x)",
           "def rank(x): return sets.compile_context_sets(x)"),
    "H3": ("from {mod} import {fn} as rows", "def setup(registry): return rows",
           "def setup(registry): registry.add(rows)"),
    "T3": ("from {mod} import {fn} as gate", "def mount(registry): pass",
           "def mount(registry): registry.register('fallback', gate)"),
    "H4": ("from {mod} import {fn}", "def input_frame(x): return encode_field(x)",
           "def output_frame(x): return encode_field(x)"),
    "T4": ("from {mod} import {fn} as snapshot", "def offline(tok, x): return snapshot(tok, x)",
           "def online(tok, x): return snapshot(tok, x)"),
    "H5": ("from {mod} import {fn} as bounds", "def format_row(x): return spare(x)",
           "def format_row(x): return spare(x), bounds(x)"),
    "T5": ("from {mod} import {fn} as proof", "def handlers(): return spare",
           "def handlers(): return proof, spare"),
    "H6": ("from {mod} import {fn} as family", "def detect(src): return family(src)",
           "def detect(src): return src"),
    "T6": ("from {mod} import {fn}", "def plot(rows): return coverage_curve(rows)",
           "def plot(rows): return tuple(rows)"),
}


def source_case(key, root=None):
    path, name, line, expected, declaration = ANCHORS[key]
    repo, _ = REPOS[key[0]]
    module = path.removeprefix("src/").removesuffix(".py").replace("/", ".")
    target = module + "." + name
    template, old, new = EDITS[key]
    binding = template.format(mod=module, fn=name)
    family = FAMILIES[int(key[1]) - 1]
    prefix = [binding]
    if family == "shared":
        prefix.append("from auxiliary import transform as spare")
    if family == "late":
        alias = binding.split()[-1]
        prefix.extend(f"slot_{i} = {alias}" for i in range(300 if key == "H3" else 173))
    overlay = {
        "client.py": [*prefix, new],
        "prior.py": [*prefix, old],
        "auxiliary.py": ["def transform(x): return x", f"def {name}(*args): return args"],
        "catalog.py": [f"from {module} import {name} as exported"],
    }
    sources = {p: ("\n".join(lines) + "\n").encode() for p, lines in overlay.items()}
    # A line-preserving declaration projection suffices for packet readback.
    # Retrieval always requires the complete independently checked module.
    module_bytes = ("\n" * (line - 1) + declaration + "\n").encode()
    if root is not None:
        module_bytes = (root / repo / path).read_bytes()
        if (sha256(module_bytes).hexdigest() != expected
                or module_bytes.decode().splitlines()[line - 1] != declaration):
            raise ValueError("pilot module differs from pinned source")
    sources[path] = module_bytes
    question = (
        "Classify the target in the sole routine of client.py. "
        "Use direct for a static call, registration for passing it to a registry, "
        "reference for returning it as a value, absent for no lexical use in the routine, "
        "or insufficient if the excerpts do not establish this. "
        "Shown client.py and prior.py routines are complete single-line definitions. "
        "Target tags identify candidates and cannot establish bindings. The module import is stable, "
        "but parameters shadow imports. Other files have independent bindings. "
        "Cite the focal import and routine in client.py. If either is missing, cite just "
        "the other as partial evidence. Where two IDs share a line use only the focal ID."
    )
    if family == "replacement":
        question = question.split("Cite the focal")[0] + (
            "For a direct call, choose replaced instead if the same binding in prior.py "
            "had a different caller. For every decision including insufficient, cite "
            "both imports and all visible routines in client.py and prior.py."
        )
    return target, question, sources
