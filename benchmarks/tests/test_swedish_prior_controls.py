"""Verify exclusion projections on synthetic source bytes without an owner checkout."""

from hashlib import sha1
import unittest
from unittest.mock import patch

from benchmarks.harness.identity import canonical_json
from benchmarks.linguistic_meaning import prior_controls as controls


def sources(files):
    return {path: (sha1(b"blob %d\0" % len(raw) + raw).hexdigest(), *controls._SOURCES[path][1:])
            for path, raw in files.items()}


class SwedishPriorControlsTests(unittest.TestCase):
    def setUp(self):
        self.files = {}
        self.expected = []
        for i, path in enumerate(controls.PATHS):
            lines = []
            for n in range((56, 65, 36, 44, 38, 36)[i]):
                # Repeated passages represent different occurrences in the owner inventory.
                text = f"Övning {i} / {n // 2} / övning"
                aliases = (text,)
                if (i, n) == (4, 0):
                    text = "Övning\0slut"
                    aliases = ("Övning slut", "Övningslut")
                if (i, n) == (5, 0):
                    text = "Övning\u2028slut"
                    aliases = (text,)
                row = {"source" if i == 5 else "text": text, "focus": "övning",
                       "id": f"EXCLUDED-{n}", "annotation": "EXCLUDED", "options": ["EXCLUDED"]}
                lines.append(canonical_json(row))
                self.expected.append((aliases, ("övning",)))
            self.files[path] = b"".join(lines)

    def rejected(self, files):
        with self.assertRaisesRegex(ValueError, "^Swedish prior controls rejected$") as caught:
            controls.project(files)
        self.assertIsNone(caught.exception.__context__)

    def test_owner_order_multiple_occurrences_and_separator_aliases(self):
        self.rejected(self.files)  # A well-formed substitute has no production authority.
        with patch.object(controls, "_SOURCES", sources(self.files)):
            actual = controls.project(dict(reversed(self.files.items())))
        self.assertEqual(actual, self.expected)
        self.assertEqual(len(actual), 275)
        self.assertEqual(sum(len(texts) for texts, _ in actual), 276)
        self.assertNotIn("EXCLUDED", repr(actual))

    def test_requires_exact_files_and_raw_pins(self):
        pins = sources(self.files)
        with patch.object(controls, "_SOURCES", pins):
            self.rejected({**self.files, "EXCLUDED": b"EXCLUDED"})
            for path, raw in self.files.items():
                with self.subTest(path=path):
                    self.rejected({p: v for p, v in self.files.items() if p != path})
                    for bad in (bytearray(raw), raw.replace(b"EXCLUDED", b"UNLISTED", 1),
                                raw.replace(b"\n", b"\r\n")):
                        self.rejected({**self.files, path: bad})

    def test_file_limits_and_row_contract_even_with_substituted_pins(self):
        path = controls.PATHS[-1]
        _, tail = self.files[path].split(b"\n", 1)
        for malformed in (b"", b"\xff", b"[]", b'{"focus":"X","text":"X"}',
                          b'{"focus":"X","focus":"X","source":"X"}',
                          b'{"focus":null,"source":"X"}', b'{"focus":"","source":"X"}',
                          b'{"focus":"Z","source":"X"}', b'{"focus":"X","source":"X\\u0000"}',
                          b'{"focus":"X","source":"X"}' + b" " * 1024):
            files = {**self.files, path: malformed + b"\n" + tail}
            with patch.object(controls, "_SOURCES", sources(files)):
                self.rejected(files)
        valid = b'{"focus":"X","source":"X"}'
        for malformed in (tail, self.files[path] + valid + b"\n", (valid.ljust(950) + b"\n") * 36):
            files = {**self.files, path: malformed}
            with patch.object(controls, "_SOURCES", sources(files)):
                self.rejected(files)
