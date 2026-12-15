# Prior Swedish tokenizer controls v1

Freeze this projection against EvalShot `8f5f3c501a1291ca68dc65c0efdaeb48a0f1a05d`
for [#101](https://github.com/Hugloss/EvalShot/issues/101). The existing
[public screen](PROTOCOL_SV_EXPOSURE.md) covers four EvalShot inventories.
Six additional public, first-party exercises belong to
[tokenizer-engine](https://github.com/Hugloss/tokenizer-engine/tree/29e67a8e5a05f0bbc8752497099277d8148f1832).
Treat them as previously exposed controls for exclusion only.

## Pinned owner inputs

Use the following order at owner commit `29e67a8e5a05f0bbc8752497099277d8148f1832`.
The links describe the authored controls. Paths are relative to the owner root.

| Study | Path | Rows | Git blob |
| --- | --- | ---: | --- |
| [BENCH046](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/experiments/wsd010_public_transfer/PROTOCOL_WSD012.md) | `benchmarks/context_challenges/cases.jsonl` | 56 | `b9c96cd03bb62bb39bfebcc0175d7f2f40ac361f` |
| [BENCH050](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/docs/MEANING_CHOICE_BENCHMARK.md) | `benchmarks/context_challenges/meaning_choice_cases.jsonl` | 65 | `7d17226797868b3952dfcd0d1ee351cabdc645fe` |
| [SEM001](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/benchmarks/semantic_choices/PROTOCOL_SEM001.md) | `benchmarks/semantic_choices/cases.jsonl` | 36 | `d82748b4943ced5b2e1e89539e09d836afc27c3d` |
| [WSD010](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/experiments/anchored_cue_evidence/PROTOCOL_WSD010.md) | `experiments/anchored_cue_evidence/cases_050.jsonl` | 44 | `8e2910bb05cf77641ed6cf8e9044f1ebb0cff5dc` |
| [WSD013](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/experiments/source_disjoint_cues/PROTOCOL_WSD013.md) | `experiments/source_disjoint_cues/cases_013.jsonl` | 38 | `6c8c74a34a29b0043c203ea84216aa9b0465faa3` |
| [WSD021](https://github.com/Hugloss/tokenizer-engine/blob/29e67a8e5a05f0bbc8752497099277d8148f1832/experiments/mention_local_frames/PROTOCOL_WSD021.md) | `experiments/mention_local_frames/cases.jsonl` | 36 | `8adc7e2595784b84df3fd01b7c8bd953b7afc19c` |

## Projection

Supply `prior_controls.project(files)` with a dictionary mapping exactly
the six `prior_controls.PATHS` to original file bytes. Require at most
32 KiB per file, the exact Git blob identity and row count, strict UTF-8
JSON objects and at most 1 KiB per row. Reject drift or malformed inputs
without echoing data or returning partial results. The function reads no
paths, executes no owner code and fetches no source.

Return one pair of tuples per row in the table order and then file order.
Use the passage in `text`, except for WSD021 which uses `source`, and the
single target spelling in `focus`. Preserve all 275 rows, including repeated
passages and multiple occurrence positions. Keep the projections in memory
only. Exclude choices, labels, IDs, explanations and other metadata. Never
treat the row count as independent support.

For the one WSD013 passage containing a deliberate NUL separator, project
two screening aliases in order, first replacing NUL with a space, then
removing it. Count the row once even when both aliases match. Preserve the
original bytes for identity checks. All other passages project as a single
string. Require each string to pass the public screen's normalization
checks. These aliases never change the original exercise or its scoring.

These six sources do not supply a reviewed common inventory of roots,
lemmas, expression variants or origin families. A surface match calls for
review. Its absence cannot establish isolation, rights, model quality or
eligibility for a hidden test. SweWiC and other training or prior exposure
records remain separate.
