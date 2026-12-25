#!/usr/bin/env python3
"""Build, or verify, the public clean tree from one named commit, with no Git history.

Purpose: release work package 2. The public code release is a new repository built from a
clean tree of this private one. This script writes that tree from a full commit SHA and
nothing else that varies: it reads blobs with Git (replacement objects disabled, inherited
``GIT_*`` variables removed), so the working tree, untracked files and local configuration
cannot leak in, and two builds of one commit are byte-identical.

What it applies, all read from ``provenance/deposit/release_scope_2026-11-16.json`` AT THE
SOURCE COMMIT:

- leaves out the follow-up-paper paths (``follow_up_paper.tracked_paths``), the paths the
  owner decided not to publish (``clean_tree.publication_exclusions``, each with its
  decision issue and reason; added 2026-11-17 for #1574, #1602, #1607 and #1620), and the
  paths that cannot work without them (``clean_tree.dependent_exclusions``);
- removes, from the list files named in ``clean_tree.line_filters``, the lines that name a
  left-out path. Each filter must remove at least one line, and no left-out path may remain
  anywhere in a filtered file;
- adds the gitignored files in ``kept_in_scope``, each checked against its tracked hash
  record before it is copied from ``--data-root``;
- withholds private Drive IDs (``clean_tree.drive_withholding``; owner decision of
  2026-11-20 on #1602). Every Drive file, folder or shared-drive ID in the named ``sources``
  (bare, in a URL path, after ``id=`` or ending a sentence; #1728) that the ``public``
  manifests do not also name is replaced, in every shipped file, by a numbered placeholder
  (``withheld-<issue>-NN-not-public``, numbered in sorted order), so equal IDs stay equal.
  Each source must name at least one such ID, and no such ID may survive in a rewritten
  source. An added file that carries one is refused before anything is written; a non-UTF-8
  file that carries one is refused while staging, which leaves nothing behind. The manifest
  records the count and the rewritten files, never an ID;
- masks user names in home paths (``clean_tree.home_path_masking``; owner decision of
  2026-11-22 on #1732): in each named file, ``/Users/<name>`` and ``/home/<name>`` become
  ``/Users/<user>`` and ``/home/<user>``, and the dash-encoded form of Claude project
  directories (``-Users-<name>-``) becomes ``-Users-<user>-`` (#1737). Only files that nothing
  in the public tree pins by hash are named. Each must be a UTF-8 regular file with at least
  one home path, and the build refuses if any shipped file carries a masked file's source
  hash (a pin the rewrite would break). The manifest records counts;
- removes named provenance records from the public copy of a builder's source
  (``clean_tree.record_stripping``; owner decision of 2026-11-23 on #1756). The identifiers
  come from a tracked record. Four forms are removed from the source, each as whole lines: an
  entity statement, an activity statement, a claim record in a list, and a bare identifier in
  a list. The registry records a count for each form, and the build refuses a different
  count. The optional part ``yaml_lists`` names YAML files, each with a count: a list item
  that holds one of the identifiers, alone on its line, is removed. No identifier may remain
  as a value of its own in a stripped file, no list may be left empty, and no shipped file
  may hold the SHA-256 of an unstripped YAML file. The manifest records the counts;
- optionally replaces ``LICENSE`` with the bytes of ``--licence-file``, unchanged;
- says which pinned files of the plan manifests the tree carries
  (``clean_tree.plan_manifest_pins``; owner decision of 2026-12-23 on #2338). A plan manifest
  pins files by SHA-256 as they were when its plan was frozen. For each kept file that one of
  the rule's patterns matches, the manifest records how many pinned members the tree holds
  with the pinned bytes, which it holds with other bytes (and whether the file already
  differed at the source commit, and whether this build rewrote it) and which it does not
  hold (and whether the source commit tracks them). No file is changed for this. A pattern
  that matches no kept file, and a matched file that is not a plan manifest, are refused.

It refuses, before writing anything: an abbreviated or symbolic commit, an existing output
directory, an exclusion rule that matches nothing, an added file whose bytes differ from its
hash record, paths that collide when case is folded, a path inside a symlinked directory,
a symlink whose target is absolute or leaves the tree, and a ``LICENSE`` that is a symlink.
It builds into a temporary sibling directory and renames it into place only on success.

It then writes ``RELEASE_MANIFEST.json`` at the tree root: every file with its SHA-256,
size and mode, plus what was left out, filtered and added, and a ``tree_sha256`` over the
sorted listing of mode, content hash (or symlink target) and path. The manifest holds no
timestamp and no absolute path.

Modes:
  build   --source-commit SHA --output-dir DIR --data-root DIR [--licence-file FILE]
  verify  --tree DIR [--expected-tree-sha256 HEX] [--committed]
          Recompute the listing hash and totals from the manifest, re-hash every file,
          check executable bits, and report unlisted files and empty directories.
          Recompute the record of the plan manifests' pinned files from the tree.
          ``--committed`` checks the blobs of HEAD in the tree's own Git repository instead
          of the working files, which is what a push sends. Exit 1 on any difference.

Inputs are read only. Nothing is pushed, tagged or published.

Serves: release work package 2 (#83, #722, #972; review fixes #1608, #1609, #1613-#1616;
owner publication decisions of 2026-11-17: #1574, #1602, #1607, #1620; Drive withholding
for #1602 added 2026-11-21; the check that the SHA-256 of an ART file that does not ship
sits only in the files the registry records, #1677, added 2026-11-23; removal of named records
from a builder's source in the public copy, #1756, added 2026-11-23; removal of activity
statements and of YAML list items, #1805, added 2026-11-25; the record of the plan
manifests' pinned files, #2338, added 2026-12-23).
Date: 2026-11-16.
"""

from __future__ import annotations

import argparse
import ast
from collections.abc import Callable, Iterable
from fnmatch import fnmatchcase
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tokenize
from typing import Any

REGISTRY = "provenance/deposit/release_scope_2026-11-16.json"
MANIFEST = "RELEASE_MANIFEST.json"
GENERATOR = "scripts/adhoc/build_public_clean_tree_20261116.py"
LICENCE = "LICENSE"
FULL_COMMIT = re.compile(r"[0-9a-f]{40}")
FILE_MODES = {"100644": 0o644, "100755": 0o755}
SYMLINK_MODE = "120000"
SCHEMA_VERSION = 2
#: A Drive file or folder ID: starts with 1, 25 to 50 URL-safe characters, mixed case with a
#: digit. Not preceded by a word character, '.' or '-'; not followed by a word character or '-'.
#: So an ID in a URL path (/d/<id>, folders/<id>), after id= or before a full stop is found (#1728).
DRIVE_ID = re.compile(
    r"(?<![\w.-])(?=1[A-Za-z0-9_-]{24,49}(?![\w-]))"
    r"(?=[A-Za-z0-9_-]*[0-9])(?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])1[A-Za-z0-9_-]{24,49}(?![\w-])(?!\.\w)"
)
#: A shared-drive ID: 0A and 17 more URL-safe characters (#1730).
SHARED_DRIVE_ID = re.compile(r"(?<![\w-])0A[A-Za-z0-9_-]{17}(?![\w-])")
#: Any token where a Drive, Docs or Sheets locator sits, whatever its shape (#1735). The survivor
#: check uses it, so an ID the shape patterns miss (an old 0B… file ID, a 44-character sheet
#: key, an ID after '-') fails the build instead of shipping.
POSITIONED_ID = re.compile(r"(?:gdrive:|/d/|folders/|drives/|[?&]id=|[?&]key=)([A-Za-z0-9_-]{15,})")


#: A home directory with its user name, as the clean-tree locator scanner counts it (#1732).
HOME_PATH = re.compile(r"(/(?:Users|home)/)[A-Za-z0-9._-]+(?![A-Za-z0-9._-])")
#: The same path as a Claude project directory name: '/' becomes '-' (#1737). The name ends at
#: '-', '/', a quote, whitespace or the end (#1738). Claude also writes '.' and '_' as '-', so
#: only the first part of a dotted user name is masked; no user name in this tree is dotted.
HOME_PATH_DASHED = re.compile(r"(-(?:Users|home)-)[A-Za-z0-9._]+(?=[-/\"'\s]|$)")
USER_PLACEHOLDER = "<user>"


def mask_home_paths(content: bytes, path: str) -> tuple[bytes, int]:
    """Replace the user name of every home path in one file; refuse a file with none."""
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"home_path_masking names a file that is not UTF-8: {path}") from None
    text, slashed = HOME_PATH.subn(r"\g<1>" + USER_PLACEHOLDER, text)
    text, dashed = HOME_PATH_DASHED.subn(r"\g<1>" + USER_PLACEHOLDER, text)
    count = slashed + dashed
    if not count:
        raise ValueError(f"home_path_masking names a file with no home path: {path}")
    return text.encode("utf-8"), count


def drive_ids(text: str) -> set[str]:
    """Every Drive file, folder and shared-drive ID in a text."""
    return set(DRIVE_ID.findall(text)) | set(SHARED_DRIVE_ID.findall(text))


