#!/usr/bin/env python3
"""Pack the evaluation reports and receipts of the Codex units cohort v1.1 into one archive (#2338).

Purpose: the execution account of that cohort
    (provenance/agentic_program_units_v1_1_execution_account.json) indexes four report folders
    and two receipts that neither the code release nor the deposit held. The owner decided on
    2026-12-23 that they go into the deposit. Zenodo takes at most 100 files in one record, so
    they ship as one archive, as the trial records and the surveys do. The preservation receipt
    holds one home path, so it goes in as a copy in which the user name is replaced by the
    placeholder the public tree uses, under its own name (``.masked.json``); the original does
    not ship. The account indexes a folder by the SHA-256 of its MANIFEST.json, which lists the
    folder's other files with their sizes and hashes, and a receipt by its own SHA-256. Every
    file is compared with that chain before it is packed, and again when an archive is read.
Inputs:  pack:   --data-root, the checkout that holds the files under outputs/.
         record, check: --archive, an archive this script packed. With --data-root, check also
                 masks the receipt the account indexes again and compares it with the copy.
         The account is read under --repository (default: this one).
Outputs: pack:   --output, a zip that must not exist: a README and the files at their repository
                 paths. It is stored uncompressed, with fixed times and names in order, so its
                 bytes depend on the files alone and a scan of the archive reads its text files.
         record: --output (default: the tracked record), written only to an absent path.
         check:  exit 1 if the tracked record is not the record of --archive.
Serves:  #2338 (deposit #1411). Date: 2026-12-24.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

GENERATOR = "scripts/adhoc/archive_evaluation_reports_20261224.py"
ACCOUNT = "provenance/agentic_program_units_v1_1_execution_account.json"
ARCHIVE = "outputs/agentic_evaluation_reports/codex_units_v1_1_evaluation_reports_2026-12-24.zip"
RECORD = "provenance/deposit/evaluation_reports_archive_2026-12-24.json"
ISSUE = "#2338"
DECISION = (
    "The owner decided on 2026-12-23 (recorded on #2338) that the four report folders and the two "
    "receipts that the execution account of the Codex units cohort v1.1 indexes, and that neither "
    "release held, go into the deposit. The preservation receipt holds a home path and ships as a "
    "copy with the user name masked."
)
WHAT_CHANGED = "the user name in each home path, replaced in the file's bytes; nothing else"
FOLDER_MANIFEST = "MANIFEST.json"
README_NAME = "README.txt"
#: The account's two receipts: the one that ships as it is, and the one that ships masked.
PLAIN_RECEIPT = "audit_receipt"
MASKED_RECEIPT = "preservation_receipt"
#: A home path that carries the public tree's placeholder instead of a user name.
PLACEHOLDER_PATH = re.compile(r"[/-](?:Users|home)[/-]<user>")
#: What each report folder holds, by its key in the account.
FOLDERS: dict[str, str] = {
    "descriptives": (
        "the median and the lower quartile of each metric by model group, arm and endpoint, and "
        "the usage records they were counted with"
    ),
    "report": (
        "the report of the completed cohort: the scores of each trial and of the deterministic "
        "comparators, the table by model group and arm, the summary and the audit of the traces"
    ),
    "unit_diagnostic": (
        "a diagnostic of the concentration units in the selected factors; it was made after the "
        "answers were read and is not a registered metric"
    ),
    "visualizations": "two plots of the frozen scores, each as PDF and PNG, and the points they show",
}
RECEIPTS: dict[str, str] = {
    PLAIN_RECEIPT: "the receipt of the audit of the completed cohort",
    MASKED_RECEIPT: "the receipt of the cohort's preservation, as a masked copy (see below)",
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def masked_name(path: str) -> str:
    """The name the masked copy of a JSON file ships under."""
    if not path.endswith(".json"):
        raise ValueError(f"not a JSON file: {path}")
    return path[: -len(".json")] + ".masked.json"


def mask(data: bytes, path: str) -> tuple[bytes, int]:
    """The file's bytes with the user name of each home path replaced, and how many."""
    # The public tree's own function, so the copy carries the placeholder the tree writes.
    from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree

    try:
        return clean_tree.mask_home_paths(data, path)
    except ValueError as error:
        raise ValueError(f"no home path to mask: {path}") from error


