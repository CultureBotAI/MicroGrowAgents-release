"""The recipe-table helper and erratum E12 state the same recipe, and the helper's cells say what they rest on (#2033, #2052, #2053).

The recipe page and the bench data are outside the repository, so the inputs here are small tables
built in the test. The erratum is read from docs/DESIGN_LINEAGE_ERRATA.md.
"""

from __future__ import annotations

from pathlib import Path
import re

import pytest

from scripts.adhoc import build_recipe_table_sources_20261208 as helper
from scripts.adhoc import check_round2_delivered_levels_against_matrix_20261208 as check

ERRATA = Path(__file__).resolve().parents[1] / "docs" / "DESIGN_LINEAGE_ERRATA.md"
PLAIN = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
HASHES = {"table": "t" * 64, "readme": "r" * 64}


def plain(name: str) -> str:
    return name.translate(PLAIN).replace("·", ".").strip()


def in_mm(text: str) -> float:
    value, unit = re.fullmatch(r"([\d.]+) (mM|µM)", text.strip()).groups()  # type: ignore[union-attr]
    return float(value) / (1000 if unit == "µM" else 1)


def erratum() -> str:
    """Erratum E12 alone: from its heading to the next heading of the same or a higher level."""
    text = ERRATA.read_text(encoding="utf-8")
    start = text.index("### E12.")
    body = start + len("### E12.")
    following = re.search(r"^#{2,3} ", text[body:], flags=re.MULTILINE)
    assert following is not None
    return text[start:body + following.start()]


def test_the_erratum_and_the_helper_give_the_same_recipe_levels() -> None:
    published = {component: float(value) for component, value, _, _ in helper.PUBLISHED}
    compared = set()
    for line in erratum().splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) == 4 and re.match(r"[\d.]+ (mM|µM) \(", cells[2]):
            assert in_mm(cells[2].split(" (")[0]) == pytest.approx(published[plain(cells[0])], rel=1e-9), cells[0]
            compared.add(plain(cells[0]))
    also = re.search(r"also lists (.+?)\. Phosphate", erratum().replace("\n", " ")).group(1)  # type: ignore[union-attr]
    items = [re.fullmatch(r"(.+) \(([\d.]+ (?:mM|µM))\)", item.strip()) for item in re.split(r", | and ", also)]
    for item in items:
        assert item is not None
        assert in_mm(item.group(2)) == pytest.approx(published[plain(item.group(1))], rel=1e-9), item.group(1)
        compared.add(plain(item.group(1)))
    # every level of the recipe page that the helper holds is stated in the erratum, except the phosphate sum
    assert compared == set(published) - {"total phosphate"}


@pytest.mark.parametrize(("table", "design", "scale", "same"), [
    ("0.000917117", "0.0009171168357", 1, True),     # the table prints fewer digits
    ("0.000917117", "0.0009171268357", 1, False),
    ("0.001", "1.0", 1000, True),                    # the protocol gives CoCl2 in µM
    ("0.001", "1000.0", 1_000_000, True),            # and PQQ in nM
    ("25", "25.0", 1, True),
    ("25", "26.0", 1, False),
    ("25", "25.4", 1, False),                        # a level printed as a whole number is not half a unit wide
    ("0.1235", "0.12345", 1, True),                  # a half-way value rounded up
    ("0.1234", "0.12345", 1, True),                  # or to even
    ("0.13", "0.125", 1, False),                     # printed too coarsely to establish agreement: refused
    ("6.78E-05", "6.783294240012764e-05", 1, True),  # one delivered level is printed in scientific notation
    ("6.78E-05", "6.793294240012764e-05", 1, False),
    ("0", "0.0", 1, True),
    ("0", "0.0004", 1, False),
])
def test_a_delivered_level_agrees_only_within_its_printed_digits_and_a_tenth_of_a_percent(
    table: str, design: str, scale: int, same: bool
) -> None:
    assert helper.close(table, design, scale) is same


def test_the_69_condition_check_runs_the_helpers_comparison_and_reads_the_helpers_files() -> None:
    assert check.close is helper.close
    assert (check.TABLE, check.ARCHIVE) == (helper.TABLE, helper.ARCHIVE)