def _git_env() -> dict[str, str]:
    """The caller's environment without GIT_* variables, with replacement objects off."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    return env


def _git(repository: Path, *args: str) -> bytes:
    command = ["git", "--no-replace-objects", "-C", str(repository), *args]
    done = subprocess.run(command, capture_output=True, env=_git_env())
    if done.returncode != 0:
        message = done.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git {' '.join(args[:2])} failed ({done.returncode}): {message}")
    return done.stdout


def _safe(value: str) -> str:
    path = PurePosixPath(value)
    if not value or path.is_absolute() or ".." in path.parts or "\\" in value:
        raise ValueError(f"unsafe path: {value!r}")
    return value


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _matches(path: str, rule: dict[str, Any]) -> bool:
    target = rule["path"]
    if rule["kind"] == "directory":
        return path.startswith(target if target.endswith("/") else target + "/")
    return path == target


def _listing_line(item: dict[str, Any]) -> str:
    identity = item["sha256"] if "sha256" in item else "symlink:" + item["symlink_target"]
    return f"{item['mode']} {identity}  {item['path']}\n"


def tree_hash(files: list[dict[str, Any]]) -> str:
    """SHA-256 over the sorted listing of mode, content hash or symlink target, and path."""
    ordered = sorted(files, key=lambda item: item["path"])
    return _sha256("".join(_listing_line(item) for item in ordered).encode("utf-8"))


def totals_of(files: list[dict[str, Any]], left_out_count: int) -> dict[str, int]:
    """The manifest's totals, computed from its file list."""
    return {
        "file_count": len(files),
        "regular_files": sum(1 for item in files if "sha256" in item),
        "symlinks": sum(1 for item in files if "symlink_target" in item),
        "size_bytes": sum(item.get("size_bytes", 0) for item in files),
        "left_out_count": left_out_count,
    }


def resolve_commit(repository: Path, source_commit: str) -> str:
    """Return the commit only if the full SHA resolves to exactly itself."""
    if FULL_COMMIT.fullmatch(source_commit) is None:
        raise ValueError("source commit must be a full lowercase Git commit identifier")
    resolved = _git(repository, "rev-parse", "--verify", source_commit + "^{commit}").decode().strip()
    if resolved != source_commit:
        raise ValueError("source commit did not resolve exactly")
    return resolved


def list_tree(repository: Path, commit: str) -> list[tuple[str, str, str]]:
    """Return (mode, blob, path) for every entry of the commit's tree."""
    entries = []
    for record in _git(repository, "ls-tree", "-r", "-z", commit).split(b"\0"):
        if not record:
            continue
        meta, raw_path = record.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        if kind != "blob":
            raise ValueError(f"unsupported tree entry ({kind}): {raw_path.decode()}")
        entries.append((mode, blob, _safe(raw_path.decode())))
    return entries


def check_paths(paths: list[str], symlinks: dict[str, str]) -> None:
    """Refuse case-folding collisions, paths under a symlink, and escaping symlink targets."""
    folded: dict[str, str] = {}
    directories: set[str] = set()
    for path in paths:
        key = path.casefold()
        if key in folded:
            raise ValueError(f"paths collide when case is folded: {folded[key]!r} and {path!r}")
        folded[key] = path
        parts = PurePosixPath(path).parts
        directories.update("/".join(parts[:index]).casefold() for index in range(1, len(parts)))
    files_as_directories = sorted(path for key, path in folded.items() if key in directories)
    if files_as_directories:
        raise ValueError(f"a file path is also a directory when case is folded: {files_as_directories}")
    folded_links = {path.casefold() for path in symlinks}
    for path in paths:
        parts = PurePosixPath(path).parts
        for index in range(1, len(parts)):
            if "/".join(parts[:index]).casefold() in folded_links:
                raise ValueError(f"path lies inside a symlinked directory: {path!r}")
    for path, target in symlinks.items():
        if PurePosixPath(target).is_absolute():
            raise ValueError(f"symlink with an absolute target: {path!r} -> {target!r}")
        depth = len(PurePosixPath(path).parts) - 1
        for part in PurePosixPath(target).parts:
            depth += -1 if part == ".." else (0 if part == "." else 1)
            if depth < 0:
                raise ValueError(f"symlink target leaves the tree: {path!r} -> {target!r}")


DECISION = re.compile(r"#\d+")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
#: Every name the registry's ``clean_tree`` section may hold.
CLEAN_TREE_KEYS = frozenset({
    "builder", "document", "dependent_exclusions", "line_filters", "publication_exclusions_status",
    "publication_exclusions", "withdrawn_additions", "art_identities_kept", "art_other_identities",
    "record_stripping", "drive_withholding", "home_path_masking", "plan_manifest_pins",
})


def _check_publication_rules(rules: list[dict[str, Any]]) -> None:
    """Each owner publication rule names a path, its kind, one decision issue and a reason.

    A rule may carry ``keep``: files under it that ship anyway, each with a reason (for
    example a preregistered evidence source inside a left-out notes directory).
    """
    for rule in rules:
        if not str(rule.get("path", "")).strip():
            raise ValueError(f"publication rule without a path: {rule!r}")
        if rule.get("kind") not in ("file", "directory"):
            raise ValueError(f"publication rule with an unknown kind: {rule.get('path')!r}")
        if DECISION.fullmatch(str(rule.get("decision", ""))) is None:
            raise ValueError(f"publication rule without a single decision issue (#NNN): {rule.get('path')!r}")
        if not str(rule.get("reason", "")).strip():
            raise ValueError(f"publication rule without a reason: {rule.get('path')!r}")
        for kept in rule.get("keep", []):
            if not _matches(str(kept.get("path", "")), rule) or not str(kept.get("reason", "")).strip():
                raise ValueError(f"keep entry outside its rule or without a reason: {kept!r}")


def _check_withholding_rule(rule: dict[str, Any]) -> None:
    if DECISION.fullmatch(str(rule.get("decision", ""))) is None:
        raise ValueError("drive_withholding needs a single decision issue (#NNN)")
    if not str(rule.get("reason", "")).strip():
        raise ValueError("drive_withholding needs a reason")
    if not rule.get("sources") or not rule.get("public"):
        raise ValueError("drive_withholding needs sources and public manifests")


def withheld_ids(sources: dict[str, str], public: list[str]) -> list[str]:
    """The Drive IDs named in the sources and in no public manifest, sorted.

    Refuses a source that names none: a stale rule would otherwise pass in silence.
    """
    kept_public = set().union(*(drive_ids(text) for text in public))
    found: set[str] = set()
    for path, text in sources.items():
        private = drive_ids(text) - kept_public
        if not private:
            raise ValueError(f"drive_withholding source names no private Drive ID: {path}")
        found |= private
    return sorted(found)


def withhold(content: bytes, replacements: dict[str, str], path: str) -> tuple[bytes, int]:
    """Replace every withheld ID in one file; return the new bytes and the count.

    Substring replacement, not the token pattern, so an ID inside a URL path is caught too.
    """
    raw = [identifier.encode("utf-8") for identifier in replacements]
    if not any(identifier in content for identifier in raw):
        return content, 0
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"a withheld Drive ID is in a file that is not UTF-8: {path}") from None
    count = 0
    for identifier in sorted(replacements, key=len, reverse=True):
        count += text.count(identifier)
        text = text.replace(identifier, replacements[identifier])
    return text.encode("utf-8"), count


SHA256_HEX = re.compile(r"[0-9a-f]{64}")


def _check_identity_rule(rule: dict[str, Any], modes: dict[str, str]) -> None:
    """Refuse an ``art_identities_kept`` rule that is unexplained or names nothing (#1677)."""
    if DECISION.fullmatch(str(rule.get("decision", ""))) is None:
        raise ValueError("art_identities_kept needs a single decision issue (#NNN)")
    if not str(rule.get("reason", "")).strip():
        raise ValueError("art_identities_kept needs a reason")
    misplaced = sorted(
        key for key in ("stripped_members", "stripped_entries", "containers", "also_named") if key in rule
    )
    if misplaced:
        # In that layout the builder would accept the registry and apply none of it (#1767).
        raise ValueError(f"art_identities_kept: {misplaced} belong under art_other_identities")
    sources = rule.get("identities") or {}
    if not sources.get("baseline_entities") and not sources.get("availability_originals"):
        raise ValueError("art_identities_kept names no identities to search for")
    entries = rule.get("files") or []
    if not entries:
        raise ValueError("art_identities_kept needs the files that keep an identity")
    for entry in entries:
        if not str(entry.get("reason", "")).strip():
            raise ValueError(f"art_identities_kept: no reason for {entry.get('path')}")
        count = entry.get("hashes")
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            raise ValueError(f"art_identities_kept: hashes must be a positive count for {entry.get('path')}")
    named = [entry["path"] for entry in entries]
    named += [sources[key] for key in ("baseline", "availability") if sources.get(key)]
    absent = sorted({str(path) for path in named if path not in modes})
    if absent:
        raise ValueError(f"art_identities_kept paths absent from the tree: {absent}")
    linked = sorted({path for path in named if modes[path] == SYMLINK_MODE})
    if linked:
        raise ValueError(f"art_identities_kept names a symlink, which holds no bytes to search: {linked}")


