"""Fictional token relationships. No authored questions or external repositories."""

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import io
import json
import sys
import unittest
from unittest.mock import patch

from benchmarks.swedish_language import teaching


def sample():
    return {
        "schema": teaching.SCHEMA, "counts": [1, 2, 2, 2, 1, 2],
        "words": [[10, 201, 202, 203], [11, 204, 205, 206]],
        "expected": [
            [1, 1, 10, 301, 0, 0], [2, 1, 11, 302, 0, 0],
            [3, 2, 10, 301, 0, 0], [4, 2, 11, 302, 0, 0],
            [5, 3, 10, 303, 0, 0], [6, 3, 11, 304, 0, 0],
            [7, 4, 11, 302, 0, 0], [8, 5, 10, 305, 101, 401],
            [9, 5, 11, 306, 101, 402], [12, 0, 0, 0, 0, 0],
        ],
        "observed": [
            [1, 301, 201, 202, 203], [2, 302, 204, 205, 206],
            [3, 301, 201, 202, 203], [4, 302, 204, 205, 206],
            [5, 303, 201, 202, 203], [6, 304, 204, 205, 206],
            [7, 302, 204, 205, 206], [8, 305, 201, 401, 203],
            [9, 306, 204, 402, 206], [12, 0, 0, 0, 0],
        ]
    }


class TeachingTests(unittest.TestCase):
    def invoke(self, data, status="FAIL"):
        raw = data if type(data) is bytes else json.dumps(data).encode()
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["teaching.py"]), \
                patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw))), \
                redirect_stdout(out), redirect_stderr(err):
            code = teaching.run()
        self.assertEqual(err.getvalue(), "")
        self.assertEqual(code, {"PASS": 0, "FAIL": 1, "INVALID": 2}[status])
        result = json.loads(out.getvalue())
        if status != "PASS":
            self.assertEqual(result, {"schema": teaching.SCHEMA, "status": status})
        return result

    def test_situations_follow_the_current_word_without_order_dependence(self):
        data = sample()
        data["observed"].reverse()
        self.assertEqual(self.invoke(data, "PASS"), {
            "schema": teaching.SCHEMA, "status": "PASS", "checked": 10, "supported": 9,
            "words": 2, "groups": 1, "by_type": [1, 2, 2, 2, 1, 2]})

    def test_wrong_word_wrong_context_and_out_of_scope_feedback(self):
        for row, field, wrong in ((0, 2, 204), (1, 4, 203), (5, 1, 303),
                                  (7, 3, 402), (8, 3, 205), (9, 3, 202), (3, 2, 0)):
            data = sample()
            data["observed"][row][field] = wrong
            self.invoke(data)

    def test_no_dropped_questions_or_absent_comparison_sides(self):
        data = sample()
        data["observed"].pop()
        self.invoke(data)
        for index in (1, 5, 8):
            data = sample()
            data["counts"][data["expected"][index][1]] -= 1
            del data["expected"][index], data["observed"][index]
            self.invoke(data)
        data = sample()
        data["counts"][5] = 1
        self.invoke(data)

    def test_distinct_roles_and_identifier_domains(self):
        for wrong in (201, 0, 101, 10):
            data = sample()
            data["words"][0][1] = wrong
            for row in data["observed"]:
                if row[2] == 201:
                    row[2] = wrong
            if wrong == 201:
                data["words"][0][2] = 201
            self.invoke(data)

    def test_reject_text_ids_duplicate_keys_and_invalid_values(self):
        original = sample()
        for invalid in (b"", b"\xff", b'{"a":1,"a":2}', b"x" * (teaching.MAX_BYTES + 1),
                        [], {}, {**original, "secret": "PRIVATE"}):
            self.invoke(invalid, "INVALID")
        for field in ("observed", "expected", "words"):
            data = deepcopy(original)
            data[field].append(data[field][0])
            self.invoke(data, "INVALID")
            for value in (True, 1.0, None, "PRIVATE", -1, 2**53):
                data = deepcopy(original)
                data[field][0][1] = value
                self.invoke(data, "INVALID")
