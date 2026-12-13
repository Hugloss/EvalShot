"""Cross the actual process boundary with small, deterministic provider replies."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.adapters.hashmarks import HashmarksSubject
from benchmarks.harness.model import TrialContext
from benchmarks.hashmarks_retrieval_probe import (
    HashmarksRetrievalProbeError,
    _command,
    run_hashmarks_retrieval_probe,
)
from scripts.agent_economics import refactor_locality as locality
from scripts.agent_economics.refactor_locality_qualification import _hm_node, _hm_packet

TARGET = "src/pkg/core.py::authority"


class ProviderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.before = self.root / "before"
        self.after = self.root / "after"
        self.provider = self.root / ".venv/bin/hashmarks"
        self.provider.parent.mkdir(parents=True)
        for directory in (self.before, self.after):
            directory.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=directory, check=True)
            (directory / "sample").write_text(directory.name)
            subprocess.run(["git", "add", "sample"], cwd=directory, check=True)

    def serve(self, program):
        self.provider.write_text(
            "#!" + sys.executable + "\nimport sys,json\nfrom pathlib import Path\n"
            "args=sys.argv[1:]\n" + program + "\n"
        )
        self.provider.chmod(0o755)

    def test_adapter_and_replay_pass_query_as_data(self):
        self.serve("""
if args[-2:] == ['map','sync']:
    print('{}')
else:
    assert args[-2:] == ['--','--help']
    if 'task-evidence' in args:
        assert args[-4] == '--limit' and args[-3] in ('20','50')
        print(json.dumps({'schema':'hashmarks.task-evidence.v3','task':args[-1],
                          'retrieval':{'results':[{'path':'a.py','name':'--help'}]}}))
    else:
        print(json.dumps({'query':args[-1],'results':[{'path':'a.py','name':'--help'}]}))
""")
        subject = HashmarksSubject()
        context = TrialContext(
            self.after,
            self.root / "control",
            {"HASHMARKS_BENCH_SOURCE": str(self.root)},
        )
        for method, field in (
            (subject.query, "query"),
            (subject.direct_task_evidence, "task"),
        ):
            answer = method(context, "--help")
            self.assertEqual(answer.payload["process"]["return_code"], 0)
            self.assertEqual(json.loads(answer.raw)[field], "--help")
        with patch(
            "benchmarks.hashmarks_retrieval_probe._observed_queries",
            return_value=(["--help"], {"path": "a.py", "symbol": "--help"}, "frozen"),
        ):
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=t@example.invalid",
                    "commit",
                    "-qm",
                    "base",
                ],
                cwd=self.after,
                check=True,
            )
            report = run_hashmarks_retrieval_probe(
                results_root=self.root,
                task_id="fixture",
                workspace=self.after,
                executable=self.provider,
            )
        self.assertTrue(report["exact_symbol_find_returned_target"])
        self.assertEqual(
            [row["evidence"]["expected_target_rank"] for row in report["observations"]],
            [1, 1],
        )

    def test_replay_rejects_bad_packets_and_timeout(self):
        for program in (
            "print('[]')",
            'print(\'{\\"a\\":1,\\"a\\":1}\')',
            "print('{\\\"a\\\":1e999}')",
            "import time; time.sleep(2)",
        ):
            with (
                self.subTest(program=program),
                self.assertRaises(HashmarksRetrievalProbeError),
            ):
                self.serve(program)
                _command(
                    (str(self.provider),),
                    self.after,
                    cache_root=self.root,
                    timeout=0.25,
                )

    def observe_pair(self, *, mismatch=False, swapped=False):
        for directory in (self.before, self.after):
            packet = _hm_packet(
                directory.name,
                [
                    _hm_node("src/pkg/core.py", "authority", 1, 11),
                    _hm_node(
                        "src/pkg/util.py",
                        "helper",
                        1,
                        4,
                        depth=1,
                        callers=2,
                        caller_paths=["src/pkg/core.py", "tests/test_util.py"],
                    ),
                ],
            )
            if mismatch and directory == self.after:
                packet["provider_implementation_identity"] = "sha256:different-build"
                del packet["evidence_identity"]
                packet["evidence_identity"] = locality._hashmarks_identity(packet)
            (directory / "packet.json").write_text(json.dumps(packet))
        self.serve(
            """
