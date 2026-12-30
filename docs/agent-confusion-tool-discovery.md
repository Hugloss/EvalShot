# Hashmarks discovery in the blinded diagnostic

**One of four agents offered Hashmarks used it with the final menu.**
Both arms passed all four tasks. The commands worked in the isolated
interface. These results do not establish an accuracy benefit.

The [required-first comparison](agent-confusion-required-first.md)
forces a lookup before assisted source access. Its calls do not count
toward voluntary use here.

The [first blinded run](agent-confusion-blinded-development.md) recorded
zero Hashmarks calls across four assisted assignments. All four agents
subsequently recalled both operation names. They described using direct
search and source inspection for narrowly scoped questions. One inferred
that source-only instructions excluded the optional lookups. These are
retrospective accounts. They cannot establish why any particular choice
was made.

## Availability and delivery audit

The original interface offered two operation names in prose with their
argument labels. The task response itself contained no operation catalog.
The agents had a read-only command interface, without native MCP tool
registration in their ChatGPT sessions. The original probes established
installation and map sync. Neither verifies a usable query response.

The operator replayed the original CLI arguments on fresh, isolated copies of
the four inputs. Each copy matched the frozen workspace digest. A separate
MCP catalog probe found both operations among 15 names on all four copies.
All eight CLI checks succeeded. Both operations were
denied on each bare control. The MCP observation establishes what the
server offered, not what the participant saw.

| Input | Task evidence bytes | Find bytes | Task evidence pages at 16,000 bytes |
| --- | ---: | ---: | ---: |
| Test selection | 52,323 | 6,220 | 4 |
| Wrapper | 68,296 | 9,055 | 5 |
| Permitted direction | 67,683 | 8,298 | 5 |
| Reversed direction | 67,738 | 8,561 | 5 |

The previous display cut all four task-evidence packets off at 20,000
bytes. No continuation was available. This defect did not cause the
original non-use, since no participant received a packet in that run.
All four find probes also reported incomplete search coverage and
unknown freshness. Paging preserves those limits. It cannot recover
candidates omitted by the producer.

## Revision 2 · Operation names and paging

The operator issued the available operations with each task, allowed
rediscovery and explicitly permitted read-only lookups during source
inspection. The assisted menu placed indexed operations first in
alphabetical order. The operator checked the CLI responses and native
catalog in disposable copies, outside participant state and call counts.
A continuation read uses the original saved bytes and digest. All four
task packets reconstructed exactly. A continuation is a display request,
never a new subject invocation.

| Task | Bare | Optional access | Find | Task evidence | Additional pages |
| --- | --- | --- | ---: | ---: | ---: |
| Test selection | PASS | PASS | 1 | 3 | 1 |
| Wrapper | FAIL | PASS | 2 | 1 | 0 |
| Permitted direction | PASS | FAIL | 1 | 1 | 0 |
| Reversed direction | PASS | PASS | 2 | 1 | 0 |

All four assisted sessions invoked Hashmarks. The interface emitted
161,201 of 353,597 captured subject payload bytes across 12 successful
queries, excluding display labels. No session requested the entire
task-evidence packet. The bare wrapper answer identified the wrong
delegation step. The assisted permitted-direction answer gave the
wrong policy path. Each arm passed three of four tasks.

**This run is confounded.** All four assisted participants reported
refused source requests after locking their answers. Two specifically
recalled treating the operation and argument labels as one name.
For example, the interface expected `read` where an agent tried
`read file`. Rejections before dispatch left no per-request log in this
revision. Their frequency and effect cannot be recovered. The increase
in observed invocation cannot be attributed to clearer discovery alone.

## Revision 3 · Literal command examples

The [discovery helper](../benchmarks/blinded_discovery.py) now renders
literal JSON arrays. Source examples appear first, in the same order
for both arms. An operator can supply the task and menu together and
return the same menu on request. Available operations remain optional.

1. Verify the pinned subject and stage independent copies of the reviewed
   input. Obtain the catalog with `probe_mcp_tool_catalog`. Provide
   `operation_catalog` with that proof, the CLI base, query strings and
   a bounded probe callback in the isolated copy. The helper uses
   `lookup_argv` for both commands and checks the query and response.
   Refuse unavailable or inconsistent assisted conditions. For the
   control, call `operation_catalog(assisted=False)` without subject inputs.
