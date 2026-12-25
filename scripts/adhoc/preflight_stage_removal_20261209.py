"""Read-only preflight before removing deposit staging folders: links, hard links and what resolves into them.

Purpose: the same checks as the safe-delete preflight, in one process. That script starts one interpreter per symbolic link
         and did not finish on tmp/handoffs, which holds very many links. Nothing is removed or changed here.
Inputs:  --search-root DIR (repeatable; scanned for symbolic links, not followed), TARGET... (absolute directories).
Outputs: a JSON report on stdout: per target its file count, bytes, newest modification date, files with more than one hard
         link, symbolic links inside it, and every symbolic link under the search roots that resolves into it.
Serves:  the owner's approval of 2026-12-09 to remove four superseded stage folders under tmp/handoffs/ (issue #2054).
Date:    2026-12-09
Changed: 2026-12-10, after the run, for the review in issue #2058. It now stops on a search root that is missing or a folder
         it cannot read, and counts links to directories among the links inside a target.
Limits:  real .git directories are not searched; a link is judged by where it finally resolves, so one that only passes
         through a target on the way elsewhere is missed, and paths are compared with regard to case. See issue #2058;
         recheck_survivors_of_removed_stages_20261210.py searches without these three limits.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path


def _stop(error: OSError) -> None:
    raise SystemExit(f"cannot read {error.filename}: {error.strerror}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--search-root", action="append", type=Path, required=True)
    parser.add_argument("targets", nargs="+", type=Path)
    args = parser.parse_args(argv)
    for root in args.search_root:
        if not root.is_dir():
            raise SystemExit(f"{root} is not a directory")
    targets = [str(target) for target in args.targets]
    report: dict[str, dict] = {}
    for target in targets:
        if not os.path.isabs(target) or os.path.islink(target) or not os.path.isdir(target):
            raise SystemExit(f"{target} is not an absolute path to a real directory")
        files = size = hard = links = 0
        newest = 0.0
        for folder, folders, names in os.walk(target, onerror=_stop):
            links += sum(os.path.islink(os.path.join(folder, name)) for name in folders)
            for name in names:
                path = os.path.join(folder, name)
                if os.path.islink(path):
                    links += 1
                    continue
                status = os.lstat(path)
                files, size, newest = files + 1, size + status.st_size, max(newest, status.st_mtime)
                hard += status.st_nlink > 1
        report[target] = {"files": files, "bytes": size, "newest_file": time.strftime("%Y-%m-%d", time.localtime(newest)),
                          "files_with_more_than_one_hard_link": hard, "symbolic_links_inside": links, "inbound_symbolic_links": []}
    scanned = 0
    for root in args.search_root:
        for folder, folders, names in os.walk(root, onerror=_stop):
            folders[:] = [name for name in folders if name != ".git" or os.path.islink(os.path.join(folder, name))]
            for name in [*folders, *names]:
                path = os.path.join(folder, name)
                if not os.path.islink(path):
                    continue
                scanned += 1
                real = os.path.realpath(path)
                for target in targets:
                    inside = os.path.realpath(target)
                    if (real == inside or real.startswith(inside + os.sep)) and not path.startswith(target + os.sep):
                        report[target]["inbound_symbolic_links"].append(path)
    print(json.dumps({"symbolic_links_scanned": scanned, "search_roots": [str(root) for root in args.search_root], "targets": report}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