def inputs() -> tuple[dict[str, dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    levels = {"Phosphates": "6.06", "NH4SO4": "9.81", "CoCl2": "0.000917", "Succinate": "18.65", "Methanol": "66.29", "PQQ": "0.000118"}
    control = {"Phosphates": "25", "NH4SO4": "50", "CoCl2": "0.001", "Succinate": "15", "Methanol": "125", "PQQ": "0.001"}
    table = {"MPOB_001": levels, "ctrl_media": control}
    matrix = [{"Total_Phosphate": "6.0600001", "(NH4)2SO4": "9.8100001", "CoCl2": "0.00091700001", "Succinate": "18.6500001",
               "Methanol": "66.2900001", "PQQ": "0.00011800001"}]
    protocol = [{"Type": "ctrl_media", "Total_Phosphate_mM": "25.0", "(NH4)2SO4_mM": "50.0", "CoCl2_uM": "1.0",
                 "Succinate_mM": "15.0", "Methanol_mM": "125.0", "PQQ_nM": "1000.0"},
                {"Type": "experimental", "Total_Phosphate_mM": "6.06", "(NH4)2SO4_mM": "9.81", "CoCl2_uM": "0.917",
                 "Succinate_mM": "18.65", "Methanol_mM": "66.29", "PQQ_nM": "118.0"}]
    return table, matrix, protocol


def cells() -> dict[tuple[str, str], dict[str, str]]:
    table, matrix, protocol = inputs()
    return {(row["medium"], row["component"]): row for row in helper.build_rows(table, matrix, protocol, ["MPOB_001"], HASHES)}


def test_each_cell_says_what_it_rests_on() -> None:
    cell = cells()
    assert cell[("MPOB_001", "methanol")]["value"] == "66.29"
    assert "row 1 of the matrix" in cell[("MPOB_001", "methanol")]["note"]
    assert cell[("MP_plus (ctrl_media)", "PQQ")]["value"] == "0.001"
    # citrate is not named in the operator's answer: it is in the recipe's trace-metal stock
    assert "trace-metal stock" in cell[("MPOB_001", "sodium citrate")]["note"]
    assert "not named in the answer" in cell[("MPOB_001", "sodium citrate")]["note"]
    # cobalt is a designed factor and is also in the recipe's trace-metal stock; the operator says the base held none
    assert helper.SECTION_0H in cell[("MPOB_001", "CoCl2")]["note"]
    assert "MP_MEDIUM_COMPARISON_REPORT.md" not in cell[("MPOB_001", "CoCl2")]["note"]
    assert ("MPOB_001", "CoCl2.6H2O") not in cell
    assert cell[("published MP", "carbon source")]["basis"] == "not on record"
    assert cell[("MPOB_001", "CaCl2.2H2O")]["value"] == "0"
    # the 48-well media's base is on record since 2026-12-11 (answer 6), no longer an inference
    assert cell[("MPOB_001", "CaCl2.2H2O")]["source"] == helper.ANSWER_1211
    assert "answer 6" in cell[("MPOB_001", "CaCl2.2H2O")]["note"]
    assert all("had the same base is an inference" not in row["note"] for row in cell.values())
    assert "answer 6" in cell[("MPOB_001", "PIPES")]["note"]
    # that the recipe page is the recipe the answer meant is still an inference from its heading (E12)
    for medium in ("MPOB_001", "MP_plus (ctrl_media)"):
        assert "inference from its heading" in cell[(medium, "PIPES")]["note"], medium


def test_the_mp_wells_of_the_48_well_plate_carry_only_what_the_operator_answered() -> None:
    cell = cells()
    answered = {"methanol": ("50", "mM", helper.ANSWER_METHANOL),
                "CaCl2.2H2O": ("0", "mM", helper.ANSWER_1211),
                "CoCl2.6H2O": ("0.002", "mM", helper.RECIPE),  # the recipe page's level, by answer 7 (#2086)
                # the reply of 2026-12-16 and the table sent with it (#2269)
                helper.MP_WELLS_OTHER_CARBON: ("0", "mM", helper.ANSWER_1216),
                "(NH4)2SO4": ("8", "mM", helper.ANSWER_1216),
                "PQQ": ("0", "mM", helper.ANSWER_1216)}
    assert all(("MP wells of the 48-well plate", component) in cell for component in answered)
    cobalt = cell[("MP wells of the 48-well plate", "CoCl2.6H2O")]
    assert cobalt["source_sha256"] == helper.RECIPE_SHA256 and "answer 7" in cobalt["note"]
    assert cobalt["value"] == next(value for name, value, _, _ in helper.PUBLISHED if name == "CoCl2.6H2O")
    # the clause about the published recipe is for components the recipe page lists (#2086)
    for component in (helper.MP_WELLS_OTHER_CARBON, "lanthanide", "PQQ", "thiamin", "biotin"):
        assert "not filled from the published recipe" not in cell[("MP wells of the 48-well plate", component)]["note"]
    # since 2026-12-22 the rest of the medium follows the page, so no cell of it says that any more
    assert all("not filled from the published recipe" not in row["note"]
               for (medium, _), row in cell.items() if medium == "MP wells of the 48-well plate")
    for (medium, component), row in cell.items():
        if medium != "MP wells of the 48-well plate":
            continue
        if component in answered:
            assert (row["value"], row["unit"], row["source"]) == answered[component], component
        elif component in helper.BASE_BY_REFERENCE or component in helper.PHOSPHATE_BY_REFERENCE:
            continue  # the page's levels, by the answer of 2026-12-22; their own tests below
        else:
            assert row["value"] == "" and row["basis"] == "not on record", component
    assert "answer 7" in cell[("MP wells of the 48-well plate", "CaCl2.2H2O")]["note"]
    # "as published" is the record's reading of the answer, not the operator's statement (#2068)
    assert "read as the recipe page's 2 µM" in cell[("MP wells of the 48-well plate", "CoCl2.6H2O")]["note"]
    # methanol was their only carbon source, by the operator's answer of 2026-12-16 (#2269); the cell is still
    # named for what was open
    assert ("MP wells of the 48-well plate", "carbon source") not in cell
    other = cell[("MP wells of the 48-well plate", "carbon source other than methanol")]
    assert other["basis"] == "operator's answer" and "only carbon source" in other["note"]
    assert "2026-12-16" in other["source"] and "not answered" not in other["note"]
    # values read from the table carry that basis, and say that the table states no units
    # and that their row is not confirmed: the same row's phosphate value is disputed (#2269)
    # the row's one disputed value was withdrawn as a typo on 2026-12-22, so the row is no longer
    # carried as unconfirmed; both values still agree with the recipe page (#2030)
    for component in ("(NH4)2SO4", "PQQ"):
        row = cell[("MP wells of the 48-well plate", component)]
        assert row["basis"] == "operator's table" and "no units" in row["note"], component
        assert "typo" in row["note"] and "agrees with the recipe page" in row["note"], component
        assert "not confirmed" not in row["basis"] and "item 7" not in row["note"], component


def test_the_mp_wells_phosphate_is_the_recipes_level_by_the_answer_of_2026_12_22() -> None:
    """The operator answered 3.33 mM and called the table's 30 a typo (2026-12-22, #2030).

    Until that answer the cell was empty, because the only two records of it disagreed
    ninefold. The answer settles it at the recipe page's total, so the cell carries the
    page's level and names both the answer and the withdrawn value.
    """
    cell = cells()
    row = cell[("MP wells of the 48-well plate", "total phosphate")]
    published = next(value for name, value, _, _ in helper.PUBLISHED if name == "total phosphate")
    assert (row["value"], row["unit"]) == (published, "mM")
    assert row["basis"] == "published recipe's level, applied by the operator's answer"
    assert row["source"] == helper.RECIPE and row["source_sha256"] == helper.RECIPE_SHA256
    assert "3.33" in row["note"] and "typo" in row["note"] and helper.ANSWER_1222 in row["note"]
    # the two salts the page lists are at its levels too, by the same answer, and each says so:
    # the answer gave a phosphate total, so these cells are not covered by "the rest of the medium"
    for salt in ("K2HPO4.3H2O", "NaH2PO4.H2O"):
        salt_row = cell[("MP wells of the 48-well plate", salt)]
        assert salt_row["value"] == next(v for name, v, _, _ in helper.PUBLISHED if name == salt), salt
        assert salt_row["source_sha256"] == helper.RECIPE_SHA256, salt
        assert "3.33" in salt_row["note"] and "typo" in salt_row["note"], salt
        assert "one of the two" in salt_row["note"], salt
        assert "rest of these wells" not in salt_row["note"], salt
    assert helper.ANSWER_1216 in helper.TRACKED_ANSWERS and helper.ANSWER_1222 in helper.TRACKED_ANSWERS


def test_the_rest_of_the_mp_wells_medium_follows_the_recipe_page_by_that_answer() -> None:
    """"The rest of the medium was the same as the published recipe" (2026-12-22, #2030).

    It answers the second part of item 2, open since 2026-12-02. Every component the page
    lists is filled at the page's level, with the exceptions already on record: no CaCl2,
    and cobalt read as the page's 2 µM by the answer of 2026-12-11.
    """
    cell = cells()
    page = {name: value for name, value, _, _ in helper.PUBLISHED}
    for component in helper.BASE_BY_REFERENCE:
        row = cell[("MP wells of the 48-well plate", component)]
        assert (row["value"], row["unit"]) == (page[component], "mM"), component
        assert row["basis"] == "published recipe's level, applied by the operator's answer", component
        assert row["source"] == helper.RECIPE and row["source_sha256"] == helper.RECIPE_SHA256, component
        assert helper.ANSWER_1222 in row["note"], component
    assert cell[("MP wells of the 48-well plate", "CaCl2.2H2O")]["value"] == "0"
    # a component the page does not list cannot be filled by reference to it
    for component in ("lanthanide", *helper.VITAMINS):
        row = cell[("MP wells of the 48-well plate", component)]
        assert row["value"] == "" and row["basis"].startswith("not on record"), component


def test_the_hash_in_a_row_is_the_hash_of_the_file_the_row_names() -> None:
    known = {helper.RECIPE: helper.RECIPE_SHA256, helper.TABLE: HASHES["table"], helper.PLATE_README: HASHES["readme"]}
    for row in cells().values():
        if row["source_sha256"]:
            assert known[row["source"]] == row["source_sha256"], (row["medium"], row["component"])
        else:
            assert row["source"] in helper.TRACKED_ANSWERS, (row["medium"], row["component"])
    by_reference = cells()[("MPOB_001", "PIPES")]
    assert by_reference["source"] == helper.RECIPE
    assert helper.ANSWER in by_reference["note"]


def test_every_medium_has_a_row_for_every_component_and_a_missing_record_says_so() -> None:
    cell = cells()
    media = {medium for medium, _ in cell}
    assert media == {"published MP", "MP wells of the 48-well plate", "MP_plus (ctrl_media)", "MPOB_001"}
    for medium in media:
        names = {component for m, component in cell if m == medium}
        for wanted in ("PIPES", "MgCl2.6H2O", "CaCl2.2H2O", "sodium citrate", "FeSO4.7H2O", "lanthanide", "thiamin", "biotin", "PQQ"):
            assert wanted in names, (medium, wanted)
        assert names & {"carbon source", "succinate", helper.MP_WELLS_OTHER_CARBON}, medium
    # every cell of the MP wells that neither an answer nor the recipe page covers (#2269, #2030)
    by_reference = set(helper.BASE_BY_REFERENCE) | set(helper.PHOSPHATE_BY_REFERENCE)
    mp_wells = [row for (medium, c), row in cell.items() if medium == "MP wells of the 48-well plate"
                and c not in helper.MP_WELLS and c not in by_reference]
    assert len(mp_wells) >= 3  # lanthanide and the two vitamins: the page lists none of them
    assert all(row["value"] == "" and row["basis"] == "not on record" for row in mp_wells)
    assert set(helper.MP_WELLS) == {"methanol", "CaCl2.2H2O", "CoCl2.6H2O", helper.MP_WELLS_OTHER_CARBON,
                                    "(NH4)2SO4", "PQQ"}
    assert helper.PHOSPHATE_BY_REFERENCE == ["K2HPO4.3H2O", "NaH2PO4.H2O", "total phosphate"]
    assert all(row["value"] == "" and row["basis"].startswith("not on record") for (_, c), row in cell.items() if c in ("thiamin", "biotin"))
    assert all(row["basis"] for row in cell.values())
    # the rule a reader of the table relies on: a cell without a value says "not on record", every time (#2270)
    # (twelve cells of the MP wells stopped being empty on 2026-12-22, so the floor here is lower than it was)
    empty = [row for row in cell.values() if row["value"] == ""]
    assert len(empty) >= 10 and all(row["basis"].startswith("not on record") for row in empty)
    assert all(not row["basis"].startswith("not on record") for row in cell.values() if row["value"] != "")


def test_a_delivered_level_that_differs_from_the_design_is_refused() -> None:
    table, matrix, protocol = inputs()
    matrix[0]["Methanol"] = "150.0"
    with pytest.raises(SystemExit, match="MPOB_001: the delivered table and the design disagree"):
        helper.build_rows(table, matrix, protocol, ["MPOB_001"], HASHES)


def test_a_medium_with_no_matrix_row_is_refused() -> None:
    table, matrix, protocol = inputs()
    table["MPOB_000"] = table["MPOB_002"] = table["MPOB_001"]
    for medium in ("MPOB_000", "MPOB_002"):
        with pytest.raises(SystemExit, match=f"{medium}: the matrix has no row"):
            helper.build_rows(table, matrix, protocol, [medium], HASHES)


def test_only_rows_typed_as_the_control_are_compared_with_the_control_and_none_is_refused() -> None:
    table, matrix, protocol = inputs()
    assert helper.build_rows(table, matrix, protocol, [], HASHES)  # the experimental protocol row is not taken for a control
    with pytest.raises(SystemExit, match="no ctrl_media row"):
        helper.build_rows(table, matrix, protocol[1:], [], HASHES)


def test_a_condition_listed_twice_is_refused() -> None:
    rows = [{"condition": "MPOB_001", "PQQ": "1"}, {"condition": "MPOB_001", "PQQ": "2"}]
    with pytest.raises(SystemExit, match="MPOB_001 is listed more than once"):
        helper.by_condition(rows)
    assert helper.by_condition(rows[:1]) == {"MPOB_001": rows[0]}
