"""Public development schedule and offline transcript readback for neutral presentation."""

from dataclasses import asdict, dataclass
from hashlib import sha256
import sys

from benchmarks.harness.identity import canonical_json, digest
from benchmarks.harness.native_observation_economics import strict_json
from .layout_analysis import Slot, analyze, grade
from .layouts import variants
from .packets import INSTRUCTION
from .pilot_pairs import pairs
from .pilot_sources import REPOS

SCHEMA = "evalshot.neutral-pilot.v1"
# Pair the original and a single source edit. Same prompt twice per layout.
STRATA = {"complete": ("H1", "T1", "H3", "T3", "H4", "T4", "H6", "T6"),
          "withheld": ("H5", "T5", "H6", "T6")}
LAYOUTS = ("flat", "order")
PROTOCOL = dict(schema=SCHEMA, layouts=LAYOUTS, strata=STRATA, instruction=INSTRUCTION,
                repeats=(1, 2), scope="exploratory ChatGPT transcript",
                model="gpt-6-luna", effort="low", inherited_history=False,
                primary="complete justified, order minus flat, equal source-pair weights",
                minimum_gain=0.10, tolerated_withheld_loss=0.0, tolerate_extra_false_absence=0,
                missing="bounds, no point estimate or promotion for incomplete contrasts")


@dataclass(frozen=True)
class Job:
    slot: Slot
    prompt: str
    task_id: str
    reverse: bool

    def summary(self):
        return dict(slot=asdict(self.slot), task_id=self.task_id, reverse=self.reverse,
                    prompt_sha256=sha256(self.prompt.encode()).hexdigest(),
                    prompt_bytes=len(self.prompt.encode()))


def schedule():
    catalog = {pair.name: pair for pair in pairs()}
    assignments, sources, comparisons = [], {}, []
    for level, names in STRATA.items():
        cell = "C" if level == "complete" else "A"
        for index, key in enumerate(names):
            pair = catalog[key]
            reference = (pair.left.case_id, pair.right.case_id, pair.change)
            if reference not in comparisons:
                comparisons.append(reference)
            # Within each two-repository block alternate which source is mirrored.
            reverse = bool((index + index // 2) % 2)
            for side, (case, packet) in enumerate(zip((pair.left, pair.right),
                                                       pair.presentations(cell), strict=True)):
                layouts = variants(packet.prompt, reverse=reverse, layouts=LAYOUTS)
                for repeat in PROTOCOL["repeats"]:
                    first = (side + index + repeat - 1) % 2
                    for name in LAYOUTS[first:] + LAYOUTS[:first]:
                        slot = Slot(case.case_id, level, repeat, name, REPOS[key[0]][0])
                        assignments.append(Job(slot, layouts[name], packet.task_id, reverse))
                        sources[slot] = (case, packet)
    if len(assignments) != len(sources):
        raise ValueError("duplicate layout assignment")
    # Deterministic shuffle of matched blocks, preserving the balanced arm order.
    blocks = [assignments[i:i + 2] for i in range(0, len(assignments), 2)]
    blocks.sort(key=lambda block: digest([SCHEMA, block[0].summary()]))
    return tuple(job for block in blocks for job in block), sources, tuple(comparisons)


def plan():
    jobs, _, comparisons = schedule()
    return dict(protocol=PROTOCOL, pairs=comparisons, assignments=[j.summary() for j in jobs])


def readback(records, *, expected_plan):
    jobs, sources, comparisons = schedule()
    if digest(plan()) != expected_plan or type(records) is not list or len(records) != len(jobs):
        raise ValueError("changed plan or missing assignment records")
    decisions, readers, rows = {}, set(), []
    for job, record in zip(jobs, records, strict=True):
        if (type(record) is not dict or set(record) != {"assignment", "reader", "answer"}
                or record["assignment"] != digest(job.summary())):
            raise ValueError("unmatched assignment")
        reader = record["reader"]
        if type(reader) is not str or not reader.strip() or reader != reader.strip() or reader in readers:
            raise ValueError("a distinct reader ID is required for every slot")
        readers.add(reader)
        result = grade(*sources[job.slot], record["answer"])
        decisions[job.slot] = result
        rows.append(dict(assignment=record["assignment"], slot=asdict(job.slot), result=asdict(result)))
    summary = analyze([j.slot for j in jobs], decisions, pairs=comparisons)
    return dict(plan_sha256=expected_plan, transcript_sha256=digest(records), rows=rows,
                protocol=PROTOCOL, summary=summary, provider_usage=None, isolation_verified=False)


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("records", type=Path, nargs="?")
    cli.add_argument("--plan")
    cli.add_argument("--sha256")
    args = cli.parse_args()
    if args.records is None:
        output = plan()
    else:
        raw = args.records.read_bytes()
        if sha256(raw).hexdigest() != args.sha256:
            raise ValueError("transcript bytes differ from pin")
        output = readback(strict_json(raw), expected_plan=args.plan)
    sys.stdout.buffer.write(canonical_json(output))
