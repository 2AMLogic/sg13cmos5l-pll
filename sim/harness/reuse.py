"""Inputs reused from a sibling repo at a pinned commit (``reuse.lock.json``).

The sub-blocks are not copied into this repo. ``sim/tools/fetch-reuse.py``
materializes the locked files under the git-ignored ``sim/build/reuse/``, and
every testbench load re-hashes what it is about to simulate against the lock.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
LOCK_PATH = REPO_ROOT / "reuse.lock.json"
CACHE_DIR = REPO_ROOT / "sim" / "build" / "reuse"


class ReuseError(ValueError):
    """A locked input is unlisted, absent, or does not match its lock entry."""


@dataclass(frozen=True)
class LockedInput:
    repo: str
    commit: str
    path: str
    sha256: str
    source: Path = Path()
    data: bytes = b""

    def provenance(self) -> dict:
        return {"repo": self.repo, "commit": self.commit, "path": self.path,
                "sha256": self.sha256}


def lock_entries(lock_path: Path | None = None) -> dict[str, LockedInput]:
    """``{path: entry}`` for every file the lock pins."""
    lock_path = lock_path or LOCK_PATH
    try:
        sources = json.loads(lock_path.read_text())["sources"]
        return {
            item["path"]: LockedInput(source["repo"], source["commit"],
                                      item["path"], item["sha256"])
            for source in sources for item in source["files"]
        }
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ReuseError(f"cannot read {lock_path}: {exc!r}") from exc


def cache_path(entry: LockedInput, cache_dir: Path | None = None) -> Path:
    return (cache_dir or CACHE_DIR) / entry.commit / entry.path


def verify(entry: LockedInput, data: bytes, origin: object) -> None:
    found = hashlib.sha256(data).hexdigest()
    if found != entry.sha256:
        raise ReuseError(
            f"{origin}: SHA-256 {found} does not match the reuse.lock.json entry for "
            f"{entry.path} at {entry.repo}@{entry.commit} ({entry.sha256}); "
            "nothing was simulated"
        )


def load_inputs(paths, lock_path: Path | None = None,
                cache_dir: Path | None = None) -> tuple[LockedInput, ...]:
    """Read and hash-verify the materialized copies of ``paths``."""
    if not paths:
        return ()
    entries = lock_entries(lock_path)
    loaded: list[LockedInput] = []
    for path in paths:
        if path not in entries:
            raise ReuseError(f"{path!r} is not pinned in reuse.lock.json")
        entry = entries[path]
        source = cache_path(entry, cache_dir)
        try:
            data = source.read_bytes()
        except OSError as exc:
            raise ReuseError(
                f"locked input {source} is not materialized; run "
                "python3 sim/tools/fetch-reuse.py"
            ) from exc
        verify(entry, data, source)
        loaded.append(LockedInput(entry.repo, entry.commit, entry.path, entry.sha256,
                                  source, data))
    return tuple(loaded)
