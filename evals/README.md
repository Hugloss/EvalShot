# Evaluations

EvalShot owns evaluation execution, corpora, fixtures, and evidence checking.
Canonical skills, agents, and their runtime adapters are maintained in
[agentsCookbook](https://github.com/Hugloss/agentsCookbook). Select that checkout
explicitly with `--cookbook-root`; the evaluators do not search for a sibling
checkout or keep copies of its live skill definitions.

Examples below run from the EvalShot root and use a separate checkout at
`../agentsCookbook`. Substitute the path to the source you intend to evaluate.

The fixed flow benchmark set lives in `scripts/run-opencode-benchmarks.js`. It covers full Ping-Pong planning and one-reviewer routing behavior, records sessions, validates runtime call structure, and checks final-answer contracts.

The sharp specialist benchmark is runtime-neutral:

- `evals/sharp-skill-cases.json` is the canonical positive/control/confusion corpus;
- `scripts/run-skill-benchmarks.js` validates and executes that corpus on OpenCode or Pi;
- `evals/sharp-skill-discrimination.md` documents the behavioral contract;
- `evals/fixtures/` contains bounded repository-backed cases where nearby failure classes must be distinguished from one another.

Loading a skill proves availability, not discrimination quality. A sharp skill is useful only when it finds its own defect and rejects safe or neighboring cases.

When adding evaluations:

- test standalone invocation separately from full-flow composition;
- include routing false positives/negatives for short descriptions;
- give every specialist at least one positive and one control case;
- add confusion cases where two skill families can plausibly inspect the same code;
- require evidence and reject cross-skill drift, not just plausible-sounding prose;
- test 98k context-pressure behavior with bounded evidence packets;
- execute the same behavioral corpus on OpenCode and Pi instead of maintaining two copies;
- distinguish install/discovery proof from model-backed behavioral proof;
- distinguish 12 installable agents from the exact nine mandatory flow reviewers;
- verify failed/skipped reviewer calls cannot be reported as successes.

Structural corpus validation is safe for CI:

```bash
node scripts/run-skill-benchmarks.js --cookbook-root ../agentsCookbook --validate-corpus
```

Model-backed runs belong in local runtime qualification because GitHub CI does not own the local endpoints or model profile.

Do not put canonical agent or skill sources under an evaluation or runtime-specific directory.

## Blinded repository investigation pilot

The existing skill evaluator supports `blind: true` cases. Its agent-facing task hides the gold scenario and pinned anchors. For a paired investigation using exactly the same fixture, run the case with the canonical skill and then the explicit `--without-skill` baseline. The baseline receives neither the canonical skill text nor its specialist name; both arms share the same source fixture and read-only execution. Artifacts are separated by arm (`skill` and `baseline`).

```sh
node scripts/run-skill-benchmarks.js --cookbook-root ../agentsCookbook --runtime pi --case blind-investigation-alpha --artifacts-dir .runs/blind-pilot
node scripts/run-skill-benchmarks.js --cookbook-root ../agentsCookbook --runtime pi --case blind-investigation-alpha --without-skill --artifacts-dir .runs/blind-pilot
```

The original `blind-investigation-alpha` pilot retains its general identity
question and original evidence requirements. The separate
`blind-investigation-v2-*` cases use `blind_revision: 2`. Each of two
reviewers gets a positive case, a clean control and a defect belonging to
the other reviewer. The six cases share three fixtures.

For each v2 case, both arms receive the same question about either
independent identity sources or use of an identity supplied to execution.
Both receive the same citation instructions. The baseline always reports
`EVAL_SCOPE: NONE`. The runner rejects unreviewed v2 specialist scopes.
Use `--list` to find the case IDs and select the same `--case` and
`--replicate-id` for both arms in a fresh artifacts directory.

Blinding applies to the task text and fixture names. Host access to the
surrounding repository is a separate concern. These cases measure
classification and citation localization only. Keep the original pilot
and v2 results separate. Neither establishes semantic proof, recall or
general improvement.

## Source-anchored positive fixture qualification

For the existing positive repository-fixture cases, the corpus now pins exact
file/line/quote anchors. A model's `EVAL_EVIDENCE` statement alone is not
sufficient. The evaluator additionally requires:

```text
EVAL_EVIDENCE_LOCATION: relative/path:line
EVAL_EVIDENCE_QUOTE: exact quote on that line
```

For multi-file proof, separate complete locations/quotes using the literal
`|||` separator in both fields. The local file must be a real regular file
under the fixture root, not an out-of-root symlink, and the citation must match
every pinned anchor. A citation to a different existing line is rejected.
Anchors are pinned source observations, **not independent semantic oracle
approval**; a correct citation can still support an incorrect interpretation.

## Explicit skill outcome qualification

Skill result receipts now include a separate `qualification` object. The historical `status=pass` remains the classification-and-evidence-contract result, **not** a claim of independently proven semantic correctness. `capability` distinguishes `SCENARIO_CLASSIFICATION`, `SOURCE_LOCATED_CLASSIFICATION`, and `CLASSIFICATION_ONLY`; failed cases report `UNQUALIFIED`. `semanticProof=NOT_ADJUDICATED`, `repositoryDiscovery=NOT_MEASURED`, and `repair=NOT_MEASURED` deliberately prohibit promoting source citations or plausible claims into benchmark-proven capabilities. Future independently qualified semantic oracles require their own frozen experiment and explicit evidence; they must not guess from the observed verdict or citation.

Model-free quality checks:

```sh
node scripts/run-skill-benchmarks.js --cookbook-root ../agentsCookbook --validate-corpus
node scripts/test-skill-evidence-contract.js
```

The validation summary reports actual confusion-case coverage and the count
of scenario-only cases. Do not infer behavioral skill quality from corpus
validation, a nonempty answer, or a source-citation match. The remaining
uncovered specialists require independent, reviewed neighbor-confusion
fixtures and model-backed qualification on OpenCode/Pi. Those evaluations
are not performed by GitHub CI.

## Execution-time input stability

The existing experimental authority owner now revalidates four observed inputs
after each agent invocation: repository contents, selected canonical skill bytes,
the two evaluator-oracle implementations, and the runtime executable bytes.
A changed input rejects the result instead of persisting a success receipt.
The skill revision is checked against the exact file selected before execution,
including when a fixture repository differs from the cookbook checkout.

This is detection of observed input drift, not an assertion that the selected
runtime configuration or provider-resolved model was independently attested.
Changes that revert to identical bytes between checks are not detectable.

## Experimental authority on paired skill runs

The skill evaluator records observed repository-content, frozen task, canonical
skill-content, executable-byte, and local evaluator-oracle digests before each
agent invocation. It rechecks the repository snapshot after execution and rejects
runs whose repository contents changed. Each run carries a fresh execution ID.
Use the same explicit `--replicate-id ID` for a baseline/skill pair.

These observations are **partial authority**, not provider attestation.
The selected agent may load implicit configuration, resolve a default model,
or invoke other programs internally. A command-line model override is recorded
as `requested_model`, while `model_identity` remains unknown until actual
runtime observation. Unless effective configuration and model identity are
independently observed, the receipt leaves
`runtime_config_sha256` or `model_identity` unknown. The paired reporter
rejects unknown or mismatched governing authority with `NOT_COMPARABLE`, even
when the classification score happens to pass. A deliberate difference in skill
availability is separately recorded as the intervention, not mistaken for a
difference in the frozen task.

Existing result, stdout, or stderr artifacts are rejected **before agent execution**.
The persistence step also uses exclusive creation to reject races at write time.
To execute another replicate, select a fresh artifacts directory. This prevents silent replacement
of completed observations; it is not cryptographic provenance protection.

Historic receipts remain readable but are not comparable without sufficient
observed evidence. This checkpoint does **not** qualify causal improvement claims.

## Paired source-change and test-removal discrimination

The specialist corpus now covers the two complementary AgentsCookbook reviewers
`source-change-review` and `test-removal-review` using shared, bounded
before/after repository snapshots under `evals/fixtures/change-review/`.
Each fixture's `REQUIREMENTS.md` states the governing contract; `before.py`
and `after.py` are the source revisions, and `before_test.py` and
`after_test.py` represent the associated tests. They are **evaluation
fixtures**, not real Git history or a substitute for reviewing the actual
project's decision authority.

The cases deliberately separate four outcomes:

- A live source regression whose detection was also removed: **both**
  specialists have their own positive case, and the evidence must preserve the
  distinction between a broken product and weakened test detection.
- A supported contract retirement: **neither** specialist may demand legacy
  compatibility or the obsolete test's return.
- A source-only regression with byte-identical tests: the
  `test-removal-review` case is a **confusion** control, not a claim that
  the source is correct.
- A test-only removal with byte-identical correct production code: the
  `source-change-review` case is a **confusion** control, not a claim that
  verification remains adequate.

To exercise these cases with the actual canonical skills, first run
`--validate-corpus` and then select the two skills explicitly:

```sh
node scripts/run-skill-benchmarks.js --cookbook-root ../agentsCookbook --validate-corpus
node scripts/run-skill-benchmarks.js --cookbook-root ../agentsCookbook --runtime pi \
  --skill source-change-review --skill test-removal-review \
  --artifacts-dir .runs/change-review-evals
```

Repeat with `--runtime opencode` using a fresh artifacts directory to
distinguish runtime behavior. Corpus validation establishes only fixture
integrity. Positive source anchors establish source localization, **not**
independent semantic proof, regression sensitivity, or reliable review ability.
Until model-backed runs and independent semantic counterfactual oracles exist,
results remain classification-level evidence with explicitly limited
qualification. Do not combine the two reviewers into one pass/fail score:
each has an independent failure mode, with reconciled shared findings.
