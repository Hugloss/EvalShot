# Development pilot for caller evidence

This is a source-controlled development set. Twelve distinct edits are
authored against real function declarations. They are static contrasts
in bounded workspaces, not claims about historical changes, runtime
dispatch or repository-wide recall. The earlier review751 and mixed
questions and the two initial packet controls are excluded. Reserve
future changes on other targets in **different modules** for confirmation.
No held-out changes were retrieved or selected here.

## Freeze before retrieval

Use every entry in [the source recipe](pilot_sources.py) in [review
order](pilot.py). One complete production module and four overlay files
form each workspace. The original and edited endpoints live in prior.py
and client.py. The independent catalog and auxiliary files supply neutral
and same-name evidence. The [anchor list](pilot_anchors.json) records the
path, symbol, declaration line, complete module SHA-256 and exact excerpt
at the two repository commits. Offline packets use a line-preserving
projection of that excerpt. Retrieval requires the whole pinned module.
Overlay source and reviewed decisions are bound by the M1 manifest pins.

| Family | Hashmarks | tokenizer-engine |
| --- | --- | --- |
| Renamed import | H1 encode_text | T1 correct_word |
| Receiver identity | H2 validated_position | T2 compile_context_sets |
| Late registration | H3 displayed_caller_lines | T3 decide |
| Equal-count replacement | H4 encode_field | T4 prepare_compound |
| Shared location | H5 validated_range | T5 correct_text |
| Closed absence | H6 manifest_family | T6 coverage_curve |

Two independent agent reviewers inspected the sources without the answer
key or retrieval results. Each then checked the final 24 distinct evidence
sets. Both supplied the same SHA-256 over sorted lines containing the
case and A or C, decision, and sorted minimal IDs separated by spaces,
with a final newline. The [test](../tests/test_decision_pilot.py) verifies
`6f27f97a548e1ef4ef6e4c3291c24e6a9274c80d5e14f96aa1c06f80c66adc00`
and grades all four presentations and repeats with M3. These are agent
checks, with no claim of independent human review.

Both reviewers required the client import and routine, plus the prior
import and routine for replacements. Shared-line tasks remove the import
and retain the focal routine ID. Other omissions remove the routine.
Omissions require insufficient with the remaining evidence. A lexical
absence applies only to the whole named routine. Target tags are candidates.
A line matching two targets does not establish a binding by itself.

Rejected designs retained here for audit. The original replacement
instruction conflicted about partial citations. It now explicitly requires
both imports and every visible routine. The first neutral substitution
exposed the treatment by catalog path. Rotating it by schedule position
still exposed the treatment within each repository. The final rotation
uses the same pattern in both repositories. Each neutral path occurs in
four of six withheld and two of six complete tasks per repository. Partial
correlation, question type, line numbers and length remain possible cues.
The prior alias is never shown with a withheld client binding. All twelve
edits remain in the set. No selection uses retrieval success.

## Two fixed strategies

Both strategies receive the same sorted scope enumerated from the entire
workspace and the same public symbol. No gold path, location, family,
required ID or decision enters the query policy. Start with the symbol
leaf. Follow up once with the most frequent alias in visible matching
from imports, resolving ties by first appearance. Otherwise use the module
leaf. We rejected ignoring a particular catalog alias during design because
it would supply fixture knowledge to the policy.

Compare [literal line search](retrieval.py) with the pinned Hashmarks
[scoped occurrences component](pilot_observer.py). Use cold isolated
state without sync or a daemon. Take up to eight matches with one context
line on each side per request. Search counts matching lines while the
observer counts occurrences. Deduplicate locations per response and stop
at the first line beyond 1,024 UTF-8 bytes including path, line number and
newlines. Always make both requests. Record first and cumulative coverage.
Exact path, line and full text are required. Clipped lines are charged
without credit. A shared location can expose both focal and decoy text.
Complete coverage means all required excerpts were shown. This does not
grade their interpretation or certify absence.

Raw response sizes use canonical JSON of each native result, a list of
line tuples for search and the full structured packet for the observer.
Their representations differ. Compare excerpt bytes on the common
renderer separately. Do not equate any byte count with tokens.
No model execution, CLI/MCP transport timing or cold index benchmark is
part of this exercise.

## Rebuild

From EvalShot, first run the offline checks. The digest of the replay definitions alone
is `d963ff9fc7827dd5e645f3b50f194aea6c4d107264ebf2ff8cbf60dd78effa2e`.
Twelve cases times four cells times two repeats yield 96 distinct
definitions. The second order reverses the first. Each repository
contributes three cases per manipulated row position. A real study
requires a new declared model and plan before observation.

```sh
taskset -c 0,1 python -B -m benchmarks.decision_replay.pilot
taskset -c 0,1 python -B -m unittest benchmarks.tests.test_decision_pilot
```

