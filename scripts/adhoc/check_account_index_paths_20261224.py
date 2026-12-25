#!/usr/bin/env python3
"""Check where each path that the execution accounts index is: code release, deposit, or neither.

Purpose: the three execution accounts index files and folders by path and SHA-256, and most of
them were never tracked. The owner decided on 2026-12-23 (#2338, item 6) that a tracked record
says, for each indexed path, whether a reader finds it in the public code release, in the
deposit, or in neither, and whether a file in neither was found on the development machine with
the indexed hash. The check is mechanical: it compares hashes. Nobody opened the files for it,
and the record says "checked".

An indexed path is a value under a key named ``path`` with a hash beside it: ``sha256`` for a
file, ``manifest_sha256`` (and sometimes ``summary_sha256``) for a folder, which is then
identified by its MANIFEST.json (and its summary.json).

Steps:
  record  write the record
  check   make the record again from the same inputs and compare it with the written one
Inputs: --tree, a public tree built by scripts/adhoc/build_public_clean_tree_20261116.py (its
          RELEASE_MANIFEST.json lists each file's SHA-256; the files found are hashed again);
        --candidate, the deposit candidate's record, and --archive-record, the record of the
          archive in it that holds indexed files;
        --search-root LABEL=DIRECTORY (repeatable, in order), where the development machine
          keeps untracked files; only the labels are written;
        --account (repeatable; default: the three accounts), --repository.
Output: provenance/deposit/account_index_check_2026-12-24.json, or --output; written only to an
        absent path.
Serves: #2338 (item 6); release work (#83). Date: 2026-12-24.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]

GENERATOR = "scripts/adhoc/check_account_index_paths_20261224.py"
BUILDER = "scripts/adhoc/build_public_clean_tree_20261116.py"
ACCOUNTS = (
    "provenance/agentic_program_execution_account.json",
    "provenance/agentic_program_units_v1_1_execution_account.json",
    "provenance/agentic_program_claude_v1_execution_account.json",
)
RECORD = "provenance/deposit/account_index_check_2026-12-24.json"
ARCHIVE_RECORD = "provenance/deposit/evaluation_reports_archive_2026-12-24.json"
CANDIDATE = "provenance/deposit/candidate_2026-12-24.json"
ISSUE = "#2338"
CHECKED_ON = "2026-12-24"
TREE_MANIFEST = "RELEASE_MANIFEST.json"
FOLDER_MANIFEST = "MANIFEST.json"
FOLDER_SUMMARY = "summary.json"
#: The hashes an account puts beside a path, and the file of a folder that each one is of.
HASH_KEYS = ("sha256", "manifest_sha256", "summary_sha256")
FOUND = ("code_release", "deposit", "deposit_masked_copy", "neither")
WITH_HASH = "found with the indexed hash"
OTHER_HASH = "found with another hash"
NOT_FOUND = "not found"

DECISION = (
    "The owner decided on 2026-12-23 (recorded on #2338) that a tracked record says where each "
    "path indexed by the execution accounts is: in the code release, in the deposit, or in "
    "neither, and which files in neither were found with the indexed hash. The record is of a "
    "mechanical check and says checked."
)
WHAT_WAS_CHECKED = (
    "For each indexed path, three things were checked, in this order. Whether the public tree "
    "named under code_release holds a file with the indexed SHA-256, at the indexed path or at "
    "another one. Whether the deposit candidate holds it inside the archive named under deposit, "
    "as a file with the indexed SHA-256 or as a copy with a user name masked. And, for a path in "
    "neither release and for the original of a masked copy, whether the development machine had "
    "a file with the indexed SHA-256 at the indexed path. The check compares hashes and nothing "
    "else."
)
WHAT_WAS_NOT_CHECKED = [
    "What the files hold. Nobody opened or read a file for this record.",
    "The other files of a folder. A folder was checked by its MANIFEST.json, and by its "
    "summary.json where the account gives that hash; the record of the archive in the deposit "
    "gives every file of the folders that are in it.",
    "Strings in the accounts that name a file with no hash beside them, such as a configuration, "
    "a session folder or a run log.",
    "Whether a file in neither release stays on the development machine. Such a file can be "
    "checked against the account only by someone who has it.",
]
HOW_TO_READ = (
    "Each account lists its indexed paths once, with the hashes the account gives (indexed) and "
    "every place in the account that names the path (indexed_at). found is code_release, "
    "deposit, deposit_masked_copy or neither. A path in the code release has released_at, which "
    "differs from the path when the release holds the same bytes under another name. A path in "
    "the deposit has archive, and a masked copy also has copy, its name inside the archive. "
    "on_the_development_machine is given for a path in neither release and for the original of "
    "a masked copy, with found_in, one of the places listed under development_machine. "
    "released_with_other_bytes marks a path at which the code release holds a file with a hash "
    "other than the indexed one."
)
STATUS = (
    "Checked on 2026-12-24 for the deposit candidate of that date. Nothing has been uploaded. A "
    "later candidate or release commit needs the check again."
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def indexed_paths(account: Any) -> list[dict[str, Any]]:
    """Each path the account indexes, once, with its hashes and every place that names it."""
    found: dict[str, dict[str, Any]] = {}

    def walk(node: Any, trail: str) -> None:
        if isinstance(node, dict):
            path = node.get("path")
            if isinstance(path, str):
                hashes = {key: node[key] for key in HASH_KEYS if isinstance(node.get(key), str)}
                if "sha256" not in hashes and "manifest_sha256" not in hashes:
                    raise ValueError(f"{path}: indexed with no hash beside it ({trail or 'top'})")
                row = found.setdefault(path, {"path": path, "indexed": hashes, "indexed_at": []})
                if row["indexed"] != hashes:
                    raise ValueError(f"{path}: indexed with two different sets of hashes")
                row["indexed_at"].append(trail or "(top)")
            for key, value in node.items():
                walk(value, f"{trail}.{key}" if trail else key)
        elif isinstance(node, list):
            for position, value in enumerate(node):
                walk(value, f"{trail}[{position}]")

    walk(account, "")
    return sorted(found.values(), key=lambda row: row["path"])


def identifying_files(row: dict[str, Any], at: str | None = None) -> dict[str, str]:
    """Name -> SHA-256 of the files that identify an indexed path, placed at ``at``."""
    place: str = at or row["path"]
    hashes = row["indexed"]
    if "manifest_sha256" not in hashes:
        return {place: hashes["sha256"]}
    files = {f"{place}/{FOLDER_MANIFEST}": hashes["manifest_sha256"]}
    if "summary_sha256" in hashes:
        files[f"{place}/{FOLDER_SUMMARY}"] = hashes["summary_sha256"]
    return files


def release_files(tree: Path) -> dict[str, str]:
    """Path -> SHA-256 of every regular file of a built public tree, as its manifest lists them."""
    path = tree / TREE_MANIFEST
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if manifest.get("git_history") != "none" or len(str(manifest.get("tree_sha256"))) != 64:
        raise ValueError(f"not a built public tree: {tree.name} has no {TREE_MANIFEST} that declares one")
    # A symbolic link has a target and no hash of its own.
    return {item["path"]: item["sha256"] for item in manifest["files"] if "sha256" in item}


def in_code_release(row: dict[str, Any], files: dict[str, str]) -> dict[str, Any] | None:
    """Where the code release holds the indexed bytes, and a mark if it holds other bytes at the path."""
    wanted = identifying_files(row)
    if all(files.get(name) == sha256 for name, sha256 in wanted.items()):
        return {"found": "code_release", "released_at": row["path"]}
    # The mark is worked out before a copy is looked for, so that a copy does not hide it (#2344).
    other_bytes = any(name in files and files[name] != sha256 for name, sha256 in wanted.items())
    mark: dict[str, Any] = {"released_with_other_bytes": True} if other_bytes else {}
    if "sha256" in row["indexed"]:
        # The same bytes under another name: a tracked copy of a file that was never tracked.
        copies = sorted(name for name, sha256 in files.items() if sha256 == row["indexed"]["sha256"])
        if copies:
            return {"found": "code_release", "released_at": copies[0], **mark}
    return mark or None


def in_deposit(row: dict[str, Any], archive: dict[str, Any]) -> dict[str, Any] | None:
    """How the archive holds an indexed path, by the archive's record, or None."""
    members = {member["name"]: member["sha256"] for member in archive["members"]}
    held = {"archive": archive["archive"]["repository_path"]}
    for item in archive["items"]:
        if item["kind"] == "masked_copy":
            original = item["original"]
            if original["path"] == row["path"] and original["sha256"] == row["indexed"].get("sha256"):
                return {"found": "deposit_masked_copy", **held, "copy": item["copy"]["name"]}
        elif item["path"] == row["path"]:
            if all(members.get(name) == sha256 for name, sha256 in identifying_files(row).items()):
                return {"found": "deposit", **held}
    return None


