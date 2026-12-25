"""Opt-in detection of net checkout changes after pytest teardown (#1029).

Inventory dotfiles, ignored files, bytes, links, and empty directories without
following symlinks. Git metadata, the active Python environment, and named tool
cache directories are exempt. This compares final state; it does not intercept
transient writes that are completely undone before the session finishes.
"""

from __future__ import annotations

from collections.abc import Iterator
import hashlib
import os
from pathlib import Path
import stat
import sys

import pytest


_CACHE_DIRECTORIES = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"})
Snapshot = dict[str, tuple[int, str]]


def snapshot(root: Path, environment: Path) -> Snapshot:
    """Capture every non-exempt entry's type, mode and contents under the checkout."""
    entries: Snapshot = {}

    def visit(directory: Path) -> None:
        for path in directory.iterdir():
            if path == root / ".git" or path == environment:
                continue
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode) and path.name in _CACHE_DIRECTORIES:
                continue
            relative = path.relative_to(root).as_posix()
            if stat.S_ISLNK(mode):
                entries[relative] = (mode, os.readlink(path))
            elif stat.S_ISREG(mode):
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    while chunk := stream.read(1024 * 1024):
                        digest.update(chunk)
                entries[relative] = (mode, digest.hexdigest())
            else:
                entries[relative] = (mode, "")
                if stat.S_ISDIR(mode):
                    visit(path)

    visit(root)
    return entries


class CheckoutWriteGuard:
    """Compare the checkout before collection and after all session fixture teardown."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.environment = Path(sys.prefix).resolve()
        self.before: Snapshot | None = None

    @pytest.hookimpl(tryfirst=True)
    def pytest_sessionstart(self, session: pytest.Session) -> None:
        """Include import/collection-time writes in the guarded session."""
        self.before = snapshot(self.root, self.environment)

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> Iterator[None]:
        """The outer wrapper resumes after pytest's final fixture teardown hook."""
        yield
        if self.before is None:
            return
        after = snapshot(self.root, self.environment)
        changes = []
        for path in sorted(self.before.keys() | after.keys()):
            if path not in self.before:
                changes.append(f"added: {path}")
            elif path not in after:
                changes.append(f"removed: {path}")
            elif self.before[path] != after[path]:
                changes.append(f"changed: {path}")
        if not changes:
            return
        if session.exitstatus == pytest.ExitCode.OK:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED
        reporter = session.config.pluginmanager.get_plugin("terminalreporter")
        if reporter is not None:
            reporter.write_sep("=", "checkout write guard failed", red=True)
            for change in changes:
                reporter.write_line(change, red=True)
        else:
            print("checkout write guard failed:\n" + "\n".join(changes), file=sys.stderr)
