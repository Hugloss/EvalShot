"""Local adapter for the authentic Hashmarks scoped source component."""
import sys
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.harness.identity import canonical_json, digest


def scoped(root, paths, literal, *, limit):
    """Use cold isolated state and return excerpts with selected diagnostics."""
    from hashmarks.client import IdentityClient
    from hashmarks.codemap.decision_session import DecisionScope
    from hashmarks.codemap.indexing_lifecycle import RepositoryIndex
    from hashmarks.codemap.providers import TreeSitterRangeProvider
    from hashmarks.codemap.repository_file_discovery import RepositoryFiles
    from hashmarks.codemap.repository_observation import RepositoryObservationSource
    from hashmarks.codemap.repository_source import RepositorySource
    from hashmarks.file_store import FileDigestStore
    from hashmarks.store import ArtifactStore, WorkspaceMapStore

    workspace = Path(root).resolve(strict=True)
    if not workspace.is_dir():
        raise NotADirectoryError(workspace)
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        state = Path(tmp)
        store = WorkspaceMapStore(state / "codemap.sqlite3")
        stack.callback(store.close)
        store.bind_workspace(workspace)
        digests = FileDigestStore(state / "identity.sqlite3")
        stack.callback(digests.close)
        artifacts = ArtifactStore(state / "artifacts.sqlite3")
        stack.callback(artifacts.close)
        reader = IdentityClient(
            workspace, state_dir=state, socket_path=state / "identity.sock", timeout=0.1
        )
        index = RepositoryIndex(
            RepositoryFiles(workspace),
            store,
            digests,
            artifacts,
            range_provider=TreeSitterRangeProvider.auto(),
            observation_source=RepositoryObservationSource(reader),
        )
        source = RepositorySource(index, DecisionScope(index))
        packet = source.scoped_occurrences(paths, literal, limit=limit, context_lines=1)

    modules = {name: sha256(Path(m.__file__).read_bytes()).hexdigest()
               for name, m in sys.modules.items()
               if name == "hashmarks" or name.startswith("hashmarks.")}
    if digest(modules) != "ce574c7ec76b53ccece8868f2a4c37a406f3cf9076a88dd2dd8a7a6139cd7a4f":
        raise ValueError("observer imports differ from pinned source")
    lines = []
    for hit in packet["occurrences"]:
        for row in hit["context_excerpt"]:
            lines.append((hit["path"], row["line"], row["text"],
                          row["truncated_left"] or row["truncated_right"]))
    return lines, {
        "response_bytes": len(canonical_json(packet)),
        "truncated": packet["truncation"] != "complete",
        "matches": packet["observed_match_count"], "freshness": packet["freshness"],
        "negative_evidence": packet["negative_evidence"],
        "source_bytes": packet["observed_source_bytes"],
    }
