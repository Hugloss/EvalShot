from __future__ import annotations

from .focus_evidence import focus_parser, run_cli
from .refactor_focus_workflow import refactor_focus_audit


def main(argv: list[str] | None = None) -> None:
    parser = focus_parser(
        "Prioritize oversized files in a bounded Hashmarks navigation sample.",
        navigation=True,
    )
    parser.add_argument("--file-line-threshold", type=int, default=800)
    parser.add_argument("--function-line-threshold", type=int, default=80)
    parser.add_argument("--top-n", type=int, default=3)
    run_cli(parser, parser.parse_args(argv), refactor_focus_audit)


if __name__ == "__main__":
    main()