def _positive(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def _rule_issue(rule: dict[str, Any], name: str) -> tuple[str, str]:
    """Return the key and the issue a rule cites: ``decision`` once the owner has ruled, else ``issue`` (#1769)."""
    given = [key for key in ("decision", "issue") if key in rule]
    if len(given) != 1:
        raise ValueError(f"{name} needs exactly one of decision (the owner has ruled) and issue (not yet)")
    if DECISION.fullmatch(str(rule[given[0]])) is None:
        raise ValueError(f"{name}: {given[0]} must be a single issue (#NNN)")
    if given[0] == "issue" and "decided" in rule:
        raise ValueError(f"{name}: decided is a date of decision; a rule that cites an issue has none (#1774)")
    return given[0], str(rule[given[0]])


def _check_other_identities_rule(rule: dict[str, Any], modes: dict[str, str], has_identities: bool) -> None:
    """Refuse an ``art_other_identities`` rule that is unexplained or names nothing (#1759)."""
    _rule_issue(rule, "art_other_identities")
    if not str(rule.get("reason", "")).strip():
        raise ValueError("art_other_identities needs a reason")
    named: list[str] = []
    stripping = rule.get("stripped_members")
    if stripping is not None:
        if not has_identities:
            raise ValueError("art_other_identities.stripped_members needs art_identities_kept, which names the entities")
        if not str(stripping.get("reason", "")).strip():
            raise ValueError("art_other_identities.stripped_members needs a reason")
        if not _positive(stripping.get("removed")):
            raise ValueError("art_other_identities.stripped_members: removed must be a positive count")
        if not stripping.get("list_key") or not stripping.get("id_key"):
            raise ValueError("art_other_identities.stripped_members needs list_key and id_key")
        named.append(str(stripping.get("path")))
    entry_rules = rule.get("stripped_entries") or []
    if not isinstance(entry_rules, list) or not all(isinstance(entry, dict) for entry in entry_rules):
        raise ValueError("art_other_identities.stripped_entries must be a list of rules")
    for entry in entry_rules:
        where = f"art_other_identities.stripped_entries ({entry.get('path')})"
        if not str(entry.get("reason", "")).strip():
            raise ValueError(f"{where} needs a reason")
        if not _positive(entry.get("removed")):
            raise ValueError(f"{where}: removed must be a positive count")
        if not entry.get("container") or not isinstance(entry.get("identifiers"), list) or not entry["identifiers"]:
            raise ValueError(f"{where} needs a container and the identifiers to remove")
        if "decision" in entry and DECISION.fullmatch(str(entry["decision"])) is None:
            raise ValueError(f"{where}: decision must be a single issue (#NNN)")
        if "decided" in entry and ("decision" not in entry or DATE.fullmatch(str(entry["decided"])) is None):
            raise ValueError(f"{where}: decided must be a date (YYYY-MM-DD) beside a decision")
        named.append(str(entry.get("path")))
    if len({str(entry.get("path")) for entry in entry_rules} | ({str(stripping.get("path"))} if stripping else set())) \
            != len(entry_rules) + (1 if stripping else 0):
        raise ValueError("art_other_identities: a file is named by two stripping rules")
    containers = rule.get("containers")
    if containers is not None:
        if not containers.get("sources"):
            raise ValueError("art_other_identities.containers needs the sources that give the archive hashes")
        if not str(containers.get("reason", "")).strip():
            raise ValueError("art_other_identities.containers needs a reason")
        listed = containers.get("files") or []
        if not isinstance(listed, list) or not all(isinstance(entry, dict) for entry in listed):
            raise ValueError("art_other_identities.containers: files must be a list of path and count entries")
        for entry in listed:
            if not _positive(entry.get("hashes")):
                raise ValueError(f"art_other_identities.containers: hashes must be a positive count for {entry.get('path')}")
        named += [*containers["sources"], *(str(entry.get("path")) for entry in containers.get("files") or [])]
    if stripping is None and containers is None and not entry_rules:
        raise ValueError("art_other_identities names nothing to strip or confine")
    also = rule.get("also_named") or []
    if not isinstance(also, list) or not all(
        isinstance(entry, dict) and all(str(entry.get(key, "")).strip() for key in ("path", "what", "reason"))
        for entry in also
    ):
        raise ValueError("art_other_identities.also_named entries need a path, what they name and a reason")
    named += [str(entry["path"]) for entry in also]
    absent = sorted({path for path in named if path not in modes})
    if absent:
        raise ValueError(f"art_other_identities paths absent from the tree: {absent}")
    linked = sorted({path for path in named if modes[path] == SYMLINK_MODE})
    if linked:
        raise ValueError(f"art_other_identities names a symlink: {linked}")


def kept_identities(rule: dict[str, Any], read: Callable[[str], bytes]) -> set[str]:
    """The SHA-256 values the rule names, read from the tree's own inventories (#1677).

    The registry names entities and paths, never a hash, so it adds no copy of an identity.
    """
    sources = rule["identities"]
    found: set[str] = set()
    if sources.get("baseline_entities"):
        entities = json.loads(read(sources["baseline"]))["entities"]
        for name in sources["baseline_entities"]:
            if name not in entities:
                raise ValueError(f"art_identities_kept: {sources['baseline']} has no entity {name}")
            found.add(str(entities[name].get("sha256")))
    if sources.get("availability_originals"):
        entries = json.loads(read(sources["availability"]))["files"]
        for name in sources["availability_originals"]:
            if name not in entries:
                raise ValueError(f"art_identities_kept: {sources['availability']} has no entry {name}")
            found.add(str((entries[name].get("derivative") or {}).get("sha256")))
    malformed = sum(1 for value in found if SHA256_HEX.fullmatch(value) is None)
    if malformed:
        raise ValueError(f"art_identities_kept: {malformed} named identity is not a SHA-256")
    return found


def strip_members(content: bytes, rule: dict[str, Any], identifiers: Iterable[str]) -> tuple[bytes, int]:
    """Drop the named members from a JSON manifest's list; return the new bytes and the count (#1759).

    The source must already be in the layout this writes (two-space indent, one final newline),
    so the members are the only thing that changes.
    """
    data = json.loads(content)
    if (json.dumps(data, indent=2) + "\n").encode("utf-8") != content:
        raise ValueError(f"{rule['path']} is not in the JSON layout the rewrite preserves")
    wanted = set(identifiers)
    members = data[rule["list_key"]]
    kept = [member for member in members if member.get(rule["id_key"]) not in wanted]
    data[rule["list_key"]] = kept
    return (json.dumps(data, indent=2) + "\n").encode("utf-8"), len(members) - len(kept)


def strip_entries(content: bytes, rule: dict[str, Any]) -> tuple[bytes, int]:
    """Drop the named entries from a list or a mapping of a JSON file; return the bytes and the count (#1759).

    ``container`` names a top-level key. For a list, ``id_key`` is the field that identifies an
    entry; for a mapping, the identifiers are its keys. The layout rule of :func:`strip_members` holds.
    """
    data = json.loads(content)
    if (json.dumps(data, indent=2) + "\n").encode("utf-8") != content:
        raise ValueError(f"{rule['path']} is not in the JSON layout the rewrite preserves")
    wanted = set(rule["identifiers"])
    if rule["container"] not in data:
        raise ValueError(f"{rule['path']}: the container {rule['container']!r} is absent")
    held = data[rule["container"]]
    if isinstance(held, dict):
        if rule.get("id_key"):
            raise ValueError(f"{rule['path']}: {rule['container']!r} is a mapping, whose keys identify entries; id_key does not apply")
        present = set(held)
        kept: Any = {key: value for key, value in held.items() if key not in wanted}
    elif isinstance(held, list) and rule.get("id_key"):
        if not all(isinstance(entry, dict) for entry in held):
            raise ValueError(f"{rule['path']}: the entries of {rule['container']!r} must be objects to be found by id_key")
        present = {entry.get(rule["id_key"]) for entry in held}
        kept = [entry for entry in held if entry.get(rule["id_key"]) not in wanted]
    else:
        raise ValueError(f"{rule['path']}: {rule['container']!r} must be a mapping, or a list with id_key given")
    unmatched = len(wanted - present)
    if unmatched:
        # The count alone does not show that each named entry was there (#1773).
        raise ValueError(f"{rule['path']}: {unmatched} identifier(s) match no entry of {rule['container']!r}")
    data[rule["container"]] = kept
    return (json.dumps(data, indent=2) + "\n").encode("utf-8"), len(held) - len(kept)


def container_identities(rule: dict[str, Any], read: Callable[[str], bytes]) -> set[str]:
    """The SHA-256 of each archive that holds a file that does not ship, read from its manifest."""
    found = {str((json.loads(read(source)).get("archive") or {}).get("sha256")) for source in rule["sources"]}
    malformed = sum(1 for value in found if SHA256_HEX.fullmatch(value) is None)
    if malformed:
        raise ValueError(f"art_other_identities.containers: {malformed} source gives no archive SHA-256")
    return found


def identity_hits(read: Callable[[str], bytes], paths: Iterable[str], identities: set[str]) -> dict[str, int]:
    """Map each path whose bytes carry an identity to the number of distinct identities it carries.

    The search is for the full hexadecimal value in either case. A prefix, a value split across
    lines and another encoding are not searched for.
    """
    wanted = [value.lower().encode("ascii") for value in sorted(identities)]
    hits: dict[str, int] = {}
    for path in paths:
        data = read(path).lower()
        count = sum(1 for value in wanted if value in data)
        if count:
            hits[path] = count
    return hits


def identity_carriers(files: Iterable[dict[str, Any]], identities: set[str],
                      what: str = "one of the ART files that do not ship") -> list[str]:
    """Say which tree entries carry an identity other than in their bytes (#1758).

    A file whose own SHA-256 is an identity is one of the files that must not ship, and the
    manifest would publish its hash. A path or a symlink target can also spell a value.
    """
    wanted = {value.lower() for value in identities}
    spelled = re.compile("|".join(re.escape(value) for value in sorted(wanted)), re.IGNORECASE) if wanted else None
    problems = []
    for item in files:
        path = item["path"]
        # The report must not repeat a value, so a path that spells one is shown without it.
        shown = spelled.sub("<sha256>", path) if spelled else path
        if str(item.get("sha256", "")).lower() in wanted:
            problems.append(f"{shown} (the file is {what})")
        if spelled and spelled.search(path):
            problems.append(f"{shown} (the value is in the file name)")
        if spelled and spelled.search(str(item.get("symlink_target", ""))):
            problems.append(f"{shown} (the value is in the symlink target)")
    return problems


def _check_kept_identities(staging: Path, files: list[dict[str, Any]], rule: dict[str, Any],
                           sources: dict[str, bytes]) -> tuple[dict[str, Any], set[str]]:
    """Refuse a tree in which an identity sits anywhere but in the recorded files (#1677).

    ``sources`` holds the inventories as the source commit has them. The public copy of one may
    have lost the entry that gives a value (#1759), and the value must still be searched for.
    """
    def read(path: str) -> bytes:
        return (staging / path).read_bytes()

    identities = kept_identities(rule, lambda path: sources[path] if path in sources else read(path))
    carriers = identity_carriers(files, identities)
    if carriers:
        raise ValueError(f"SHA-256 of an ART file that does not ship: {', '.join(carriers)}")
    found = identity_hits(read, (item["path"] for item in files if "sha256" in item), identities)
    recorded = {entry["path"]: entry["hashes"] for entry in rule["files"]}
    if found != recorded:
        differing = sorted(path for path in found.keys() | recorded.keys() if found.get(path) != recorded.get(path))
        detail = ", ".join(f"{path} (found {found.get(path, 0)}, recorded {recorded.get(path, 0)})" for path in differing)
        raise ValueError(f"SHA-256 of an ART file that does not ship, outside the recorded files or counts: {detail}")
    block: dict[str, Any] = {
        "decision": rule["decision"],
        "reason": rule["reason"],
        "identity_count": len(identities),
        "files": [{"path": entry["path"], "hashes": entry["hashes"]} for entry in rule["files"]],
    }
    return block, identities


def _check_containers(staging: Path, files: list[dict[str, Any]], containers: dict[str, Any]) -> tuple[dict[str, Any], set[str]]:
    """Refuse a tree that ships an archive of non-shipping files, or carries its hash elsewhere (#1759)."""
    def read(path: str) -> bytes:
        return (staging / path).read_bytes()

    archives = container_identities(containers, read)
    shipped = identity_carriers(files, archives, "an archive that holds files that do not ship")
    if shipped:
        raise ValueError(f"SHA-256 of an archive that holds files that do not ship: {', '.join(shipped)}")
    held = identity_hits(read, (item["path"] for item in files if "sha256" in item), archives)
    listed = {entry["path"]: entry["hashes"] for entry in containers.get("files") or []}
    if held != listed:
        differing = sorted(path for path in held.keys() | listed.keys() if held.get(path) != listed.get(path))
        detail = ", ".join(f"{path} (found {held.get(path, 0)}, recorded {listed.get(path, 0)})" for path in differing)
        raise ValueError(f"SHA-256 of an archive that holds files that do not ship, outside the recorded files: {detail}")
    block = {
        "count": len(archives),
        "files": [{"path": entry["path"], "hashes": entry["hashes"]} for entry in containers.get("files") or []],
    }
    return block, archives


STRIP_KINDS = ("entity_statements", "activity_statements", "claim_records", "list_references")
#: The name a builder gives the call that appends a record, and the kind of statement it makes.
STATEMENT_KINDS = {"E": "entity_statements", "A": "activity_statements"}


def strip_records(source: str, identifiers: Iterable[str]) -> tuple[str, dict[str, int]]:
    """Remove named provenance records from a builder's source; return it with the counts (#1756).

    Four forms are removed, each located in the syntax tree and cut out as whole lines:
    an ``E(entity("<id>", ...))`` statement, an ``A(activity("<id>", ...))`` statement (#1805),
    a ``{"claim_id": "<id>", ...}`` element of a list, and a bare ``"<id>"`` element of a list
    (a reference from a kept record). A longer string that mentions an identifier is prose and
    stays. The result must parse, and no identifier may remain as a value of its own: a kept
    record that names a removed one in a single-valued field is refused.
    """
    wanted = set(identifiers)
    tree = ast.parse(source)
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}

    def named(node: ast.AST) -> bool:
        return isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in wanted

    found: list[tuple[int, int, int, int, str]] = []
    for node in ast.walk(tree):
        kind = None
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            call = node.value
            inner = call.args[0] if call.args else None
            if (isinstance(call.func, ast.Name) and call.func.id in STATEMENT_KINDS and isinstance(inner, ast.Call)
                    and inner.args and named(inner.args[0])):
                kind = STATEMENT_KINDS[call.func.id]
        elif isinstance(node, ast.Dict) and isinstance(parents.get(node), ast.List):
            if any(isinstance(key, ast.Constant) and key.value == "claim_id" and named(value)
                   for key, value in zip(node.keys, node.values)):
                kind = "claim_records"
        elif named(node) and isinstance(parents.get(node), ast.List):
            kind = "list_references"
        if kind:
            assert isinstance(node, (ast.expr, ast.stmt)) and node.end_lineno is not None
            assert node.end_col_offset is not None
            found.append((node.lineno, node.end_lineno, node.col_offset, node.end_col_offset, kind))
    spans = [span for span in found
             if not any(other != span and other[0] <= span[0] and span[1] <= other[1] for other in found)]
    # A list of a kept record that holds only removed identifiers would be left empty: the
    # record has lost all it referred to there, so it has to go too (#1754, #1811). A list
    # inside a removed record goes with that record and is not counted.
    for node in ast.walk(tree):
        if not (isinstance(node, ast.List) and node.elts and all(named(item) for item in node.elts)):
            continue
        assert node.end_lineno is not None
        inside = any(kind != "list_references" and first <= node.lineno and node.end_lineno <= last
                     for first, last, _, _, kind in found)
        if not inside:
            raise ValueError(f"a list of a kept record would be left empty (line {node.lineno}); "
                             "the record that holds it has to be removed too")
    lines = source.splitlines(keepends=True)
    # Offsets are in UTF-8 bytes, so the lines are measured the same way.
    for first, last, start, end, kind in spans:
        before = lines[first - 1].encode("utf-8")[:start].decode("utf-8")
        after = lines[last - 1].encode("utf-8")[end:].decode("utf-8")
        if before.strip() or after.strip() not in ("", ","):
            raise ValueError(f"a record to remove does not sit on its own lines (line {first}, {kind})")
    dropped = {number for first, last, *_ in spans for number in range(first, last + 1)}
    stripped = "".join(line for number, line in enumerate(lines, 1) if number not in dropped)
    remaining = sum(1 for node in ast.walk(ast.parse(stripped)) if named(node))
    if remaining:
        raise ValueError(f"{remaining} identifier(s) of a removed record remains as a value in the source")
    # The syntax tree holds no comments, so they are read as tokens (#1771).
    comments = [token.string for token in tokenize.generate_tokens(io.StringIO(stripped).readline)
                if token.type == tokenize.COMMENT]
    naming = sum(1 for comment in comments if any(identifier in comment for identifier in wanted))
    if naming:
        raise ValueError(f"{naming} comment(s) in the stripped source name a removed record")
    counts = {kind: sum(1 for span in spans if span[4] == kind) for kind in STRIP_KINDS}
    return stripped, counts


