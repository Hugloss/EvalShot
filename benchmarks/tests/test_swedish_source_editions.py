"""Edition-specific handoff checks using synthetic references only."""

import hashlib
import json
import unittest

from benchmarks.linguistic_meaning import readiness


class SwedishSourceEditionTests(unittest.TestCase):
    def test_exact_view_pairs_start_blocked_for_each_use(self):
        editions = {
            "coderoomor-v.01": (
                "CodeRoomor_v01_lemgramView.csv",
                "CodeRoomor_v01_morphemeView.csv",
            ),
            "swefn-2.0": ("swefn-2-0.json.zip", "swefn-2-0.tsv.zip"),
        }
        self.assertEqual(readiness.VIEWS, editions)
        for source, files in editions.items():
            for use in readiness.USES:
                with self.subTest(source=source, use=use):
                    provider = "c" * 64 if use == "provider-disclosure" else None
                    form = readiness.template(source, use, provider)
                    self.assertEqual(form["acquisition"]["files"], dict.fromkeys(files))
                    self.assertEqual(form["rights"]["decision"], "unknown")
                    form["index"].update(commit="a" * 40, selection_sha256="b" * 64)
                    raw = json.dumps(form).encode()
                    scope = {
                        "source": source,
                        "use": use,
                        "provider_sha256": provider,
                        "expected_sha256": hashlib.sha256(raw).hexdigest(),
                    }
                    result = readiness.check(raw, **scope)
                    self.assertEqual(result["status"], "BLOCKED")
                    self.assertFalse(result["source_admitted"])
                    self.assertEqual(
                        {row["owner"] for row in result["blockers"]},
                        {"data-index", "data-acquisition"},
                    )
                    other = next(k for k in editions if k != source)
                    with self.assertRaises(ValueError):
                        readiness.check(raw, **{**scope, "source": other})
