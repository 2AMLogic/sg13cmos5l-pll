#!/usr/bin/env python3
"""Materialize every file in reuse.lock.json and verify its SHA-256.

Each file is read at the locked commit: from a local clone with --from-clone
(``git show <commit>:<path>``), else from GitHub over HTTPS. The bytes are
written under sim/build/reuse/<commit>/ only if the hash matches the lock.
Exit 0 when all files match, 1 otherwise.
"""

import argparse
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import reuse  # noqa: E402


def read_source(entry, clone):
    if clone:
        return subprocess.run(
            ["git", "-C", clone, "show", f"{entry.commit}:{entry.path}"],
            capture_output=True, check=True).stdout
    url = f"https://raw.githubusercontent.com/{entry.repo}/{entry.commit}/{entry.path}"
    request = urllib.request.Request(url, headers={"User-Agent": "fetch-reuse"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--from-clone", metavar="DIR",
                        help="local clone of the sibling repo holding the locked commit")
    args = parser.parse_args()
    failed = 0
    for entry in reuse.lock_entries().values():
        try:
            data = read_source(entry, args.from_clone)
            reuse.verify(entry, data, f"{entry.repo}@{entry.commit}:{entry.path}")
        except (OSError, subprocess.CalledProcessError, reuse.ReuseError) as exc:
            print(f"FAIL {entry.path}: {exc}", file=sys.stderr)
            failed += 1
            continue
        target = reuse.cache_path(entry)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        print(f"ok   {entry.sha256}  {entry.path}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
