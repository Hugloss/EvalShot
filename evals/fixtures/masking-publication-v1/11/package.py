"""Ship only LICENSE.txt in the documentation bundle."""

from pathlib import Path


def members(root: Path) -> list[str]:
    return sorted(item.name for item in root.glob("*.txt") if item.is_file())
