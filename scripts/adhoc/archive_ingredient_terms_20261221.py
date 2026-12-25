#!/usr/bin/env python3
"""Pack the ingredient tables' licence record, label and citation updates into one archive.

Purpose: the licence record of 2026-12-04 says that the next deposit candidate takes it and
    the citation updates of the two ingredient tables into its members. Seven files would put
    the deposit over Zenodo's limit of 100 files, so they ship as one archive. Every member is
    a tracked file, so the archive can be made again from a checkout, with the same bytes.
Inputs:  the seven tracked files named in MEMBERS, read from --repository (default: this one).
Outputs: pack: --output, a zip that must not exist: a README and the seven files under their
         repository paths. It is stored uncompressed, with fixed times and names in order, so
         the bytes do not depend on the machine and a scan of the archive also reads the files.
         check: exit 1 if --archive is not the archive made now, and the members that differ.
Serves:  the deposit candidate of 2026-12-21 (#2054). Date: 2026-12-21.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

LICENCE = "provenance/deposit/ingredient_tables_licence_2026-12-04.json"
LABEL = "provenance/deposit/ingredient_tables_label_2026-12-04.json"
UPDATES = "provenance/deposit/ingredient_citation_updates_2026-12-04"
#: The archive's files, by their paths in the repository.
MEMBERS = (
    LABEL,
    LICENCE,
    f"{UPDATES}/README.md",
    f"{UPDATES}/doi_lookups.json",
    f"{UPDATES}/original_sheet_citation_updates.tsv",
    f"{UPDATES}/roles_table_citation_updates.tsv",
    f"{UPDATES}/summary.json",
)
README_NAME = "README.txt"
README = f"""Terms and citation updates of the two ingredient tables
=======================================================

This archive belongs to two files of the deposit:

  data/raw/mp_medium_ingredient_properties_original.csv          the original ingredient sheet
  data/processed/mp_medium_ingredient_properties_with_roles.csv  the ingredient-roles table

Licence. Both tables, and the citation updates in this archive, carry CC BY 4.0. That is
the owner's decision of 2026-12-04, recorded in
  {LICENCE}

Label. Read the tables with their label of 2026-12-04:
  {LABEL}
It says that the notes in the tables appear to have been drafted by an AI model, that many
of the papers cited beside the notes do not support them, and that the tables are kept as
they were. Its fourth statement, that the licence is not decided, is replaced by the
licence record.

Citation updates. For every cited statement of the two tables, these files say whether the
cited DOI exists and what a later review of the sources found. Start with the README:
  {UPDATES}/README.md
  {UPDATES}/summary.json
  {UPDATES}/roles_table_citation_updates.tsv
  {UPDATES}/original_sheet_citation_updates.tsv
  {UPDATES}/doi_lookups.json

Every file keeps the path and the bytes it has in the MicroGrowAgents repository. Links in
the README of the citation updates point into that repository.
"""


def _entry(name: str, data: bytes, archive: zipfile.ZipFile) -> None:
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def pack(repository: Path) -> bytes:
    """The archive. Every field that could differ between machines is fixed."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        _entry(README_NAME, README.encode("utf-8"), archive)
        for name in sorted(MEMBERS):
            _entry(name, (repository / name).read_bytes(), archive)
    return buffer.getvalue()


def differs(data: bytes, repository: Path) -> list[str]:
    """The names in an archive whose bytes are not those of the repository's files, or of the README."""
    expected = {README_NAME: README.encode("utf-8")} | {
        name: (repository / name).read_bytes() for name in MEMBERS
    }
    with zipfile.ZipFile(io.BytesIO(data)) as packed:
        found = {name: packed.read(name) for name in packed.namelist()}
    return sorted(name for name in expected.keys() | found.keys() if expected.get(name) != found.get(name))


def main(argv: list[str] | None = None) -> int:
    """Pack the archive, or compare one with the archive made now."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", choices=("pack", "check"))
    parser.add_argument("--repository", type=Path, default=REPO)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args(argv)
    data = pack(args.repository)
    if args.command == "check":
        if not args.archive:
            parser.error("check needs --archive")
        on_disk = args.archive.read_bytes()
        same = on_disk == data
        print(json.dumps({"archive": "identical" if same else "different"}))
        return 0 if same else 1
    if not args.output:
        parser.error("pack needs --output")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as handle:
        handle.write(data)
    print(json.dumps({"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
