# LING002 source readiness v1

This offline check addresses the initial source assessment in
[LING002](https://github.com/Hugloss/EvalShot/issues/83) and
[SWLANG001](https://github.com/Hugloss/EvalShot/issues/85).
The design starts from EvalShot `db3e2c764439b36a8e6db4eeed54768c3ad81225`.
It leaves the frozen public benchmarks, oracles and campaign admission unchanged.

## Current disposition

See the [edition-specific status](SWEDISH_SOURCE_EDITIONS.md#scope-check-for-issue-100).
The offline checker still reports only structural completeness. The local
verification and its exclusions are separate from campaign admission.

## Historical starting point

Both sources have discovery records. As of 15 December 2026 the linked issues
provide no reviewed permission or verified original-byte receipts for either.
Keep each source independent. A missing morphology receipt blocks that source
alone. Authored controls, split checks and simulated host integration can proceed.

| Edition | Required views of one source | Evidence still needed |
| --- | --- | --- |
| [CoDeRooMor v.01](https://sprakbanken.se/en/resources/coderoomor) | Lemgram and morpheme CSVs | [Review](https://github.com/Hugloss/data-index/issues/446) learner and coursebook provenance, then [verify](https://github.com/Hugloss/data-acquisition/issues/562) both originals and their alignment |
| [SweFN 2.0](https://sprakbanken.se/en/resources/swefn-2-0) | JSON and TSV archives | [Review](https://github.com/Hugloss/data-index/issues/447) example sentences and lexical dependencies, then [verify](https://github.com/Hugloss/data-acquisition/issues/563) both archives, members and schemas |

Use the publisher's **archive** spelling `swefn-2-0.json.zip` and
`swefn-2-0.tsv.zip`. The uncompressed file descriptions use `2.0`.
Never count different representations as independent samples.

## Operator procedure

Generate one empty reference form per edition and intended use. Keep the
completed forms, reports and all underlying evidence in authorized private
storage. The form is an EvalShot checklist. The upstream owners retain the
canonical catalog, permissions, originals and receipts.

```sh
uv --offline run --no-project python -m benchmarks.linguistic_meaning.readiness \
  template swefn-2.0 evaluation
uv --offline run --no-project python -m benchmarks.linguistic_meaning.readiness \
  check swefn-2.0 evaluation --sha256 "$REVIEWED_FORM_SHA256" < "$PRIVATE_FORM"
```

Select `swefn-2.0` or `coderoomor-v.01`. Check `evaluation`, `training`,
`publication` and `provider-disclosure` separately. For disclosure, pass
`--provider-sha256` with the reviewed provider identity digest in both commands.
An external inference plan needs both evaluation and provider disclosure checks.

- Pin the exact catalog commit and the digest of the upstream selection
  identifying its source, edition and both views. The rights and acquisition
  references must point to the same selection.
- Record the rights decision (`unknown`, `denied` or `approved`) and the digest
  of the decision for this use. After authorized acquisition, record the
  immutable receipt digest, both original file digests and the digest of the
  independent verification record. Use JSON `null` for absent digests.
- Supply the expected SHA-256 of the exact reviewed form bytes independently.
  The checker reads at most 16 KiB plus one overflow byte from standard input.
  It rejects extra fields, duplicate keys, malformed identities, wrong
  editions, mismatched uses, conflicting selection pins and changed bytes.
  It never opens a referenced file or contacts a provider.

Exit 1 reports blockers and owners. Exit 2 rejects invalid input without
echoing it. Exit 0 for `check` means `REFERENCES_COMPLETE_UNVERIFIED` only.
The check cannot authenticate a decision, validate original bytes or confer
permission. A synthetic complete form must remain `UNQUALIFIED`. Independent
review, test isolation and verified execution remain separate campaign gates.
