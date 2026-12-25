"""Skip a test whose subject a public clean tree leaves out by an owner decision.

The public clean tree (``scripts/adhoc/build_public_clean_tree_20261116.py``) leaves out
paths named in the release-scope registry, for example ``.github/`` (#1607) and
``.claude/settings.json`` (#1620), and records every left-out path in its
``RELEASE_MANIFEST.json``. Tests that read one of those files cannot run there.

:func:`unless_shipped` skips such a test only when the manifest declares a clean tree,
records the path as left out, AND the file is absent. So:

- in this repository there is no such manifest and the tests run; a merely missing file
  fails them loudly;
- a stray manifest that does not declare a clean tree is ignored;
- if the public repository later adds the file back (for example its own workflow), the
  tests run again.

The manifest parser is shared with ``scripts/check_license_consistency.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.check_license_consistency import release_manifest_left_out

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "RELEASE_MANIFEST.json"


def left_out(repo: Path = REPO_ROOT) -> dict[str, str]:
    """Left-out path -> its decision issue (or reason), from a declared clean tree's manifest."""
    return release_manifest_left_out(repo)


def skip_reason(paths: tuple[str, ...], repo: Path = REPO_ROOT) -> str | None:
    """Why a test reading ``paths`` should skip in ``repo``, or None if it should run."""
    recorded = left_out(repo)
    gone = [path for path in paths if path in recorded and not (repo / path).exists()]
    if not gone:
        return None
    return "left out of this public clean tree: " + ", ".join(f"{path} ({recorded[path]})" for path in gone)


def declared_manifest(repo: Path = REPO_ROOT) -> dict | None:
    """The manifest of a public clean tree, or None; a stray file that declares none is ignored.

    Same test as ``release_manifest_left_out``: ``"git_history": "none"`` and a 64-character
    ``tree_sha256``. Tests that need more than the left-out list read the manifest through this.
    """
    manifest = repo / MANIFEST
    if not manifest.is_file():
        return None
    data = json.loads(manifest.read_text(encoding="utf-8"))
    declared = isinstance(data, dict) and data.get("git_history") == "none" and len(str(data.get("tree_sha256"))) == 64
    return data if declared else None


def stripped_count(path: str, repo: Path = REPO_ROOT) -> int:
    """How many entries a declared clean tree's builder removed from ``path``; 0 anywhere else (#1759).

    The public clean tree ships some inventories without the entries of files that are not in the
    release, and its manifest records the count for each. A test that counts entries subtracts it.
    """
    data = declared_manifest(repo)
    if data is None:
        return 0
    block = data.get("art_other_identities") or {}
    rules = [block.get("stripped_members") or {}, *(block.get("stripped_entries") or [])]
    return sum(rule.get("removed", 0) for rule in rules if rule.get("path") == path)


ROUND2_VIEW_RECORDS = "provenance/deposit/round2_release_view_records.json"


def round2_view_dropped(repo: Path = REPO_ROOT) -> frozenset[str]:
    """IDs the Round-2 build does not hold here: the release view's dropped records in a declared
    clean tree, none anywhere else (#1805).

    The public copy of the Round-2 builder is stripped of the records that list names, so a test
    that pins one of them asserts its absence there.
    """
    if declared_manifest(repo) is None:
        return frozenset()
    listed = json.loads((repo / ROUND2_VIEW_RECORDS).read_text(encoding="utf-8"))
    return frozenset(listed["dropped_records"])


def unless_shipped(*paths: str) -> pytest.MarkDecorator:
    """Skip when the public clean tree left out any of ``paths`` and the file is absent."""
    reason = skip_reason(paths)
    return pytest.mark.skipif(reason is not None, reason=reason or "")