def home_paths(data: bytes) -> int:
    """How many home paths with a user name a text holds, by the public tree's own patterns."""
    from scripts.adhoc import build_public_clean_tree_20261116 as clean_tree

    text = data.decode("utf-8").replace(clean_tree.USER_PLACEHOLDER, "")
    return len(clean_tree.HOME_PATH.findall(text)) + len(clean_tree.HOME_PATH_DASHED.findall(text))


def indexed_items(account: dict[str, Any]) -> list[dict[str, Any]]:
    """The items: each report folder the account indexes, then its two receipts."""
    items: list[dict[str, Any]] = [
        {
            "indexed_as": f"reports.{key}",
            "kind": "folder",
            "path": entry["path"],
            "manifest_sha256": entry["manifest_sha256"],
        }
        for key, entry in sorted(account["reports"].items())
    ]
    for key, kind in ((PLAIN_RECEIPT, "file"), (MASKED_RECEIPT, "masked_copy")):
        items.append({"indexed_as": key, "kind": kind, "path": account[key]["path"], "sha256": account[key]["sha256"]})
    return items


def _wrapped(text: str, indent: str = "      ", width: int = 96) -> str:
    """`text` as indented lines no longer than `width`."""
    lines, line = [], indent
    for word in text.split():
        if len(line) + len(word) + 1 > width and line.strip():
            lines.append(line.rstrip())
            line = indent
        line += word + " "
    return "\n".join([*lines, line.rstrip()])


def readme(account: dict[str, Any]) -> str:
    """The archive's README: what each item is, how to check it, the masked copy and the terms."""
    listing = []
    for key, entry in sorted(account["reports"].items()):
        if key not in FOLDERS:
            raise ValueError(f"no description of the report folder: {key}")
        listing.append(f"  {entry['path']}/\n{_wrapped(FOLDERS[key])}")
    receipt = account[MASKED_RECEIPT]
    listing.append(f"  {account[PLAIN_RECEIPT]['path']}\n{_wrapped(RECEIPTS[PLAIN_RECEIPT])}")
    listing.append(f"  {masked_name(receipt['path'])}\n{_wrapped(RECEIPTS[MASKED_RECEIPT])}")
    items = "\n".join(listing)
    return f"""The evaluation reports and receipts of one registered cohort of trials
======================================================================

The cohort is {account["cohort"]}.
Its execution account in the MicroGrowAgents repository,
  {ACCOUNT}
indexes the report folders and the two receipts below. Until this archive they were in neither
the code release nor the deposit. Each file is here at the path the account gives it, so the
archive unpacks into outputs/.

{items}

Checking. The account indexes a folder by the SHA-256 of its {FOLDER_MANIFEST}, which lists the
folder's other files with their sizes and SHA-256 values. It indexes a receipt by the SHA-256
of the file.

The masked copy. The account indexes the preservation receipt as
  {receipt["path"]}
with the SHA-256
  {receipt["sha256"]}
That file holds a home path with a user name, and it is not released. The copy here differs
from it only in that path: the user name is replaced by <user>, as in /Users/<user>. So the
copy does not have the SHA-256 the account gives. The record of this archive in the repository,
  {RECORD}
gives the SHA-256 of both.

Terms. The reports, the plots and the receipts were written by the project's code and carry
the project's CC BY 4.0 data licence. The factor selections that the reports score and repeat
were written by AI models in the trials. Like the trial records in this deposit (owner
decision of 2026-12-03), those answers are not covered by that licence.
"""


def read_sources(account: dict[str, Any], data_root: Path) -> dict[str, bytes]:
    """The files of the indexed items under ``data_root``, by name in the archive.

    The receipt that ships masked is read at the hash the account gives and masked here.
    Every other file is read as it is; ``pack`` compares it with the account's chain.
    """
    sources: dict[str, bytes] = {}
    for item in indexed_items(account):
        target = data_root / item["path"]
        if item["kind"] == "folder":
            for path in sorted(target.rglob("*")):
                if path.is_file() and path.name != ".DS_Store":
                    sources[path.relative_to(data_root).as_posix()] = path.read_bytes()
        elif item["kind"] == "file":
            sources[item["path"]] = target.read_bytes()
        else:
            original = target.read_bytes()
            if _sha256(original) != item["sha256"]:
                raise ValueError(f"not the bytes the account indexes: {item['path']}")
            sources[masked_name(item["path"])], _ = mask(original, item["path"])
    return sources