2. Use `describe_operations` on the checked catalog. Keep the same
   operation set at dispatch. Record rejected requests separately from
   executed calls, without returning diagnostics or private paths to
   the participant. Do not silently reinterpret invalid command names.
3. Save the original output before displaying it. Bind each continuation
   to the active session, call number and digest. Use `observation_page`
   to return a UTF-8 segment and the next byte offset, or null at the
   end. Label a partial page explicitly. Never infer that a participant
   read or acted on an entire response.
4. Keep probes, cached pages, refused requests and voluntary subject
   queries in separate counts. Keep raw records private.

The offline check exercised a ranged source read, literal search,
directory listing and rejection of the combined labels.
The assisted interface returned complete query results through paging.
The bare interface rejected both subject commands.

Eight new participants then received the literal examples. The operator
checked each delivered menu against the catalog and the original task.

| Task | Bare | Optional access | Bare calls | Calls with access | Hashmarks calls within that total |
| --- | --- | --- | ---: | ---: | ---: |
| Test selection | PASS | PASS | 4 | 4 | 0 |
| Wrapper | PASS | PASS | 4 | 3 | 1 |
| Permitted direction | PASS | PASS | 4 | 4 | 0 |
| Reversed direction | PASS | PASS | 5 | 4 | 0 |

The interface recorded 32 observations and zero refused requests.
Two bare searches returned no matches. Those were completed searches.
Counts exclude task retrieval and answer submission. The wrapper agent
requested task evidence, received the first 16,000 of 61,659 bytes
and then read two source files. Nobody requested another page or used
indexed search. The other three agents with access used direct source
operations throughout.

The two reruns changed both presentation and participants. Even the
order of operations in the menu changed. Keep them separate. The final
run demonstrates voluntary use with functioning source alternatives.
It cannot establish what caused the different choices across runs.

## Verification and limits

The [public task definitions](agent-confusion-ac04-ac05-coverage-map.md),
answer keys, starting order and budgets stayed fixed. The operator used
[EvalShot at 76de4b0](https://github.com/Hugloss/EvalShot/commit/76de4b00aeda96010dec7c7a82050250dca66ff6)
and the clean Hashmarks runtime at
`50180c1a84bf5a6dc480e18fbab1811710364b25`. Each assignment received a
fresh conversation without prior answers, reviewer records or grading
keys. Agents could see their available operations. The two directions
are one contrast under the same policy. Repeating the assignments
does not add independent cases.

The observation commands ran serially on two CPUs in network-isolated
children with read-only checkouts. Final responses matched the locked
submissions. All eight grades in each rerun reproduced on fresh copies. The controls
cannot attest the host's full context, attention, serving costs or
all possible interactions outside the observation interface. No
participant was required to invoke a subject tool. These records remain
separate from native OpenCode receipts, family qualification, causal
comparisons and independent confusion adjudications.

| Revision 2 private evidence | SHA-256 commitment |
| --- | --- |
| Frozen procedure | `912d46db58c2761b446206021e5f1e8baf96f94fe0fd139e48d379ac6716854b` |
| Ordered receipts | `e7d694df8a9a9756822dfd45807482cb3fa89d83d54b2778b856e19ab14c8694` |
| Display audit | `fff4dacf484ce3597e4b0c7d1ac10149bafe0dd6a74d858a805dd8fd24263625` |

| Revision 3 private evidence | SHA-256 commitment |
| --- | --- |
| Frozen procedure | `275ab4d10b29dd068d3a8988be46d48dcd2105bcf3eca9055116a793bdc32a7c` |
| Ordered receipts | `8dc57ec9d77dc3f915f82f45b297da1cbe7e95fdf561ee0da379925c390f3188` |
| Display audit | `4e4bac201dd74a2f9c7983602a15eaf446daacdf5cbaa2c2adc25d16a92a07d8` |

Run the offline regressions from the repository root with Python 3.11.

```sh
python -m unittest benchmarks.tests.test_blinded_discovery benchmarks.tests.test_subject_tool_measurements benchmarks.tests.test_hashmarks_task_evidence_compat
```

These fixtures validate discovery and delivery mechanics. [Issue 149](https://github.com/Hugloss/EvalShot/issues/149)
retains the independent native, comparison and held-out work.
