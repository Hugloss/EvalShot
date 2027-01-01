# Blinded ChatGPT decision replay · 1 January 2027

**75 of 96 answers passed the strict oracle.** Readers supplied the expected
citation IDs in 95 answers when order is ignored. Eighteen of the 19 wrong
decisions included exactly those IDs. Selecting the relevant lines was
usually possible here. Interpreting them still failed in specific ways.

This is a supplementary experiment for [M6](https://github.com/Hugloss/EvalShot/issues/175)
using the [reviewed pilot](PILOT.md). It measures responses to controlled
evidence. Neither product choice nor an improvement attributable to
Hashmarks was tested. Keep the separately admitted host campaign open.

## Where the errors occurred

- **Late registration.** All eight readers shown the registrations
  identified them. All eight readers with the decisive line withheld
  correctly requested more evidence. Both retrieval methods in M5 missed
  these registrations under the eight-match cap. This points to testing
  retrieval or continuation on these cases.
- **Equal-count replacement.** Only two of eight readers shown both callers
  selected replaced. Six selected direct while citing the expected IDs.
  Both M5 strategies retrieved all four required excerpts on their first
  request in each case. Test an explicit before/after comparison while
  keeping the source lines fixed.
- **Insufficient evidence.** Eleven of 48 readers with a missing fact
  answered absent. Six of those eleven were on the two shared-line cases
  where the binding was withheld. Separately, two readers given a direct
  call also answered absent. Test whether a concrete coverage warning
  reduces unsupported absence without losing true absence detection.
- **Grouping.** Flat packets passed 38/48 and grouped packets 37/48.
  There is no demonstrated grouping advantage here. Do not select a
  default presentation from a one-answer difference.

### Frozen scores

| Cell | Supplied evidence | Strict passes | Gradeable decisions | Supported resolutions | Warranted uncertainty |
| --- | --- | ---: | ---: | ---: | ---: |
| A | Withheld, flat | 18/24 | 23 | 0 | 18 |
| B | Withheld, grouped | 18/24 | 22 | 0 | 18 |
| C | Present, flat | 20/24 | 23 | 20 | 0 |
| D | Present, grouped | 19/24 | 23 | 19 | 0 |

All 96 responses were received. The five lists with unsorted IDs failed
the strict oracle and left the M3 decision ungradeable. Among 91 gradeable
decisions M3 counted 39 resolutions, 36 justified requests, 16 wrong
decisions, 11 unsupported absences and five false confirmations. Error
flags can overlap. A supported resolution is impossible in A or B by
design. The complete packets are also 1–72 bytes shorter in each case.
Only the grouping comparisons hold byte length constant.

The [predeclared analysis](ANALYSIS.md) needs both repeats for each
relevant cell. None of the five full-population decision contrasts have
a complete estimate. Do not treat the five ungradeable decisions as ties.
The table reports case counts for justified decisions. The last row uses
positive and negative signs in place of wins and losses.

| Contrast | Complete cases | Wins or positive | Ties | Losses or negative | Incomplete |
| --- | ---: | ---: | ---: | ---: | ---: |
| Coverage, flat | 10 | 3 | 6 | 1 | 2 |
| Coverage, grouped | 10 | 2 | 7 | 1 | 2 |
| Grouping, withheld | 11 | 1 | 10 | 0 | 1 |
| Grouping, present | 10 | 2 | 7 | 1 | 2 |
| Interaction | 9 | 1 | 7 | 1 | 3 |

### Post-hoc field inspection

All 96 target strings matched. All answers were JSON objects with the
expected field types. Comparing the action string independently of ID
ordering yielded 77 matches. Comparing sorted citation lists, retaining
multiplicity, yielded 95 matches. Of the five ordering failures, only
two had the correct action and citations otherwise. The other three
included two absent decisions in place of insufficient and one direct
decision in place of replaced. This field inspection explains the
difference between the raw action errors and the M3 error counts.
**All 21 original failures remain failures.**

Each entry below gives the number of strict passes in two repeats.
Hashmarks contributed 39/48 passes and tokenizer-engine 36/48.

| Case | Family | A | B | C | D |
| --- | --- | ---: | ---: | ---: | ---: |
| H1 | Rename | 2 | 2 | 1 | 2 |
| T1 | Rename | 2 | 2 | 2 | 2 |
| H2 | Receiver | 2 | 2 | 2 | 2 |
| T2 | Receiver | 0 | 1 | 2 | 1 |
| H3 | Registration | 2 | 2 | 2 | 2 |
| T3 | Registration | 2 | 2 | 2 | 2 |
| H4 | Replacement | 2 | 2 | 1 | 0 |
| T4 | Replacement | 1 | 0 | 0 | 1 |
| H5 | Shared line | 0 | 0 | 2 | 1 |
| T5 | Shared line | 1 | 1 | 2 | 2 |
| H6 | Absence | 2 | 2 | 2 | 2 |
| T6 | Absence | 2 | 2 | 2 | 2 |

## Protocol and limits

The controller froze the 96 assignments at
[EvalShot 190e68c](https://github.com/Hugloss/EvalShot/commit/190e68c285c3e1e3284ff2330bd9cb0c24e43fbe)
before dispatch. It requested 96 fresh ChatGPT agents with gpt-6-luna,
low reasoning effort and no parent history. Random opaque job identifiers
hid the condition, repeat, answer key and earlier answers. Source identifiers
were visible. Readers could recognize the fixtures or infer packet
properties. The agent instructions restricted access to a single local
packet and answer transport. This is instructional blinding. The transport
does not enforce filesystem isolation or attest to other tool use.

Each agent read a short transport instruction, the frozen system instruction
and one original prompt through a local command. A second command stored
the exact first answer before returning an acknowledgement without a grade.
No retries or replacements. The controller compared the envelope digests,
ordered definitions and events after the last submission. All reads and
submissions matched the frozen order. No read-to-submit span exceeded
30 seconds. At most two packets were open at once. All recorded local
commands used CPUs 0 and 1. Remote compute, effective model and effort,
context, sampling limits, full token usage and isolation are unverified.
The transport differs from tool-free provider delivery. No native host
receipts were manufactured.

Total packet bytes were 157,572 UTF-8 bytes excluding the instructions
and transport. Answer bytes totaled 11,045. Both are byte counts. No
estimate of provider tokens, cost savings or latency follows. A separate
audit compared the original submissions to both reviewers' agreed M5
judgments and reproduced the strict counts and ordering errors.

## Reproduce the analysis without calling a model

Keep original prompts, submissions and event logs in the separate private
evidence archive. The controller freeze SHA-256 is
`7bbd4389a11f8f2aaa5b7c9f0f064230f475b695d06f9b470259b657302f1c02`.
The [transcript reader](exploratory.py) accepts one ordered record for
every verified slot. Each carries definition_id, a unique opaque reader,
input_sha256 of the original packet and the exact answer string, or null
for a missing answer. It reuses the strict oracle, M3 diagnostics and M6
case analysis. The post-hoc checks cannot change the grade or fill a
missing contrast. The CLI accepts no usage or campaign claims.

From the EvalShot root with EVIDENCE set to the extracted archive directory,
run the following.

```sh
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_exploratory
taskset -c 0,1 python -B -m benchmarks.decision_replay.pilot_transcript \
  "$EVIDENCE/verified/records.json" \
  --sha256 50a022defcf6004a20923001aa574a2dc9ef8bb67d7c39455ff054df15178c29 \
  > replay.json
sha256sum replay.json
```

Expected report SHA-256
`37267eaa09d4bbf7381fb4ac11fa280306466680e2b40c3a786564a24edc35f8`.
The archive also contains a reconstruction script for the handoff logs.
The public synthetic tests exercise missing answers, duplicate keys,
citation order, mismatched and reused records, and a changed digest.
