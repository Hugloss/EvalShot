# Optional reviewed groups for SVSTUDY001

Use this supplement only for the [predeclared exploratory breakdowns](PROTOCOL_SVSTUDY001.md#optional-reviewed-annotations).
The custodian must verify each annotation independently and pin the exact
completed bytes before examining responses. A structural check cannot
verify a linguistic interpretation or reviewer independence.

Use `study_annotations.template(suite)` privately. Preserve the schema
`evalshot.svstudy001-annotations.v1`, cohort digest and entire `cases`
mapping, including the `task_digest` of each original case. Never distribute
the template to a model. Retain the completed UTF-8 JSON outside Git.
Use at most 16 MiB, unique fields and no extra data.

## Contexts

Set each entry of `contexts` to a list of distinct tags in original context
order. Use one entry per word or choice passage and two per context pair.
Leave unknown entries null. An empty list means reviewed with no tags.
Use only these names.

| Kind | Allowed tags |
| --- | --- |
| Compound, derivation or stem boundary | `complex_form` |
| Compound meaning | `head_relation`, `polysemy`, `negation`, `reversal` |
| Figurative | `literal_decoy`, `discontinuous`, `negation`, `reversal` |
| Synonym | `related`, `broader`, `derivational`, `polysemy`, `negation`, `reversal` |
| Choice | `polysemy`, `negation`, `reversal`, `regional`, `register`, `long_reading`, `paraphrase` |

A literal decoy must have a literal key. Reserve long reading and paraphrase
for the reading track. A tag describes an existing decision. For example,
head-relation accuracy measures correctness of the reviewed compound claim.
Tags cannot establish a second, more detailed grade.

## Linkers

Only compound boundaries include `linkers`. Use null for unknown, an empty
list for reviewed absence, or an ordered list of nonoverlapping spans.
Each span has the form `[[start_codepoint,start_utf8],[end_codepoint,end_utf8]]`.
Both endpoints must be consecutive internal gaps in every reference analysis.
Count one recovery only when both endpoints are adjacent in the predicted
analysis. An abstention recovers zero spans. Missing answers contribute no
observations. The oracle cannot distinguish other predicted gaps as linker
proposals, so linker precision is unavailable.

## Reporting

Only the in-process study report supplies reverified gradeable presentations.
It counts each decision once per replicate, requiring both orders except
for boundaries. Each group reports case support, context count and joint
performance by ordinal slot. The two synonym outcomes are separate. A false
positive means either order predicted true on a negative item. A miss means
either order failed to return true on a positive item, including abstentions.
Do not add overlapping groups, use them as extra hypothesis tests or publish
small groups without independent disclosure review.
