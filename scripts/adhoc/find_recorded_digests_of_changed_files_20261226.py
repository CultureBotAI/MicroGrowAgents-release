"""Find where a digest of a changed file's former bytes is written down, ignored and compressed files included.

Purpose: the address rewrite of #2362 must not change a file whose bytes are fixed by a recorded
    hash. `rewrite_repository_addresses_20261226.py` reads hex digests in tracked UTF-8 text only
    (#2368). This check takes every file that differs from a Git ref, computes the SHA-256, Git blob
    id, MD5 and SHA-1 of the bytes it had there, and searches the given folders for them in full:
    with ripgrep, which does not follow `.gitignore` here, reads binary files as text and
    decompresses gzip, bzip2, xz, lz4, zstd and brotli files (so the members of a `.tar.gz` too);
    and inside the members of ZIP containers (`.zip`, `.xlsx`, `.docx`, `.whl`, `.npz` and the like).
Not covered: a container inside a container, a shortened digest, and a digest stored as raw bytes.
Inputs: `--base`, the Git ref to compare with; `--root`, a folder to search (repeatable);
    `--skip-top`, the name of an entry directly under a root to leave out (repeatable); the
    checkout it runs in. Needs `rg` on the PATH. `.git`, `.venv`, `node_modules` and `__pycache__`
    folders are never searched.
Outputs: on stdout, what ripgrep could not read, then each holder with the changed files whose
    former digest it holds. Exit status 0.
Issue #2368 (review of the pull request for #2362). Date: 2026-12-26.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from collections.abc import Iterator
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

SKIPPED = (".git", ".venv", "node_modules", "__pycache__")
CHUNK = 16 * 1024 * 1024


def former_digests(root: Path, base: str) -> dict[str, tuple[str, str]]:
    """Map each digest of a changed file's bytes at `base` to (file, kind of digest)."""
    names = subprocess.run(["git", "diff", "--name-only", "-z", base, "--"], cwd=root, capture_output=True, check=True)
    digests: dict[str, tuple[str, str]] = {}
    for name in sorted(n for n in names.stdout.decode().split("\0") if n):
        before = subprocess.run(["git", "show", f"{base}:{name}"], cwd=root, capture_output=True)
        if before.returncode != 0:  # the file is new
            continue
        data = before.stdout
        for kind, value in (
            ("sha256", hashlib.sha256(data).hexdigest()),
            ("git blob", hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()),
            ("md5", hashlib.md5(data, usedforsecurity=False).hexdigest()),
            ("sha1", hashlib.sha1(data, usedforsecurity=False).hexdigest()),
        ):
            digests[value] = (name, kind)
    return digests


def _rg(patterns: Path, *more: str) -> list[str]:
    return ["rg", "--text", "--ignore-case", "--fixed-strings", "--only-matching", "--no-line-number",
            "--file", str(patterns), *more]


def search_streams(roots: list[Path], patterns: Path) -> dict[str, set[str]]:
    """Plain, binary and single-stream compressed files, whatever `.gitignore` says."""
    command = _rg(patterns, "-uu", "--search-zip", "--with-filename", "--no-heading", "--null",
                  *(f"--glob=!{name}" for name in SKIPPED), "--", *map(str, roots))
    found = subprocess.run(command, capture_output=True)
    # Status 2 means that some file could not be read or decompressed; the others were searched.
    unread = [line for line in found.stderr.decode(errors="replace").splitlines() if line.strip()]
    if found.returncode not in (0, 1, 2) or (found.returncode == 2 and not unread):
        raise SystemExit(f"rg failed with status {found.returncode}")
    print(f"messages from rg about files it could not read: {len(unread)}", flush=True)
    for line in unread[:20]:
        print(f"  {line[:300]}", flush=True)
    holders: dict[str, set[str]] = defaultdict(set)
    for row in found.stdout.split(b"\n"):
        if b"\0" in row:
            holder, _, value = row.partition(b"\0")
            holders[holder.decode(errors="replace")].add(value.decode().lower())
    return holders


def _files(roots: list[Path]) -> Iterator[Path]:
    for root in roots:
        if root.is_file():
            yield root
            continue
        for folder, subfolders, names in os.walk(root):
            subfolders[:] = [s for s in subfolders if s not in SKIPPED]
            yield from (Path(folder) / name for name in names)


def search_zip_members(roots: list[Path], patterns: Path) -> tuple[dict[str, set[str]], int]:
    """The members of ZIP containers, which ripgrep does not open: decompressed here, searched by it."""
    holders: dict[str, set[str]] = defaultdict(set)
    containers = 0
    for path in _files(roots):
        try:
            with path.open("rb") as handle:
                if handle.read(4) != b"PK\x03\x04":
                    continue
            with zipfile.ZipFile(path) as container, tempfile.TemporaryFile() as matches:
                containers += 1
                search = subprocess.Popen(_rg(patterns, "--no-filename", "-"), stdin=subprocess.PIPE, stdout=matches)
                assert search.stdin is not None
                for member in container.infolist():
                    with container.open(member) as stream:
                        shutil.copyfileobj(stream, search.stdin, CHUNK)
                    search.stdin.write(b"\n")  # keeps the end of one member apart from the start of the next
                search.stdin.close()
                if search.wait() not in (0, 1):
                    print(f"  rg failed on the members of {path}", flush=True)
                matches.seek(0)
                for value in matches.read().split():
                    holders[f"{path} (in a member)"].add(value.decode().lower())
        except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
            print(f"  could not read {path}: {type(error).__name__}", flush=True)
    return holders, containers


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--base", required=True)
    parser.add_argument("--root", type=Path, action="append", required=True)
    parser.add_argument("--skip-top", action="append", default=[])
    args = parser.parse_args()
    leave_out = {*args.skip_top, *SKIPPED}
    roots = [child for root in args.root for child in sorted(root.iterdir()) if child.name not in leave_out]

    checkout = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
    digests = former_digests(checkout, args.base)
    files = {name for name, _ in digests.values()}
    print(f"changed since {args.base}: {len(files)} files that existed there, {len(digests)} digests searched", flush=True)
    with tempfile.NamedTemporaryFile("w", suffix=".txt") as listed:
        listed.write("\n".join(digests) + "\n")
        listed.flush()
        holders = search_streams(roots, Path(listed.name))
        print(f"holders among plain, binary and compressed files: {len(holders)}", flush=True)
        in_containers, containers = search_zip_members(roots, Path(listed.name))
    holders.update(in_containers)
    print(f"ZIP containers opened: {containers}")
    print(f"holders of a former digest: {len(holders)}")
    for holder in sorted(holders):
        named = sorted({f"{digests[value][0]} ({digests[value][1]})" for value in holders[holder]})
        print(f"  {holder}: {len(named)}")
        for line in named:
            print(f"    {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
