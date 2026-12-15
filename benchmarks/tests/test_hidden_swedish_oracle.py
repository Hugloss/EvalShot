"""Synthetic controls for private Swedish payload validation and grading."""

import json
import unittest

from benchmarks.harness.identity import canonical_json as encode
from benchmarks.swedish_language import hidden_oracle as oracle


def choice(track="syntax", gold="a", **extra):
    row = {"text": "Den röda boken låg på bordet.", "options": ["En bok.", "En stol."], **extra}
    return (track, {"original": encode(row), "swapped": encode({**row, "options": row["options"][::-1]})},
            encode({"choice_id": gold}), encode({"kind": "choice"}))


def boundary(refs=None, *, stratum="compound", word="ålbur"):
    return ("compounds", {"original": encode({"word": word})},
            encode({"references": [[[2, 3]]] if refs is None else refs}),
            encode({"kind": "boundary", "stratum": stratum}))


def paired(kind, items, answers):
    track = {"compound_meaning": "compounds", "figurative": "figurative", "synonym": "synonyms"}[kind]
    return (track, {"original": encode({"items": items}), "swapped": encode({"items": items[::-1]})},
            encode({"answers": answers}), encode({"kind": kind}))


def figure():
    return [
        {"text": "Hon höll trots allt masken.", "focus": ["höll", "masken"]},
        {"text": "Hon höll masken i handen.", "focus": ["höll", "masken"]},
    ]


