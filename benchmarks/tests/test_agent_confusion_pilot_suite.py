from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from benchmarks.harness.subject_exposure import (
    validate_subject_exposure_admission_contract,
)
from benchmarks.harness.suite import load_suite

BASE = Path(__file__).resolve().parents[1] / "suites/repository-intelligence"
PILOT = BASE / "agent-confusion-pilot-v1"

SELECTED = [
    ("behavioral-v4", "freshness-00"),
    ("behavioral-v4", "declarations-00"),
    ("behavioral-v4", "verification-00"),
    ("behavioral-v4", "change_impact-00"),
    ("behavioral-v4", "negative_bounds-00"),
    ("multidomain-v2", "code_owners-02"),
]
COMMAND_CASES = [name for _, name in SELECTED if name != "code_owners-02"]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AgentConfusionPilotSuiteTests(unittest.TestCase):
    def test_suite_loads_with_six_tasks_and_twelve_draft_trials(self) -> None:
        suite = load_suite(PILOT)
        self.assertEqual(sorted(suite.tasks), sorted(name for _, name in SELECTED))
        conditions = suite.experiment["conditions"]
        self.assertEqual(
            [c["id"] for c in conditions],
            ["none-opencode-native", "hashmarks-opencode-native"],
        )
        self.assertEqual(sum(c["trials"] for c in conditions) * len(suite.tasks), 12)
        self.assertEqual(suite.experiment["version"], 4)
        rows = suite.trial_definitions()
        self.assertEqual(
            [(r["task_id"], r["condition_id"]) for r in rows],
            [
                (task, f"{arm}-opencode-native")
                for i, task in enumerate(suite.experiment["tasks"])
                for arm in (("hashmarks", "none") if i % 2 else ("none", "hashmarks"))
            ],
        )
        self.assertEqual(
            validate_subject_exposure_admission_contract(
                suite=suite, expected_rows=rows
            ),
            [{"subject_id": "hashmarks", "required_tool": "hashmarks_task_evidence"}],
        )
        self.assertNotIn(
            "diagnostic_required_tool", suite.agents["opencode-native"]["configuration"]
        )

    def test_revised_tasks_preserve_source_and_fixture_pins(self) -> None:
        provenance = json.loads((PILOT / "provenance.json").read_text())
        pins = {item["id"]: item for item in provenance["tasks"]}
        for source_suite, name in SELECTED:
            source = BASE / source_suite / "tasks" / f"{name}.json"
            current = PILOT / "tasks" / f"{name}.json"
            self.assertEqual(_sha(source), pins[name]["source_sha256"])
            self.assertEqual(_sha(current), pins[name]["sha256"])
            task = json.loads(current.read_text())
            original = json.loads(source.read_text())
            original["version"] = 2
            original["repository"]["history"] = "commit-only"
            if original["mode"] == "edit":
                original["oracle"]["identity"]["version"] = "2"
                self.assertNotEqual(original.pop("prompt"), task.pop("prompt"))
            self.assertEqual(task, original)
            self.assertEqual(task["oracle"]["identity"], pins[name]["oracle_identity"])
            if task.get("mutation"):
                artifact = task["mutation"]["artifact"]
                self.assertEqual(
                    _sha(BASE / source_suite / artifact), _sha(PILOT / artifact), name
                )
                self.assertEqual(
                    _sha(PILOT / artifact), task["mutation"]["sha256"], name
                )
            for fixture in task.get("fixtures", []):
                self.assertEqual(
                    _sha(BASE / source_suite / fixture["artifact"]),
                    _sha(PILOT / fixture["artifact"]),
                    name,
                )

    def test_cases_json_entries_are_verbatim_from_sources(self) -> None:
        pilot_cases = json.loads((PILOT / "cases.json").read_text())["cases"]
        headroom = json.loads((BASE / "headroom-v2/cases.json").read_text())["cases"]
        behavioral = json.loads((BASE / "behavioral-v4/cases.json").read_text())[
            "cases"
        ]
        for name in COMMAND_CASES:
            source = (
                behavioral[name] if name == "negative_bounds-00" else headroom[name]
            )
            if source["file_checks"]:
                self.assertEqual(
                    [x["path"] for x in pilot_cases[name]["file_checks"]],
                    [x["path"] for x in source["file_checks"]],
                )
                source.pop("file_checks")
                pilot_cases[name].pop("file_checks")
            self.assertEqual(pilot_cases[name], source, name)
        self.assertEqual(sorted(pilot_cases), sorted(COMMAND_CASES))

    def test_provenance_marks_draft_unapproved(self) -> None:
        provenance = json.loads((PILOT / "provenance.json").read_text())
        self.assertFalse(provenance["frozen"])
        self.assertEqual(provenance["status"], "draft-unapproved")
        self.assertEqual(provenance["admission"], "pending")
        self.assertEqual(len(provenance["tasks"]), 6)

    def test_oracle_health_passes_for_command_cases(self) -> None:
        for name in COMMAND_CASES:
            result = subprocess.run(
                [sys.executable, str(PILOT / "oracle.py"), "health", name],
                check=False,
                timeout=10,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, f"{name}: {result.stderr}")

    def test_oracle_rejects_wrong_and_missing_answers(self) -> None:
        oracle = _load_module("pilot_oracle", PILOT / "oracle.py")
        expected = oracle.CASES["freshness-00"]["expected"]
        wrong_key = next(iter(expected))
        with tempfile.TemporaryDirectory() as tmp:
            wrong = oracle.grade_answer(
                "freshness-00", {wrong_key: "definitely-wrong"}, Path(tmp)
            )
            self.assertFalse(wrong["passed"])
            self.assertTrue(wrong["rubric"]["semantic_gradeable"])
            observed = oracle.observe_answer(None)
            self.assertFalse(observed["semantic_gradeable"])
            missing = oracle.grade_answer(
                "freshness-00",
                observed["actual"],
                Path(tmp),
                answer_observation=observed,
            )
            self.assertFalse(missing["passed"])
            self.assertFalse(missing["rubric"]["semantic_gradeable"])

    def test_edit_oracles_require_the_actual_change_without_executing_code(self):
        oracle = _load_module("pilot_oracle", PILOT / "oracle.py")
        cases = {
            "change_impact-00": (
                "def shared() -> str: return 'new'",
                'def shared() -> str: return "old"  # return "new"',
            ),
            "freshness-00": (
                "def new_owner(): return 1",
                "def old_owner(): return 1  # def new_owner():",
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, (valid, partial) in cases.items():
                case = oracle.CASES[name]
                target = root / case["file_checks"][0]["path"]
                target.parent.mkdir(parents=True)
                for source, expected in (
                    (valid, True),
                    (partial, False),
                    (valid + "\n" + partial, False),
                    (valid + "\nraise Exception()", False),
                    (valid + "(", False),
                ):
                    with self.subTest(case=name, source=source):
                        target.write_text(source)
                        result = oracle.grade_answer(name, case["expected"], root)
                        self.assertIs(result["passed"], expected)
                        self.assertEqual(
                            bool(result["rubric"]["failed_file_checks"]), not expected
                        )

    def test_score_module_is_importable(self) -> None:
        score = _load_module("pilot_score", PILOT / "score.py")
        self.assertTrue(callable(score.score))
        self.assertTrue(callable(score.main))


if __name__ == "__main__":
    unittest.main()
