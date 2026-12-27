# AC03 — V1 admission audit (model-free, no inference)

This historical audit covers the first draft. Sections 1–3 describe
the original blockers. Section 4 records the later adapter work.
The [unapproved run](agent-confusion-ac03-wave1-unapproved-run.md)
used revision 1. Each later revision requires fresh admission.

## 1. OpenCode (pilot suite, draft conditions)

```sh
./benchmark prepare --new \
  --suite benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1 \
  --env-file /tmp/opencode/ac03.env
# ADMISSION [1/12] change_impact-00 / hashmarks-opencode-native
# benchmark run unavailable: hashmarks-opencode-native cannot enter
# campaign: native OpenCode config could not be resolved
```

Admission fails at the first trial. `prepare` is documented as
model-free campaign admission, and nothing was published: the
campaign root contains only the lock and active-run marker, no
numbered run.

The operator confirmed the native configuration included providers
and a default model. Local provider names and paths are withheld.
The original adapter did not understand the installed OpenCode CLI.

- It runs `opencode --pure debug config`; installed
  `opencode v2.6.7` rejects `--pure` ("Unrecognized flag").
- v2 `debug config` returns a list of config documents, not one
  merged config object.
- v2 model is an object (`{providerID, model}`) and providers
  live under `providers`/`agents` (plural), while the runtime
  expects a string `model` under `provider`/`agent` (singular).

Fixing this is a scoped adapter port (config resolution,
model/provider lookup, and a decision on what replaces `--pure`
isolation), with its own tests — not a host-config edit and not
something to fake by dropping checks. Until the port lands and
`check` passes, OpenCode stays unadmitted.

`preflight` alone cannot run either — it requires a saved run
(`no saved run ...; use prepare --new`), and `prepare` is the
blocked step.

## 2. Codex (alternative agent, headroom-v2 conditions)

The draft pilot has no Codex conditions, so Codex readiness was
audited on `headroom-v2`, which shares the same agent/subject
definitions:

```sh
./benchmark check --suite benchmarks/suites/repository-intelligence/headroom-v2 \
  --agent codex-native --env-file /tmp/opencode/ac03-codex.env
# codex-native + bare: FAILED: native Codex launch flags are not
#   supported by observed CLI help
# codex-native + hashmarks: FAILED: (same)
# codex-native + enola: FAILED: (same)
# benchmark runtime: NOT READY
```

Root cause: local `codex-cli 0.121.0`. `codex exec --help`
supports `--ephemeral` and `--json` but **not**
`--approve-for-me`, which `benchmarks/adapters/codex_native.py`
`validate_native_launch` requires (alongside `--no-daemon` on the
top-level help). This is an adapter/CLI version mismatch, not a
missing model: the flag is an approval boundary, so it must not be
silently dropped. Resolution is adapter/host authority work:
pin a Codex CLI version that supports the emitted flags, or make a
separate, tested adapter change — neither is an AC03 inference
step.

## 3. Conclusion

Both candidates were blocked during the initial audit.

- **OpenCode:** the adapter could not read the v2 configuration.
- **Codex:** installed CLI lacks `--approve-for-me`.

The AC03 wave-1 run must wait for (a) the AC01/AC02 human gates,
(b) a host/adapter resolution for one agent, and (c) a fresh
`check` + `prepare` pass recorded against the frozen pilot suite
(and, for Codex, a frozen experiment with Codex conditions).
Until then the draft pilot stays unadmitted and no trial may be
run from it.

## 4. Resolution: OpenCode v2 port (same branch, after §1–§3)

The v1→v2 incompatibility was ported in
`scripts/opencode-runtime.js` (and the `node` absolute-path fix in
`benchmarks/adapters/opencode_native.py`):

- `debug config` document lists are merged in order; object
  models (`{providerID, model}`) and plural `providers`/`agents`
  are understood; `--pure` became `--standalone`.
- Effective-config verification detects the effective MCP shape
  independently (v2 normalizes to nested `mcp.servers`).
- In standalone mode the connection probe is a direct MCP
  `initialize` handshake against the selected server, because
  v2 `mcp list` queries the managed background service and
  ignores the benchmark overlay.
- `node` is resolved to an absolute path before entering
  bubblewrap (the sandbox environment has no `PATH`).

One host-configuration fact remains user-owned: providers live in
`~/.opencode/opencode.json`, which OpenCode only discovers from
working directories under `$HOME`. Trial workspaces live under
`/tmp`, so the benchmark env must pass
`OPENCODE_CONFIG_DIR="$HOME/.opencode"` through
`BENCHMARK_PASSTHROUGH_ENV_KEYS` (set in the shell, not the env
file). No host config file was edited.

Evidence after the port (all model-free, campaign root in
`/tmp/opencode/`):

```sh
node scripts/test-opencode-runtime.js            # PASS
OPENCODE_CONFIG_DIR="$HOME/.opencode" ./benchmark check \
  --suite .../agent-confusion-pilot-v1 --agent opencode-native \
  --env-file /tmp/opencode/ac03.env
# opencode-native + bare: READY
# opencode-native + hashmarks: CONNECTED
# benchmark runtime: READY
./benchmark prepare --new ...                    # 12/12 admitted, run 000001
./benchmark preflight --run-id 000001 ...        # 12/12 READY,
#   native model resolved, all oracles healthy
```

The historical CONNECTED label came from a direct server probe.
It cannot attest that OpenCode connected or presented the tools.
The revised readiness check reports this distinction.

Remaining gates before a qualified trial include AC01
calibration, AC02 reviewer freeze, and operator spend approval.
The earlier admission does not transfer to a revised pilot.

## 5. Verification performed (V1)

Commands above, all model-free, all with campaign roots under
`/tmp/opencode/` (nothing written into the repository). The
repository working tree was clean before and after.
