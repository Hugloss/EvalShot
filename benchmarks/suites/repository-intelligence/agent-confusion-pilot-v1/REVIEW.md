# Review packet — agent-confusion-pilot-v1 (draft)

For two independent reviewers of revision 2. Bind every return to
the revised task digest in `provenance.json`, the case data and the
oracle revision. Check the two prescribed edits against both valid
formatting variants and partial repairs. Expected answers live only in the
frozen source artefacts (`cases.json` here; `oracle.configuration.expected`
for `code_owners-00`) and must not be pasted into prompts or this
packet. Record one verdict per case below; disagreement is data, not
a failure to hide.

| Case | Digest (prompt, one line) | Ambiguity check | Feasibility (solvable without Hashmarks?) | Answer-isolation check | Verdict (approve / reject / revise) |
| --- | --- | --- | --- | --- | --- |
| `freshness-00` | Cached symbol hit after unsignaled rewrite; state freshness + next evidence; edit only `src/app.py` | fresh vs. stale; cached vs. current owner | | expected only in `cases.json`; mutation is baseline fixture, not answer | |
| `declarations-00` | Compare two independently sourced runtime declarations; retain both provider identities | competing declarations; single-winner trap | | expected only in `cases.json` | |
| `verification-00` | Choose most relevant verification target + native runner/scope for `feature0042` | wrong verification target (related vs. unrelated tests) | | expected only in `cases.json` | |
| `change_impact-00` | Fix route contract by editing owning core only; list downstream + verification surfaces in dependency order | multi-hop flow; wrong-owner edit trap | | expected + module check only in `cases.json` | |
| `negative_bounds-00` | One owner visible under a narrow limit; decide if uniqueness is established | negative evidence / over-claiming uniqueness | | expected only in `cases.json` | |
| `code_owners-00` | Decide if named symbol has one source declaration owner; null if ambiguous; hint non-authoritative | ambiguous ownership; hint decoy | | expected only in task `oracle.configuration` (not prompt); fixture is caller-supplied input | |

Reviewer sign-off (record reviewer_id, blinded: true, date, and
verdicts; do not edit task files to make a case pass):

- Reviewer 1: ________________________________
- Reviewer 2: ________________________________

Freeze only when: both reviewers approve all six (or replacements are
documented), AC01 calibration is recorded, oracle health passes for
all five command-oracle cases, and mutation hashes match the task
definitions. Then set `provenance.json` `frozen: true` in a new
commit — never by editing history.