def on_development_machine(row: dict[str, Any], roots: list[tuple[str, Path]]) -> dict[str, Any]:
    """Whether a search root has the path with the indexed hashes; the first such root is named."""
    other: str | None = None
    for label, root in roots:
        wanted = identifying_files(row)
        if not all((root / name).is_file() for name in wanted):
            continue
        if all(_sha256_file(root / name) == sha256 for name, sha256 in wanted.items()):
            return {"on_the_development_machine": WITH_HASH, "found_in": label}
        other = other or label
    if other is not None:
        return {"on_the_development_machine": OTHER_HASH, "found_in": other}
    return {"on_the_development_machine": NOT_FOUND}


def totals_of(rows: list[dict[str, Any]]) -> dict[str, int]:
    """Counts of the rows by where they were found; a path in neither also by the machine's state."""
    found = Counter(row["found"] for row in rows)
    state = Counter(row["on_the_development_machine"] for row in rows if row["found"] == "neither")
    return {
        "indexed_paths": len(rows),
        **{key: found[key] for key in FOUND},
        "neither_found_with_the_indexed_hash": state[WITH_HASH],
        "neither_found_with_another_hash": state[OTHER_HASH],
        "neither_not_found": state[NOT_FOUND],
    }


def check_account(
    account: Any, files: dict[str, str], archive: dict[str, Any], roots: list[tuple[str, Path]]
) -> dict[str, Any]:
    """The rows of one account and their totals."""
    rows = []
    for row in indexed_paths(account):
        released = in_code_release(row, files) or {}
        if "found" not in released:
            released = {**released, **(in_deposit(row, archive) or {"found": "neither"})}
        row = {**row, **released}
        if row["found"] in ("neither", "deposit_masked_copy"):
            row.update(on_development_machine(row, roots))
        rows.append(row)
    return {"totals": totals_of(rows), "paths": rows}


