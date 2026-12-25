#!/usr/bin/env python3
"""Write one row per medium and component for a table of full recipes, each with its record.

Purpose: the manuscript side asked what the repository records for the recipes of published MP,
MP_plus (the control ``ctrl_media``) and the five media of the 48-well follow-up. This script
reads the designed factor levels from the delivered round-2 condition table, checks them against
the matrix round 2 executed and against the control rows of that design's pipetting protocol,
and writes every cell with the record it comes from. A cell with no record says so; nothing is
filled from a design summary.

The published recipe is NOT read from a file here: the recipe page is bench correspondence kept
outside the repository. Its levels are the constants below, as stock divided by dilution, the
same values as erratum E12 of docs/DESIGN_LINEAGE_ERRATA.md, with the file's sha256.

Inputs (read only, local data that is not tracked):
- data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv
- MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz (repository root)
- data/experimental/round2_validation/48well/plate_map.csv and the README.md beside it
Output: ``--out`` (a TSV outside the repository), columns medium, component, value, unit,
basis, source, source_sha256, note. Every medium has a row for every component; a row without
a record has an empty value and a basis that starts "not on record". ``source_sha256`` is the
hash of the file named in ``source``; it is empty where the source is a tracked document.

Serves: #2033, #2052, #2053 and the manuscript side's request for a recipe table. Date: 2026-12-08.
Updated 2026-12-11 (#2030): the operator's answers of 2026-12-04, 2026-12-10 and 2026-12-11 put the 48-well
media on the screen base without CoCl2, and give the MP wells of the 48-well plate methanol, CaCl2 and CoCl2.
Updated 2026-12-16 (#2269): the operator's reply of 2026-12-16 says methanol was the only carbon source of the
MP wells; the table sent with it gives their ammonium sulfate and PQQ. Its phosphate value, 30, is about nine
times the recipe page's, so that cell stays empty and says why: its basis starts "not on record", as for every
row without a value, and names the table.
Updated 2026-12-22 (#2030): the operator answered that the MP wells held 3.33 mM phosphate, that the 30 was a
typo in the earlier email, and that the rest of their medium was the same as the published recipe. So every
component of those wells that the recipe page lists is filled at the page's level, except the two already on
record otherwise (no CaCl2; cobalt read as the page's 2 µM), and the ammonium-sulfate and PQQ cells no longer
say that their row is unconfirmed. A component the page does not list (lanthanide, the vitamins) stays off the
record: the answer applies the page, and the page does not list it.
"""

from __future__ import annotations

import argparse
import csv
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
import hashlib
import io
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[2]
TABLE = "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv"
ARCHIVE = "MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz"
MEMBER = "plate_designs_v10_maxprooptblock_long/"
PLATE_MAP = "data/experimental/round2_validation/48well/plate_map.csv"
PLATE_README = "data/experimental/round2_validation/48well/README.md"
RECIPE_SHA256 = "2bc3f1e3c875b12cda1313c7a2fd4e0e96e9502f7be9779c1a6519a5ec2698ad"
RECIPE = "operator's recipe page 'Table S1: Recipe for MP Medium' (outside the repository)"
ANSWER = "docs/EXPERIMENTALIST_QS_RESOLVED.md, section 0g, answer 3 (2026-12-08)"
SECTION_0H = "docs/EXPERIMENTALIST_QS_RESOLVED.md, section 0h"
ANSWER_METHANOL = f"{SECTION_0H}, the answer of 2026-12-04 on methanol"
ANSWER_1211 = f"{SECTION_0H}, the answers of 2026-12-11"
ANSWER_1216 = f"{SECTION_0H}, the reply of 2026-12-16"
ANSWER_1222 = f"{SECTION_0H}, the reply of 2026-12-22"
# sources that are tracked documents, so carry no hash
TRACKED_ANSWERS = (ANSWER, ANSWER_METHANOL, ANSWER_1211, ANSWER_1216, ANSWER_1222)