#: A block-sequence item that holds one scalar and nothing else on its line.
YAML_ITEM = re.compile(r"[ \t]*-[ \t]+(?P<scalar>.*?)[ \t]*")


def _yaml_scalars(node: Any, seen: set[int]) -> Iterable[str]:
    """Every scalar of a composed YAML document: keys, values and list items, as written."""
    if node is None or id(node) in seen:
        return
    seen.add(id(node))
    if isinstance(node.value, str):
        yield node.value
        return
    for child in node.value:
        for part in child if isinstance(child, tuple) else (child,):
            yield from _yaml_scalars(part, seen)


def _without_items(data: Any, wanted: set[str]) -> tuple[Any, int]:
    """Parsed YAML without the list items that equal an identifier, and the count of lists left empty."""
    if isinstance(data, list):
        emptied = 0
        kept = []
        for item in data:
            if isinstance(item, str) and item in wanted:
                continue
            child, inner = _without_items(item, wanted)
            kept.append(child)
            emptied += inner
        return kept, emptied + (1 if data and not kept else 0)
    if isinstance(data, dict):
        pruned = {key: _without_items(value, wanted) for key, value in data.items()}
        return {key: value for key, (value, _) in pruned.items()}, sum(inner for _, inner in pruned.values())
    return data, 0


def strip_yaml_items(text: str, identifiers: Iterable[str], path: str) -> tuple[str, int]:
    """Remove the list items that name a removed record from a YAML file; return it with the count (#1805).

    One form is removed: a block-sequence item whose scalar equals an identifier, alone on its
    line (``- <id>``, any indentation, quoted or not). The line is cut out whole. Comments and
    every other line keep their bytes. Both texts must parse. No identifier may remain as a
    scalar of its own (a mapping key or value, an item of a flow list, an item that shares its
    line); a longer string that mentions one is prose and stays. No list that held items may
    be left empty: the record that holds it has to go instead (#1754). The parsed result must
    equal the parsed source without those items, so nothing else changed.
    """
    import yaml  # A project dependency, needed only by a rule that names YAML lists.

    wanted = set(identifiers)

    def scalar_of(line: str) -> str | None:
        match = YAML_ITEM.fullmatch(line.rstrip("\r\n"))
        if match is None:
            return None
        scalar = match.group("scalar")
        quoted = len(scalar) >= 2 and scalar[0] == scalar[-1] and scalar[0] in "\"'"
        return scalar[1:-1] if quoted else scalar

    try:
        before = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise ValueError(f"{path}: the source does not parse as YAML") from error
    lines = text.splitlines(keepends=True)
    kept_lines = [line for line in lines if scalar_of(line) not in wanted]
    stripped = "".join(kept_lines)
    try:
        after = yaml.safe_load(stripped)
        composed = yaml.compose(stripped, Loader=yaml.SafeLoader)
    except yaml.YAMLError as error:
        raise ValueError(f"{path}: the stripped text does not parse as YAML") from error
    remaining = sum(1 for scalar in _yaml_scalars(composed, set()) if scalar in wanted)
    if remaining:
        raise ValueError(f"{path}: {remaining} identifier(s) of a removed record remains as a value of its own")
    expected, emptied = _without_items(before, wanted)
    if emptied:
        raise ValueError(f"{path}: {emptied} list(s) would be left empty; the record that holds the list has to go")
    if after != expected:
        raise ValueError(f"{path}: stripping changes more than the list items that name a removed record")
    return stripped, len(lines) - len(kept_lines)


