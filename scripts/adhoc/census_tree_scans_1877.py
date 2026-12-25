"""pytest plugin: which test modules scan the repository's own folders while they run (#1877).

Purpose: a whole-tree check can be broken by a change that no test names, so the pull-request
         selector cannot pick it and it has to be in the critical tier. Text searches missed
         such checks twice (#1880 and the review after it). This records what happens instead:
         every folder listing under the checkout, and every `git ls-files`/`git grep`, made by
         test code or by what it calls.
Inputs:  a pytest run with `-p scripts.adhoc.census_tree_scans_1877`; CENSUS_OUT, the JSON file
         to write.
Outputs: CENSUS_OUT: {test module: {"dirs": [shallowest folders listed], "git": [commands],
         "scripts": [repository scripts run as a subprocess]}}. A subprocess's own listings are
         not seen, so scripts it runs are named for a reader to check.
Serves:  #1877, PR #1878. Date: 2026-12-03.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
TESTS = f"{REPO}/tests/"
#: Not part of what a pull request can add: local data, caches and environments.
IGNORED = {".venv", ".git", "data", "outputs", "tmp", ".temp", "dist", "build", "site"}
found: dict[str, dict[str, set[str]]] = {}


def _module() -> str | None:
    """The test module whose code led here, or None for pytest's and the import system's own."""
    frame = sys._getframe(2)
    while frame is not None:
        name = frame.f_code.co_filename
        if name.startswith("<frozen importlib"):
            return None
        if name.startswith(TESTS) and Path(name).name.startswith("test_"):
            return name[len(str(REPO)) + 1:]
        frame = frame.f_back  # type: ignore[assignment]
    return None


def _note(module: str, kind: str, value: str) -> None:
    found.setdefault(module, {"dirs": set(), "git": set(), "scripts": set()})[kind].add(value)


def _hook(event: str, args: tuple[Any, ...]) -> None:
    if event in ("os.scandir", "os.listdir"):
        target = args[0]
        if not isinstance(target, (str, os.PathLike)) and target is not None:
            return
        path = os.path.abspath(os.fspath(target) if target is not None else ".")
        if path != str(REPO) and not path.startswith(f"{REPO}/"):
            return
        relative = os.path.relpath(path, REPO)
        if relative.split("/")[0] in IGNORED or "__pycache__" in relative:
            return
        module = _module()
        if module:
            _note(module, "dirs", relative)
    elif event == "subprocess.Popen":
        command = args[1] if isinstance(args[1], (list, tuple)) else [args[1]]
        words = [os.fspath(w) if isinstance(w, os.PathLike) else str(w) for w in command]
        cwd = os.path.abspath(os.fspath(args[2])) if args[2] else os.getcwd()
        in_repo = cwd.startswith(str(REPO)) or any(w.startswith(str(REPO)) for w in words)
        if not in_repo:
            return
        module = _module()
        if not module:
            return
        if any(w in ("ls-files", "grep", "ls-tree") for w in words) and "git" in words[0]:
            _note(module, "git", " ".join(words[:8])[:160].replace(str(REPO), "REPO"))
        for word in words:
            name = word.replace(f"{REPO}/", "")
            if name.startswith("scripts/") and name.endswith((".py", ".sh")):
                _note(module, "scripts", name)


sys.addaudithook(_hook)


def pytest_unconfigure() -> None:
    result = {}
    for module, kinds in sorted(found.items()):
        dirs = sorted(kinds["dirs"])
        shallow = [d for d in dirs if d == "." or not any(
            d != o and (o == "." or d.startswith(f"{o}/")) for o in dirs)]
        result[module] = {"dirs": shallow, "git": sorted(kinds["git"]), "scripts": sorted(kinds["scripts"])}
    Path(os.environ["CENSUS_OUT"]).write_text(json.dumps(result, indent=1) + "\n")