For coverage, put clean, trusted checkouts of
[Hashmarks](https://github.com/Hugloss/Hashmarks/tree/297c9cac186353d9e66e5a543c8e618f96dfc797)
and [tokenizer-engine](https://github.com/Hugloss/tokenizer-engine/tree/f208ecf6c41d60ee034d52e2843ae0c1eb4f7109)
under the same directory using those exact names. Use Python 3.12 without
site packages. The observer checks the imported module content digest.

```sh
ROOT=/path/to/checkouts
PYTHONPATH="$ROOT/Hashmarks" taskset -c 0,1 python -B -S -m benchmarks.decision_replay.pilot_coverage "$ROOT"
```

## Frozen comparison results

[Before retrieval](https://github.com/Hugloss/EvalShot/commit/ea7551eec4176c43126bfd8a2a5b2a73ec5110ac),
we committed the choices, plan, reviewed evidence and both query strategies.
That commit pins the retrieval policy separately from the replay digest.
On CPUs 0 and 1 with Python 3.12.16 and the 82 verified observer modules,
two independent builds gave the same printed coverage JSON, SHA-256
`b6315ef190ae9dfb50385438614162752ef1ac46a7602209e37ec63448805598`.
A third readback retaining the 48 responses reproduced every row and
byte count. Generated outputs remain outside Git.

**Neither strategy found more required evidence.** Each achieved complete
coverage in 8/12 cases at first response and 10/12 at equal budget. Each
repository contributed 4/6 then 5/6. Both strategies showed 10/12
decisive excerpts on each pass. H5 and T5 initially showed the binding
but lacked the shared routine. Their second queries supplied the missing
line and exposed the other target on it too. Both strategies increased
support coverage from 24/28 to 26/28 facts. Visible tagged distractors
increased from 24 to 26. Distinct tags on one line count separately.

The misses persisted on H3 and T3. The second queries found 616 and
349 matches respectively. The registrations ranked 302nd and 175th in
literal line order. Both strategies stopped at eight matches. The 1,024
byte budget still had room. Additional bytes alone would not have exposed
the registrations under that policy. The missing IDs were 5824e97b
and 6cb84ad2. The initially missing shared-line IDs were ed75a699
and ed5846bb. The other eight cases were already complete. On H2, H4,
T2 and T6 the follow-up selected the unrelated exported alias and added
no required facts.

| Case | Follow-up | Search excerpt bytes | Observer excerpt bytes | Search response bytes | Observer response bytes |
| --- | --- | ---: | ---: | ---: | ---: |
| H1 | pack | 534 + 194 | 534 + 194 | 660 + 369 | 5,374 + 3,953 |
| H2 | exported | 1,021 + 93 | 1,021 + 93 | 1,257 + 107 | 7,602 + 2,549 |
| H3 | rows | 750 + 307 | 750 + 307 | 878 + 1,022 | 5,659 + 7,991 |
| H4 | exported | 699 + 67 | 699 + 67 | 1,120 + 81 | 7,524 + 2,483 |
| H5 | bounds | 722 + 336 | 722 + 336 | 848 + 463 | 5,586 + 4,095 |
| H6 | family | 710 + 710 | 710 + 710 | 838 + 992 | 7,602 + 7,521 |
| T1 | repair | 981 + 246 | 981 + 246 | 1,321 + 590 | 7,225 + 4,771 |
| T2 | exported | 707 + 88 | 707 + 88 | 832 + 102 | 5,600 + 2,538 |
| T3 | gate | 628 + 275 | 628 + 275 | 756 + 958 | 5,440 + 7,901 |
| T4 | snapshot | 767 + 856 | 767 + 550 | 892 + 1,319 | 5,636 + 7,637 |
| T5 | proof | 677 + 300 | 677 + 300 | 802 + 427 | 5,522 + 4,045 |
| T6 | exported | 887 + 80 | 887 + 80 | 1,192 + 94 | 7,085 + 2,526 |
| Total | 24 requests per method | 12,635 | 12,329 | 17,920 | 133,865 |

Each addition shows first request plus follow-up. Both strategies scanned
111,388 source bytes, exceeded the excerpt limit on H2 and T1 first
requests, and returned zero internally clipped lines. The observer also
hit its match limit on the H6 and T4 follow-ups, making four truncations
against two for search. The 306-byte difference in rendered excerpts
came entirely from T4 truncation. All 24 observer responses reported stale
freshness and inadmissible negative evidence. The absence labels come
from independent reading of complete routines.

This is a null coverage contrast on constrained source slices. No claims
follow about voluntary use, the wider product, agent decisions, latency,
or model token savings. The model-free schedule has **zero live outcomes**.
