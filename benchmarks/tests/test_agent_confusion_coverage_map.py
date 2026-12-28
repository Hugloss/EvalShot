"""Check AC04/AC05 inventory accounting, independently of campaign outcomes."""

import re
import unittest
from collections import Counter
from pathlib import Path


class CoverageMapTests(unittest.TestCase):
    def test_every_definition_has_one_complete_row(self):
        path = (
            Path(__file__).resolve().parents[2]
            / "docs/agent-confusion-ac04-ac05-coverage-map.md"
        )
        expected = {
            f"{family}{number:03d}"
            for family in ("UNDER", "FLOW", "ARCH", "MOD", "VERIFY")
            for number in range(1, 7)
        }
        seen = Counter()
        for line in path.read_text(encoding="utf-8").splitlines():
            if not re.match(r"^\|\s*[A-Z]+[0-9]{3}\s*\|", line):
                continue
            cells = [part.strip() for part in line.strip("|").split("|")]
            self.assertEqual(len(cells), 4, line)
            self.assertTrue(all(cells), line)
            key, obligation, _, status = cells
            self.assertIn(
                status.strip("*").split()[0], {"gap", "partial", "mapped"}, line
            )
            seen[key] += 1
            if key == "ARCH006":
                self.assertIn("boundary", obligation.lower())
                self.assertIn("direction", obligation.lower())
        self.assertEqual(seen, Counter(expected))