def check_members(account: dict[str, Any], sources: dict[str, bytes]) -> dict[str, str]:
    """Name -> what pins it, for every file; refused unless the files are the indexed ones."""
    pins: dict[str, str] = {}
    listed: dict[str, dict[str, Any]] = {}
    masked = ""
    for item in indexed_items(account):
        where = f"{item['indexed_as']} in {ACCOUNT}"
        if item["kind"] == "folder":
            name = f"{item['path']}/{FOLDER_MANIFEST}"
            if name in sources and _sha256(sources[name]) != item["manifest_sha256"]:
                raise ValueError(f"not the manifest the account indexes: {name}")
            pins[name] = where
            if name in sources:
                for row in json.loads(sources[name])["files"]:
                    listed[f"{item['path']}/{row['path']}"] = row
        elif item["kind"] == "file":
            pins[item["path"]] = where
            if item["path"] in sources and _sha256(sources[item["path"]]) != item["sha256"]:
                raise ValueError(f"not the bytes the account indexes: {item['path']}")
        else:
            masked = masked_name(item["path"])
    pins |= {name: f"the {FOLDER_MANIFEST} of its folder" for name in listed}
    expected = {*pins, masked}
    if set(sources) != expected:
        raise ValueError(
            "the members are not the files the account indexes: "
            f"missing {sorted(expected - set(sources))}, not indexed {sorted(set(sources) - expected)}"
        )
    for name, row in listed.items():
        if (_sha256(sources[name]), len(sources[name])) != (row["sha256"], row["size_bytes"]):
            raise ValueError(f"not the bytes its folder's manifest lists: {name}")
    if home_paths(sources[masked]):
        raise ValueError(f"the masked copy holds a home path: {masked}")
    try:
        json.loads(sources[masked])
    except ValueError:
        raise ValueError(f"the masked copy is not JSON: {masked}") from None
    if not PLACEHOLDER_PATH.search(sources[masked].decode("utf-8")):
        raise ValueError(f"the masked copy has no masked home path: {masked}")
    return pins


def stored_size(sizes: dict[str, int]) -> int:
    """The size of an uncompressed archive of files with these names and sizes."""
    return sum(30 + 46 + 2 * len(name.encode("utf-8")) + size for name, size in sizes.items()) + 22


def _entry(name: str, data: bytes, packed: zipfile.ZipFile) -> None:
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o644 << 16
    packed.writestr(info, data)


def pack(account: dict[str, Any], sources: dict[str, bytes]) -> bytes:
    """The archive of these files: the README, then each file the account's chain pins, by name."""
    check_members(account, sources)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as packed:
        _entry(README_NAME, readme(account).encode("utf-8"), packed)
        for name in sorted(sources):
            _entry(name, sources[name], packed)
    return buffer.getvalue()


