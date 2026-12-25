#!/usr/bin/env python3
"""Pack the 160 Codex trial records into one archive for the deposit, the same bytes each time.

Purpose: the owner decided that the records go into the deposit and not into the public tree.
    One archive keeps the deposit under Zenodo's limit of 100 files.
Inputs:  --records, the folder trial_record_20261203.py wrote (codex_fault_trials/ with 120
         records and codex_factor_selection_trials/ with 40). Every record must pass that
         script's check.
Outputs: pack: --output, a zip that must not exist: the records and a README. It is stored
         uncompressed, with fixed times and names in order, so the bytes do not depend on the
         machine and a scan of the archive also reads the records.
         absent: exit 1 if any file under --tree has the name or the content of a record, or the
         content of --archive.
Serves:  the deposit candidate of 2026-12-04 (#1411). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from scripts.adhoc import trial_record_20261203 as trial  # noqa: E402

#: Folder of the archive -> the number of registered trials it must hold.
FOLDERS = {"codex_fault_trials": 120, "codex_factor_selection_trials": 40}
README_NAME = "README.txt"
README = """Records of the evaluation trials run with OpenAI's Codex CLI
============================================================

The responses and the tool calls in these files were written by an AI model.
These files are not covered by the project's CC BY 4.0 data licence.
Some of them repeat the evidence the model was given, which is also in
provenance/prereg/evidence_v1 of the repository and keeps the terms of its sources.

codex_fault_trials/            120 trials that tested how the model handles faulty evidence
codex_factor_selection_trials/  40 trials that tested which factors the model selects

There is one JSON file for each registered trial: what the model was given, its tool calls
and their results, its answer, and the registered score of that answer. The raw session logs
are not included.

To check the files, unpack this archive, and run this in a copy of the MicroGrowAgents
repository. No model is called:

  uv run python scripts/adhoc/trial_record_20261203.py check FOLDER/*.json
"""


def members(records: Path) -> dict[str, bytes]:
    """Archive path -> bytes, for every record; refused if one is missing or fails its check."""
    found: dict[str, bytes] = {}
    for folder, count in FOLDERS.items():
        paths = sorted((records / folder).glob("*.json"))
        if len(paths) != count:
            raise ValueError(f"{folder}: expected {count} records, found {len(paths)}")
        failed = [path.name for path in paths if trial.failed_checks(path)]
        if failed:
            raise ValueError(f"{folder}: {len(failed)} records fail their check: {failed[:3]}")
        found |= {f"{folder}/{path.name}": path.read_bytes() for path in paths}
    return found


def pack(files: dict[str, bytes]) -> bytes:
    """The archive. Every field that could differ between machines is fixed."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for name, data in [(README_NAME, README.encode("utf-8")), *sorted(files.items())]:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    return buffer.getvalue()


def found_in(tree: Path, archive: bytes) -> list[str]:
    """Files under a tree that have a record's name or content, or are the archive itself."""
    with zipfile.ZipFile(io.BytesIO(archive)) as packed:
        records = [name for name in packed.namelist() if name != README_NAME]
        hashes = {hashlib.sha256(packed.read(name)).hexdigest() for name in records}
    names = {Path(name).name for name in records}
    hashes.add(hashlib.sha256(archive).hexdigest())
    return sorted(
        path.relative_to(tree).as_posix()
        for path in tree.rglob("*")
        if path.is_file()
        and (path.name in names or hashlib.sha256(path.read_bytes()).hexdigest() in hashes)
    )


def main() -> int:
    """Pack the records, or search a tree for them."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    packer = commands.add_parser("pack")
    packer.add_argument("--records", type=Path, required=True)
    packer.add_argument("--output", type=Path, required=True)
    search = commands.add_parser("absent")
    search.add_argument("--archive", type=Path, required=True)
    search.add_argument("--tree", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "absent":
        found = found_in(args.tree, args.archive.read_bytes())
        print(json.dumps({"trial_records_in_the_tree": found}))
        return 1 if found else 0
    data = pack(members(args.records))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as handle:
        handle.write(data)
    print(json.dumps({"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