# (table column, matrix column, protocol column, protocol units per table unit, component, unit shown)
FACTORS = [
    ("Phosphates", "Total_Phosphate", "Total_Phosphate_mM", 1, "total phosphate", "mM"),
    ("NH4SO4", "(NH4)2SO4", "(NH4)2SO4_mM", 1, "(NH4)2SO4", "mM"),
    ("CoCl2", "CoCl2", "CoCl2_uM", 1000, "CoCl2", "mM"),
    ("Succinate", "Succinate", "Succinate_mM", 1, "succinate", "mM"),
    ("Methanol", "Methanol", "Methanol_mM", 1, "methanol", "mM"),
    ("PQQ", "PQQ", "PQQ_nM", 1_000_000, "PQQ", "mM"),
]
# the recipe page: component, final level, unit, stock and dilution
PUBLISHED = [
    ("PIPES", "30", "mM", "300 mM, 10X; pH 6.75 with KOH"),
    ("K2HPO4.3H2O", "1.45", "mM", "145.0 mM, 100X"),
    ("NaH2PO4.H2O", "1.8769", "mM", "187.69 mM, 100X"),
    ("total phosphate", "3.3269", "mM", "sum of the two phosphate salts"),
    ("MgCl2.6H2O", "0.5", "mM", "2 M, 4000X"),
    ("(NH4)2SO4", "8", "mM", "2 M, 250X"),
    ("CaCl2.2H2O", "0.02", "mM", "2 M, 100,000X; added after autoclaving"),
    ("sodium citrate", "0.04553", "mM", "45.53 mM, 1000X"),
    ("ZnSO4.7H2O", "0.0012", "mM", "1.2 mM, 1000X"),
    ("MnCl2.4H2O", "0.001", "mM", "1.0 mM, 1000X"),
    ("FeSO4.7H2O", "0.018", "mM", "18 mM, 1000X"),
    ("(NH4)6Mo7O24.4H2O", "0.002", "mM", "2 mM, 1000X"),
    ("CuSO4.5H2O", "0.001", "mM", "1 mM, 1000X"),
    ("CoCl2.6H2O", "0.002", "mM", "2 mM, 1000X"),
    ("Na2WO4.2H2O", "0.00033", "mM", "0.33 mM, 1000X"),
]
BASE_BY_REFERENCE = ["PIPES", "MgCl2.6H2O", "sodium citrate", "ZnSO4.7H2O", "MnCl2.4H2O", "FeSO4.7H2O",
                     "(NH4)6Mo7O24.4H2O", "CuSO4.5H2O", "Na2WO4.2H2O"]
# the phosphate cells of the MP wells, settled by the answer of 2026-12-22 (#2030)
PHOSPHATE_BY_REFERENCE = ["K2HPO4.3H2O", "NaH2PO4.H2O", "total phosphate"]
COLUMNS = ["medium", "component", "value", "unit", "basis", "source", "source_sha256", "note"]


def sha256(data: bytes) -> str:
    """Return the SHA-256 of some bytes."""
    return hashlib.sha256(data).hexdigest()


TOLERANCE = Decimal("0.001")


def close(a: str, b: str, scale: int = 1) -> bool:
    """Whether the delivered level ``a`` is the design's level ``b`` divided by ``scale``.

    The delivered table prints fewer digits than the design. The two agree when the design's
    value, rounded to the last digit the table prints (half up or half to even, in decimal
    arithmetic, also for scientific notation), is the delivered value, and the two differ by no
    more than a tenth of a percent. The second condition keeps a level printed as a whole number
    from matching anything within half a unit; a level printed too coarsely to meet it is refused.
    """
    delivered, designed = Decimal(a), Decimal(b) / Decimal(scale)
    exponent = delivered.as_tuple().exponent
    quantum = Decimal(1).scaleb(exponent if isinstance(exponent, int) else 0)
    rounded = {designed.quantize(quantum, rounding=mode) for mode in (ROUND_HALF_UP, ROUND_HALF_EVEN)}
    return delivered in rounded and abs(delivered - designed) <= TOLERANCE * abs(designed)


