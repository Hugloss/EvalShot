"""Family-specific entry point to the existing reviewed confusion projection."""

from pathlib import Path

from benchmarks.harness.agent_confusion import family_score_main

if __name__ == "__main__":
    raise SystemExit(family_score_main(Path(__file__).resolve().parent))
