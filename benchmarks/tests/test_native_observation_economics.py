"""Contract controls: facts, paired coverage, native channels, and receipt integrity."""
from __future__ import annotations

import base64
import copy
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.native_observation_economics import (
    CAPTURE_SCHEMA, RECIPE_SCHEMA, attempt_report, fact_results, mcp_output_texts,
    planned_attempts, recipe_sha256, report, strict_json, validate_recipe,
)
from benchmarks.harness.native_observation_history import verify_history_index
from benchmarks.harness.native_observation_transport import validate_hashmarks_calls
from benchmarks.harness.receipt import write_receipt
from benchmarks.native_observation_economics import main, readback

PIN1 = {"commit": "a" * 40, "tree": "b" * 40}
PIN2 = {"commit": "c" * 40, "tree": "d" * 40}
LAUNCHER = "e" * 64
CALL = {"argv": ["source-observation", "x.py", "--line", "2"]}


def fixture():
    return {
        "schema": RECIPE_SCHEMA, "id": "test", "source": PIN1,
        "subjects": {"baseline": PIN1, "candidate": PIN2}, "cache": "cold",
        "replicates": [1, 2], "tokenizer": {"package": "tiktoken", "version": "0.14.0", "encodings": ["o200k_base"]},
        "cases": [{"id": "lookup", "transport": "cli",
                   "arms": {"baseline": [CALL, CALL], "candidate": [CALL]},
                   "facts": [{"id": "line", "expected": 2, "baseline": {"call": 1, "pointer": "/line"},
                              "candidate": {"call": 0, "pointer": "/line"}}]}],
    }


def proc(packet, call=CALL):
    raw = canonical(packet)
    result = {"argv": ["/subject/.venv/bin/hashmarks", "--workspace", ".", "--state-dir", "/state", *call["argv"]],
              "cwd": "/workspace",
              "metrics": {"return_code": 0, "signal": None, "timed_out": False, "executable_missing": False,
                          "stdout_truncated": False, "stderr_truncated": False, "elapsed_ms": 10}}
    for stream, data in [("stdout", raw), ("stderr", b"")]:
        result[f"{stream}_b64"] = base64.b64encode(data).decode()
        result[f"{stream}_sha256"] = hashlib.sha256(data).hexdigest()
        result["metrics"][f"{stream}_bytes"] = len(data)
    return result


def population(recipe):
    bindings = {a: {**p, "executable_sha256": LAUNCHER} for a, p in recipe["subjects"].items()}
    rows = []
    for case, repeat, arm in planned_attempts(recipe):
        source = {**bindings[arm], "root": "/subject", "working_copy_clean": True}
        rows.append({"case": case, "replicate": repeat, "arm": arm, "status": "COMPLETE", "setup_ms": 1,
                     "setup": {"available": True, "observed_identity": {"version": "test", "executable_sha256": LAUNCHER, "source": source}},
                     "workspace_delta": {"added": [], "removed": [], "changed": []},
                     "processes": [proc({"line": 2}) for _ in range(2 if arm == "baseline" else 1)]})
    return {"schema": CAPTURE_SCHEMA, "recipe_sha256": recipe_sha256(recipe), "affinity": [0, 1],
            "runtime_bindings": bindings, "attempts": rows}


def count(s):
    return {"o200k_base": len(s)}