def by_condition(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    """The delivered table by condition; a condition listed twice is refused."""
    table: dict[str, dict[str, str]] = {}
    for row in rows:
        if row["condition"] in table:
            raise SystemExit(f"{row['condition']} is listed more than once in the delivered table")
        table[row["condition"]] = row
    return table


SAME_BASE = (f"the answer is about the round-2 screen media; answer 6 of 2026-12-11 ({SECTION_0H}) puts the 48-well "
             "follow-up media on the same base")
CITRATE_NOTE = ("not named in the answer: it is included because the recipe page's trace-metal stock contains it, "
                "and the answer says the trace metals followed the published recipe")
COBALT_NOTE = ("the recipe page's trace-metal stock also holds CoCl2 (2 µM final), which is not added here: the base "
               f"trace metals held no CoCl2 ({SECTION_0H}: the answer of 2026-12-10 for the screen media, answer 6 of "
               "2026-12-11 for the 48-well media)")
_COBALT = next((value, unit, stock) for name, value, unit, stock in PUBLISHED if name == "CoCl2.6H2O")
MP_WELLS = {  # the MP wells of the 48-well plate: what the operator answered, and nothing else
    # component: (value, unit, basis, source, source_sha256, note)
    "methanol": ("50", "mM", "operator's answer", ANSWER_METHANOL, "", "the published-MP wells held 50 mM methanol"),
    "CaCl2.2H2O": ("0", "mM", "operator's answer", ANSWER_1211, "", "answer 7: no CaCl2 in the published-MP wells"),
    # the level is the recipe page's, so the page and its hash are the source (#2086)
    "CoCl2.6H2O": (_COBALT[0], _COBALT[1], "recipe page's level, by the operator's answer", RECIPE, RECIPE_SHA256,
                   f"answer 7 of 2026-12-11 ({SECTION_0H}): CoCl2 as published, read as the recipe page's "
                   f"{float(_COBALT[0]) * 1000:g} µM ({_COBALT[2]}) (#2068)"),
}
MP_WELLS_OTHER_CARBON = "carbon source other than methanol"  # named for what was open until 2026-12-16
TABLE_1216 = ("the table sent with the reply of 2026-12-16 gives {value} in its MP row; the table states no units, "
              "and is read as mM because its five designed media equal the design's mM levels")
# that row's phosphate value was withdrawn as a typo on 2026-12-22, so the row is no longer carried
# as unconfirmed; the answer of that day also puts the rest of the medium at the recipe page's levels
TYPO_1222 = ("; the same row's phosphate value, 30, was withdrawn as a typo by the answer of 2026-12-22 (#2030), "
             f"recorded in {ANSWER_1222}")
MP_WELLS.update({  # the reply of 2026-12-16 and its table (#2269)
    MP_WELLS_OTHER_CARBON: ("0", "mM", "operator's answer", ANSWER_1216, "",
                            "answer 2 of 2026-12-16: 50 mM methanol was the only carbon source of the published-MP "
                            "wells; the table's MP row has no succinate"),
    "(NH4)2SO4": ("8", "mM", "operator's table", ANSWER_1216, "",
                  TABLE_1216.format(value="8") + TYPO_1222 + "; this value agrees with the recipe page's 8 mM"),
    "PQQ": ("0", "mM", "operator's table", ANSWER_1216, "",
            TABLE_1216.format(value="0") + TYPO_1222 + "; this value agrees with the recipe page, which lists no PQQ"),
})
# "The rest of the medium was the same as the published recipe" (2026-12-22): every component the page
# lists, except the two already on record otherwise, is at the page's level (#2030)
REST_1222 = ("the answer of 2026-12-22 puts the rest of these wells' medium at the published recipe's levels "
             f"({ANSWER_1222})")
LEVEL_1222 = "the level is the recipe page's ({stock}); {page}"
# the phosphate cells are not covered by "the rest of the medium": the answer gave their total outright
PHOSPHATE_1222 = ("the operator answered 3.33 mM for these wells and called the 30 of the table of 2026-12-16 a "
                  f"typo ({ANSWER_1222}); 3.33 mM is the recipe page's total, {{value}} mM, as the answer rounds it")
SALT_1222 = "this salt is one of the two the recipe page sums to that total"
RECIPE_PAGE = ("that the recipe page is the published recipe the answer meant is an inference from its heading "
               "(erratum E12 of docs/DESIGN_LINEAGE_ERRATA.md)")
VITAMINS = ("thiamin", "biotin")


def build_rows(
    table: dict[str, dict[str, str]],
    matrix: list[dict[str, str]],
    protocol: list[dict[str, str]],
    media: list[str],
    hashes: dict[str, str],
) -> list[dict[str, str]]:
    """One row per medium and component, each with the record it comes from.

    ``table`` is the delivered condition table by condition, ``matrix`` the executed matrix in row
    order, ``protocol`` the design's pipetting protocol, ``media`` the follow-up media, and
    ``hashes`` the sha256 of the condition table (``table``) and of the 48-well plate's README
    (``readme``).
    """
    rows: list[dict[str, str]] = []

    def add(medium: str, component: str, value: str, unit: str, basis: str, source: str, digest: str, note: str = "") -> None:
        rows.append(dict(zip(COLUMNS, [medium, component, value, unit, basis, source, digest, note], strict=True)))

    for component, value, unit, stock in PUBLISHED:
        add("published MP", component, value, unit, "recipe page, stock divided by dilution", RECIPE, RECIPE_SHA256, stock)
    for component in ("carbon source", "lanthanide", "PQQ", *VITAMINS):
        add("published MP", component, "", "", "not on record", RECIPE, RECIPE_SHA256, "the recipe page does not list it")
    for component in ["methanol", *(name for name, _, _, _ in PUBLISHED), MP_WELLS_OTHER_CARBON, "lanthanide", "PQQ",
                      *VITAMINS]:
        if component in MP_WELLS:
            value, unit, basis, source, digest, note = MP_WELLS[component]
            add("MP wells of the 48-well plate", component, value, unit, basis, source, digest, note)
        elif component in BASE_BY_REFERENCE or component in PHOSPHATE_BY_REFERENCE:
            value, unit, stock = next((v, u, s) for name, v, u, s in PUBLISHED if name == component)
            level = LEVEL_1222.format(stock=stock, page=RECIPE_PAGE)
            if component in PHOSPHATE_BY_REFERENCE:
                total = next(v for name, v, _, _ in PUBLISHED if name == "total phosphate")
                clause = PHOSPHATE_1222.format(value=total)
                if component != "total phosphate":
                    clause = f"{clause}; {SALT_1222}"
                note = f"{clause}; {level}"
            else:
                note = f"{REST_1222}; {level}"
            add("MP wells of the 48-well plate", component, value, unit,
                "published recipe's level, applied by the operator's answer", RECIPE, RECIPE_SHA256, note)
        else:
            # only a component the recipe page does not list reaches this branch (lanthanide, the vitamins):
            # every component it lists is either answered outright or filled by reference to the page
            add("MP wells of the 48-well plate", component, "", "", "not on record", PLATE_README, hashes["readme"],
                "the plate's README calls MP the standard minimal medium and states no level for any component")

    controls = [row for row in protocol if row["Type"] == "ctrl_media"]
    if not controls:
        raise SystemExit("the design's pipetting protocol has no ctrl_media row")
    for medium in ["ctrl_media", *media]:
        label = "MP_plus (ctrl_media)" if medium == "ctrl_media" else medium
        record = table[medium]
        if medium == "ctrl_media":
            agree = all(close(record[t], row[p], scale) for row in controls for t, _, p, scale, _, _ in FACTORS)
            check = f"equals all {len(controls)} control rows of the design's pipetting protocol"
        else:
            number = int(medium.split("_")[1])
            if not 1 <= number <= len(matrix):
                raise SystemExit(f"{medium}: the matrix has no row {number}")
            agree = all(close(record[t], matrix[number - 1][m]) for t, m, _, _, _, _ in FACTORS)
            check = f"equals row {number} of the matrix round 2 executed"
        if not agree:
            raise SystemExit(f"{medium}: the delivered table and the design disagree")
        for column, _, _, _, component, unit in FACTORS:
            note = f"{check}; {COBALT_NOTE}" if component == "CoCl2" else check
            add(label, component, record[column], unit, "designed level, delivered condition table", TABLE, hashes["table"], note)
        for component, value, unit, stock in PUBLISHED:
            if component in BASE_BY_REFERENCE:
                note = (f"{ANSWER} names PIPES, MgCl2 and the trace metals; the level is the recipe page's ({stock}); "
                        f"{RECIPE_PAGE}; {SAME_BASE}")
                if component == "sodium citrate":
                    note = f"{CITRATE_NOTE} ({ANSWER}); the level is the recipe page's ({stock}); {RECIPE_PAGE}; {SAME_BASE}"
                add(label, component, value, unit, "published recipe's level, applied by the operator's answer", RECIPE, RECIPE_SHA256, note)
        add(label, "CaCl2.2H2O", "0", "mM", "operator's answer", ANSWER_1211, "",
            f"no CaCl2 was added: {ANSWER} for the screen media; answer 6 of 2026-12-11 for the 48-well media")
        add(label, "lanthanide", "", "", "not on record for the 48-well plate", PLATE_README, hashes["readme"],
            "the round-2 screen's Nd dose is in README.md's round table; the follow-up plate's README names none")
        for component in VITAMINS:
            add(label, component, "", "", "not on record", ANSWER, "",
                "the answer does not name vitamins; the v10 generator names them both as left out and as 'MP standard' "
                "(erratum E12 of docs/DESIGN_LINEAGE_ERRATA.md)")
    return rows


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, default=ROOT, help="checkout that holds the local data")
    args = parser.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"refusing to overwrite {args.out}")
    root = args.data_root

    table_bytes = (root / TABLE).read_bytes()
    table = by_condition(list(csv.DictReader(io.StringIO(table_bytes.decode("utf-8")))))
    with tarfile.open(root / ARCHIVE) as archive:
        matrix_bytes = archive.extractfile(MEMBER + "design_matrix_v10.csv").read()  # type: ignore[union-attr]
        protocol_bytes = archive.extractfile(MEMBER + "pipetting_protocol_v10.csv").read()  # type: ignore[union-attr]
    matrix = list(csv.DictReader(io.StringIO(matrix_bytes.decode("utf-8"))))
    protocol = list(csv.DictReader(io.StringIO(protocol_bytes.decode("utf-8"))))
    plate_bytes = (root / PLATE_MAP).read_bytes()
    plate = {row["condition"] for row in csv.DictReader(io.StringIO(plate_bytes.decode("utf-8"))) if row["role"] == "sample"}
    media = sorted(name for name in plate if name.startswith("MPOB_"))
    if plate != set(media) | {"ctrl_media", "MP"} or len(media) != 5:
        raise SystemExit(f"the 48-well plate map holds other sample conditions than expected: {sorted(plate)}")
    readme_bytes = (root / PLATE_README).read_bytes()
    rows = build_rows(table, matrix, protocol, media, {"table": sha256(table_bytes), "readme": sha256(readme_bytes)})

    args.out.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    with args.out.open("x", encoding="utf-8") as target:
        target.write(buffer.getvalue())
    print(f"{len(rows)} rows for {len({row['medium'] for row in rows})} media -> {args.out.name}")
    print(f"condition table {sha256(table_bytes)}\nmatrix member   {sha256(matrix_bytes)}\nprotocol member {sha256(protocol_bytes)}\nplate map       {sha256(plate_bytes)}\nplate README    {sha256(readme_bytes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
