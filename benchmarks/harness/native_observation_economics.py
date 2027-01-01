"""Model-free economics of predeclared native observation sequences.

This is not an agent trial, host attestation, or a provider token measure.
The evaluator counts captured native text and independently frozen facts;
only pairs whose required facts survive on both arms receive savings.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Callable

from benchmarks.harness.host_input_attestation import canonical
from benchmarks.harness.native_mcp_bridge_contract import (
    _valid_tool_schema, _validate_call_input,
)
from scripts.agent_economics.bounded_process import ProcessResult

RECIPE_SCHEMA = "evalshot.native-observation-economics.v1"
CAPTURE_SCHEMA = "evalshot.native-observation-capture.v1"
REPORT_SCHEMA = "evalshot.native-observation-report.v1"
ARMS = ("baseline", "candidate")
MAX_CALLS = 16
MAX_CASES = 32
MAX_PAYLOAD = 16_000_000


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("duplicate JSON key")
    return value


def strict_json(raw: bytes | str) -> Any:
    value = json.loads(raw, object_pairs_hook=_unique)
    canonical(value)  # Reject nonfinite numeric and invalid Unicode values.
    return value


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fields(value: object, fields: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f"invalid {label} fields")
    return value


def _label(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}", value))


def _pin(value: object) -> None:
    pin = _fields(value, {"commit", "tree"}, "Git pin")
    if any(not isinstance(pin[k], str) or not re.fullmatch(r"[a-f0-9]{40}", pin[k]) for k in pin):
        raise ValueError("invalid Git commit/tree pin")


def _call(value: object, transport: str) -> None:
    if transport == "cli":
        row = _fields(value, {"argv"}, "CLI call")
        argv = row["argv"]
        if (not isinstance(argv, list) or not 1 <= len(argv) <= 64
                or any(not isinstance(x, str) or not x or "\x00" in x or len(x) > 4096 for x in argv)):
            raise ValueError("invalid CLI argv")
    else:
        row = _fields(value, {"tool", "arguments"}, "MCP call")
        if not _label(row["tool"]) or not isinstance(row["arguments"], dict) or len(canonical(row["arguments"])) > 16_384:
            raise ValueError("invalid MCP call")


def _locator(value: object, calls: Sequence[object]) -> None:
    row = _fields(value, {"call", "pointer"}, "fact locator")
    if (type(row["call"]) is not int or not 0 <= row["call"] < len(calls)
            or not isinstance(row["pointer"], str)
            or len(row["pointer"]) > 2048
            or row["pointer"] and not row["pointer"].startswith("/")
            or re.search(r"~(?![01])", row["pointer"])):
        raise ValueError("invalid fact locator")


def validate_recipe(value: object) -> dict[str, Any]:
    recipe = _fields(value, {"schema", "id", "source", "subjects", "cache", "replicates", "tokenizer", "cases"}, "recipe")
    if recipe["schema"] != RECIPE_SCHEMA or not _label(recipe["id"]) or recipe["cache"] not in ("cold", "warm"):
        raise ValueError("invalid recipe identity or cache")
    _pin(recipe["source"])
    subjects = _fields(recipe["subjects"], set(ARMS), "subjects")
    for pin in subjects.values():
        _pin(pin)
    if any(subjects["baseline"][key] == subjects["candidate"][key] for key in ("commit", "tree")):
        raise ValueError("comparison requires distinct subject commits and trees")
    repeats = recipe["replicates"]
    if (not isinstance(repeats, list) or not 2 <= len(repeats) <= 10 or len(repeats) % 2
            or any(type(x) is not int or x < 0 for x in repeats) or len(set(repeats)) != len(repeats)):
        raise ValueError("require 2–10 distinct even-count replicate IDs")
    tokenizer = _fields(recipe["tokenizer"], {"package", "version", "encodings"}, "tokenizer")
    encodings = tokenizer["encodings"]
    if (tokenizer["package"] != "tiktoken" or not _label(tokenizer["version"])
            or not isinstance(encodings, list) or not 1 <= len(encodings) <= 2
            or any(x not in ("o200k_base", "cl100k_base") for x in encodings)
            or len(set(encodings)) != len(encodings)):
        raise ValueError("invalid tokenizer contract")
    cases = recipe["cases"]
    if not isinstance(cases, list) or not 1 <= len(cases) <= MAX_CASES:
        raise ValueError("invalid case count")
    ids = set()
    for raw_case in cases:
        case = _fields(raw_case, {"id", "transport", "arms", "facts"}, "case")
        if not _label(case["id"]) or case["id"] in ids or case["transport"] not in ("cli", "mcp"):
            raise ValueError("invalid or duplicate case ID/transport")
        ids.add(case["id"])
        arms = _fields(case["arms"], set(ARMS), "arms")
        for calls in arms.values():
            if not isinstance(calls, list) or not 1 <= len(calls) <= MAX_CALLS:
                raise ValueError("invalid observation sequence length")
            for call in calls:
                _call(call, case["transport"])
        facts = case["facts"]
        if not isinstance(facts, list) or not 1 <= len(facts) <= 128:
            raise ValueError("invalid independent fact count")
        names = set()
        for raw_fact in facts:
            fact = _fields(raw_fact, {"id", "expected", *ARMS}, "fact")
            if not _label(fact["id"]) or fact["id"] in names:
                raise ValueError("invalid or duplicate fact ID")
            names.add(fact["id"])
            canonical(fact["expected"])
            for arm in ARMS:
                _locator(fact[arm], arms[arm])
    canonical(recipe)
    return recipe


def recipe_sha256(recipe: Mapping[str, Any]) -> str:
    return _sha(canonical(recipe))


def planned_attempts(recipe: Mapping[str, Any]) -> list[tuple[str, int, str]]:
    return [
        (case["id"], repeat, arm)
        for case in recipe["cases"]
        for index, repeat in enumerate(recipe["replicates"])
        for arm in (ARMS if index % 2 == 0 else ARMS[::-1])
    ]


def _pointer(value: Any, pointer: str) -> Any:
    if pointer == "":
        return value
    for part in pointer[1:].split("/"):
        key = part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict):
            value = value[key]
        elif isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]*", key):
            value = value[int(key)]
        else:
            raise KeyError(pointer)
    return value


def fact_results(case: Mapping[str, Any], arm: str, packets: Sequence[Any]) -> list[dict[str, Any]]:
    results = []
    for fact in case["facts"]:
        location = fact[arm]
        try:
            actual = _pointer(packets[location["call"]], location["pointer"])
            matched = canonical(actual) == canonical(fact["expected"])
            results.append({"id": fact["id"], "matched": matched, "state": "MATCH" if matched else "MISMATCH"})
        except (IndexError, KeyError, TypeError, ValueError):
            results.append({"id": fact["id"], "matched": False, "state": "UNOBSERVED"})
    return results


def process_capture(result: ProcessResult) -> dict[str, Any]:
    return {
        "argv": list(result.argv),
        "cwd": result.cwd,
        "metrics": result.metrics(),
        "stdout_b64": base64.b64encode(result.stdout).decode("ascii"),
        "stderr_b64": base64.b64encode(result.stderr).decode("ascii"),
        "stdout_sha256": _sha(result.stdout),
        "stderr_sha256": _sha(result.stderr),
    }


def _captured_bytes(process: Mapping[str, Any], stream: str) -> bytes:
    encoded = process[f"{stream}_b64"]
    if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_PAYLOAD + 2) // 3):
        raise ValueError("oversized or invalid encoded capture")
    raw = base64.b64decode(encoded, validate=True)
    if len(raw) > MAX_PAYLOAD or _sha(raw) != process[f"{stream}_sha256"] or len(raw) != process["metrics"][f"{stream}_bytes"]:
        raise ValueError("capture payload digest/length mismatch")
    return raw


def _healthy(process: Mapping[str, Any]) -> bool:
    m = process["metrics"]
    return (type(m.get("return_code")) is int and m["return_code"] == 0 and m.get("signal") is None
            and all(m.get(flag) is False for flag in (
                "timed_out", "executable_missing", "stdout_truncated", "stderr_truncated"
            )))


def mcp_frames(raw: bytes, *, complete: bool) -> dict[str, dict[str, Any]]:
    if complete and raw and not raw.endswith(b"\n"):
        raise ValueError("incomplete MCP frame")
    content = raw if complete else raw[:raw.rfind(b"\n") + 1]
    result = {}
    for line in content.splitlines():
        if not line.strip():
            continue
        frame = strict_json(line)
        if not isinstance(frame, dict) or frame.get("jsonrpc") != "2.0":
            raise ValueError("invalid MCP frame")
        if "id" not in frame and isinstance(frame.get("method"), str):
            continue
        identity = frame.get("id")
        if not isinstance(identity, str) or identity in result or ("result" in frame) == ("error" in frame):
            raise ValueError("invalid or duplicate MCP response")
        result[identity] = frame
    return result


def validate_mcp_catalog(frames: Mapping[str, Any], calls: Sequence[Mapping[str, Any]]) -> None:
    init = frames["init"].get("result")
    info = init.get("serverInfo") if isinstance(init, dict) else None
    if not isinstance(info, dict) or info.get("name") != "Hashmarks" or not isinstance(info.get("version"), str) or not info["version"]:
        raise ValueError("native server identity unavailable")
    catalog = frames["catalog"].get("result")
    tools = catalog.get("tools") if isinstance(catalog, dict) else None
    if not isinstance(tools, list) or catalog.get("nextCursor") is not None or not tools or len(tools) > 128 or any(not _valid_tool_schema(t) for t in tools):
        raise ValueError("invalid native tool catalog")
    by_name = {tool["name"]: tool for tool in tools}
    if len(by_name) != len(tools):
        raise ValueError("duplicate native tools")
    for call in calls:
        _validate_call_input(by_name[call["tool"]], call["arguments"])


def mcp_output_texts(raw: bytes, calls: Sequence[Mapping[str, Any]]) -> list[str]:
    frames = mcp_frames(raw, complete=True)
    expected = {"init", "catalog", *(f"call-{i}" for i in range(len(calls)))}
    if set(frames) != expected:
        raise ValueError("incomplete or unexpected native MCP response population")
    validate_mcp_catalog(frames, calls)
    texts = []
    for i in range(len(calls)):
        reply = frames[f"call-{i}"].get("result")
        if (not isinstance(reply, dict) or reply.get("isError", False) is not False):
            raise ValueError("native MCP call unavailable")
        content = reply.get("content")
        if not isinstance(content, list) or len(content) != 1 or not isinstance(content[0], dict) or content[0].get("type") != "text" or not isinstance(content[0].get("text"), str):
            raise ValueError("native MCP text channel unavailable")
        text = content[0]["text"]
        parsed = strict_json(text)
        if "structuredContent" in reply and canonical(reply["structuredContent"]) != canonical(parsed):
            raise ValueError("native MCP text/structured content mismatch")
        texts.append(text)
    return texts


def measured_texts(case: Mapping[str, Any], arm: str, processes: Sequence[Mapping[str, Any]]) -> list[str]:
    calls = case["arms"][arm]
    expected_count = len(calls) if case["transport"] == "cli" else 1
    if len(processes) != expected_count:
        raise ValueError("incomplete native process population")
    outputs = []
    for index, process in enumerate(processes):
        argv = process.get("argv")
        expected = calls[index]["argv"] if case["transport"] == "cli" else ["mcp"]
        if not isinstance(argv, list) or argv[1:4] != ["--workspace", ".", "--state-dir"] or argv[5:] != expected:
            raise ValueError("native invocation differs from planned operation")
        raw = _captured_bytes(process, "stdout")
        _captured_bytes(process, "stderr")
        if not _healthy(process):
            raise ValueError("native process failed or exceeded bounds")
        outputs.append(raw)
    if case["transport"] == "mcp":
        return mcp_output_texts(outputs[0], calls)
    return [raw.decode("utf-8") for raw in outputs]


def token_counter(recipe: Mapping[str, Any]) -> Callable[[str], dict[str, int]]:
    import importlib.metadata
    import tiktoken

    specification = recipe["tokenizer"]
    if importlib.metadata.version("tiktoken") != specification["version"]:
        raise ValueError("installed tokenizer version differs from frozen recipe")
    encoders = {name: tiktoken.get_encoding(name) for name in specification["encodings"]}
    return lambda text: {name: len(encoder.encode_ordinary(text)) for name, encoder in encoders.items()}


def _sum_tokens(texts: Sequence[str], count: Callable[[str], dict[str, int]]) -> dict[str, int]:
    tokens: dict[str, int] = {}
    for text in texts:
        for name, value in count(text).items():
            tokens[name] = tokens.get(name, 0) + value
    return tokens


def attempt_report(case: Mapping[str, Any], arm: str, attempt: Mapping[str, Any], count: Callable[[str], dict[str, int]]) -> dict[str, Any]:
    row = {"case": case["id"], "arm": arm, "replicate": attempt["replicate"], "status": attempt["status"], "facts": None,
           "observations": None, "output_text_bytes": None, "output_tokens_estimate": None,
           "setup_ms": attempt["setup_ms"], "elapsed_ms": None,
           "request_descriptor_tokens_estimate": None, "structured_tokens_estimate": None,
           "catalog_tokens_estimate": None, "native_stdout_bytes": None}
    # Integrity-check even unsuccessful retained captures; never drop failed arms.
    for process in attempt["processes"]:
        _captured_bytes(process, "stdout")
        _captured_bytes(process, "stderr")
    if attempt["status"] not in ("COMPLETE", "INCOMPLETE", "CONTAMINATED"):
        raise ValueError("invalid native attempt status")
    if attempt["status"] != "COMPLETE":
        return row
    try:
        texts = measured_texts(case, arm, attempt["processes"])
        packets = [strict_json(text) for text in texts]
    except (ValueError, KeyError, IndexError, UnicodeError, TypeError):
        return {**row, "status": "INCOMPLETE"}
    facts = fact_results(case, arm, packets)
    tokens = _sum_tokens(texts, count)
    calls = case["arms"][arm]
    request_tokens = _sum_tokens([canonical(call).decode("utf-8") for call in calls], count)
    structured = catalog = None
    if case["transport"] == "mcp":
        frames = mcp_frames(_captured_bytes(attempt["processes"][0], "stdout"), complete=True)
        catalog = count(canonical(frames["catalog"]["result"]).decode("utf-8"))
        results = [frames[f"call-{i}"]["result"] for i in range(len(calls))]
        if all("structuredContent" in result for result in results):
            structured = _sum_tokens([canonical(result["structuredContent"]).decode("utf-8") for result in results], count)
    return {**row, "status": "PASS" if all(f["matched"] for f in facts) else "FAIL",
            "facts": facts, "observations": len(texts), "output_text_bytes": sum(len(t.encode("utf-8")) for t in texts),
            "output_tokens_estimate": tokens,
            "request_descriptor_tokens_estimate": request_tokens,
            "catalog_tokens_estimate": catalog,
            "structured_tokens_estimate": structured,
            "native_stdout_bytes": sum(p["metrics"]["stdout_bytes"] for p in attempt["processes"]),
            "elapsed_ms": sum(p["metrics"]["elapsed_ms"] for p in attempt["processes"])}


def report(recipe: dict[str, Any], capture: dict[str, Any], count: Callable[[str], dict[str, int]]) -> dict[str, Any]:
    validate_recipe(recipe)
    if capture.get("schema") != CAPTURE_SCHEMA or capture.get("recipe_sha256") != recipe_sha256(recipe):
        raise ValueError("capture belongs to a different recipe")
    attempts = capture.get("attempts")
    if not isinstance(attempts, list) or [(a["case"], a["replicate"], a["arm"]) for a in attempts] != planned_attempts(recipe):
        raise ValueError("capture population/order differs from frozen recipe")
    affinity = capture.get("affinity")
    if not isinstance(affinity, list) or len(affinity) != 2 or any(type(cpu) is not int or cpu < 0 for cpu in affinity) or len(set(affinity)) != 2:
        raise ValueError("unqualified CPU affinity")
    bindings = _fields(capture.get("runtime_bindings"), set(ARMS), "runtime bindings")
    for arm, raw in bindings.items():
        binding = _fields(raw, {"commit", "tree", "executable_sha256"}, "runtime binding")
        if any(binding[key] != recipe["subjects"][arm][key] for key in ("commit", "tree")) or not re.fullmatch(r"[a-f0-9]{64}", str(binding["executable_sha256"])):
            raise ValueError("runtime binding differs from frozen subject")
    for attempt in attempts:
        if attempt["status"] == "COMPLETE":
            setup = attempt.get("setup", {})
            observed = setup.get("observed_identity", {})
            source = observed.get("source", {})
            binding = bindings[attempt["arm"]]
            delta = attempt.get("workspace_delta")
            if (setup.get("available") is not True or not observed.get("version")
                    or observed.get("executable_sha256") != binding["executable_sha256"]
                    or not isinstance(source, dict) or any(source.get(key) != binding[key] for key in ("commit", "tree", "executable_sha256"))
                    or source.get("working_copy_clean") is not True
                    or delta != {"added": [], "removed": [], "changed": []}
                    or ("sync" in setup) != (recipe["cache"] == "warm")):
                raise ValueError("complete attempt lacks bound preparation/workspace evidence")
            root = source.get("root")
            if not isinstance(root, str) or any(
                not isinstance(p.get("argv"), list) or not p["argv"] or p["argv"][0] != root + "/.venv/bin/hashmarks"
                for p in attempt["processes"]
            ):
                raise ValueError("native process launcher differs from prepared binding")
    cases = {case["id"]: case for case in recipe["cases"]}
    rows = [attempt_report(cases[a["case"]], a["arm"], a, count) for a in attempts]
    by_key = {(r["case"], r["replicate"], r["arm"]): r for r in rows}
    pairs = []
    for case in recipe["cases"]:
        for repeat in recipe["replicates"]:
            old, new = (by_key[case["id"], repeat, arm] for arm in ARMS)
            qualified = old["status"] == new["status"] == "PASS"
            savings = {}
            for name in recipe["tokenizer"]["encodings"]:
                baseline = (old["output_tokens_estimate"] or {}).get(name)
                candidate = (new["output_tokens_estimate"] or {}).get(name)
                savings[name] = (round(100 * (baseline - candidate) / baseline, 2)
                                 if qualified and baseline and candidate is not None else None)
            pairs.append({"case": case["id"], "replicate": repeat, "qualified": qualified,
                          "observations_before": old["observations"], "observations_after": new["observations"],
                          "output_tokens_saved_percent": savings})
    return {"schema": REPORT_SCHEMA, "recipe_sha256": recipe_sha256(recipe),
            "evidence_scope": "actual-local-controller-observations-not-agent-trials",
            "model_calls": 0, "observed_model_input_tokens": None, "observed_model_output_tokens": None,
            "agent_effectiveness_established": False, "attempts": rows, "pairs": pairs}
