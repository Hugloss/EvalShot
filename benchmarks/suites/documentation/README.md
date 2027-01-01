# Documentation decisions

Can a reader combine documented rules and recognize what the evidence leaves
unknown? Each question describes a situation, followed by two or more
claims to judge and cite. A complete answer needs multiple documents.

The [offline controller](../../documentation.py) uses the existing EvalShot
Git, identity and immutable receipt helpers. The caller replay oracle handles
a single target, an action and evidence IDs. This suite grades multiple
decisions with physical source citations, including unknown as a correct
answer where warranted. It has no dependency on a retrieval tool or live
model. It does not start agents, set runtime limits or authorize a trial.

## TOC-002 · Hashmarks v1

The first subject is [Hashmarks at b4a4038c](https://github.com/Hugloss/Hashmarks/tree/b4a4038c94646c4805227cc854113c0e038a082c).
Keep the development examples separate from the [direct locator controls](../../../docs/toc-001.md).

| Family | What a reader must distinguish | Development | Held out |
| --- | --- | ---: | ---: |
| Procedure | Similar operations with different requirements | 2 | 4 |
| Scope | The same input under different counting or representation rules | 2 | 4 |
| Uncertainty | A supported negative versus an unresolved question | 2 | 4 |

The [development cases](hashmarks-v1/dev.json) contain 17 judgments.
The 12 private cases contain 36. The [freeze](hashmarks-v1/freeze.json)
commits to both ordered lists, the common instruction, family counts and
the Git commit and tree. The private file stays with the evaluator.
Verification of the public split alone says nothing about availability
of the private file. The previously published lookup questions remain
controls and do not enter either split.

## Verify and grade

Run from the EvalShot root with Python 3.11 and a trusted local clone that
contains the source commit. Git reads the specified objects directly.
A clean reader workspace and the actual evidence delivered to a reader
must be established separately by the evaluation harness.

```bash
suite=benchmarks/suites/documentation/hashmarks-v1
pin=52a33143f78ac789092241eb02ca301d72c08d12415d63c7db531a4d426c4a25
args=(--suite "$suite" --digest "$pin" --source "$HASHMARKS_CLONE")
taskset -c 0,1 python -m benchmarks.documentation verify "${args[@]}"
taskset -c 0,1 python -m benchmarks.documentation screen "${args[@]}"
taskset -c 0,1 python -m benchmarks.documentation questions "${args[@]}" > "$CONTROL/questions.json"
taskset -c 0,1 python -m benchmarks.documentation score "${args[@]}" \
  --responses "$CONTROL/responses.json" --receipt "$CONTROL/new-result"
```

Use a private control directory outside both repositories. Choose two
available CPU IDs. For confirmation, append `--holdout "$CONTROL/holdout.json"`
to the common arguments. This verifies both splits together and selects
only the held-out cases for questions, text screening or grading. Keep
the question export, responses and receipts away from the reader workspace.
Only send the value for one question to its assigned reader. The controller
keeps its key, a digest of the freeze, split and visible prompt.

Supply a JSON object keyed by those question digests. Each value is an
array in the same order as the claims. A response for a hypothetical
two-claim question could look like this.

```json
[
  {"answer": "yes", "path": "docs/storage.md", "start": 2, "end": 4},
  {"answer": "unknown", "path": "docs/recovery.md", "start": 17, "end": 20}
]
```

A strict pass requires every label and citation. Each source span is
1-based, inclusive, at most 12 physical lines, and must cover an entire
accepted passage in the named file. Alternative passages can be frozen
before evaluation. A relevant passage absent from the key is a possible
scoring miss. Record it for independent review and keep the original
verdict. A citation match alone cannot establish what the reader saw.

Missing assignments stay INCOMPLETE. An invalid shape, count, label or
coordinate stays INVALID. A readable wrong decision or wrong supporting
passage fails. The diagnostics count readable labels even alongside a
format error. They separate wrong decisions with correct citations from
unsupported answers and unwarranted certainty. Unknown keys and duplicate
JSON fields invalidate intake. Keep raw replies and record any parser
failure in the external trial record. An exit of zero from score means
the report was written. Consult the statuses in the receipt for outcomes.

## Freeze another subject

1. Select the trusted Git commit and tree. Review independent facts from
   its documentation. Choose situations with distinct rules and credible
   competing interpretations. Group variants and close paraphrases in the
   same split. Keep direct lookups as controls.
2. Follow the development file format for both lists. Use unique IDs and
   questions, family labels and distinct claims. Each support entry names
   an exact path, inclusive bounds and SHA-256 of the Git blob's selected
   LF-delimited lines joined by LF without a final LF. Declare all approved
   alternatives. No single path may support every claim in the question.
3. Use `benchmarks.harness.identity.digest` over each ordered list, the
   instruction string and the completed freeze object separately. Retain
   the final pin independently. Store only public development material and
   the freeze in Git. Give new content or grading rules a new version.
4. Verify both splits and review the cases manually. The boundary check
   uses apparent ATX headings, including any heading-like lines in code
   samples. The optional Markdown screen checks for literal text shortcuts
   after case folding and whitespace normalization. It cannot detect all
   equivalent summaries. A new suite may use other text formats for
   verification and scoring. The screen only covers tracked Markdown.

## Qualification and negative controls

The initial review found shared section exposure in a draft pair.
Replacing the development scenario separated the splits. Another review
found a valid second citation for the development retry scenario. Both
passages are admitted. The frozen cases cite 25 documents. Across all
120 tracked Markdown files, no single file repeated an accepted passage
for every claim in any question, no complete claim was copied verbatim,
and no accepted passage was contained in a single heading.

The following checks use scripted inputs on the public split.

| Input | Strict outcomes | Diagnostic |
| --- | --- | --- |
| All keyed labels and citations | 6 passed | 17 correct |
| Change each first label only | 6 failed | 6 wrong judgments with correct citations |
| Change each first cited path only | 6 failed | 17 correct labels, 11 matching citations |
| Replace the first start line with a boolean | 6 invalid | All 17 labels still readable |
| Omit alternating assignments | 3 passed, 3 incomplete | All 6 questions retained |

Giving every claim a correct citation but a constant yes, no or unknown
label yielded zero fully correct questions for each rule across both
splits. These checks exercise the grader. No reader has been evaluated.

For a later comparison, give search alone, current TOC plus search and
compact TOC plus search identical questions, source access, follow-up rules
and budgets. Allow targeted reads, regexes and query refinement. Report the
fully correct question count first. Distinguish observed retrieval coverage,
citations, interpretation, formatting, actual usage and local cost estimates.
Record every failed assignment. Do not trade lower accuracy for a savings
claim. Freeze the candidate before opening the held-out questions to readers.
