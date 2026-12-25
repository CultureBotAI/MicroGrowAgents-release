"""Say how many bytes of a staging folder sit on disk blocks that no other given copy shares (macOS, APFS).

Purpose: `du` counts a cloned file in full, so it overstates what removing a staging folder frees. This compares the physical
         device offset of each file (at its start and at its middle) with those of files in folders that stay and with the
         file at the same path in the checkout. Equal offsets mean shared blocks. Read-only; an estimate from two offsets.
Inputs:  --target DIR (repeatable), --stays DIR (repeatable), --checkout DIR, --scratch DIR for the self-check (two small
         files are written there and removed).
Outputs: a JSON report on stdout: per target, bytes shared with a folder that stays, with the checkout file, only with another
         target, and on blocks of its own. Before measuring, it checks that a clone made with `cp -c` shares an offset with
         its source and a plain copy does not, and stops if not.
Serves:  the removal of superseded deposit stages under tmp/handoffs/ on 2026-12-09 (issue #2054).
Date:    2026-12-09
Changed: 2026-12-10, after the run, for the review in issue #2058. It now stops when a folder is missing or unreadable or
         when two of the --target and --stays folders are the same or nested; runs its self-check in a new folder inside
         --scratch, so it cannot overwrite a file already there; and counts a file whose offsets it could not read as
         "not mapped", not as a file on blocks of its own.
Limits:  only two offsets per file are compared, so a file is counted whole as shared or not shared; offsets are compared
         without the device they are on, so every folder must be on one volume; a sparse or hard-linked file is counted at
         its full size. See issue #2058.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import struct
import subprocess
import tempfile
from pathlib import Path

#: fcntl command F_LOG2PHYS_EXT of <sys/fcntl.h>; struct log2phys is packed to four bytes: flags, contiguous bytes, offset.
F_LOG2PHYS_EXT = 65
LAYOUT = "=Iqq"
BLOCK = 4096


def offsets(path: Path) -> tuple[int, int] | None:
    """The device offsets of the file's first block and of its middle block, or None when it has no blocks to report."""
    size = path.stat().st_size
    if size == 0:
        return None
    descriptor = os.open(path, os.O_RDONLY)
    try:
        found = []
        for position in (0, size // 2 // BLOCK * BLOCK):
            answer = fcntl.fcntl(descriptor, F_LOG2PHYS_EXT, struct.pack(LAYOUT, 0, BLOCK, position))
            found.append(struct.unpack(LAYOUT, answer)[2])
        return found[0], found[1]
    except OSError:
        return None
    finally:
        os.close(descriptor)


def _stop(error: OSError) -> None:
    raise SystemExit(f"cannot read {error.filename}: {error.strerror}")


def separate(roots: list[Path]) -> None:
    """Stop unless every folder exists and no two are the same folder or one inside the other."""
    for root in roots:
        if not root.is_dir():
            raise SystemExit(f"{root} is not a directory")
    real = [Path(os.path.realpath(root)) for root in roots]
    for index, (first, name) in enumerate(zip(real, roots)):
        for second, other in zip(real[index + 1:], roots[index + 1:]):
            if os.path.samefile(first, second):
                raise SystemExit(f"{name} and {other} are the same folder")
            for outer, inner in ((first, second), (second, first)):
                if any(os.path.samefile(parent, outer) for parent in inner.parents):
                    raise SystemExit(f"one of {name} and {other} contains the other")


Offsets = tuple[int, int]


def tally(files: list[tuple[int, Offsets | None, Offsets | None]], staying: set[Offsets], others: set[Offsets]) -> dict[str, int]:
    """Bytes by where each file's blocks are; ``files`` gives each file's size, its offsets and its checkout file's."""
    counts = {"bytes_shared_with_a_folder_that_stays": 0, "bytes_shared_with_the_checkout_file": 0,
              "bytes_shared_only_with_another_target": 0, "bytes_on_blocks_of_its_own": 0, "bytes_not_mapped": 0}
    for size, found, source in files:
        if found is None:
            counts["bytes_not_mapped"] += size
        elif found in staying:
            counts["bytes_shared_with_a_folder_that_stays"] += size
        elif source == found:
            counts["bytes_shared_with_the_checkout_file"] += size
        elif found in others:
            counts["bytes_shared_only_with_another_target"] += size
        else:
            counts["bytes_on_blocks_of_its_own"] += size
    return counts


def regular_files(root: Path) -> list[Path]:
    return sorted(path for folder, _, names in os.walk(root, onerror=_stop) for name in names
                  if (path := Path(folder) / name).is_file() and not path.is_symlink())


def self_check(scratch: Path) -> None:
    """Stop unless a clone shares its source's offset and a plain copy does not. Works in a new folder inside ``scratch``."""
    with tempfile.TemporaryDirectory(dir=scratch, prefix="shared-blocks-self-check-") as folder:
        source, clone, copy = (Path(folder) / f"{name}.bin" for name in ("source", "clone", "copy"))
        source.write_bytes(os.urandom(1 << 20))
        subprocess.run(["cp", "-c", str(source), str(clone)], check=True)
        subprocess.run(["cp", str(source), str(copy)], check=True)
        os.sync()
        first = offsets(source)
        if first is None or first != offsets(clone) or first == offsets(copy):
            raise SystemExit("self-check failed: device offsets do not tell a clone from a copy here")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", action="append", type=Path, required=True)
    parser.add_argument("--stays", action="append", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    args = parser.parse_args(argv)
    separate([*args.target, *args.stays])
    self_check(args.scratch)
    staying = {found for root in args.stays for path in regular_files(root) if (found := offsets(path))}
    measured = {target: {path: offsets(path) for path in regular_files(target)} for target in args.target}
    report = {}
    for target, files in measured.items():
        others = {found for other, theirs in measured.items() if other != target for found in theirs.values() if found}
        rows = []
        for path, found in files.items():
            parts = path.relative_to(target).parts
            source = args.checkout.joinpath(*parts[parts.index("repository_files") + 1:]) if "repository_files" in parts else None
            rows.append((path.stat().st_size, found, offsets(source) if source is not None and source.is_file() else None))
        report[str(target)] = {"files": len(files), **tally(rows, staying, others)}
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