class HiddenOracleTests(unittest.TestCase):
    def reject(self, case):
        with self.assertRaisesRegex(ValueError, "^invalid SVTEST001 case$"):
            oracle.validate_case(*case)
        with self.assertRaisesRegex(ValueError, "^invalid SVTEST001 case$"):
            oracle.grade(*case, "original", "a")

    def ungradeable(self, case, answer):
        result = oracle.grade(*case, "original", answer)
        self.assertTrue(result["valid"])
        self.assertFalse(result["passed"])
        self.assertFalse(result["semantic_gradeable"])
        self.assertFalse(result["format_compliant"])
        self.assertIsNone(result["semantic_success"])
        self.assertIsNone(result["normalized_actual"])
        self.assertEqual(result["semantic_status"], "UNSCORABLE")
        self.assertEqual(result["metrics"], {})
        self.assertNotIn("PRIVATE_CANARY", json.dumps(result))

    def test_choice_preserves_presented_decision_and_handles_both_orders(self):
        for track in ("syntax", "logic", "reading", "reference", "pragmatics"):
            case = choice(track)
            self.assertEqual(oracle.validate_case(*case), "choice")
            for arm, expected in (("original", "a"), ("swapped", "b")):
                for answer in ("a", "b", "null"):
                    result = oracle.grade(*case, arm, f" {answer}\n")
                    self.assertIs(result["passed"], expected == answer)
                    normalized = result["normalized_actual"]
                    self.assertEqual(normalized, {"choice_id": None if answer == "null" else answer})
                    self.assertEqual(oracle.axis_outcomes("choice", case[2], normalized, arm),
                                     {"choice": [expected == answer]})
                    self.assertNotIn("expected", result)

    def test_ambiguity_is_distinct_from_ungradeable_or_unsafe(self):
        case = choice(gold=None)
        self.assertTrue(oracle.grade(*case, "swapped", "null")["passed"])
        risk = oracle.grade(*case, "swapped", "a")["metrics"]["choice"]
        self.assertEqual((risk["unsafe_guesses"], risk["covered"], risk["ambiguous"]), (1, 0, 1))
        for bad in ("A", '"null"', "", "a b", "PRIVATE_CANARY", None, " " * 65_536 + "a",
                    "å" * 40_000, "\ud800"):
            self.ungradeable(case, bad)

    def test_repeated_focus_and_missing_word(self):
        case = choice(text="Bil och bil.", focus="bil", occurrence=1)
        self.assertEqual(oracle.validate_case(*case), "choice")
        for change in ({"focus": "bil", "occurrence": 2}, {"focus": "il", "occurrence": 0},
                       {"focus": "bil", "occurrence": False}, {"focus": "bil"},
                       {"options": ["Bil", "bil"]}, {"options": ["a", "b", "c"]}):
            self.reject(choice(text="Bil och bil.", **change))

    def test_swapped_drift_and_hidden_side_channels_are_rejected(self):
        track, inputs, key, rule = choice()
        for updated in (
            {"original": inputs["original"]},
            {**inputs, "swapped": inputs["original"]},
            {**inputs, "swapped": inputs["swapped"].replace(b"bok", b"bil")},
            {**inputs, "extra": b"PRIVATE_CANARY"},
            {**inputs, "swapped": encode({"gold": "PRIVATE_CANARY"})},
        ):
            self.reject((track, updated, key, rule))
        self.reject(choice(answer="PRIVATE_CANARY"))
        self.reject(choice("compounds"))
        self.reject(choice("unsupported"))
        self.reject(choice(gold=True))
        self.reject((track, inputs, key, encode({"kind": "choice", "override": "PRIVATE_CANARY"})))
        with self.assertRaises(ValueError):
            oracle.grade(track, inputs, key, rule, "other", "a")

    def test_exact_byte_encoding_bounds_and_unicode(self):
        track, inputs, key, rule = choice()
        for value in (b'{"choice_id":"a","choice_id":"a"}\n', b'{"choice_id":NaN}\n',
                      key[:-1], key + b"\n", b" " + key, key.decode(), b"\xff", b"[" * 1500,
                      encode({"choice_id": "a", "private": "PRIVATE_CANARY"}), b"x" * 65_537):
            self.reject((track, inputs, value, rule))
        self.reject((track, inputs, key, rule + b"x" * 1024))
        self.reject(choice(text="a\u030a"))
        self.reject(choice(text="bok\u200b"))
        self.reject(choice(text="a" * 24_001))
        self.reject(choice(text="TEXT\nPRIVATE_CANARY"))
        self.reject((track, {**inputs, "original": b"x" * 131_073}, key, rule))

    def test_stems_require_explicit_empty_analysis(self):
        case = boundary([[]], stratum="stem", word="räv")
        for response, predicted, exact, abstain in (
            ('{"gaps":[]}', 0, 1, 0), ("null", 0, 0, 1), ('{"gaps":[[2,3]]}', 1, 0, 0),
        ):
            result = oracle.grade(*case, "original", response)
            self.assertEqual(result["passed"], bool(exact))
            counts = result["metrics"]["boundary"]
            self.assertEqual((counts["predicted_gaps"], counts["exact_words"], counts["abstentions"]),
                             (predicted, exact, abstain))
            self.assertIsNone(counts["recall"])
            self.assertEqual(counts["f1"], 0 if predicted else None)
        with self.assertRaises(ValueError):
            oracle.grade(*case, "swapped", "null")

    def test_gap_alternatives_cannot_be_combined(self):
        case = boundary([[[1, 2]], [[2, 3]]])
        self.assertEqual(oracle.validate_case(*case), "boundary")
        self.assertTrue(oracle.grade(*case, "original", '{"gaps":[[2,3]]}')["passed"])
        result = oracle.grade(*case, "original", '{"gaps":[[1,2],[2,3]]}')
        self.assertFalse(result["passed"])
        self.assertAlmostEqual(result["metrics"]["boundary"]["f1"], 2 / 3)
        unequal = boundary([[[2, 3], [3, 4]], [[1, 2]]])
        self.assertEqual(oracle.grade(*unequal, "original", "null")
                         ["metrics"]["boundary"]["reference_gaps"], 2)
        case = boundary([[[1, 1]]], stratum="derivation", word="otur")
        self.assertEqual(oracle.grade(*case, "original", '{"gaps":[]}')["metrics"]["boundary"]["f1"], 0)

    def test_invalid_gold_and_invalid_answer_have_different_consequences(self):
        for bad in ([[1, 1]], [[2, 2]], [[0, 0]], [[5, 6]], [[2, 3], [2, 3]],
                    [[3, 4], [2, 3]], [[1, 2], [2, 2]], [[True, 2]], [[2, 3.0]], None):
            self.reject(boundary([bad]))
            self.ungradeable(boundary(), json.dumps({"gaps": bad}))
        for case in (boundary([]), boundary([[]]), boundary([[[2, 3]], [[2, 3]]]),
                     boundary(stratum="stem"), boundary(word="två ord"), boundary(stratum="unknown")):
            self.reject(case)
        self.ungradeable(boundary(), '{"gaps":[],"gaps":[]}')
        self.ungradeable(boundary(), '{"gaps":[],"gold":"PRIVATE_CANARY"}')

    def test_discontinuous_idiom_and_false_figurative_rates(self):
        case = paired("figurative", figure(), [True, False])
        result = oracle.grade(*case, "swapped", '{"answers":[false,true]}')
        self.assertTrue(result["passed"])
        self.assertEqual(result["normalized_actual"], {"answers": [True, False]})
        errors = oracle.grade(*case, "swapped", '{"answers":[true,null]}')["metrics"]["figurative"]
        self.assertEqual((errors["misses"], errors["false_positives"], errors["covered"]), (1, 1, 1))
        self.assertNotIn("masken", json.dumps(result, ensure_ascii=False))

    def test_context_structure_and_order(self):
        for fields in ({"focus": ["höll", "höll"]}, {"focus": ["masken", "höll"]},
                       {"focus": ["mask"]}, {"focus": []}, {"probe": "unused"},
                       {"private": "PRIVATE_CANARY"}):
            items = figure()
            items[0].update(fields)
            self.reject(paired("figurative", items, [True, False]))
        self.reject(paired("figurative", figure()[:1], [True]))
        self.reject(paired("figurative", figure()[:1] * 2, [True, True]))
        self.reject(paired("figurative", figure(), [True, 0]))
        track, inputs, key, rule = paired("figurative", figure(), [True, False])
        inputs["swapped"] = inputs["original"]
        self.reject((track, inputs, key, rule))
        self.reject(paired("compound_meaning", figure(), [True, False]))
        case = paired("figurative", figure(), [True, False])
        for bad in ('{"answers":[1,false]}', '{"answers":[true]}', '{"answers":[true,null,null]}',
                    '{"answers":[true,null],"passed":true}', '{"answers":[true,NaN]}', "null"):
            self.ungradeable(case, bad)

    def test_compound_claim_reversal(self):
        items = [{"text": t, "focus": ["matsal"], "probe": "En plats för måltider."}
                 for t in ("Det var en matsal.", "Skolans matsal var stängd.")]
        case = paired("compound_meaning", items, [True, True])
        self.assertFalse(oracle.grade(*case, "swapped", '{"answers":[false,true]}')["passed"])
        result = oracle.grade(*case, "original", '{"answers":[true,true]}')
        self.assertEqual(result["metrics"]["compound_meaning"]["true_positives"], 2)

    def test_separate_synonym_axes_and_ambiguous_decisions(self):
        items = [
            {"text": "Katja öppnade dörren.", "focus": ["öppnade"], "probe": "öppna"},
            {"text": "Den är stor.", "focus": ["stor"], "probe": "betydande"},
        ]
        gold = [{"equivalent": True, "grammatical": False},
                {"equivalent": None, "grammatical": True}]
        case = paired("synonym", items, gold)
        answer = {"answers": [{**gold[1], "equivalent": True}, gold[0]]}
        result = oracle.grade(*case, "swapped", json.dumps(answer))
        self.assertFalse(result["passed"])
        self.assertEqual(result["metrics"]["equivalent"]["unsafe_guesses"], 1)
        self.assertEqual(result["metrics"]["grammatical"]["correct"], 2)
        self.assertEqual(oracle.axis_outcomes("synonym", case[2], result["normalized_actual"], "swapped"),
                         {"equivalent": [True, False], "grammatical": [True, True]})
        self.ungradeable(case, json.dumps({"answers": [gold[0], None]}))
        self.ungradeable(case, json.dumps({"answers": [gold[0], {**gold[1], "grammatical": 1}]}))
        self.reject(paired("synonym", items, [{"equivalent": False}, gold[1]]))

    def test_fixed_instructions_reject_unknown_kind(self):
        texts = {oracle.instruction(kind) for kind in
                 ("boundary", "choice", "compound_meaning", "figurative", "synonym")}
        self.assertEqual(len(texts), 5)
        with self.assertRaises(ValueError):
            oracle.instruction("PRIVATE_CANARY")

    def test_outcome_vectors_reject_wrong_arity_or_decision_types(self):
        key = encode({"answers": [True, False]})
        for malformed in ({"answers": []}, {"answers": [1, False]}, {"answers": [True, False, None]}):
            with self.assertRaises(ValueError):
                oracle.axis_outcomes("compound_meaning", key, malformed, "original")
        for kind, arm in (("other", "original"), ("figurative", "other"), ("boundary", "swapped")):
            with self.assertRaises(ValueError):
                oracle.axis_outcomes(kind, key, {"answers": [True, False]}, arm)
