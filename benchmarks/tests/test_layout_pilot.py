"""Public schedule controls. Never contact an agent."""

from collections import Counter
import json
import unittest

from benchmarks.decision_replay.layout_pilot import plan, readback, schedule, digest


class LayoutPilotTests(unittest.TestCase):
    def test_schedule_and_counterbalancing(self):
        jobs, sources, pairs = schedule()
        self.assertEqual(len(jobs), 96)
        self.assertEqual(len(pairs), 10)
        self.assertEqual(len(set(j.prompt for j in jobs)), 48)
        self.assertEqual(len(sources), 96)
        self.assertEqual(Counter((j.slot.coverage, j.slot.layout) for j in jobs), {
            ("complete", "order"): 32, ("complete", "flat"): 32,
            ("withheld", "order"): 16, ("withheld", "flat"): 16})
        for a, b in zip(jobs[::2], jobs[1::2], strict=True):
            self.assertEqual(a.task_id, b.task_id)
            self.assertNotEqual(a.slot.layout, b.slot.layout)
            self.assertEqual(a.slot.repeat, b.slot.repeat)
            self.assertEqual(Counter(a.prompt.splitlines()), Counter(b.prompt.splitlines()))
            self.assertEqual(len(a.prompt.encode()), len(b.prompt.encode()))
        self.assertEqual(Counter(j.slot.layout for j in jobs[::2]), {"flat": 24, "order": 24})
        self.assertEqual(Counter(j.reverse for j in jobs), {True: 48, False: 48})

    def test_incomplete_and_tampered_records(self):
        pin = digest(plan())
        jobs, sources, _ = schedule()
        records = [dict(assignment=digest(j.summary()), reader=str(i), answer=None)
                   for i, j in enumerate(jobs)]
        record = records[0]
        record["answer"] = json.dumps({"target": "other", "decision": "direct", "citations": []})
        report = readback(records, expected_plan=pin)
        self.assertFalse(report["rows"][0]["result"]["strict"])
        for group in report["summary"]["strata"].values():
            self.assertIsNone(group["contrasts"]["order"]["overall"]["difference"])
        for changed in (records[:-1], records[::-1], [{**record, "reader": "1"}, *records[1:]]):
            with self.assertRaises(ValueError):
                readback(changed, expected_plan=pin)
        with self.assertRaises(ValueError):
            readback(records, expected_plan="0"*64)
