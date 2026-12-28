# Public development cases for UNDER004 and FLOW006

**Frozen 29 December 2026 after two independent blinded approvals per
case** (see `docs/agent-confusion-draft-review-2026-12-29.md`).
Development batch only: this confers no family qualification. The
six assignments alternate the starting condition. The review file
binds each row to the full task and experiment, and the freeze
checks apply even if someone tries to omit the review declaration.

- On Hashmarks, trace the package import to the definition in
  `hashmarks/digest.py`. A consumer that also imports the function is
  a decoy. On agentsCookbook, follow the lazy attribute in
  `scripts/agent_economics/__init__.py` to the workflow module. A CLI
  import is another consumer. Both public sources use commit-only history.
- FLOW006 measures two static import hops. Count conditional imports,
  including the type-only edge in `hashmarks/merkle.py`. A module
  importing the symbol and another direct importer belongs only in the
  direct set. This exercise cannot establish runtime breakage or identify
  every affected dependency. The prompt withholds the definition path
  also tested in UNDER004.

The task files contain answer keys and must remain outside participant
workspaces. Prepare isolated packets with the existing oracle review
command. Require two independent approvals per case, a separate freeze,
an accepted development design and an authorized budget before execution.

```sh
suite=benchmarks/suites/repository-intelligence/agent-confusion-draft-v1
./benchmark validate-suite --suite "$suite"
./benchmark plan --suite "$suite"
./benchmark oracle-review-check --suite "$suite" --require-complete
```

The last command must fail while reviews are pending. These design cases
confer no family qualification. ARCH006 still needs an authoritative
boundary rule and both permitted and forbidden edges.
