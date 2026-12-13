from __future__ import annotations

from .focus_evidence import focus_parser, run_cli
from .hotspot_focus import DEFAULT_RANKING, RANKING_DIMENSIONS, hotspot_focus_audit


def main(argv: list[str] | None = None) -> None:
    parser = focus_parser(
        "Rank sampled Hashmarks files with optional bounded Git history.",
        navigation=True,
    )
    parser.add_argument("--top", dest="top_n", type=int, default=20)
    parser.add_argument(
        "--rank-by",
        default=",".join(DEFAULT_RANKING),
        help="Comma-separated dimensions from " + ", ".join(sorted(RANKING_DIMENSIONS)),
    )
    parser.add_argument("--history-max-commits", type=int, default=500)
    parser.add_argument("--history-max-bytes", type=int, default=8_000_000)
    parser.add_argument("--git-timeout-seconds", type=float, default=10.0)
    parser.add_argument(
        "--history-policy", choices=("auto", "required", "disabled"), default="auto"
    )
    args = parser.parse_args(argv)
    args.ranking_dimensions = tuple(
        s.strip() for s in args.rank_by.split(",") if s.strip()
    )
    del args.rank_by
    run_cli(parser, args, hotspot_focus_audit)


if __name__ == "__main__":
    main()