if 'structural-locality' in args:
    assert args[-2:] == ['--', 'src/pkg/core.py::authority']
    print(Path('packet.json').read_text())
else:
    import hashlib
    assert 'structural-locality-delta' in args
    before, after = [json.loads(Path(args[args.index(opt)+1]).read_text())
                     for opt in ('--before','--after')]
    same = before['provider_implementation_identity'] == after['provider_implementation_identity']
    delta = {
        'schema':'hashmarks.structural-locality-delta.v1', 'target':before['target'],
        'comparable':same, 'incomparability_reasons':[] if same else ['provider-implementation'],
        'before_repository_identity':before['repository_identity'],
        'after_repository_identity':after['repository_identity'],
        'before_evidence_identity':before['evidence_identity'],
        'after_evidence_identity':after['evidence_identity'],
        'measurement_configuration_identity':before['measurement_configuration_identity'],
        'dimension_delta':dict.fromkeys(before['dimensions'],0),'introduced_symbol_ids':[],
    }
    if SWAPPED:
        delta['before_evidence_identity'] = after['evidence_identity']
    encoded = json.dumps(delta,sort_keys=True,separators=(',',':')).encode()
    delta['evidence_identity'] = 'sha256:'+hashlib.sha256(encoded).hexdigest()
    print(json.dumps(delta))
""".replace("SWAPPED", str(swapped))
        )
        output = self.root / "live.json"
        locality.main(
            [
                "observe-hashmarks",
                TARGET,
                "--before-root",
                str(self.before),
                "--repository-root",
                str(self.after),
                "--hashmarks-executable",
                str(self.provider),
                "--artifact",
                str(output),
            ]
        )
        return json.loads(output.read_text())

    def test_live_pair_binds_execution_but_replay_is_diagnostic(self):
        pair = self.observe_pair()
        self.assertEqual(
            pair["comparison"]["status"], locality.LOCALITY_PRESERVED_OR_IMPROVED
        )
        for side in ("before", "after"):
            endpoint = pair[side]
            receipt = endpoint["observation_receipt"]
            snapshot = endpoint["snapshot"]
            self.assertEqual(
                receipt["environment_identity"],
                endpoint["execution"]["environment_identity"],
            )
            self.assertTrue(snapshot["claims"]["provider_execution_observed"])
            helper = next(s for s in snapshot["symbols"] if s["qualname"] == "helper")
            self.assertIsNone(helper["exact_non_verifier_caller_count"])
            self.assertIsNone(helper["direct_verifier_count"])
            replay = locality.locality_snapshot_from_hashmarks(
                packet=endpoint["packet"], observation_receipt=receipt
            )
            self.assertFalse(replay["claims"]["independent_structural_provider"])
        offline = locality.compare_locality(
            pair["before"]["snapshot"], pair["after"]["snapshot"]
        )
        self.assertEqual(offline["status"], locality.INSUFFICIENT_LOCALITY_EVIDENCE)

    def test_incomparable_or_unbound_delta_cannot_grant_a_verdict(self):
        for option, reason in (
            ("mismatch", "hashmarks-delta:provider-implementation"),
            ("swapped", "hashmarks-delta-binding"),
        ):
            with self.subTest(option=option):
                result = self.observe_pair(**{option: True})["comparison"]
                self.assertEqual(
                    result["status"], locality.INSUFFICIENT_LOCALITY_EVIDENCE
                )
                self.assertIn(reason, result["unresolved_evidence"])
                self.assertEqual(result["deltas"], {})
                self.assertIsNone(result["claims"]["all_new_structure_earned_value"])