def _check_stripping_rule(rule: dict[str, Any], modes: dict[str, str]) -> None:
    """Refuse a ``record_stripping`` rule that is unexplained or names nothing (#1756)."""
    _rule_issue(rule, "record_stripping")
    if not str(rule.get("reason", "")).strip():
        raise ValueError("record_stripping needs a reason")
    removed = rule.get("removed") or {}
    counted = isinstance(removed, dict) and set(removed) == set(STRIP_KINDS) and all(
        isinstance(removed[kind], int) and not isinstance(removed[kind], bool) and removed[kind] >= 0
        for kind in STRIP_KINDS
    )
    if not counted or sum(removed.values()) < 1:
        raise ValueError(f"record_stripping: removed must give a count for each of {list(STRIP_KINDS)}, not all zero")
    pins = rule.get("stale_pins", [])
    if not isinstance(pins, list) or not all(isinstance(pin, str) for pin in pins):
        raise ValueError("record_stripping: stale_pins must be a list of paths")
    if len(set(pins)) != len(pins):
        raise ValueError("record_stripping: a stale pin is listed twice")
    lists = rule.get("yaml_lists", [])
    if not isinstance(lists, list) or not all(
        isinstance(entry, dict) and isinstance(entry.get("path"), str) for entry in lists
    ):
        raise ValueError("record_stripping: yaml_lists must be a list of rules, each with a path and a removed count")
    for entry in lists:
        if not _positive(entry.get("removed")):
            raise ValueError(f"record_stripping.yaml_lists ({entry['path']}): removed must be a positive count")
    list_paths = [entry["path"] for entry in lists]
    if len(set(list_paths)) != len(list_paths):
        raise ValueError("record_stripping: a yaml_lists path is listed twice")
    handled = sorted(set(list_paths) & {rule.get("path"), *pins})
    if handled:
        raise ValueError(f"record_stripping: yaml_lists names the stripped builder or a stale pin: {handled}")
    records = rule.get("records") or {}
    named_paths = [rule.get("path"), records.get("source"), *pins, *list_paths]
    absent = sorted({str(path) for path in named_paths if path not in modes})
    if absent:
        raise ValueError(f"record_stripping paths absent from the tree: {absent}")
    linked = sorted({str(path) for path in named_paths if modes[str(path)] == SYMLINK_MODE})
    if linked:
        raise ValueError(f"record_stripping names a symlink: {linked}")
    if not isinstance(records.get("key"), list) or not records["key"]:
        raise ValueError("record_stripping: records.key must be the path of keys to the identifier list")


def matching_manifests(patterns: Iterable[str], regular_files: Iterable[str]) -> list[str]:
    """The regular files that a pattern of ``plan_manifest_pins`` matches, sorted."""
    wanted = list(patterns)
    return sorted(path for path in regular_files if any(fnmatchcase(path, pattern) for pattern in wanted))


def pinned_members(content: bytes, path: str) -> dict[str, str]:
    """Map each path a plan manifest pins to its pinned SHA-256; refuse a file of another shape."""
    def refuse(why: str) -> ValueError:
        return ValueError(f"plan_manifest_pins names a file that is not a plan manifest: {path} ({why})")
    try:
        listed = json.loads(content)["files"]
        pairs = [(item["path"], item["sha256"]) for item in listed]
    except (ValueError, KeyError, TypeError) as error:
        raise refuse("no list of files with a path and a sha256") from error
    if not pairs:
        raise refuse("it pins no file")
    if any(not isinstance(name, str) or not isinstance(digest, str) or SHA256_HEX.fullmatch(digest.lower()) is None
           for name, digest in pairs):
        raise refuse("a member has no path or no SHA-256")
    members = {name: digest.lower() for name, digest in pairs}
    if len(members) != len(pairs):
        raise refuse("it pins a path twice")
    return members


def compare_pins(members: dict[str, str], shipped: dict[str, str | None]) -> dict[str, Any]:
    """Sort a plan manifest's members by what the tree holds at each path.

    ``shipped`` maps every path of the tree to its SHA-256, or to None for a symlink.
    """
    changed = sorted(path for path, digest in members.items() if path in shipped and shipped[path] != digest)
    absent = sorted(path for path in members if path not in shipped)
    return {"members": len(members), "unchanged": len(members) - len(changed) - len(absent),
            "changed": changed, "absent": absent}


def rewritten_paths(manifest: dict[str, Any]) -> set[str]:
    """Every file whose bytes the build changed, as the tree's manifest lists them.

    The record of the plan manifests' pins says of a changed member whether the build rewrote
    it; ``verify`` checks that statement against these lists, so the build refuses to write a
    manifest in which they are not complete (#2340).
    """
    paths = {item["path"] for item in manifest.get("filtered", [])}
    for key in ("withheld_drive_ids", "masked_home_paths"):
        paths.update(item["path"] for item in manifest.get(key, {}).get("files", []))
    stripped = manifest.get("stripped_records") or {}
    if stripped:
        paths.add(stripped["path"])
    paths.update(item["path"] for item in stripped.get("yaml_lists", []))
    other = manifest.get("art_other_identities") or {}
    paths.update(item["path"] for item in other.get("stripped_entries", []))
    if other.get("stripped_members"):
        paths.add(other["stripped_members"]["path"])
    licence = manifest.get("licence") or {}
    if "replaced_sha256" in licence and licence["replaced_sha256"] != licence.get("sha256"):
        paths.add(licence["path"])
    return paths


def _pin_reasons(found: dict[str, Any], rewritten: set[str], left_out: set[str]) -> dict[str, Any]:
    """What a tree itself shows about why a pinned member is changed or absent."""
    return {
        "changed": [{"path": path, "rewritten_by_build": path in rewritten} for path in found["changed"]],
        "absent": [{"path": path, "tracked_at_source_commit": path in left_out} for path in found["absent"]],
    }


def _pins_record(staging: Path, rule: dict[str, Any], manifest: dict[str, Any],
                 source_digests: dict[str, str]) -> dict[str, Any]:
    """Compare each plan manifest's pinned members with the files that ship (#2338)."""
    shipped: dict[str, str | None] = {item["path"]: item.get("sha256") for item in manifest["files"]}
    rewritten = rewritten_paths(manifest)
    by_digest = {path for path, digest in source_digests.items() if shipped.get(path) not in (None, digest)}
    if by_digest != rewritten:
        raise ValueError(
            f"{MANIFEST} would not list exactly the files the build rewrote: {sorted(by_digest ^ rewritten)}"
        )
    left_out = {item["path"] for item in manifest["left_out"]}
    compared = []
    for name in rule["manifests"]:
        members = pinned_members((staging / name).read_bytes(), name)
        found = compare_pins(members, shipped)
        reasons = _pin_reasons(found, rewritten, left_out)
        compared.append({
            "path": name,
            "members": found["members"],
            "unchanged": found["unchanged"],
            "changed": [{"path": entry["path"],
                         "differs_at_source_commit": source_digests.get(entry["path"]) != members[entry["path"]],
                         "rewritten_by_build": entry["rewritten_by_build"]} for entry in reasons["changed"]],
            "absent": reasons["absent"],
        })
    return {"decision": rule["decision"], "reason": rule["reason"], "manifests": compared}


def _check_pins_rule(rule: dict[str, Any], modes: dict[str, str]) -> dict[str, Any]:
    """Check ``plan_manifest_pins`` and resolve its patterns to the kept manifests (#2338)."""
    if DECISION.fullmatch(str(rule.get("decision", ""))) is None:
        raise ValueError("plan_manifest_pins needs a single decision issue (#NNN)")
    if not str(rule.get("reason", "")).strip():
        raise ValueError("plan_manifest_pins needs a reason")
    patterns = rule.get("manifests")
    if not isinstance(patterns, list) or not patterns or not all(isinstance(item, str) for item in patterns):
        raise ValueError("plan_manifest_pins names no manifest: manifests must be a list of paths or patterns")
    # A pattern that matches nothing would drop its manifests from the record in silence.
    idle = [pattern for pattern in patterns if not matching_manifests([pattern], modes)]
    if idle:
        raise ValueError(f"plan_manifest_pins patterns that match no kept file: {idle}")
    manifests = matching_manifests(patterns, modes)
    linked = [path for path in manifests if modes[path] == SYMLINK_MODE]
    if linked:
        raise ValueError(f"plan_manifest_pins names a symlink, which is not a plan manifest: {linked}")
    return {"decision": rule["decision"], "reason": rule["reason"], "manifests": manifests}


