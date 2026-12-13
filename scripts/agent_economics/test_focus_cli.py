from __future__ import annotations

import argparse
from pathlib import Path

from .focus_evidence import focus_parser, run_cli
from .test_focus import GateSpec, test_focus_audit


def _gate(value: str) -> GateSpec:
    if "=" not in value:
        raise argparse.ArgumentTypeError("gate must be NAME=COMMAND")
    name, command = value.split("=", 1)
    if not name.strip() or not command.strip():
        raise argparse.ArgumentTypeError("gate must contain non-empty NAME and COMMAND")
    return GateSpec(name=name.strip(), command=command.strip())


def _changed_paths(
    values: list[Path], path_file: Path | None, repository_root: Path
) -> list[Path]:
    result = list(values)
    if path_file is not None:
        source = path_file if path_file.is_absolute() else repository_root / path_file
        try:
            with source.open(encoding="utf-8") as lines:
                for number, line in enumerate(lines, start=1):
                    if number > 10_000:
                        raise ValueError("changed-paths file exceeds 10,000-line bound")
                    # # and whitespace are literal filename characters.
                    value = line.removesuffix("\n")
                    if value:
                        result.append(Path(value))
        except OSError as exc:
            raise ValueError(f"cannot read changed-paths file: {exc}") from exc
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = focus_parser(
        "Group Hashmarks verification paths by stage for a change set."
    )
    parser.add_argument("--changed-path", action="append", type=Path, default=[])
    parser.add_argument(
        "--changed-paths-file",
        type=Path,
        help="UTF-8 file of literal paths, one per line. Only empty lines are skipped.",
    )
    parser.add_argument("--task", default=argparse.SUPPRESS)
    parser.add_argument("--impact-max-depth", type=int)
    parser.add_argument("--impact-limit", type=int, help="Hashmarks per-surface limit.")
    parser.add_argument("--max-tests-per-stage", type=int, default=50)
    parser.add_argument(
        "--gate",
        dest="gates",
        action="append",
        type=_gate,
        default=[],
        metavar="NAME=COMMAND",
        help="Describe a broader gate without executing it.",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.changed_paths = _changed_paths(
            args.changed_path, args.changed_paths_file, args.repository_root.resolve()
        )
    except ValueError as exc:
        parser.exit(2, f"{exc}\n")
    del args.changed_path, args.changed_paths_file
    run_cli(parser, args, test_focus_audit)


if __name__ == "__main__":
    main()
