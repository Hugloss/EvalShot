# Native observation economics (model-free)

This is the reusable evaluation layer for comparing **how much native tool
evidence must be returned for the same independently specified decision
facts**. It is not an agent preference, reasoning-effort or provider-billing
experiment.

Each v1 recipe freezes the public source commit and tree, both trusted
Hashmarks executable source commits and trees, the CLI or MCP observation
sequence for each arm, cache state, replicate IDs, tokenizer version and
per-arm JSON pointers to independently specified facts. Expected path, line,
byte digest, multiplicity, snippet and coverage data in the shipped source
recipes were derived from the exact selected Git blobs, not from either
subject's response. Scope/negative-authority expectations are explicit.
The same fact can live at different paths in differently shaped responses.
A candidate may return less than a full original packet, but must preserve
the stipulated facts to earn savings.

The controller alternates arm order and uses a fresh commit-only workspace
and isolated HOME/TMP/XDG/state per attempt. It checks the selected launcher
SHA-256, clean source checkout and source pin using the existing adapter;
warm setup performs exactly one explicit sync, cold setup performs none.
Setup time is recorded separately. It uses the existing bounded subprocess
executor and MCP input-shape validator. Each CLI sequence or native stdio MCP
session uses a 120-second observation deadline and bounded output; no agent,
network sandbox, model host or independent monitor is created. This is safe
only for explicitly selected, trusted local installations. Workspace and
subject identity checks do not prove filesystem/network isolation.

Receipts retain every attempted native process with exact stdout/stderr,
byte counts, digests and outcomes. MCP initialization, catalog and each call
are captured in sequence; malformed, failed, incomplete, duplicate, or
text/structured-inconsistent responses cannot qualify. Per-attempt and
aggregate receipts use EvalShot's existing create-once receipt machinery.
The report counts native JSON text using both pinned local tokenizers,
separately records canonical structured payload, catalog and request
descriptor token proxies, plus full native stdout bytes. These channels
are not added together as model context unless an actual host observes that
inclusion. Provider input/output tokens remain null, model calls zero.
Only pairs in which both arms match every independent fact receive savings;
missing or failed arms and negative savings are retained.

## Run or read back

Prepare the selected commits in independent clean Hashmarks worktrees
using their own locked dependency environments (`uv sync --frozen --extra mcp`).
The workload can be supplied from a separate clone containing the pinned
source commit. Install the optional tokenizer **in the controller's Python
environment**; it is not a default EvalShot dependency or CI requirement.
The selected tokenizer's normal vocab cache is required.

```sh
python -m pip install 'tiktoken==0.14.0'

recipe=benchmarks/suites/native-observation-economics/hashmarks-scoped-line-anchors-v1.json
old=/path/to/clean-old-hashmarks
new=/path/to/clean-new-hashmarks
taskset -c 0,1 python -m benchmarks.native_observation_economics run \
  --recipe "$recipe" --capture /path/to/new-private-capture \
  --source "$old" --baseline-source "$old" --candidate-source "$new" \
  --baseline-launcher-sha256 "$(sha256sum "$old/.venv/bin/hashmarks" | cut -d' ' -f1)" \
  --candidate-launcher-sha256 "$(sha256sum "$new/.venv/bin/hashmarks" | cut -d' ' -f1)"

python -m benchmarks.native_observation_economics readback \
  --recipe "$recipe" --capture /path/to/new-private-capture
```

For separate collection and grading, replace `run` with `capture` using
the same arguments. Capture writes the identical create-once receipt
format without loading either tokenizer. Its exit 0 only records a
written cohort, which may contain failed attempts. It prints no raw
traces. Run `readback` with the pinned tokenizer to verify and grade it.

Choose two CPU IDs actually available on the host. A run or readback returns
2 if any pair is not qualified (including the deliberately negative recipes).
Do not delete those receipts or rerun only a failing arm. Raw capture data
belongs outside Git and may contain local paths; keep it private.

## Frozen campaigns

| Recipe | Purpose |
| --- | --- |
| [Scoped line anchors](hashmarks-scoped-line-anchors-v1.json) | Four and two files, both CLI and MCP, same-file no-call-saving control |
| [Source path diversity](hashmarks-source-path-diversity-v1.json) | Small preview plus known fallback vs balanced first result, and roomy one-call control |
| [Mixed-literal v1](hashmarks-source-path-diversity-negative-v1.json) | Retained rejected pointer-order protocol (both arms failed the original fixed-position rubric) |
| [Mixed-literal v2](hashmarks-source-path-diversity-negative-v2.json) | Fresh independently specified mixed-literal counterexample; balanced preview loses required locator |
| [Authored documentation fragments](hashmarks-toc-declared-fragments-v1.json) | Same first CLI/MCP question; three exact authored link locators retained from independently read Markdown |

See [TOC-001](../../../docs/toc-001.md) for the Markdown workload preparation,
the retained [pointer failure](hashmarks-toc-markdown-v1.json) and the
[corrected baseline](hashmarks-toc-markdown-v2.json).

The [qualification report](../../../docs/native-observation-economics-20270101.md)
records the actual measured results, negative controls and host-readiness limit.
The [TOC qualification](../../../docs/native-observation-toc-20270101.md)
records an additional authored-link replay and channel-accounting example.
Use a new recipe ID when changing the source pin, subject, oracle or protocol.

## Historical evidence registry

[History index](history/hashmarks-history-index.json) identifies 60 existing
public Hashmarks experiment directories (95 exact report/manifest pointers at
one Git commit). They retain historical evidence in its owning repository;
this index does not regrade, copy or assert equivalence of those experiments.
Only entries with a nonempty `replay_recipes` list have an explicitly
associated new executable recipe; the other original probes and reports
remain available from the source pin. These are associated replays, not
claims that their complete original workload or environment is identical.

```sh
python -m benchmarks.native_observation_economics verify-history \
  --index benchmarks/suites/native-observation-economics/history/hashmarks-history-index.json \
  --source /path/to/hashmarks-clone-containing-the-indexed-commit
```

For agent effectiveness, uncertainty, source correctness, actual model
input/output tokens, observed followups and low/high reasoning effort,
use the existing paired-campaign and independently monitored host contracts
(see [EvalShot issue 161](https://github.com/Hugloss/EvalShot/issues/161)).
A successful native observation replay cannot satisfy that live-host gate.
The [exploratory blinded Luna-low pilot](../../../docs/native-observation-blind-luna-20270101.md)
records separate actual agent answers and a two-turn controller-edit control; it is
not an independently monitored native-host comparison.