def plan(entries: list[tuple[str, str, str]], registry: dict[str, Any]) -> dict[str, Any]:
    """Decide what is kept, left out and filtered. Pure: no file or Git access."""
    follow_up = registry["follow_up_paper"]["tracked_paths"]
    unknown = sorted(set(registry.get("clean_tree", {})) - CLEAN_TREE_KEYS)
    if unknown:
        # A misspelt rule name would be accepted and its rule never applied (#1771).
        raise ValueError(f"unknown names under clean_tree: {unknown}")
    dependent = registry.get("clean_tree", {}).get("dependent_exclusions", [])
    publication = registry.get("clean_tree", {}).get("publication_exclusions", [])
    _check_publication_rules(publication)
    rules = ([(rule, "follow_up_paper") for rule in follow_up]
             + [(rule, "dependent") for rule in dependent]
             + [(rule, "publication") for rule in publication])
    kept, left_out = [], []
    hits = {id(rule): 0 for rule, _ in rules}
    exceptions = {kept["path"] for rule in publication for kept in rule.get("keep", [])}
    for mode, blob, path in entries:
        matched = next(((rule, why) for rule, why in rules if _matches(path, rule)), None)
        if matched is None or (matched[1] == "publication" and path in exceptions):
            kept.append((mode, blob, path))
            continue
        rule, why = matched
        hits[id(rule)] += 1
        item = {"path": path, "rule": rule["path"], "reason": why}
        if why == "publication":
            item["decision"] = rule["decision"]
        left_out.append(item)
    unused = [rule["path"] for rule, _ in rules if hits[id(rule)] == 0]
    if unused:
        raise ValueError(f"exclusion rules that match nothing at this commit: {unused}")
    kept_paths = {path for _, _, path in kept}
    absent = sorted(exceptions - kept_paths)
    if absent:
        raise ValueError(f"keep entries that name no file at this commit: {absent}")
    filters = registry.get("clean_tree", {}).get("line_filters", [])
    missing = [rule["path"] for rule in filters if rule["path"] not in kept_paths]
    if missing:
        raise ValueError(f"line-filter targets absent from the tree: {missing}")
    masking = registry.get("clean_tree", {}).get("home_path_masking")
    if masking is not None:
        if DECISION.fullmatch(str(masking.get("decision", ""))) is None:
            raise ValueError("home_path_masking needs a single decision issue (#NNN)")
        if not str(masking.get("reason", "")).strip():
            raise ValueError("home_path_masking needs a reason")
        absent_masked = [path for path in masking.get("files", []) if path not in kept_paths]
        if not masking.get("files") or absent_masked:
            raise ValueError(f"home_path_masking files absent from the tree: {absent_masked}")
        linked = [path for mode, _, path in kept if path in masking["files"] and mode == SYMLINK_MODE]
        if linked:
            raise ValueError(f"home_path_masking names a symlink, which cannot be masked: {linked}")
    identities = registry.get("clean_tree", {}).get("art_identities_kept")
    if identities is not None:
        _check_identity_rule(identities, {path: mode for mode, _, path in kept})
    other_identities = registry.get("clean_tree", {}).get("art_other_identities")
    if other_identities is not None:
        _check_other_identities_rule(other_identities, {path: mode for mode, _, path in kept}, identities is not None)
    stripping = registry.get("clean_tree", {}).get("record_stripping")
    if stripping is not None:
        _check_stripping_rule(stripping, {path: mode for mode, _, path in kept})
    pins = registry.get("clean_tree", {}).get("plan_manifest_pins")
    if pins is not None:
        pins = _check_pins_rule(pins, {path: mode for mode, _, path in kept})
    withholding = registry.get("clean_tree", {}).get("drive_withholding")
    if withholding is not None:
        _check_withholding_rule(withholding)
        named = [*withholding["sources"], *withholding["public"]]
        absent_named = [path for path in named if path not in kept_paths]
        if absent_named:
            raise ValueError(f"drive_withholding paths absent from the tree: {absent_named}")
    added = [entry["path"] for entry in registry["kept_in_scope"] if not entry["tracked_in_git"]]
    clash = sorted(set(added) & kept_paths)
    if clash:
        raise ValueError(f"an added file is already tracked: {clash}")
    if any(path == LICENCE and mode == SYMLINK_MODE for mode, _, path in kept):
        raise ValueError("LICENSE is a symlink; refusing to ship or replace it")
    return {
        "kept": kept,
        "left_out": left_out,
        "line_filters": [rule["path"] for rule in filters],
        "left_out_paths": sorted(item["path"] for item in left_out),
        "added_paths": added,
        "drive_withholding": withholding,
        "home_path_masking": masking,
        "art_identities_kept": identities,
        "art_other_identities": other_identities,
        "record_stripping": stripping,
        "plan_manifest_pins": pins,
    }


def _named_path(line: str) -> str:
    """The path a list-file line names: comment and a leading './' removed."""
    text = line.split("#", 1)[0].strip()
    return text[2:] if text.startswith("./") else text


def filter_lines(content: bytes, left_out_paths: list[str]) -> tuple[bytes, list[str]]:
    """Drop the lines that name a left-out path; refuse a filter that leaves one behind."""
    names = set(left_out_paths)
    kept: list[str] = []
    removed: list[str] = []
    for line in content.decode("utf-8").splitlines(keepends=True):
        (removed if _named_path(line) in names else kept).append(line)
    result = "".join(kept)
    leftover = sorted(name for name in names if name in result)
    if leftover:
        raise ValueError(f"left-out paths still named in a filtered file: {leftover}")
    return result.encode("utf-8"), [line.strip() for line in removed]


