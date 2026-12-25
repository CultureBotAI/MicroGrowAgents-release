#!/usr/bin/env python3
"""Describe what the round-2 layout itself shows about how it was randomised.

Purpose: the operator states that the round-2 wells were assigned at random by a script, but
the script and seed are not held, and on 2026-12-11 the operator asked whether they are
needed. This reads the layout that was used (``well_assignment.xlsx``) and reports what it
shows without them:

- across plates: whether each designed medium's wells sit on one plate or are spread over
  several, how many media each plate holds, and whether the medium numbers on each plate
  form separate ranges;
- fixed wells: where the in-plate Nd standards sit, and whether they sit in the same wells
  on every plate. They are held in place, not shuffled;
- within each plate: how many pairs of one designed medium's wells are neighbours (sharing a
  side or a corner), against the same count after shuffling every label except the
  standards over all of that plate's other wells, empty wells included, many times with a
  fixed seed. The shuffle keeps each plate's labels and its standards' wells, so it stands
  for "the designed media, the control and the empty wells placed at random within the
  plate, around fixed standards".

The statistic tests one thing only: whether a medium's replicate wells cluster together, or
keep apart, more than a within-plate shuffle would make them. It cannot show which procedure
or seed was used, nor rule out a procedure that would leave no mark on that count.

It reads one file and writes nothing; the summary goes to stdout as JSON, with the input's
sha256.

Inputs: --data-root (the checkout that holds ``data/``), --permutations, --seed.
Serves: #2030 (the operator's answers of 2026-12-11, question 8). Date: 2026-12-11.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
import hashlib
import json
from pathlib import Path
import random
import re
import sys
from typing import Any

LAYOUT = "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/well_assignment.xlsx"
DESIGN = r"^MPOB_\d+$"  # designed media; ctrl_media and the in-plate Nd standards are not
FIXED = r"^Nd_"  # the in-plate Nd standards, held in place by the shuffle
ROWS, COLUMNS = "ABCDEFGH", 12  # a 96-well plate
WELL = re.compile(r"^([A-H])(\d{1,2})$")
EMPTY = ""
Row = tuple[int, str, str]


def random_generator(seed: int) -> random.Random:
    """The seeded generator every shuffle uses."""
    return random.Random(seed)


def position(well: str) -> tuple[int, int]:
    """(row, column) of a well such as ``B7`` or ``H12``, both counted from 0."""
    match = WELL.fullmatch(well)
    if match is None or not 1 <= int(match.group(2)) <= COLUMNS:
        raise ValueError(f"not a 96-well position: {well!r}")
    return ROWS.index(match.group(1)), int(match.group(2)) - 1


def canonical(well: str) -> str:
    """The well's name without zero padding, so ``B01`` and ``B1`` are one well (#2069)."""
    row, column = position(well)
    return f"{ROWS[row]}{column + 1}"


def validate(rows: Iterable[Row]) -> list[Row]:
    """The rows with canonical well names; a bad position, an empty label or a well listed twice
    on one plate is refused, so a layout is read as one label per well before anything is counted."""
    checked: list[Row] = []
    seen: set[tuple[int, str]] = set()
    for plate, well, condition in rows:
        name = canonical(well)
        if not condition:
            raise ValueError(f"plate {plate}: well {name} has no label")
        if (plate, name) in seen:
            raise ValueError(f"plate {plate}: well {name} is listed more than once")
        seen.add((plate, name))
        checked.append((plate, name, condition))
    return checked


def neighbouring_pairs(rows: Iterable[Row], design: str = DESIGN) -> int:
    """Pairs of wells of one designed medium, on one plate, that share a side or a corner."""
    pattern = re.compile(design)
    wells: dict[tuple[int, str], list[tuple[int, int]]] = defaultdict(list)
    for plate, well, condition in rows:
        if pattern.search(condition):
            wells[(plate, condition)].append(position(well))
    count = 0
    for spots in wells.values():
        for i, (r1, c1) in enumerate(spots):
            for r2, c2 in spots[i + 1:]:
                count += max(abs(r1 - r2), abs(c1 - c2)) == 1
    return count


def shuffle_within_plates(rows: Sequence[Row], generator: random.Random, fixed: str = FIXED) -> list[Row]:
    """The rows with every label except the fixed ones shuffled over that plate's other wells.

    Every well of the plate that does not hold a fixed label takes part, including wells the
    layout leaves empty, so a label can move into an empty well. Wells are matched by position,
    so ``A01`` and ``A1`` are the same well (#2069); a well listed twice on one plate is refused.
    """
    pattern = re.compile(fixed)
    by_plate: dict[int, dict[str, str]] = defaultdict(dict)
    for plate, well, condition in rows:
        row, column = position(well)
        name = f"{ROWS[row]}{column + 1}"
        if name in by_plate[plate]:
            raise ValueError(f"plate {plate}: well {name} is listed more than once")
        by_plate[plate][name] = condition
    shuffled: list[Row] = []
    for plate in sorted(by_plate):
        held = by_plate[plate]
        free = [f"{r}{c}" for r in ROWS for c in range(1, COLUMNS + 1)
                if not pattern.search(held.get(f"{r}{c}", EMPTY))]
        labels = [held.get(well, EMPTY) for well in free]
        generator.shuffle(labels)
        shuffled.extend((plate, well, condition) for well, condition in held.items() if pattern.search(condition))
        shuffled.extend((plate, well, label) for well, label in zip(free, labels) if label != EMPTY)
    return shuffled


