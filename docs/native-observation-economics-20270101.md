# Native observation economics: initial qualification

2027-01-01. Actual local controller CLI and MCP observations on exactly two CPU cores per process. Frozen public committed source; independent cold state per arm; setup excluded from observation time. No latency comparison is claimed because runs overlapped on the same cores. Tokenizer tiktoken 0.14.0, o200k_base and cl100k_base. No live model inference.

## Paired observations

| Case | Calls old→new | o200k text old→new | o200k saving | cl100k text old→new | Fact verdict (both repeats) |
| --- | ---: | ---: | ---: | ---: | --- |
| four-cli | 4→1 | 3958→1440 | 63.62% | 3921→1408 | PASS/PASS |
| four-mcp | 4→1 | 2899→1436 | 50.47% | 2839→1405 | PASS/PASS |
| two-cli | 2→1 | 1976→826 | 58.2% | 1959→805 | PASS/PASS |
| two-mcp | 2→1 | 1446→824 | 43.02% | 1417→804 | PASS/PASS |
| same-cli | 1→1 | 1314→690 | 47.49% | 1307→674 | PASS/PASS |
| same-mcp | 1→1 | 955→690 | 27.75% | 941→674 | PASS/PASS |
| bounded-followup | 2→1 | 1587→989 | 37.68% | 1554→971 | PASS/PASS |
| roomy-control | 1→1 | 1234→989 | 19.85% | 1216→971 | PASS/PASS |
| mixed-literal-cap (negative) | 1→1 | 1122→1142 | not qualified | 1104→1122 | FAIL/FAIL |
| mixed-literal-cap (negative-v2) | 1→1 | 1122→1142 | not qualified | 1104→1122 | PASS/FAIL |

All 40 attempts completed their stipulated process sequences (58 native observations). 16/20 pairs preserved all required facts; the remaining four pairs are retained negative/rejected controls, not excluded denominator. Eight distinct positive cases repeated twice, and both negative protocol revisions repeated twice. Equal token results across each replicate. The four-file anchor replay reproduces the historical positive 3958→1440 CLI and 2899→1436 native MCP proxy exactly. The two-file MCP result remains below 50%; one-file cases have no observation-count benefit.

Path diversity replay uses native-only explicit follow-up rather than the earlier guided shell/CLI mix. Small preview plus a targeted second request is 1587→989 native MCP text tokens, conditional on that exact question. The roomy baseline is a valid one-call alternative, 1234→989. The call-count benefit does not hold for that control. Mixed-literal v1 rejected both arms because the fixed baseline pointers presumed the opposite literal order. The original recipe and result remain intact. V2 freezes the sorted native literal order before a fresh run; baseline passes both repeats, and candidate loses the operation_contract.py locator and grows 1122→1142 tokens. It receives no savings credit. This is why balancing is opt-in.

## Receipt identities

Raw per-attempt and aggregate receipts are generated outside Git; each is sealed with EvalShot receipt checksums. The following digest-bound summaries do not expose private runner paths. The original historical experiments, full raw evidence (where originally retained) and negative results remain in Hashmarks via the separately verified history index. These are new local captures, not a reconstruction of past model sessions.

| Receipt | Frozen recipe SHA-256 | Aggregate result SHA-256 |
| --- | --- | --- |
| anchor | f4115327fb7f9e1a6868d297b3faa9fc931abee679800d2e08d20abe9749f030 | 767193fc8cabd9f7890f33f69d75a4111d5417f147f10adaf5c14d2c7f57f856 |
| balance | c0248306b7fc28569d92e992b8d9fd3c6b56e496715a6c9b0aabc6f98d8563ff | 643be1b09493fe8dc7e8d293aa773f5340a4d64c23f99c3d115fd1285936ffc5 |
| negative | a3cf707a4bd9958df3ef6d494c1e10f85b5f718004cc0d991ded252ef49357b0 | 70cb0278fbdb96a23606adcdccfd847d590ac216b0778096040bfa5834b2365b |
| negative-v2 | 6fa3bb141baba69efa02c5ed701d4ca99c966a1f3c69c8b2ab17dcf6798f06cc | 8616daef98398d2739900975d272d529893064068db619be56431991e7c88d3a |

60 historical directories / 95 exact source report or receipt-manifest hashes checked against the pinned Git object tree. All 95 matched. Historical experiments were not regraded. See [the registry](../benchmarks/suites/native-observation-economics/history/hashmarks-history-index.json).

## Live-agent readiness: issue 161

Observed native Codex CLI version 0.172.0-alpha.2 (version probe exit 0). The existing native namespace probe observed a private source-home alias, private descendant alias and read-only host observation; it reported no native runtime. No auth inputs were copied. The native app-server RPC was attempted under a fresh isolated home and failed at thread start with native-plugin-rpc-thread-start-failed; no thread/turn/model execution or tool exposure was established. No independently trusted host monitor is available. The only selected environment is the cloud environment. Model calls 0; provider input/output tokens unknown. This is an independently scoped local readiness observation, not an actual or attested host trial. The live-agent issue remains open.

The necessary next experiment is the existing independently attested native-host campaign, with admitted comparable bare/baseline/candidate conditions and low/high effort. Score correct target/decision, unsupported claims and incorrect references, followup counts, repeated searches, actual model input/output accounting, and after-edit removed/replaced/new callers with private independent oracles. Do not infer agent benefit from these controller measurements.

## Local validation

Nine focused unit tests and 41 integrated native/runtime/caller tests pass on two cores. The broad local test discovery on the initial eight-test candidate reported 2149 tests, 14 failures, 36 errors, 2 skips. An unchanged exact parent checkout reported 2141 tests with the identical failing/error test names and skip count; no new failure introduced. Existing sandbox socket restrictions and missing prerequisites are not worked around or marked as passing. Final focused tests include the historical pointer tamper control.