def _write_tree(repository: Path, commit: str, staging: Path, chosen: dict[str, Any],
                additions: list[tuple[str, str, bytes]], licence_file: Path | None,
                licence_bytes: bytes | None, replacements: dict[str, str] | None = None) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    filtered: list[dict[str, Any]] = []
    rewritten: list[dict[str, Any]] = []
    masked: list[dict[str, Any]] = []
    mask_rule = chosen.get("home_path_masking")
    mask_files = set(mask_rule["files"]) if mask_rule else set()
    identity_rule: dict[str, Any] = chosen.get("art_identities_kept") or {}
    other_rule: dict[str, Any] = chosen.get("art_other_identities") or {}
    member_rule = other_rule.get("stripped_members")
    stripped_members: dict[str, Any] | None = None
    stripped_source_digest = ""
    entry_rules = {entry["path"]: entry for entry in other_rule.get("stripped_entries") or []}
    stripped_entries: list[dict[str, Any]] = []
    stripped_entry_digests: dict[str, str] = {}
    identity_paths = {(identity_rule.get("identities") or {}).get(key) for key in ("baseline", "availability")}
    identity_sources: dict[str, bytes] = {}
    strip_rule = chosen.get("record_stripping")
    stripped_records: dict[str, Any] | None = None
    blobs = {path: blob for _, blob, path in chosen["kept"]}
    dropped_records: list[str] = []
    if strip_rule:
        # Read before any file is written: a YAML list is written before the builder's source (#1805).
        node: Any = json.loads(_git(repository, "cat-file", "blob", blobs[strip_rule["records"]["source"]]))
        for key in strip_rule["records"]["key"]:
            node = node[key]
        dropped_records = list(node)
    list_rules = {entry["path"]: entry for entry in (strip_rule or {}).get("yaml_lists", [])}
    stripped_lists: dict[str, int] = {}
    stripped_list_digests: dict[str, str] = {}
    pins_rule = chosen.get("plan_manifest_pins")
    #: Each kept path's SHA-256 at the source commit, to tell an edited file from a rewritten one (#2338).
    source_digests: dict[str, str] = {}
    for mode, blob, path in chosen["kept"]:
        destination = staging / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = _git(repository, "cat-file", "blob", blob)
        if pins_rule:
            source_digests[path] = _sha256(content)
        if mode == SYMLINK_MODE:
            os.symlink(content.decode("utf-8"), destination)
            files.append({"path": path, "mode": mode, "symlink_target": content.decode("utf-8")})
            continue
        if mode not in FILE_MODES:
            raise ValueError(f"unsupported file mode {mode}: {path}")
        original = content
        if path in list_rules:
            try:
                listed_text = content.decode("utf-8")
            except UnicodeDecodeError:
                raise ValueError(f"record_stripping.yaml_lists names a file that is not UTF-8: {path}") from None
            listed_text, removed_items = strip_yaml_items(listed_text, dropped_records, path)
            if removed_items != list_rules[path]["removed"]:
                raise ValueError(
                    f"{path}: removed {removed_items} list item(s), the registry records {list_rules[path]['removed']}"
                )
            content = listed_text.encode("utf-8")
            # The source digest commits to the removed items, so it is checked below and not published (#1766).
            stripped_lists[path] = removed_items
            stripped_list_digests[path] = _sha256(original)
        if strip_rule and path == strip_rule["path"]:
            text, counts = strip_records(content.decode("utf-8"), dropped_records)
            if counts != strip_rule["removed"]:
                differing = sorted(kind for kind in STRIP_KINDS if counts[kind] != strip_rule["removed"][kind])
                detail = ", ".join(f"{kind} (found {counts[kind]}, recorded {strip_rule['removed'][kind]})"
                                   for kind in differing)
                raise ValueError(f"{path}: records removed differ from the recorded counts: {detail}")
            content = text.encode("utf-8")
            cited, issue = _rule_issue(strip_rule, "record_stripping")
            stripped_records = {
                cited: issue,
                "reason": strip_rule["reason"],
                "path": path,
                "source_sha256": _sha256(original),
                "records": dropped_records,
                "removed": counts,
                "stale_pins": sorted(strip_rule.get("stale_pins", [])),
            }
        if path in identity_paths:
            identity_sources[path] = original
        if path in entry_rules:
            content, removed_entries = strip_entries(content, entry_rules[path])
            if removed_entries != entry_rules[path]["removed"]:
                raise ValueError(
                    f"{path}: removed {removed_entries} entries, the registry records {entry_rules[path]['removed']}"
                )
            # An entry the owner ruled on carries that decision; the block may still cite an open issue (#1773).
            ruled = {key: entry_rules[path][key] for key in ("decision", "decided") if key in entry_rules[path]}
            stripped_entries.append({"path": path, "removed": removed_entries, **ruled})
            stripped_entry_digests[path] = _sha256(original)
        if member_rule and path == member_rule["path"]:
            content, removed_members = strip_members(
                content, member_rule, identity_rule["identities"].get("baseline_entities", [])
            )
            if removed_members != member_rule["removed"]:
                raise ValueError(
                    f"{path}: removed {removed_members} members, the registry records {member_rule['removed']}"
                )
            # The source digest commits to the removed entries, so it is checked below and not published (#1766).
            stripped_members = {"path": path, "removed": removed_members}
            stripped_source_digest = _sha256(original)
        if path in chosen["line_filters"]:
            content, removed = filter_lines(content, chosen["left_out_paths"])
            if not removed:
                raise ValueError(f"line filter removed nothing: {path}")
            filtered.append({"path": path, "source_sha256": _sha256(original), "removed_lines": removed})
        if replacements:
            content, count = withhold(content, replacements, path)
            if count:
                rewritten.append({"path": path, "source_sha256": _sha256(original), "replacements": count})
            if path in chosen["drive_withholding"]["sources"]:
                public = set(chosen["public_drive_ids"])
                rewritten_text = content.decode("utf-8")
                found = drive_ids(rewritten_text) | set(POSITIONED_ID.findall(rewritten_text))
                survivors = {token for token in found - public if not token.startswith("withheld-")}
                if survivors:
                    raise ValueError(f"{len(survivors)} Drive ID(s) survive withholding in a source: {path}")
        if path in mask_files:
            content, count = mask_home_paths(content, path)
            masked.append({"path": path, "source_sha256": _sha256(original), "replacements": count})
        destination.write_bytes(content)
        destination.chmod(FILE_MODES[mode])
        files.append({"path": path, "mode": mode, "sha256": _sha256(content), "size_bytes": len(content)})

    added = []
    for path, hash_record, content in additions:
        destination = staging / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        destination.chmod(0o644)
        files.append({"path": path, "mode": "100644", "sha256": _sha256(content), "size_bytes": len(content)})
        added.append({"path": path, "hash_record": hash_record, "sha256": _sha256(content)})

    if masked:
        # A shipped file that carries a masked file's source hash pins it; the rewrite would
        # break that pin in silence (#1737); after the additions,
        # so files added from outside Git are checked too (#1738).
        digests = {item["source_sha256"].encode("ascii"): item["path"] for item in masked}
        for item in files:
            if "sha256" not in item:
                continue
            data = (staging / item["path"]).read_bytes()
            pinned = sorted(name for digest, name in digests.items() if digest in data)
            if pinned:
                raise ValueError(f"{pinned} pinned by hash in {item['path']}; masking would break the pin")

    if stripped_records:
        # A shipped file that holds the source hash of the stripped file pins bytes the public tree
        # no longer has. Each such file must be listed, so no pin goes stale in silence (#1737).
        digest = stripped_records["source_sha256"].encode("ascii")
        holders = sorted(item["path"] for item in files
                         if "sha256" in item and digest in (staging / item["path"]).read_bytes().lower())
        if holders != stripped_records["stale_pins"]:
            unlisted = sorted(set(holders) - set(stripped_records["stale_pins"]))
            hashless = sorted(set(stripped_records["stale_pins"]) - set(holders))
            raise ValueError(
                f"{stripped_records['path']}: files that hold its source SHA-256 but are not listed as "
                f"stale pins: {unlisted}; listed stale pins that do not hold it: {hashless}"
            )
        # A stripped YAML list has other bytes in the public tree. A shipped file that holds the
        # hash of its source would pin bytes the tree does not have; none may (#1737, #1805).
        for name, value in stripped_list_digests.items():
            digest = value.encode("ascii")
            pinning = sorted(item["path"] for item in files
                             if "sha256" in item and digest in (staging / item["path"]).read_bytes().lower())
            if pinning:
                raise ValueError(f"{name} is pinned by hash in {pinning}; stripping would break the pin")
        if list_rules:
            # In the registry's order.
            stripped_records["yaml_lists"] = [{"path": name, "removed": stripped_lists[name]} for name in list_rules]

    licence: dict[str, Any] = {"path": LICENCE, "source": "source_commit"}
    if licence_file is not None and licence_bytes is not None:
        (staging / LICENCE).write_bytes(licence_bytes)
        for item in files:
            if item["path"] == LICENCE:
                licence["replaced_sha256"] = item["sha256"]
                item.update(sha256=_sha256(licence_bytes), size_bytes=len(licence_bytes))
        licence.update(source="licence_file", source_name=licence_file.name)
    licence["sha256"] = next(item["sha256"] for item in files if item["path"] == LICENCE)

    # After the licence replacement, so the file that ships is the one searched (#1758).
    kept_art, art_identities = (
        _check_kept_identities(staging, files, identity_rule, identity_sources) if identity_rule else (None, set())
    )
    other_art: dict[str, Any] | None = None
    if other_rule:
        cited, issue = _rule_issue(other_rule, "art_other_identities")
        other_art = {cited: issue, "reason": other_rule["reason"]}
        if stripped_members:
            # A shipped file that holds the unstripped manifest's hash pins bytes the tree no longer has (#1737).
            digest = stripped_source_digest.encode("ascii")
            pinning = sorted(item["path"] for item in files
                             if "sha256" in item and digest in (staging / item["path"]).read_bytes().lower())
            if pinning:
                raise ValueError(f"{stripped_members['path']} is pinned by hash in {pinning}; stripping would break the pin")
            other_art["stripped_members"] = stripped_members
            art_identities = art_identities | {stripped_source_digest}
        elif member_rule:
            raise ValueError(f"art_other_identities.stripped_members names {member_rule['path']}, which the tree does not write")
        unwritten = sorted(set(entry_rules) - set(stripped_entry_digests))
        if unwritten:
            raise ValueError(f"art_other_identities.stripped_entries names files the tree does not write: {unwritten}")
        if stripped_entries:
            # Same pin rule as for the bundle manifest; the source digests are not published (#1766).
            for name, value in stripped_entry_digests.items():
                digest = value.encode("ascii")
                pinning = sorted(item["path"] for item in files
                                 if "sha256" in item and digest in (staging / item["path"]).read_bytes().lower())
                if pinning:
                    raise ValueError(f"{name} is pinned by hash in {pinning}; stripping would break the pin")
            order = [entry["path"] for entry in other_rule["stripped_entries"]]
            other_art["stripped_entries"] = sorted(stripped_entries, key=lambda item: order.index(item["path"]))
            art_identities = art_identities | set(stripped_entry_digests.values())
        if other_rule.get("containers"):
            other_art["containers"], archives = _check_containers(staging, files, other_rule["containers"])
            art_identities = art_identities | archives
        if other_rule.get("also_named"):
            other_art["also_named"] = other_rule["also_named"]

    files.sort(key=lambda item: item["path"])
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "source_commit": commit,
        "generator": {
            "path": GENERATOR,
            "sha256_at_source_commit": _sha256(_git(repository, "show", f"{commit}:{GENERATOR}")),
        },
        "release_scope_registry": REGISTRY,
        "git_history": "none",
        "licence": licence,
        "left_out": chosen["left_out"],
        "filtered": filtered,
        "added_from_outside_git": added,
        **({"withheld_drive_ids": {
            "decision": chosen["drive_withholding"]["decision"],
            "reason": chosen["drive_withholding"]["reason"],
            "id_count": len(replacements),
            "placeholder": _placeholder_prefix(chosen["drive_withholding"]) + "NN" + PLACEHOLDER_SUFFIX,
            "files": sorted(rewritten, key=lambda item: item["path"]),
        }} if replacements else {}),
        **({"masked_home_paths": {
            "decision": mask_rule["decision"],
            "reason": mask_rule["reason"],
            "placeholder": USER_PLACEHOLDER,
            "files": sorted(masked, key=lambda item: item["path"]),
        }} if mask_rule else {}),
        **({"art_identities_kept": kept_art} if kept_art else {}),
        **({"art_other_identities": other_art} if other_art else {}),
        **({"stripped_records": stripped_records} if stripped_records else {}),
        "totals": totals_of(files, len(chosen["left_out"])),
        "tree_sha256_listing": "sorted lines of '<mode> <sha256 | symlink:target>  <path>'",
        "tree_sha256": tree_hash(files),
        "files": files,
    }
    if pins_rule:
        # After the licence replacement and every rewrite, so the files that ship are the ones compared.
        manifest["plan_manifest_pins"] = _pins_record(staging, pins_rule, manifest, source_digests)
    manifest_text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    # The manifest records source digests that no shipped file holds (filtered, rewritten and
    # masked files, the replaced licence), so it is searched too (#1758).
    if any(value.lower() in manifest_text.lower() for value in art_identities):
        raise ValueError(f"{MANIFEST} would carry a SHA-256 that the registry confines or keeps out")
    (staging / MANIFEST).write_text(manifest_text, encoding="utf-8")
    return manifest


#: Makes the placeholder say what it is, and long enough (20+) for the repository's own
#: gdrive-ID checks, which would otherwise skip it in silence (#1730).
PLACEHOLDER_SUFFIX = "-not-public"


def _placeholder_prefix(rule: dict[str, Any]) -> str:
    return f"withheld-{rule['decision'].lstrip('#')}-"


def _replacements(repository: Path, chosen: dict[str, Any]) -> dict[str, str]:
    """Map each withheld ID to its placeholder, read from the blobs of the source commit."""
    rule = chosen["drive_withholding"]
    if rule is None:
        return {}
    blobs = {path: blob for _, blob, path in chosen["kept"]}
    def text(path: str) -> str:
        return _git(repository, "cat-file", "blob", blobs[path]).decode("utf-8")
    public = [text(path) for path in rule["public"]]
    ids = withheld_ids({path: text(path) for path in rule["sources"]}, public)
    chosen["public_drive_ids"] = sorted(set().union(*(drive_ids(item) for item in public)))
    prefix = _placeholder_prefix(rule)
    return {identifier: f"{prefix}{number:02d}{PLACEHOLDER_SUFFIX}" for number, identifier in enumerate(ids, 1)}


def build(repository: Path, source_commit: str, output_dir: Path, data_root: Path,
          licence_file: Path | None) -> dict[str, Any]:
    """Write the clean tree and its manifest; return the manifest. Nothing is left on failure."""
    if output_dir.exists() or output_dir.is_symlink():
        raise FileExistsError(f"output directory exists: {output_dir}")
    commit = resolve_commit(repository, source_commit)
    registry = json.loads(_git(repository, "show", f"{commit}:{REGISTRY}"))
    chosen = plan(list_tree(repository, commit), registry)
    symlinks = {
        path: _git(repository, "cat-file", "blob", blob).decode("utf-8")
        for mode, blob, path in chosen["kept"]
        if mode == SYMLINK_MODE
    }
    check_paths([path for _, _, path in chosen["kept"]] + chosen["added_paths"], symlinks)
    # Check everything that comes from outside Git before the first byte is written.
    additions = []
    for entry in registry["kept_in_scope"]:
        if entry["tracked_in_git"]:
            continue
        path = _safe(entry["path"])
        record = json.loads(_git(repository, "show", f"{commit}:{entry['hash_record']}"))
        content = (data_root / path).read_bytes()
        if record["path"] != path or (_sha256(content), len(content)) != (record["sha256"], record["size_bytes"]):
            raise ValueError(f"{path}: local bytes do not match {entry['hash_record']}")
        additions.append((path, entry["hash_record"], content))
    replacements = _replacements(repository, chosen)
    for path, _, content in additions:
        if any(identifier.encode("utf-8") in content for identifier in replacements):
            raise ValueError(f"an added file carries a withheld Drive ID and cannot be rewritten: {path}")
    licence_bytes = licence_file.read_bytes() if licence_file is not None else None
    if LICENCE not in {path for _, _, path in chosen["kept"]}:
        raise ValueError("the source commit has no LICENSE to ship or replace")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = output_dir.parent / f".{output_dir.name}.partial-{os.getpid()}"
    staging.mkdir()
    try:
        manifest = _write_tree(repository, commit, staging, chosen, additions, licence_file, licence_bytes,
                               replacements)
        staging.rename(output_dir)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return manifest