def _unpacked(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as packed:
        return {name: packed.read(name) for name in packed.namelist()}


def describe(data: bytes, account: dict[str, Any]) -> dict[str, Any]:
    """The identity of an archive, its members and its items; refuses one ``pack`` did not make."""
    found = _unpacked(data)
    text = readme(account).encode("utf-8")
    if found.pop(README_NAME, None) != text or pack(account, found) != data:
        raise ValueError("not the archive this script packs from these files")
    pins = check_members(account, found)
    members: list[dict[str, Any]] = [{"name": README_NAME, "sha256": _sha256(text), "size_bytes": len(text)}]
    for name in sorted(found):
        member = {"name": name, "sha256": _sha256(found[name]), "size_bytes": len(found[name])}
        members.append({**member, "pinned_by": pins[name]} if name in pins else member)
    by_name = {member["name"]: member for member in members}
    items: list[dict[str, Any]] = []
    for item in indexed_items(account):
        if item["kind"] == "folder":
            files = sorted(name for name in found if name.startswith(item["path"] + "/"))
            items.append({**item, "files": files})
        elif item["kind"] == "file":
            items.append({**item, "size_bytes": by_name[item["path"]]["size_bytes"]})
        else:
            name = masked_name(item["path"])
            items.append(
                {
                    "indexed_as": item["indexed_as"],
                    "kind": item["kind"],
                    "original": {"path": item["path"], "sha256": item["sha256"]},
                    "copy": {key: by_name[name][key] for key in ("name", "sha256", "size_bytes")},
                    "home_paths_masked": len(PLACEHOLDER_PATH.findall(found[name].decode("utf-8"))),
                    "what_changed": WHAT_CHANGED,
                }
            )
    return {
        "archive": {"repository_path": ARCHIVE, "sha256": _sha256(data), "size_bytes": len(data)},
        "items": items,
        "members": members,
        "totals": {
            "items": len(items),
            "members": len(members),
            "files_the_account_indexes": len(members) - 1,
            "member_bytes": sum(member["size_bytes"] for member in members),
        },
    }


def record(data: bytes, repository: Path) -> dict[str, Any]:
    """The tracked record of the archive."""
    account_bytes = (repository / ACCOUNT).read_bytes()
    account = json.loads(account_bytes)
    return {
        "record": "evaluation_reports_archive",
        "schema_version": 1,
        "issue": ISSUE,
        "made_by": GENERATOR,
        "made_on": "2026-12-24",
        "decision": DECISION,
        "status": (
            "A local file, and a member of the deposit candidates from the one of 2026-12-24 on. "
            "Nothing has been uploaded."
        ),
        "account": {
            "cohort": account["cohort"],
            "path": ACCOUNT,
            "sha256": _sha256(account_bytes),
            "size_bytes": len(account_bytes),
        },
        "how_to_read": (
            "The account indexes a folder by the SHA-256 of its MANIFEST.json, which lists the "
            "folder's other files with their sizes and hashes, and a receipt by its own SHA-256. "
            "Each member is in the archive under the path the account gives it. The masked copy "
            "is the one member the account does not pin: the account pins its original, which is "
            "not released."
        ),
        "checks": (
            "Each folder's MANIFEST.json and the audit receipt were read at the hash the account "
            "gives, and each other file of a folder at the hash and size its MANIFEST.json lists. "
            "A folder that held a file its MANIFEST.json does not list was refused. The "
            "preservation receipt was read at the hash the account gives and masked with the "
            "public tree's own function; the copy holds no home path with a user name and reads "
            "as JSON. The archive is stored uncompressed, so a scan of its bytes reads every "
            "text file in it."
        ),
        "not_in_the_archive": [
            "the preservation receipt as the account indexes it, which holds a home path with a user name",
            "the trial records of the cohort and the files the two receipts list",
        ],
        **describe(data, account),
    }


def masked_from(data: bytes, account: dict[str, Any], original: bytes) -> int:
    """How many home paths were masked; refused unless the archive's copy is the masking of ``original``."""
    item = account[MASKED_RECEIPT]
    if _sha256(original) != item["sha256"]:
        raise ValueError(f"not the bytes the account indexes: {item['path']}")
    made, count = mask(original, item["path"])
    if _unpacked(data).get(masked_name(item["path"])) != made:
        raise ValueError(f"not the masked copy of its original: {masked_name(item['path'])}")
    return count


def render(found: dict[str, Any]) -> str:
    """A record as written: sorted keys, two-space indent, a final newline."""
    return json.dumps(found, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Pack the archive, write its record, or compare the tracked record with an archive."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", choices=("pack", "record", "check"))
    parser.add_argument("--repository", type=Path, default=REPO)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    account = json.loads((args.repository / ACCOUNT).read_text(encoding="utf-8"))
    if args.command == "pack":
        if not args.data_root or not args.output:
            parser.error("pack needs --data-root and --output")
        data = pack(account, read_sources(account, args.data_root))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as handle:
            handle.write(data)
        print(json.dumps({"sha256": _sha256(data), "size_bytes": len(data)}))
        return 0
    if not args.archive:
        parser.error(f"{args.command} needs --archive")
    data = args.archive.read_bytes()
    found = record(data, args.repository)
    if args.command == "check":
        same = (args.repository / RECORD).read_text(encoding="utf-8") == render(found)
        result = {"record": "identical" if same else "different"}
        if args.data_root:
            original = (args.data_root / account[MASKED_RECEIPT]["path"]).read_bytes()
            (item,) = [item for item in found["items"] if item["kind"] == "masked_copy"]
            masked = masked_from(data, account, original) == item["home_paths_masked"]
            result["masked copy"] = "the masking of its original" if masked else "another count of masked paths"
            same = same and masked
        print(json.dumps(result))
        return 0 if same else 1
    output = args.output or args.repository / RECORD
    with output.open("x", encoding="utf-8") as handle:
        handle.write(render(found))
    print(json.dumps({"written": output.name, "totals": found["totals"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
