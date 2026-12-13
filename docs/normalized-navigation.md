# Navigation diagnostics for a supplied trace

Use the model-free `trace-diagnostics` command to inspect one retained
`hashmarks.agent-trace.v2` and its independently supplied
`hashmarks.agent-retrieval-evidence.v1` file.

```sh
./benchmark trace-diagnostics \
  --normalized-trace trace.json \
  --retrieval-evidence required.json \
  --output navigation.json
```

The `evalshot.normalized-navigation.v1` report binds both input files by
SHA-256 and requires matching task, task revision and repository identities.
It retains the declared required-path authority and run ID when available.
The hashes identify the supplied bytes. They cannot authenticate the original
run, qualify agent performance or establish host delivery. Output may include
repository paths and identifiers. Keep it with the original protected inputs.

## Reading the counts

- The denominator is the nonempty set of distinct required paths for one
  task. Discovery means a path appeared in this trace. A missing path can
  still exist in the repository. The counters before first or complete
  discovery exclude the discovering event and stay null for unreached milestones.
- Searches and maps credit explicit `returned_paths` and `evidence_paths`.
  The repository root `.` is valid in `path` and `paths` as a search or map
  scope. A scope alone earns no credit. Required evidence, returned paths
  and read targets still require repository-relative file paths. `grep` and
  `hashmarks_grep` use the same rule. Repeated queries compare the exact supplied strings.
- Reads also include `path` and `paths`. Each path counts once per event.
  A read mentioning two previously read paths contributes one duplicate read
  and two repeated paths. If a read combines old and new paths, the cost
  attributable to the repeated subset is unknown.
- Counts describe observed events only. Pathless reads and searches without
  queries have separate counts. Their respective repeat costs stay unknown.
  Missing estimates keep the affected totals null. These trace estimates
  cannot establish provider token consumption or savings.

The [historical Hashmarks regret protocol](https://github.com/Hugloss/Hashmarks/tree/661fa55077a9870ee0ca97cea30d2dbd074afc02/scripts/agent_evaluation)
compared modes only after both recorded all required paths. Opportunity totals
included complete runs only. The standalone diagnostic keeps incomplete
observations visible and makes no paired comparison, timing or relevance claim.
Preserve existing receipts and historical figures under their original protocol.
The separate `--results` mode still reads verified EvalShot bundles.