def _number(condition: str) -> int | None:
    match = re.search(r"(\d+)$", condition)
    return int(match.group(1)) if match else None


def _against_shuffles(observed: int, reference: list[int]) -> dict[str, Any]:
    if not reference:
        return {"neighbouring_replicate_pairs": observed}
    return {
        "neighbouring_replicate_pairs": observed,
        "shuffle_mean": round(sum(reference) / len(reference), 3),
        "shuffle_min": min(reference),
        "shuffle_max": max(reference),
        "share_of_shuffles_with_at_least_as_many": round(sum(r >= observed for r in reference) / len(reference), 4),
        "share_of_shuffles_with_at_most_as_many": round(sum(r <= observed for r in reference) / len(reference), 4),
    }


def summarise(rows: Sequence[Row], permutations: int, seed: int, design: str = DESIGN,
              fixed: str = FIXED) -> dict[str, Any]:
    """Across-plate, fixed-well and within-plate description of one layout.

    Only designed media (``design``) are counted as media. Every other label is reported per
    plate. Labels matching ``fixed`` stay in their wells in the shuffle; all others, the
    control included, are shuffled with the plate's empty wells.
    """
    if permutations < 0:
        raise ValueError(f"the number of shuffles must not be negative: {permutations}")
    rows = validate(rows)
    is_design, is_fixed = re.compile(design), re.compile(fixed)
    plates_of: dict[str, set[int]] = defaultdict(set)
    other_wells: dict[str, Counter[str]] = defaultdict(Counter)
    fixed_at: dict[str, dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    for plate, well, condition in rows:
        if is_design.search(condition):
            plates_of[condition].add(plate)
        else:
            other_wells[str(plate)][condition] += 1
        if is_fixed.search(condition):
            fixed_at[condition][plate].add(well)
    split = sorted(c for c, plates in plates_of.items() if len(plates) > 1)
    plates = sorted({plate for plate, _, _ in rows})

    numbers: dict[str, list[int]] = defaultdict(list)
    per_plate: Counter[str] = Counter()  # media with at least one well on the plate
    for condition, held in plates_of.items():
        for plate in held:
            per_plate[str(plate)] += 1
        number = _number(condition)
        if number is not None:  # a medium split across plates counts on each of them
            for plate in held:
                numbers[str(plate)].append(number)
    ranges = {plate: [min(values), max(values)] for plate, values in sorted(numbers.items())}
    spans = sorted(ranges.values())
    overlap = any(later[0] <= earlier[1] for earlier, later in zip(spans, spans[1:]))

    def well_order(well: str) -> tuple[int, int]:
        return position(well)

    fixed_wells = {label: sorted(set().union(*by_plate.values()), key=well_order)
                   for label, by_plate in sorted(fixed_at.items())}
    same_everywhere = all(set(by_plate) == set(plates) and len({frozenset(w) for w in by_plate.values()}) == 1
                          for by_plate in fixed_at.values())

    generator = random_generator(seed)
    shuffles = [shuffle_within_plates(rows, generator, fixed) for _ in range(permutations)]
    within = _against_shuffles(neighbouring_pairs(rows, design), [neighbouring_pairs(s, design) for s in shuffles])
    within["per_plate"] = {
        str(plate): _against_shuffles(
            neighbouring_pairs([r for r in rows if r[0] == plate], design),
            [neighbouring_pairs([r for r in s if r[0] == plate], design) for s in shuffles])
        for plate in plates
    }
    within.update({"shuffles": permutations, "seed": seed})
    return {
        "wells": len(rows),
        "wells_per_plate": {str(p): n for p, n in sorted(Counter(p for p, _, _ in rows).items())},
        "conditions": len(plates_of),
        "conditions_on_one_plate": len(plates_of) - len(split),
        "conditions_split_across_plates": split,
        "conditions_per_plate": dict(sorted(per_plate.items())),
        "other_wells_per_plate": {plate: dict(sorted(counts.items())) for plate, counts in sorted(other_wells.items())},
        "condition_number_range_per_plate": ranges,
        "plate_ranges_overlap": overlap,
        "fixed_wells": fixed_wells,
        "fixed_wells_same_on_every_plate": same_everywhere,
        "within_plate": within,
    }


def read_layout(path: Path) -> list[Row]:
    """(plate, well, condition) for every row of the layout workbook."""
    import openpyxl  # lazy: only the command line needs it

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook.active
        if sheet is None:
            raise ValueError(f"{path}: no active sheet")
        rows = [[None if cell is None else str(cell) for cell in row] for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()
    header = [str(cell) for cell in rows[0]]
    plate, well, condition = (header.index(name) for name in ("Plate", "Well", "Condition_ID"))
    layout: list[Row] = []
    for number, r in enumerate(rows[1:], start=2):  # sheet row numbers; the header is row 1
        if r[plate] is None:
            continue
        if r[well] is None or r[condition] is None:
            raise ValueError(f"{path}: row {number} has a plate but no well or no label")
        layout.append((int(str(r[plate])), str(r[well]), str(r[condition])))
    return layout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--permutations", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=20261211)
    args = parser.parse_args(argv)
    path = args.data_root / LAYOUT
    summary = summarise(read_layout(path), args.permutations, args.seed)
    summary = {"input": LAYOUT, "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), **summary}
    json.dump(summary, sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
