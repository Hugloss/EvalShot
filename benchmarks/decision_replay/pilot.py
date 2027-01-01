"""Frozen offline development packets. No participant or retrieval dependency."""

from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.harness.identity import digest
from benchmarks.harness.suite import load_suite

from .manifest import SCHEMA, resolve_case
from .packets import verify_replay, write_replay
from .pilot_sources import ANCHORS, REPOS, source_case

# Independent source reviews agreed on client lines and judgments below.
# For replacements both reviews also require prior.py lines 1 and 2.
REVIEW = {
    "H1": ("direct", 2), "T1": ("reference", 2),
    "T2": ("direct", 2), "H2": ("absent", 2),
    "H3": ("registration", 302), "T3": ("registration", 175),
    "T4": ("replaced", 2), "H4": ("replaced", 2),
    "H5": ("direct", 3), "T5": ("reference", 3),
    "T6": ("absent", 2), "H6": ("absent", 2),
}
FREEZE = {
    "H1": "8be693e6447d571e0e9b439c25d2cb2d0e899e48ceb536bf385c93caf8ed0f58",
    "T1": "fc153630e0ca20d23948de9f09d175b4750c947a71db8ac9c9f1404cab56acfe",
    "H2": "a8dae3068259eee1047fe469395df3fc229fc746b74fcd2c5c7e0cc6eaabd13f",
    "T2": "337074acc46316185d09de5dad5bb3ef8d6b56487e102bbefa4e93810d58de97",
    "H3": "05cefd91c50856221a305bba49928a5bae0145c2264642c3985428c4dfcad61e",
    "T3": "085e4899136a8df5a6b30c16302170275c461d167e87759073251bd93ca89aa5",
    "H4": "6e1c989097597a794ed9db70cac2997c8facc0f357f20750b5c42a806e47a54e",
    "T4": "53c5e06d42a99c7640d99ac7df03cdb783adba3c4cb5c1c82dae30a7aee78684",
    "H5": "d11d796f7353068810be6fecd6057e442f67a9ac38fc803eb8a6ec32c57fca37",
    "T5": "7713f8cfec7db9a9f4ac579105770514338b353f0c55d8f56617c6f1210fb49c",
    "H6": "c514ad7ebc511b19a6f1f5cac92cdc7f36f9be1b5ae9fe4731cdf89ceb42bd32",
    "T6": "ddfe7814c5b532e290ea342678fd22ba5cce3f6697abb83a502332d3293d4b06"
}
PLAN = "d963ff9fc7827dd5e645f3b50f194aea6c4d107264ebf2ff8cbf60dd78effa2e"
REPEATS = (41, 73)


def inputs(key):
    from hashlib import sha256

    target, question, sources = source_case(key)
    answer, body_line = REVIEW[key]
    module, _, declaration, source_hash, _ = ANCHORS[key]
    repo, revision = REPOS[key[0]]
    facts = []

    def fact(path, line, owner=target):
        uid = digest([key, path, line, owner])[:8]
        facts.append(dict(id=uid, path=path, line=line, target=owner))
        return uid

    # Counterbalance neutral sources. In the first design the catalog path
    # alone disclosed every withheld packet to a reader of the pilot.
    source, catalog, prior = (module, declaration), ("catalog.py", 1), ("prior.py", 1)
    # (replacement excerpt, common extra excerpts). Do not expose the prior
    # binding when the current binding is the withheld fact.
    neutral, extra = {
        "1": (prior, ()), "2": (source, (catalog, prior)),
        "3": (catalog, ()), "4": (source, ()),
        "5": (catalog, (source,)), "6": (prior, (source, catalog)),
    }[key[1]]
    for location in extra:
        fact(*location)
    fact("auxiliary.py", 2, "auxiliary." + target.split(".")[-1])
    binding = fact("client.py", 1)
    body = fact("client.py", body_line)
    if key.endswith("5"):
        fact("client.py", 2, "auxiliary.transform")
        fact("client.py", body_line, "auxiliary.transform")
    else:
        fact("auxiliary.py", 1, "auxiliary.transform")
    support = [binding, body]
    if key.endswith("4"):
        support.extend([fact("prior.py", 1), fact("prior.py", 2)])
    decisive = binding if key.endswith("5") else body
    substitute = fact(*neutral)
    actions = dict(direct="confirm", reference="possible", registration="possible",
                   absent="absent", insufficient="uncertain")
    if key.endswith("4"):
        actions["replaced"] = "confirm"
    return {
        "schema": SCHEMA, "case_id": key,
        "revision": f"{repo}@{revision}/{source_hash}/overlay-v1/{key}",
        "target": target, "question": question, "closed_scope": True, "actions": actions,
        "sources": {p: sha256(b).hexdigest() for p, b in sources.items()},
        "facts": facts, "answer": answer, "decisive": decisive, "substitute": substitute,
        "support": support, "uncertainty_support": [k for k in support if k != decisive],
    }, sources


def cases():
    return tuple(resolve_case(*inputs(k), expected_digest=FREEZE[k]) for k in REVIEW)


def write_plan(root):
    # A reproducible controller definition only. A real study needs fresh
    # authorized model bindings and a separately frozen plan.
    model = dict(model="offline/control", weights_sha256=digest("pilot-weights"),
                 provider=dict(host_build_sha256=digest("pilot-build"),
                               runtime_sha256=digest("pilot-runtime")),
                 temperature=0, max_tokens=128)
    repository = dict(url="https://github.com/Hugloss/EvalShot.git",
                      commit="a88fccff934b467c89c8c4e01585ca29d43de197",
                      tree="9058a12650817c0c3edb09c74674c30cac26a008")
    return write_replay(root, cases(), model=model, repository=repository,
                        replicate_ids=REPEATS, timeout_seconds=30)


def schedule():
    with TemporaryDirectory() as temp:
        path = Path(temp) / "pilot"
        if write_plan(path) != PLAN:
            raise ValueError("pilot schedule differs from freeze")
        return verify_replay(load_suite(path), cases(), expected_digest=PLAN)


if __name__ == "__main__":
    slots = schedule()
    print(json.dumps({"plan": PLAN, "cases": len(REVIEW),
                      "prompts": len({s.packet.task_id for s in slots}),
                      "planned": len(slots), "per_cell": Counter(s.packet.cell for s in slots),
                      "model_calls": 0}, sort_keys=True))
