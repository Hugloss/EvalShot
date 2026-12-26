"""Exercise the published fixture paths with disagreeing identity inputs."""

import importlib
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest


@contextmanager
def fixture_modules(name):
    root = Path(__file__).resolve().parents[1] / "evals" / "fixtures" / f"investigation-{name}"
    # Local imports repeat across these independent fixtures. Keep them out of
    # other tests and avoid writing bytecode into the measured directories.
    with (
        patch.object(sys, "path", [str(root), *sys.path]),
        patch.object(sys, "dont_write_bytecode", True),
        patch.dict(sys.modules),
    ):
        for source in root.glob("*.py"):
            sys.modules.pop(source.stem, None)
        yield


def test_independent_entry_points_can_publish_different_identities():
    source = {"manifest": "manifest-id", "artifact": "archive-id.tar"}
    with fixture_modules("alpha"):
        release = importlib.import_module("api").publish_release(source)
        restored = importlib.import_module("recovery").restore(source)
    assert release == {"accepted": "manifest-id"}
    assert restored == {"accepted": "archive-id"}


def test_only_one_worker_discards_the_supplied_identity():
    source = {"manifest": "manifest-id", "artifact": "archive-id.tar"}
    with fixture_modules("beta"):
        assert importlib.import_module("entrypoint").run(source) == {"executed_identity": "manifest-id"}
        with pytest.raises(ValueError, match="identity changed"):
            importlib.import_module("worker").execute(source, {"identity": "different"})
    with fixture_modules("gamma"):
        assert importlib.import_module("resolver").resolve(source) == {"identity": "manifest-id"}
        assert importlib.import_module("entrypoint").run(source) == {"executed_identity": "archive-id"}
