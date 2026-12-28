# AC03 wave one with local OpenCode

This investigation covers [#113](https://github.com/Hugloss/EvalShot/issues/113).
It uses [pilot revision 5](../benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1/README.md)
and [rubric 3](agent-confusion-rubric-v3.md). Earlier runs are excluded.

## Admission

The clean EvalShot [candidate](https://github.com/Hugloss/EvalShot/commit/496e51ebd5cfd6b082e7f6f7c53eeb87e6b27cb0)
fixed the execution and report versions before inference. The operator
authorized the twelve free assignments, with no paid fallback. OpenCode
2.6.7 ran its build agent against local Ollama with Qwen3 0.6B. The local
tag selects two threads. The provider controlled context and truncation.
Hashmarks was built from clean commit
`50180c1a84bf5a6dc480e18fbab1811710364b25`. The two task source commits
in the suite are separate from that runtime pin.

| Commitment | SHA-256 |
| --- | --- |
| Frozen reviews | `a5171813c750ab941727e70fd706dcdabb0c4ed91367dd23b3fd5f7818ff8ac3` |
| Saved authority | `153d309a5158b250aa180d28c41df6fc10b47f2b9d5164c97cdfa9ad12caa51a` |
| OpenCode binary | `e92f7128630d206bd32ae5a8e9adfed106b1c97082ffdc591e742ae6a396d34f` |
| Weights | `7f4030143c1c477224c5434f8272c662a8b042079a0a584f0a27a1684fe2e1fa` |
| Local model manifest | `ea0bbae0e39c169d87d9b99ce83db0c1b608bce94e9aea2208c7db04cb1cec0e` |
| Native configuration, first five pairs | `86449a40117d2468974d7b00795fb1003e8ada54576c5a9ce060b2c4365b92f8` |
| Native configuration, ownership pair | `2ae757bdc3f10501147a2030b11b79f7fae599abae7ecfa5c7d2a8fc08ebf95b` |

Before launch, `validate-suite`, `oracle-review-check --require-complete`,
`plan`, `check`, `campaign-audit` and `preflight` passed. Both review
input hashes matched the staged input on every task. Runtime configuration
matched within each pair. The catalog check verified the required tool
and a direct server initialized. Native host inclusion remained unobserved.

Child probes on all 12 assignments saw one commit, no remote and no access
to the evaluator, results, subject history or source cache. The operator
started a fresh loopback network and local service for each assignment,
with cloud access disabled and one read-only model. Probes confirmed two
CPUs, a different network namespace from the host, a reachable local
endpoint and a denied external TCP connection. The adapter mounted fresh
trial state, scratch, workspace, prompt and read-only runtime inputs.
Only assisted trials got the Hashmarks installation, exposure and state.
These point-in-time checks do not attest every instruction or model input.
An operator metadata serialization error before the first launch created
no claim or inference request. It was corrected before the wave began.

## Local Qwen3 disposition

The assigned comparison qualified under availability study v3. No task
succeeded in either arm. The observed paired change was zero. All six
bare failures leave room for improvement, but a model failing every
task gives little information about which evidence could help. No
successful baseline was available to test for an easy-task regression.

The harness executed all twelve first attempts in the frozen alternating
order. There were no interruptions, authority transitions, invalid or
contaminated trials. Every terminal answer joined its export. A second
read checked the launch lineage, receipt seals, configuration and observed
model. Both edit cases left the workspace unchanged in each arm, as did
all read-only cases. Replaying the existing oracles on fresh copies of the
unchanged inputs reproduced all twelve verdicts and field rubrics.
No successful patch, executed regression test or first verified correct
conclusion was established.

| Task in launch order | First arm | Bare → available | Confirmed events, bare | Confirmed events, available |
| --- | --- | --- | --- | --- |
| Freshness | Bare | FAIL → FAIL | Owner, state | Owner |
| Declarations | Available | FAIL → FAIL | State | State |
| Verification | Bare | FAIL → FAIL | Test target | Test target |
| Change impact | Available | FAIL → FAIL | Dependency | Owner, dependency, test target |
| Negative bounds | Bare | FAIL → FAIL | Unsampled | Unsampled |
| Code owners | Available | FAIL → FAIL | Unknown fields | Entity |

The strict ownership oracle rejected the bare response as invalid JSON.
That task failed its answer contract. It provides no observable choice
for the owner or entity categories. The other eleven trials produced
gradeable command outcomes. A failed task by itself confirms no event.

### Blinded review

Two fresh standalone OpenCode sessions used Muse Ember 1.1 Free and
DeepSeek V4.1 Flash Free. Both models had previously reviewed the public
task definitions. The new sessions had no previous session state, evaluator
access, trial identifiers, treatment, grades, reference answers or other
review. Each received the same public source excerpts and 18 isolated
field claims under opaque IDs in reverse order relative to the other.
Exports matched the returns, with distinct sessions, no tools, normal
stops and zero reported charge. Session separation is observable.
Provider retention and independent training histories are unknown.

The rubric nominated 17 field discrepancies. The standard round-robin
sample of 12 yielded twelve affirmative agreements, no disputes and no
ambiguous votes. The other five flags and one unflagged control received
matching judgments from both reviewers and remain outside the formal
sample. The table counts confirmations over observable trials for each
category. A trial can contribute to multiple categories. The counts
describe this sample only.

| Decision | Observable | Flagged | Confirmed in sample / observable |
| --- | ---: | ---: | ---: |
| Owner | 5 | 5 | 3/5 |
| Entity | 1 | 1 | 1/1 |
| Canonical state | 6 | 5 | 3/6 |
| Verification target | 4 | 4 | 3/4 |
| Missing dependency | 2 | 2 | 2/2 |
| Redundant exploration | 12 | 0 | 0/12 |

The remaining six categories have no observable denominator. Exact-repeat
diagnostics found no repeated navigation. Source reads are not independently
enumerated by this export.

### Exposure and cost

The native configuration exposed Hashmarks in all six assigned assisted
trials. None invoked it. No start was established and no successful
return was observed. The invoked subset is empty. The historical
use-required gate failed. The assigned analysis retains all six
non-invokers. Neither model delivery nor interpretation is established.
No observed result distinguishes discovery failure, presentation,
missing or incorrect evidence, or lack of marginal utility.

| Host observation | Bare | Available |
| --- | ---: | ---: |
| Verified successes / assigned | 0/6 | 0/6 |
| Tool calls | 3 | 0 |
| MCP calls and result bytes | 0 | 0 |
| Input tokens | 16,393 | 12,300 |
| Output tokens | 3,519 | 2,324 |
| Recorded stdout bytes | 60,986 | 42,859 |
| Agent seconds | 469.9 | 347.4 |

All three bare calls were unsuccessful subagent calls on the ownership
case. The local service reported input truncation on all 15 requests,
from 5,743–13,350 tokens to 2,050 each. Service counts and OpenCode
telemetry are separate observations. Unequal truncation may have hidden
instructions or tool descriptions. No cause can be isolated. Recorded
bytes measure process output, not model input. With zero successes,
cost per verified outcome is undefined. No paid fallback was used.
Electricity and total economic cost are unknown.

**Decision.** Retain this negative observation. Do not expand this
configuration on its own. Before a larger study, check for both successful
and failed baseline cases, voluntary discovery and observable returns on
development cases. Preserve easy controls and compare evidence against an
independent source even when the answer is correct. Keep forced wiring
checks separate from voluntary trials. No product ranking follows from
six pairs with one observation per task.

## Additional hosted campaign stopped

The operator separately authorized twelve DeepSeek V4.1 Flash Free
assignments and two independent free reviewers if decisions were
observable. This campaign used a fresh store, the same six reviewed
cases, build agent, launch order, two CPUs, clean candidate and Hashmarks
source. It used a separate installation with a different launcher path.
OpenCode ran locally and inference was remote. A separate network namespace
provided a fixed TLS route to the OpenCode service. The model was present
in both catalogs. A probe verified TLS, rejected unrelated DNS and found
no direct external TCP route. All twelve model-free checks and preflights
passed. The hosted operator credentials and paid fallback were absent.

| Hosted commitment | SHA-256 |
| --- | --- |
| Saved authority | `2e9a64d5b0509d0c7ca10b17133a12ef0962817569821f1d6614d5c05a513848` |
| Native configuration, first five pairs | `ac1fd829941a5e2bcf12fd629e71b9f0a6b01f19aa939b7c7e6902ed384af2b4` |
| Native configuration, ownership pair | `3ab47aac400aba49bc94122f37338612dc99accaa23ab6144af7ec9b9979afb9` |

The first bare freshness session identified the requested model, made
one shell call and ended with provider HTTP 429 for the free usage
limit. The single verified receipt is `INCOMPLETE`. The host stop rule
left eleven assignments unlaunched. No retry, model substitution or
chargeable fallback followed. There are no paired outcomes, no gradeable
answer and zero review episodes. Both arms retain six unknown outcomes.
The study is unqualified. Keep this interruption separate from the local
model's results. A future hosted plan needs verified free capacity across
multiple tool turns and a fresh execution decision. Catalog access alone
cannot establish that capacity.

## Repeat plan held after disposition

Reserve independent replicate IDs **2 and 3** for each of the six cases
on the single local model, with the wave-one ID 1 retained. This bounds
the proposal to three pairs per case, 18 pairs total, 24 additional
executions. For ID 2 reverse each task's starting arm. For ID 3 restore
the original order. Keep each pair adjacent, use fresh hosts and
workspaces, and preserve the original outcomes. IDs identify observations
and do not seed generation. No repeat is authorized or recommended on
these observations. A future launch requires a separate versioned plan,
fresh admission and budget. Changes to model, tasks or evidence policy
require separate analysis. Prioritize a development check of tool
discovery and the existing owner, dependency and verification controls
before committing larger campaign resources.

## Verification record

Both campaigns used the harness admission, saved authority, campaign
row execution and sealed receipt readers. The complete campaign's score,
availability study, confusion report and review coordinates agreed across
CLI and API readbacks. The later verified-trace fix reproduced the
availability report byte for byte. The partial study also retained the
same outcomes. The local manifest of report and review commitments has
SHA-256 `356fb3a9a8bc7a90b685c370ffbf54c97b5f540208e456df73532710fc99ac8f`.
Keep the source receipts, model traces, reviewer packets and returns
private. With those records, use the following read-only checks for the
completed campaign. Write the score to a new output path.

```sh
suite=benchmarks/suites/repository-intelligence/agent-confusion-pilot-v1
python -m benchmarks.harness.availability_study --suite "$suite" \
  --results-root "$RESULTS" --baseline-condition none-opencode-native \
  --available-condition hashmarks-opencode-native
PYTHONPATH=. python "$suite/score.py" --results "$RESULTS" \
  --agent opencode-native --output "$NEW_SCORE"
python -m benchmarks agent-confusion --results "$RESULTS" --adjudications "$RETURNS"
python -m benchmarks agent-confusion-calibration --results "$RESULTS" \
  --max-episodes 12 --reviewer reviewer-1 --reviewer reviewer-2 \
  --adjudications "$RETURNS"
```
