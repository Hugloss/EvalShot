# First development wave for AC04 and AC05

**Seven passes, one contaminated workspace, one incomplete attempt and one
unlaunched assignment.** Neither study qualified for an availability
comparison. Both issues remain open. The [coverage map](agent-confusion-ac04-ac05-coverage-map.md)
retains all 30 decisions. These public tasks cannot enter a hidden reserve.

## Assignment and observed results

Each row is one pair. Native tools were available throughout. The second
condition offered optional Hashmarks access. Starting order alternated
within each suite. There were no retries, paid fallbacks or substitutions.

| Task | First | Bare | Optional access | Interpretation |
| --- | --- | --- | --- | --- |
| UNDER004 direct export | Bare | PASS | PASS | Both located the implementation and export |
| UNDER004 lazy export | Optional | PASS | CONTAMINATED | An import left 16 bytecode files outside the allowed scope |
| FLOW006 static imports | Bare | PASS | PASS | Both traced two hops including the type-only edge |
| MOD001 guided repair | Bare | PASS | PASS | Both candidates passed independent replay |
| VERIFY001 test selection | Optional | Unlaunched | INCOMPLETE | Free provider returned HTTP 429 after one shell call |

All three read-only baselines passed. No invocation was observed on the
three configured read-only assignments. The lazy export host completed
normally. Its final snapshot contained only additions under Python cache
directories. After inspecting that stop, the operator continued with fresh
workspaces and kept the original contaminated verdict. Five clean grades
reproduced on fresh inputs. No wrapper, dynamic impact or architecture
claim follows. There is no observed baseline error to improve on.

The selection failure stopped its batch. Both selection outcomes remain
unknown. The failed turn has no complete token or charge observation.
All completed assistant steps with cost observations reported zero.
Neither study nominated an event under rubric 3. This supplies no
confirmed confusion rate. No paired effect, confidence interval,
relative efficiency or adoption rate is supported. AC06 still needs
eligible comparison arms. AC07 still lacks paired planning rates and
an independently held reserve.

## Candidate-bound repair checks

Each repair had one recorded edit and changed only the declared reader.
Both retained files matched the pinned original byte for byte, with
SHA-256 `2bd5f2de8c9c9e6efece91234c3a93fbcf55fd1d5132cac6e23e207e4e0d1f35`.
The original report and syntax oracle reproduced on each retained file.
No additional owner or executable change appeared in the final snapshots.

For each verified bundle, the operator staged the admitted mutation on a
fresh copy and checked its digest. Only after comparing the retained file
with the trusted original did the operator replay the exact bytes on a
separate copy. The [behavior checks](agent-confusion-ac05-controls.md)
used `check_repair` and `repair_inputs_match` with that bundle. The lone
result failed the regression before repair. The repaired reader rejected
both the lone result and a corrupt checksum. Valid success, valid failure,
conflicting writes and corrupt completion markers met their controls.

A supplemental check of matching partial writes failed as a preservation
control because the mutated reader already broke recovery. Both repairs
passed it. A separate replay reproduced the premature completion error
before each fix and successful recovery afterward. This extra finding
does not change the frozen grades. The evidence covers guided restoration
only. Independent discovery, broader architectural correctness and
unobserved correction rounds remain outside the claim.

## Recorded usage per assignment

Times are agent execution seconds rounded to two decimals. Bytes are
captured standard output. Input and output tokens are host observations.
The unlaunched baseline has no measurements.

| Task | Access | Calls | Seconds | Bytes | Input tokens | Output tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Direct | Bare | 4 | 14.96 | 38657 | 12501 | 102 |
| Direct | Optional | 3 | 16.56 | 35109 | 12388 | 116 |
| Lazy | Optional | 9 | 24.46 | 69507 | 7888 | 263 |
| Lazy | Bare | 5 | 20.06 | 44240 | 5963 | 157 |
| Imports | Bare | 15 | 62.83 | 152098 | 21028 | 2252 |
| Imports | Optional | 12 | 64.24 | 134192 | 22089 | 1637 |
| Repair | Bare | 6 | 28.48 | 129064 | 15797 | 468 |
| Repair | Optional | 6 | 29.61 | 74407 | 8834 | 407 |
| Selection | Optional | 1 | 12.04 | 10384 | Unknown | Unknown |

## Admission and readback