def confirm_released(tree: Path, rows: list[dict[str, Any]]) -> None:
    """Refuse a tree in which a file counted as released is not the one its manifest lists."""
    for row in rows:
        if row["found"] != "code_release":
            continue
        for name, sha256 in identifying_files(row, row["released_at"]).items():
            if not (tree / name).is_file() or _sha256_file(tree / name) != sha256:
                raise ValueError(f"not the bytes the tree's manifest lists: {name}")


def record(
    repository: Path,
    tree: Path,
    accounts: tuple[str, ...],
    archive_record: str,
    candidate_path: str,
    roots: list[tuple[str, Path]],
) -> dict[str, Any]:
    """The record of the check."""
    files = release_files(tree)
    manifest = json.loads((tree / TREE_MANIFEST).read_text(encoding="utf-8"))
    archive = json.loads((repository / archive_record).read_text(encoding="utf-8"))
    candidate = json.loads((repository / candidate_path).read_text(encoding="utf-8"))
    members = {item["repository_path"]: item["sha256"] for item in candidate["payload_items"]}
    if members.get(archive["archive"]["repository_path"]) != archive["archive"]["sha256"]:
        raise ValueError(f"the candidate does not hold the archive that {archive_record} describes")
    checked = []
    for path in accounts:
        document = json.loads((repository / path).read_text(encoding="utf-8"))
        found = check_account(document, files, archive, roots)
        confirm_released(tree, found["paths"])
        checked.append({"path": path, **found})
    whole: Counter[str] = Counter()
    for account in checked:
        whole.update(account["totals"])
    return {
        "record": "account_index_check",
        "schema_version": 1,
        "issue": ISSUE,
        "made_by": GENERATOR,
        "checked_on": CHECKED_ON,
        "decision": DECISION,
        "status": STATUS,
        "what_was_checked": WHAT_WAS_CHECKED,
        "what_was_not_checked": WHAT_WAS_NOT_CHECKED,
        "how_to_read": HOW_TO_READ,
        "code_release": {
            "built_by": BUILDER,
            "tree_built_from_commit": manifest["source_commit"],
            "tree_sha256": manifest["tree_sha256"],
            "files": len(files),
        },
        "deposit": {
            "candidate_id": candidate["candidate_id"],
            "archive": archive["archive"],
            "archive_record": archive_record,
        },
        "development_machine": {
            "searched": [label for label, _ in roots],
            "note": "The places are named, not located: their paths hold a user name.",
        },
        "accounts": checked,
        "totals": {key: whole[key] for key in checked[0]["totals"]},
    }


def render(found: dict[str, Any]) -> str:
    """A record as written: two-space indent, a final newline."""
    return json.dumps(found, indent=2) + "\n"


def _root(value: str) -> tuple[str, Path]:
    label, separator, directory = value.partition("=")
    if not separator or not label or not directory:
        raise argparse.ArgumentTypeError("a search root is LABEL=DIRECTORY")
    return label, Path(directory)


def main(argv: list[str] | None = None) -> int:
    """Write the record, or make it again and compare."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("step", choices=("record", "check"))
    parser.add_argument("--repository", type=Path, default=REPO)
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--account", action="append")
    parser.add_argument("--archive-record", default=ARCHIVE_RECORD)
    parser.add_argument("--candidate", default=CANDIDATE)
    parser.add_argument("--search-root", action="append", type=_root, default=[])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    output = args.output or args.repository / RECORD
    if args.step == "record" and output.exists():
        raise FileExistsError(f"refusing an existing destination: {output}")
    found = record(
        args.repository, args.tree, tuple(args.account or ACCOUNTS), args.archive_record,
        args.candidate, args.search_root,
    )
    if args.step == "check":
        same = output.read_text(encoding="utf-8") == render(found)
        print(json.dumps({"record": "identical" if same else "different"}))
        return 0 if same else 1
    with output.open("x", encoding="utf-8") as handle:
        handle.write(render(found))
    print(json.dumps({"written": output.name, "totals": found["totals"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
