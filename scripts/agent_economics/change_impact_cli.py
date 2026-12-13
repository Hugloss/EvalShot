from __future__ import annotations

import argparse


_MIGRATION = """The EvalShot P8 change-impact source analyzer has been retired.
Run the public Hashmarks CLI directly for repository impact evidence:

  hashmarks --workspace /repo --state-dir /state change-impact 'task description' --changed src/pkg/foo.py --max-depth 3 --impact-limit 100

Repeat --changed for multiple paths. Hashmarks emits its native evidence
contract; it does not reproduce the retired Agent Economics probe schema.
This command does not read repository source, run Hashmarks, or write artifacts.

Historical implementation and qualification:
https://github.com/Hugloss/EvalShot/tree/7e5cfe865f2edf4dbaea7bab35607bf39e3b5f76/scripts/agent_economics
"""


def build_parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser(
        description="Retired P8 change-impact probe; use Hashmarks for source evidence.",
        epilog=_MIGRATION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    # Accept legacy arguments only to return the same actionable retirement
    # error; none of their values are interpreted or passed to another tool.
    parser.parse_known_args(argv)
    parser.error(_MIGRATION)


if __name__ == "__main__":
    main()