def _check_against(manifest: dict[str, Any], actual: dict[str, dict[str, Any]],
                   expected_tree_sha256: str | None) -> dict[str, Any]:
    expected = {item["path"]: item for item in manifest["files"]}
    problems: dict[str, list[str]] = {"missing": [], "mismatch": [], "mode": [], "unlisted": []}
    for path, item in expected.items():
        found = actual.get(path)
        if found is None:
            problems["missing"].append(path)
        elif "symlink_target" in item:
            if found.get("symlink_target") != item["symlink_target"]:
                problems["mismatch"].append(path)
        elif found.get("sha256") != item["sha256"]:
            problems["mismatch"].append(path)
        elif found.get("executable") != (item["mode"] == "100755"):
            problems["mode"].append(path)
    problems["unlisted"] = sorted(set(actual) - set(expected))
    recomputed = tree_hash(manifest["files"])
    left_out_count = len(manifest.get("left_out", []))
    integrity = {
        "tree_sha256_recomputed": recomputed,
        "tree_sha256_matches_manifest": recomputed == manifest["tree_sha256"],
        "totals_match_manifest": totals_of(manifest["files"], left_out_count) == manifest["totals"],
        "expected_tree_sha256_given": expected_tree_sha256 is not None,
        "tree_sha256_matches_expected": expected_tree_sha256 in (None, recomputed),
    }
    for key in problems:
        problems[key].sort()
    clear = not any(problems.values()) and all(
        integrity[key] for key in ("tree_sha256_matches_manifest", "totals_match_manifest",
                                   "tree_sha256_matches_expected")
    )
    return {"problems": problems, "integrity": integrity, "listed": len(expected),
            "verified": len(expected) - len(problems["missing"]) - len(problems["mismatch"])
            - len(problems["mode"]), "clear": clear}


def _working_files(tree: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    actual: dict[str, dict[str, Any]] = {}
    empty_directories = []
    for directory, dirs, names in os.walk(tree, followlinks=False):
        here = Path(directory)
        if here == tree and ".git" in dirs:
            dirs.remove(".git")
        for name in list(dirs):
            if (here / name).is_symlink():
                names.append(name)
                dirs.remove(name)
        if not dirs and not names and here != tree:
            empty_directories.append(here.relative_to(tree).as_posix())
        for name in names:
            full = here / name
            relative = full.relative_to(tree).as_posix()
            if relative == MANIFEST:
                continue
            if full.is_symlink():
                actual[relative] = {"symlink_target": os.readlink(full)}
            else:
                actual[relative] = {"sha256": _sha256(full.read_bytes()),
                                    "executable": bool(full.stat().st_mode & 0o111)}
    return actual, sorted(empty_directories)


def _committed_files(tree: Path) -> tuple[dict[str, dict[str, Any]], bytes]:
    actual: dict[str, dict[str, Any]] = {}
    manifest_bytes = b""
    for mode, blob, path in list_tree(tree, "HEAD"):
        content = _git(tree, "cat-file", "blob", blob)
        if path == MANIFEST:
            manifest_bytes = content
        elif mode == SYMLINK_MODE:
            actual[path] = {"symlink_target": content.decode("utf-8")}
        else:
            actual[path] = {"sha256": _sha256(content), "executable": mode == "100755"}
    return actual, manifest_bytes


def _recheck_pins(manifest: dict[str, Any], actual: dict[str, dict[str, Any]],
                  read: Callable[[str], bytes]) -> list[str] | None:
    """Name the plan manifests whose record differs from the tree; None when there is nothing to check.

    The tree's own registry says which manifests the record must cover, so a record with a
    manifest dropped, or dropped as a whole, is found as well as one with other counts (#2338).
    The reasons are checked as far as a tree without history shows them (#2340): whether an
    absent member is on the manifest's list of files left out, whether a changed member is on
    its lists of files the build rewrote, and that a changed member the build did not rewrite
    is said to differ at the source commit. Whether a rewritten member also differed from its
    pin at the source commit cannot be recomputed here. A decision or reason other than the
    registry's is reported under the manifest's own name.
    """
    record = manifest.get("plan_manifest_pins")
    rule = None
    if "sha256" in actual.get(REGISTRY, {}):
        try:
            rule = json.loads(read(REGISTRY)).get("clean_tree", {}).get("plan_manifest_pins")
        except (ValueError, AttributeError):
            return [REGISTRY]
    if record is None and rule is None:
        return None
    try:
        listed = {item["path"]: item for item in (record or {}).get("manifests", [])}
        regular = [path for path, item in actual.items() if "sha256" in item]
        expected = matching_manifests(rule["manifests"], regular) if rule else sorted(listed)
    except (KeyError, TypeError, AttributeError):
        return [MANIFEST]
    shipped: dict[str, str | None] = {path: item.get("sha256") for path, item in actual.items()}
    try:
        rewritten = rewritten_paths(manifest)
        left_out = {item["path"] for item in manifest.get("left_out", [])}
    except (KeyError, TypeError, AttributeError):
        return [MANIFEST]
    wrong = sorted(set(expected) ^ set(listed))
    if record is not None and rule is not None and any(record.get(key) != rule.get(key) for key in ("decision", "reason")):
        wrong.append(MANIFEST)
    for path in sorted(set(expected) & set(listed)):
        item = listed[path]
        if "sha256" not in actual.get(path, {}):
            # Without the registry's rule the record's own list is checked, and it may name a
            # plan manifest that is not a regular file of the tree: a difference, not a crash (#2342).
            wrong.append(path)
            continue
        try:
            found = compare_pins(pinned_members(read(path), path), shipped)
            stated = {
                "members": item["members"], "unchanged": item["unchanged"],
                "changed": [{"path": entry["path"], "rewritten_by_build": entry["rewritten_by_build"]}
                            for entry in item["changed"]],
                "absent": [{"path": entry["path"], "tracked_at_source_commit": entry["tracked_at_source_commit"]}
                           for entry in item["absent"]],
            }
            # A member the build did not rewrite has the source commit's bytes, which are not the pinned ones.
            unexplained = [entry["path"] for entry in item["changed"]
                           if entry["differs_at_source_commit"] is not True and entry["rewritten_by_build"] is not True]
        except (ValueError, KeyError, TypeError):
            wrong.append(path)
            continue
        expected_record = {"members": found["members"], "unchanged": found["unchanged"],
                           **_pin_reasons(found, rewritten, left_out)}
        if expected_record != stated or unexplained:
            wrong.append(path)
    return sorted(wrong)


def verify(tree: Path, expected_tree_sha256: str | None = None, committed: bool = False) -> dict[str, Any]:
    """Re-check a tree against its manifest, recomputing the hash and totals from the manifest."""
    manifest_bytes = (tree / MANIFEST).read_bytes()
    manifest = json.loads(manifest_bytes)
    if committed:
        actual, committed_manifest = _committed_files(tree)
        empty_directories: list[str] = []
        manifest_committed_unchanged = committed_manifest == manifest_bytes
    else:
        actual, empty_directories = _working_files(tree)
        manifest_committed_unchanged = True
    report = _check_against(manifest, actual, expected_tree_sha256)
    report["problems"]["empty_directories"] = empty_directories
    if not manifest_committed_unchanged:
        report["problems"]["manifest"] = [f"committed {MANIFEST} differs from the working copy"]
    report["clear"] = report["clear"] and not empty_directories and manifest_committed_unchanged
    pins = _recheck_pins(
        manifest, actual,
        (lambda path: _git(tree, "show", f"HEAD:{path}")) if committed else (lambda path: (tree / path).read_bytes()),
    )
    if pins is not None:
        report["problems"]["plan_manifest_pins"] = pins
        report["clear"] = report["clear"] and not pins
    return {"source_commit": manifest["source_commit"], "checked": "committed blobs of HEAD"
            if committed else "working files", **report}


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    build_parser = commands.add_parser("build")
    build_parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    build_parser.add_argument("--source-commit", required=True)
    build_parser.add_argument("--output-dir", type=Path, required=True)
    build_parser.add_argument("--data-root", type=Path, required=True,
                              help="Checkout that holds the gitignored files named in kept_in_scope")
    build_parser.add_argument("--licence-file", type=Path, default=None,
                              help="Replace LICENSE with this file's bytes, unchanged")
    verify_parser = commands.add_parser("verify")
    verify_parser.add_argument("--tree", type=Path, required=True)
    verify_parser.add_argument("--expected-tree-sha256", default=None,
                               help="Tree hash recorded elsewhere, to anchor the check outside the manifest")
    verify_parser.add_argument("--committed", action="store_true",
                               help="Check the blobs of HEAD in the tree's Git repository, not the working files")
    args = parser.parse_args(argv)
    if args.command == "build":
        manifest = build(args.repository, args.source_commit, args.output_dir, args.data_root, args.licence_file)
        summary = {key: manifest[key] for key in ("source_commit", "tree_sha256", "totals", "licence")}
        json.dump(summary, sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
        return 0
    report = verify(args.tree, args.expected_tree_sha256, args.committed)
    json.dump(report, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if report["clear"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
