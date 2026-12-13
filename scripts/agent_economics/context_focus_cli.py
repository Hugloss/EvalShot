from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .context_focus import DISCLOSURES, ContextObservationError, observe_hashmarks_context

_LEGACY_OPTIONS = {
    "--root", "--include-suffix", "--max-files", "--max-lines", "--max-bytes",
    "--max-tokens", "--scan-max-files", "--scan-max-bytes", "--scan-max-file-bytes",
    "--max-anchors-per-file", "--repository-intelligence-path",
    "--repository-intelligence-max-bytes", "--discovery-mode", "--untracked-policy",
    "--ignored-policy", "--symlink-policy", "--exclude-path", "--no-default-excludes",
    "--git-timeout-seconds",
}
_MIGRATION = (
    "The local context-focus scanner and score-hint input have been retired. "
    "Select --hashmarks-executable, --state-dir and --level explicitly. "
    "Use Hashmarks-native --budget/--limit when needed; old discovery and "
    "file/line/byte scan limits have no equivalent translation. "
    "Output is evalshot-hashmarks-context-observation.v1, not the historical probe schema."
)


class _Parser(argparse.ArgumentParser):
    def parse_args(self, args=None, namespace=None):
        values = list(sys.argv[1:] if args is None else args)
        retired = sorted({value.split("=", 1)[0] for value in values} & _LEGACY_OPTIONS)
        if retired:
            self.error(f"retired options: {', '.join(retired)}. {_MIGRATION}")
        return super().parse_args(values, namespace)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        description="Observe task context from an explicitly selected Hashmarks installation.",
        epilog=_MIGRATION, allow_abbrev=False,
    )
    task = parser.add_mutually_exclusive_group(required=True)
    task.add_argument("--task", help="Task/query passed to Hashmarks after trimming whitespace.")
    task.add_argument("--task-file", type=Path, help="UTF-8 task/query file.")
    parser.add_argument("--repository-root", type=Path, default=Path("."))
    parser.add_argument("--hashmarks-executable", required=True, help="Explicit Hashmarks executable selection.")
    parser.add_argument("--state-dir", type=Path, required=True, help="Explicit provider state path; relative to repository root.")
    parser.add_argument("--level", choices=DISCLOSURES, required=True, help="Explicit disclosure. JSON/artifacts retain provider content at this level.")
    parser.add_argument("--budget", type=int, help="Authored provider token budget; otherwise Hashmarks owns its default.")
    parser.add_argument("--limit", type=int, help="Authored provider result limit; otherwise Hashmarks owns its default.")
    parser.add_argument("--timeout-seconds", type=float, default=60.0)
    parser.add_argument("--max-output-bytes", type=int, default=2_000_000)
    parser.add_argument("--artifact", "--artifact-path", dest="artifact", type=Path, help="Explicit output path; stores the native packet, including its selected content.")
    parser.add_argument("--format", choices=("human", "json"), default="human")
    parser.add_argument("--quiet", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        task = args.task_file.read_text(encoding="utf-8") if args.task_file is not None else args.task
        payload = observe_hashmarks_context(
            repository_root=args.repository_root, task=task,
            hashmarks_executable=args.hashmarks_executable, state_dir=args.state_dir,
            level=args.level, budget=args.budget, limit=args.limit,
            timeout_seconds=args.timeout_seconds, max_stdout_bytes=args.max_output_bytes,
        )
        if args.artifact is not None:
            artifact = args.artifact if args.artifact.is_absolute() else args.repository_root / args.artifact
            artifact.parent.mkdir(parents=True, exist_ok=True)
            artifact.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (ContextObservationError, OSError, ValueError) as exc:
        parser.exit(2, f"context-focus: {exc}\n")
    if not args.quiet:
        packet = payload["packet"] or {}
        output = payload if args.format == "json" else {
            "schema": payload["schema"], "status": payload["status"],
            "classification": payload["classification"], "detail": payload["detail"],
            "artifact": str(args.artifact) if args.artifact is not None else None,
            "disclosure": args.level, "provider_schema": packet.get("schema"),
            "stale": packet.get("stale"), "abstained": packet.get("abstained"),
            "warnings": packet.get("warnings"),
            "paths": [item["path"] for item in packet.get("items", [])],
        }
        print(json.dumps(output, ensure_ascii=False, sort_keys=True))
    if payload["status"] != "OBSERVED":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
