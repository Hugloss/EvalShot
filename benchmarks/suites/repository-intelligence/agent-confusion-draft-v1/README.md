# Public development cases for UNDER004 and FLOW006

**Development revision 2 is frozen. Execution is blocked.** The six
assignments alternate the starting condition. Two independent reviewers
approved each task and the limited diagnostic design. Neither approval
authorizes a trial. The suite directory retains its original name.
The review file binds each row to the task and experiment. The existing two-review and freeze checks apply even if
someone tries to omit the review declaration.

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

First-pass answers were derived independently from native inspection
of isolated commit-only workspaces. Both reviewers returned correct
answers for all three cases. After both responses were locked, each
reviewer checked their own answers against the grading rules, alternatives
and offline controls. Public records contain only opaque commitments.
[Review and execution limits](../../../../docs/agent-confusion-family-review.md)
apply to every assignment.

The task files contain answer keys and must remain outside participant
workspaces. Any new version needs fresh case reviews. Verify the current
freeze without launching a participant.

```sh
suite=benchmarks/suites/repository-intelligence/agent-confusion-draft-v1
./benchmark validate-suite --suite "$suite"
./benchmark plan --suite "$suite"
./benchmark oracle-review-check --suite "$suite" --require-complete
```

The review check passes, but campaign admission must still refuse launch.
These cases confer no family qualification. ARCH006 still needs an authoritative
boundary rule and both permitted and forbidden edges.
