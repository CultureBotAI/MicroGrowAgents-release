#!/usr/bin/env python3
"""Check that every delivered round-2 condition has the levels of the same-numbered matrix row.

Purpose: the statement that the 69 delivered round-2 conditions ``MPOB_NNN`` equal row NNN of the
matrix round 2 executed was first made from an inline comparison. This script is that comparison,
kept so the statement can be rerun. The comparison and the file names are those of
build_recipe_table_sources_20261208.py, so both scripts judge a level the same way.

Inputs (read only, local data that is not tracked), under ``--data-root``:
- data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv
- MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz, member
  plate_designs_v10_maxprooptblock_long/design_matrix_v10.csv
Output: one line per disagreement and a summary on standard output; exit status 1 if any
condition disagrees or the two files do not hold the same conditions.

Serves: #2033, #2052 and #2053. Date: 2026-12-08.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
from pathlib import Path
import re
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.adhoc.build_recipe_table_sources_20261208 import ARCHIVE, FACTORS, MEMBER, TABLE, close  # noqa: E402

MATRIX = MEMBER + "design_matrix_v10.csv"
COLUMNS = {table_column: matrix_column for table_column, matrix_column, _, _, _, _ in FACTORS}


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--data-root", type=Path, default=ROOT, help="checkout that holds the local data")
    args = parser.parse_args(argv)

    table_bytes = (args.data_root / TABLE).read_bytes()
    with tarfile.open(args.data_root / ARCHIVE) as archive:
        matrix_bytes = archive.extractfile(MATRIX).read()  # type: ignore[union-attr]
    table = list(csv.DictReader(io.StringIO(table_bytes.decode("utf-8"))))
    matrix = list(csv.DictReader(io.StringIO(matrix_bytes.decode("utf-8"))))
    delivered: dict[int, dict[str, str]] = {}
    for row in table:
        if re.fullmatch(r"MPOB_\d+", row["condition"]):
            number = int(row["condition"].split("_")[1])
            if number in delivered:
                raise SystemExit(f"{row['condition']} is listed more than once in the delivered table")
            delivered[number] = row

    differing = 0
    for number in sorted(delivered):
        if not 1 <= number <= len(matrix):
            print(f"MPOB_{number:03d}: the matrix has no row {number}")
            differing += 1
            continue
        bad = [name for name, column in COLUMNS.items() if not close(delivered[number][name], matrix[number - 1][column])]
        if bad:
            print(f"MPOB_{number:03d}: differs in {', '.join(bad)}")
            differing += 1
    same_set = sorted(delivered) == list(range(1, len(matrix) + 1))
    print(f"delivered conditions {len(delivered)}, matrix rows {len(matrix)}, same numbering: {same_set}, differing: {differing}")
    print(f"condition table {hashlib.sha256(table_bytes).hexdigest()}\nmatrix member   {hashlib.sha256(matrix_bytes).hexdigest()}")
    return 0 if same_set and not differing else 1


if __name__ == "__main__":
    raise SystemExit(main())