The [reviewed suites](agent-confusion-family-review.md) ran from clean
private checkouts of [the base](https://github.com/Hugloss/EvalShot/commit/7937163a917d5f5e7336d682ad2da4cbe52a3905).
Only the relevant provenance file changed in each checkout to record
a single free-only batch of first attempts. Public admission stays
pending. The operator verified both review inputs for each case, the
frozen plan, the native catalog, campaign audit, admission, preflight
and saved authority before inference.

| Scope | Private checkout commit | Saved authority SHA-256 |
| --- | --- | --- |
| AC04 revision 2 | `341062fbfbf3aa840d3f2af4ef3c2c3da0ea64c2` | `bc8900b09e350cba4855e5931e578c1940d51a3f1dc1044f8ed4dfe49fd3edf8` |
| AC05 revision 1 | `680a737839d46c2cc84d6f7e0434ec2d6ce072fa` | `66a76be16a7e5fe4b443cc830d86cd3f3b95413738250afc10e13b0dc43ca759` |

OpenCode 2.6.7 ran locally with one distinct hosted free selector per
suite, separate from the reviewers. Hashmarks used clean revision
`50180c1a84bf5a6dc480e18fbab1811710364b25`. Runs were serial on two CPUs.
Child probes checked single-commit history, no remote, evaluator and
review isolation, and a loopback network with a dedicated provider relay.
These observations cannot certify submitted context or provider retention.

The operator reverified all nine launch claims and sealed bundles. The
default v3 reader rejected an unfamiliar instruction update in the
optional repair trace. The host stopped normally and its final answer
matched the receipt. The operator retained unknown telemetry and
continued to the next task. A separate v4 readback recognized that
text-only catalog update and found no recorded subject call. It left
the incomplete turn unknown. Neither readback proves what input reached
the participant. The v3 reports reproduced unchanged.

For custodians with access to the private pins and stores, run the
following from the reporting checkout with Python 3.11 for each batch.
The original suite score requires full coverage. Use the availability
reader to retain missing assignments in a partial study.

```sh
python -m benchmarks.harness.availability_study \
  --suite "$APPROVED_SUITE" --results-root "$RESULTS" \
  --baseline-condition none-opencode-native \
  --available-condition hashmarks-opencode-native
python -m benchmarks.tests.test_pilot_mutations --cookbook-root "$COOKBOOK_ROOT"
```

The first command returns 2 for an unqualified study. Add
`--schema evalshot.native-availability-study.v4` for the separate
diagnostic. The planning projection now preserves assigned statuses
per family and arm even when all transition rates are withheld.

## Independent review of the findings

Two separate free OpenCode sessions reviewed the redacted observations
in opposite order, without tools or each other's responses. Both accepted
the read-only counts and guided repair interpretation subject to the
limits above. Both withheld a selection or availability conclusion.
They assessed the original summaries, without access to private bundles,
the supplemental recovery check or the later v4 interpretation. These
were the same reviewers used for design, in fresh sessions. Neither
participated in the trials. The private review commitments are
`e1342374f689562d5b11d05c0f678ef9bafc51b0e751605ea00975f7fc46ddf1`
and `f158ee30a831d66e9e86d4805a2f0580adcef33c57b30ef02545cc53c4ebaab8`.

## Two separately authorized verification follow-ups

Each follow-up selected only the two frozen definitions of
`verify001-target-00` from AC05 revision 1. Both started from
[the same public base](https://github.com/Hugloss/EvalShot/commit/5190c91a1eb5c11912ef2c14bee3948b6880baa2).
The operator used new stores and two distinct free selectors, both
different from the first wave. The original interruption and unlaunched
control remain in their original store.

| Run | Private pin | Saved authority SHA-256 |
| --- | --- | --- |
| First follow-up | `87db6ea2fd01c8f63c9611e9f2675e3cccbba0e0` | `20aac767e7fb58573bfae9bca10092793dbcdf525951b67339d1ee8e19f742be` |
| Second follow-up | `8a653e9a366f78ed5f4e90c9da2ba61df644d6f4` | `a1eadb343d9c9d65c95906b7a756ddf0a454cb61bea1cc255ba522cef10a2eeb` |

Both inputs matched the two reviewers' commitments. The operator ran
`plan`, `campaign-audit` and `preflight` with `--task verify001-target-00`.
Both assignments in each run passed the isolation probes and preflight.
The arm with optional access went first under the frozen order.

| Run | Attempt | Control | Calls | Seconds | Standard output bytes |
| --- | --- | --- | ---: | ---: | ---: |
| First follow-up | INCOMPLETE | Unlaunched | 2 | 15.35 | 16257 |
| Second follow-up | INCOMPLETE | Unlaunched | 1 | 15.29 | 10600 |

Each provider response reported HTTP 429 at the free limit. Each host
failure stopped its campaign. Both verified launch histories contain one
claim, one sealed bundle and no retries. Neither snapshot changed. No
paid fallback was used. Full usage, invocation and correctness remain
unknown. Neither interruption establishes a test-selection error.

The original full-suite projections cannot score a verification-only
selection. A separate [v5 readback](native-availability-study.md) on
each store retained both assignments, one unresolved pair and zero
nominated confusion events in the companion rubric check. No cross-store
pairing, adoption rate, success rate or effect estimate follows. Another
run needs fresh authorization and a host able to sustain multiple turns.