class TestNativeObservationEconomics(unittest.TestCase):
    def test_paired_facts_gate_exact_typed_value(self):
        r = fixture()
        captured = population(r)
        answer = report(r, captured, count)
        self.assertEqual([x["output_tokens_saved_percent"]["o200k_base"] for x in answer["pairs"]], [50, 50])
        self.assertEqual(answer["model_calls"], 0)
        self.assertIsNone(answer["observed_model_input_tokens"])
        self.assertFalse(answer["agent_effectiveness_established"])
        captured["attempts"][1]["processes"] = [proc({"line": "2"})]
        answer = report(r, captured, count)
        self.assertEqual(answer["attempts"][1]["status"], "FAIL")
        self.assertIsNone(answer["pairs"][0]["output_tokens_saved_percent"]["o200k_base"])
        self.assertTrue(answer["pairs"][1]["qualified"])

    def test_missing_and_failed_arms_retained(self):
        r = fixture()
        capture = population(r)
        capture["attempts"][1]["processes"] = [proc({"other": 2})]
        capture["attempts"][2]["processes"][0]["metrics"]["timed_out"] = True
        result = report(r, capture, count)
        self.assertEqual(result["attempts"][1]["facts"][0]["state"], "UNOBSERVED")
        self.assertEqual(result["attempts"][2]["status"], "INCOMPLETE")
        self.assertFalse(any(p["qualified"] for p in result["pairs"]))
        capture["attempts"].pop()
        with self.assertRaises(ValueError):
            report(r, capture, count)

    def test_bound_receipt_controls(self):
        r = fixture()
        for change in (
            lambda c: c.update(affinity=[0]),
            lambda c: c["runtime_bindings"]["baseline"].update(commit="0" * 40),
            lambda c: c["attempts"][0]["setup"].update(available=False),
            lambda c: c["attempts"][0]["workspace_delta"]["changed"].append("x.py"),
            lambda c: c["attempts"][0]["processes"][0]["argv"].__setitem__(0, "/other/hashmarks"),
            lambda c: c["attempts"][0]["processes"][0].update(stdout_sha256="0" * 64),
        ):
            with self.subTest(change=change):
                c = population(r)
                change(c)
                with self.assertRaises(ValueError):
                    report(r, c, count)

    def test_recipe_bad_population_or_locator(self):
        for change in (
            lambda r: r.update(replicates=[1, 1]),
            lambda r: r.update(replicates=[True, 2]),
            lambda r: r["subjects"].update(candidate=PIN1),
            lambda r: r["cases"][0]["facts"][0]["candidate"].update(call=1),
            lambda r: r["cases"][0]["facts"][0]["candidate"].update(pointer="/line~2"),
        ):
            r = copy.deepcopy(fixture())
            change(r)
            with self.assertRaises(ValueError):
                validate_recipe(r)
        for raw in ('{"line":2,"line":1}', '{"line":NaN}'):
            with self.assertRaises(ValueError):
                strict_json(raw)

    def test_mcp_channels_and_catalog(self):
        calls = [{"tool": "source_observation", "arguments": {"paths": ["x.py"]}}]
        def frame(id, result):
            return {"jsonrpc": "2.0", "id": id, "result": result}
        frames = [
            frame("init", {"serverInfo": {"name": "Hashmarks", "version": "x"}}),
            frame("catalog", {"tools": [{"name": "source_observation", "inputSchema": {"type": "object", "properties": {"paths": {"type": "array"}}, "required": ["paths"], "additionalProperties": False}}]}),
            frame("call-0", {"content": [{"type": "text", "text": '{"line":2}'}], "structuredContent": {"line": 2}}),
        ]
        def raw(rows):
            return b"".join(canonical(row) + b"\n" for row in rows)
        self.assertEqual(mcp_output_texts(raw(frames), calls), ['{"line":2}'])
        for bad in [frames[:-1], [*frames, frames[-1]]]:
            with self.assertRaises(ValueError):
                mcp_output_texts(raw(bad), calls)
        for change in (
            lambda rows: rows[2]["result"].update(structuredContent={"line": 3}),
            lambda rows: rows[2]["result"].update(isError=True),
            lambda rows: rows[1]["result"].update(nextCursor="more"),
            lambda rows: rows[1]["result"]["tools"][0]["inputSchema"]["properties"]["paths"].update(type="string"),
        ):
            bad = copy.deepcopy(frames)
            change(bad)
            with self.assertRaises(ValueError):
                mcp_output_texts(raw(bad), calls)

    def test_unsafe_control_overrides(self):
        for command in ["sync", "source-observation"]:
            with self.assertRaises(ValueError):
                validate_hashmarks_calls("cli", [{"argv": [command, "--state-dir=/another"]}])
        with self.assertRaises(ValueError):
            validate_hashmarks_calls("mcp", [{"tool": "post_change", "arguments": {}}])

    def test_capture_does_not_grade_or_expose_raw_traces(self):
        recipe = fixture()
        captured = population(recipe)
        captured["attempts"][0]["status"] = "INCOMPLETE"
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)
            path = directory / "recipe.json"
            path.write_bytes(canonical(recipe))
            dest = directory / "capture"
            argv = ["benchmarks.native_observation_economics", "capture",
                    "--source", str(directory / "baseline"), "--recipe", str(path), "--capture", str(dest)]
            for arm in ("baseline", "candidate"):
                (directory / arm).mkdir()
                argv.extend([f"--{arm}-source", str(directory / arm),
                             f"--{arm}-launcher-sha256", LAUNCHER])
            output = io.StringIO()
            with (patch("sys.argv", argv), patch("sys.stdout", output),
                  patch("os.sched_getaffinity", return_value={0, 1}, create=True),
                  patch("benchmarks.native_observation_economics.token_counter",
                        side_effect=AssertionError("premature tokenizer")),
                  patch("benchmarks.native_observation_economics._attempt",
                        side_effect=captured["attempts"])):
                self.assertEqual(main(), 0)
            self.assertEqual(strict_json(output.getvalue()), {
                "status": "CAPTURED", "graded": False, "attempts": 4,
                "recipe_sha256": recipe_sha256(recipe)})
            with patch("benchmarks.native_observation_economics.token_counter", return_value=count):
                graded = readback(recipe, dest)
            self.assertEqual(graded, report(recipe, captured, count))
            self.assertFalse(graded["pairs"][0]["qualified"])

    def test_readback_rejects_tamper(self):
        r = fixture()
        c = population(r)
        with tempfile.TemporaryDirectory() as temporary:
            d = Path(temporary)
            for i, row in enumerate(c["attempts"]):
                write_receipt(d / f"attempt-{i:04d}", row)
            write_receipt(d, c)
            with patch("benchmarks.native_observation_economics.token_counter", return_value=count):
                self.assertEqual(report(r, c, count), readback(r, d))
                (d / "attempt-0000" / "result.json").write_text("{}")
                with self.assertRaises(ValueError):
                    readback(r, d)

    def test_historical_pointer_verification(self):
        path = "docs/qualification/evidence/experiment/REPORT.md.txt"
        data = b"public report"
        index = {"schema": "evalshot.hashmarks-observation-history-index.v1", "source": PIN1,
                 "entries": [{"id": "experiment", "files": [{"path": path, "sha256": hashlib.sha256(data).hexdigest()}],
                              "replay_recipes": []}]}
        with patch("benchmarks.harness.native_observation_history._run_git", side_effect=[PIN1["tree"].encode(), data]):
            result = verify_history_index(index, Path("."))
            self.assertTrue(result["all_matched"])
            self.assertFalse(result["historical_measurements_regraded"])
        with patch("benchmarks.harness.native_observation_history._run_git", side_effect=[PIN1["tree"].encode(), b"changed"]):
            self.assertFalse(verify_history_index(index, Path("."))["all_matched"])
        changed = copy.deepcopy(index)
        changed["entries"][0]["files"][0]["path"] = "docs/qualification/evidence/experiment/../REPORT.md.txt"
        with patch("benchmarks.harness.native_observation_history._run_git", return_value=PIN1["tree"].encode()):
            with self.assertRaises(ValueError):
                verify_history_index(changed, Path("."))

    def test_committed_recipes(self):
        directory = Path(__file__).parents[1] / "suites/native-observation-economics"
        recipes = sorted(directory.glob("*.json"))
        self.assertGreaterEqual(len(recipes), 4)
        ids = set()
        for path in recipes:
            recipe = validate_recipe(strict_json(path.read_bytes()))
            ids.add(recipe["id"])
            for case in recipe["cases"]:
                for calls in case["arms"].values():
                    validate_hashmarks_calls(case["transport"], calls)
        index = strict_json((directory / "history/hashmarks-history-index.json").read_bytes())
        self.assertEqual(len(index["entries"]), 60)
        self.assertTrue(all(set(entry["replay_recipes"]) <= ids for entry in index["entries"]))


if __name__ == "__main__":
    unittest.main()
