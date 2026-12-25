"""What the round-2 layout shows about how it was randomised: across plates, and within each plate."""

from __future__ import annotations

import pytest

from scripts.adhoc import describe_round2_layout_restriction_20261211 as layout


def rows(assignments: dict[int, dict[str, str]]) -> list[tuple[int, str, str]]:
    """(plate, well, condition) rows from {plate: {well: condition}}."""
    return [(plate, well, condition) for plate, wells in assignments.items() for well, condition in wells.items()]


def test_conditions_kept_whole_on_one_plate_are_counted() -> None:
    data = rows({1: {"A1": "c1", "C5": "c1", "A3": "c2", "H9": "c2"},
                 2: {"A1": "c3", "D4": "c3", "B2": "c2"}})
    summary = layout.summarise(data, permutations=10, seed=1, design=r"^c\d+$")
    assert summary["conditions"] == 3
    assert summary["conditions_on_one_plate"] == 2
    assert summary["conditions_split_across_plates"] == ["c2"]
    assert summary["conditions_per_plate"] == {"1": 2, "2": 2}


def test_wells_that_are_not_designed_media_are_left_out_and_reported_per_plate() -> None:
    data = rows({1: {"A1": "ctrl_media", "A2": "Nd_15uM", "A5": "MPOB_001", "H9": "MPOB_001"},
                 2: {"A1": "ctrl_media", "D4": "ctrl_media", "D5": "Nd_15uM", "D6": "Nd_15uM"}})
    summary = layout.summarise(data, permutations=10, seed=1)
    assert summary["conditions"] == 1
    assert summary["conditions_split_across_plates"] == []
    assert summary["other_wells_per_plate"] == {"1": {"Nd_15uM": 1, "ctrl_media": 1},
                                                "2": {"Nd_15uM": 2, "ctrl_media": 2}}
    # The two neighbouring Nd_15uM wells on plate 2 are not designed media, so they do not count.
    assert summary["within_plate"]["neighbouring_replicate_pairs"] == 0


def test_adjacent_replicates_are_counted_as_neighbouring_pairs() -> None:
    # c1 fills a 2 x 2 block: all 6 pairs touch (4 sides, 2 diagonals). c2 is spread out: none touch.
    data = rows({1: {"A1": "c1", "A2": "c1", "B1": "c1", "B2": "c1",
                     "A10": "c2", "D12": "c2", "H1": "c2", "H8": "c2"}})
    summary = layout.summarise(data, permutations=200, seed=7, design=r"^c\d+$")
    assert summary["within_plate"]["neighbouring_replicate_pairs"] == 6
    assert summary["within_plate"]["per_plate"]["1"]["neighbouring_replicate_pairs"] == 6


def test_the_shuffle_keeps_fixed_wells_in_place_and_moves_the_rest_over_every_free_well() -> None:
    data = rows({1: {"B1": "Nd_15uM", "B2": "Nd_15uM", "A1": "c1", "A2": "c1", "C3": "c2", "D9": "c2"},
                 2: {"B1": "Nd_15uM", "E1": "c3", "H12": "c3"}})
    generator = layout.random_generator(3)
    moved = False
    for _ in range(20):
        shuffled = layout.shuffle_within_plates(data, generator, fixed=r"^Nd_")
        for plate in (1, 2):
            before = [(w, c) for p, w, c in data if p == plate]
            after = [(w, c) for p, w, c in shuffled if p == plate]
            # every label is still on its plate, and the standards have not moved
            assert sorted(c for _, c in before) == sorted(c for _, c in after)
            assert {(w, c) for w, c in before if c.startswith("Nd_")} == {(w, c) for w, c in after if c.startswith("Nd_")}
            # no other label lands on a standard's well
            fixed = {w for w, c in before if c.startswith("Nd_")}
            assert all(c.startswith("Nd_") for w, c in after if w in fixed)
            # wells that are empty in the layout take part, so labels can move into them
            moved |= any(w not in {x for x, _ in before} for w, _ in after)
    assert moved


def test_zero_padded_well_names_lose_no_label_in_the_shuffle() -> None:
    data = rows({1: {"B01": "Nd_15uM", "A01": "c1", "A02": "c1", "C03": "c2", "D09": "c2"}})
    shuffled = layout.shuffle_within_plates(data, layout.random_generator(5), fixed=r"^Nd_")
    assert sorted(c for _, _, c in shuffled) == sorted(c for _, _, c in data)
    standards = [(w, c) for _, w, c in shuffled if c.startswith("Nd_")]
    assert [layout.position(w) for w, _ in standards] == [layout.position("B1")]


def test_fixed_wells_are_reported_with_whether_every_plate_has_them_in_the_same_place() -> None:
    same = rows({1: {"B1": "Nd_15uM", "B2": "Nd_7.5uM", "A1": "MPOB_001"}, 2: {"B1": "Nd_15uM", "B2": "Nd_7.5uM"}})
    moved = rows({1: {"B1": "Nd_15uM", "A1": "MPOB_001"}, 2: {"B3": "Nd_15uM"}})
    first = layout.summarise(same, permutations=10, seed=1)
    assert first["fixed_wells"] == {"Nd_15uM": ["B1"], "Nd_7.5uM": ["B2"]}
    assert first["fixed_wells_same_on_every_plate"] is True
    assert layout.summarise(moved, permutations=10, seed=1)["fixed_wells_same_on_every_plate"] is False


def test_the_same_seed_gives_the_same_reference_distribution() -> None:
    data = rows({1: {"A1": "c1", "A2": "c1", "B5": "c2", "G9": "c2", "C3": "c3", "F11": "c3"}})
    first = layout.summarise(data, permutations=300, seed=11, design=r"^c\d+$")
    second = layout.summarise(data, permutations=300, seed=11, design=r"^c\d+$")
    assert first["within_plate"] == second["within_plate"]
    assert 0.0 <= first["within_plate"]["share_of_shuffles_with_at_least_as_many"] <= 1.0


def test_condition_numbers_are_compared_across_plates() -> None:
    data = rows({1: {"A1": "MPOB_001", "A5": "MPOB_002"}, 2: {"A1": "MPOB_003", "A5": "MPOB_004"}})
    summary = layout.summarise(data, permutations=10, seed=1)
    assert summary["condition_number_range_per_plate"] == {"1": [1, 2], "2": [3, 4]}
    assert summary["plate_ranges_overlap"] is False


def test_the_reference_distribution_matches_a_case_worked_by_hand() -> None:
    # Every well but A1, A2 and H12 holds a fixed standard. c1's two wells go to two of those three
    # wells, so a shuffle puts them side by side (A1-A2) in one arrangement of three: 1 pair, else 0.
    free = {"A1", "A2", "H12"}
    wells = {f"{r}{c}": "Nd_15uM" for r in "ABCDEFGH" for c in range(1, 13) if f"{r}{c}" not in free}
    data = rows({1: {**wells, "A1": "c1", "A2": "c1"}})
    within = layout.summarise(data, permutations=3000, seed=4, design=r"^c\d+$")["within_plate"]
    assert within["neighbouring_replicate_pairs"] == 1
    assert (within["shuffle_min"], within["shuffle_max"]) == (0, 1)
    assert abs(within["shuffle_mean"] - 1 / 3) < 0.03
    assert abs(within["share_of_shuffles_with_at_least_as_many"] - 1 / 3) < 0.03
    assert within["share_of_shuffles_with_at_most_as_many"] == 1.0  # ties count on both sides
    assert within["per_plate"]["1"] == {k: v for k, v in within.items() if k not in ("per_plate", "shuffles", "seed")}


def test_different_seeds_give_different_shuffles() -> None:
    data = rows({1: {f"A{c}": f"c{c}" for c in range(1, 13)}})
    first = layout.shuffle_within_plates(data, layout.random_generator(1))
    again = layout.shuffle_within_plates(data, layout.random_generator(1))
    other = layout.shuffle_within_plates(data, layout.random_generator(2))
    assert sorted(first) == sorted(again)
    assert sorted(first) != sorted(other)


def test_fixed_wells_are_compared_by_position_not_spelling() -> None:
    data = rows({1: {"B01": "Nd_15uM", "A1": "MPOB_001"}, 2: {"B1": "Nd_15uM", "A1": "MPOB_002"}})
    summary = layout.summarise(data, permutations=5, seed=1)
    assert summary["fixed_wells"] == {"Nd_15uM": ["B1"]}
    assert summary["fixed_wells_same_on_every_plate"] is True


def test_a_medium_split_across_plates_counts_in_the_number_range_of_each() -> None:
    data = rows({1: {"A1": "MPOB_001", "A5": "MPOB_005"}, 2: {"A1": "MPOB_005", "A5": "MPOB_009"}})
    summary = layout.summarise(data, permutations=5, seed=1)
    assert summary["condition_number_range_per_plate"] == {"1": [1, 5], "2": [5, 9]}
    assert summary["plate_ranges_overlap"] is True
    assert summary["conditions_split_across_plates"] == ["MPOB_005"]


@pytest.mark.parametrize("bad", [
    rows({1: {"A1": "c1", "A01": "c1"}}),   # one well listed twice
    rows({1: {"I1": "c1"}}),                # not a 96-well position
    rows({1: {"A1": ""}}),                  # a listed well with no label
])
def test_a_layout_that_cannot_be_read_as_one_label_per_well_is_refused(bad: list[tuple[int, str, str]]) -> None:
    with pytest.raises(ValueError):
        layout.summarise(bad, permutations=0, seed=1, design=r"^c\d+$")


def test_a_negative_number_of_shuffles_is_refused() -> None:
    with pytest.raises(ValueError):
        layout.summarise(rows({1: {"A1": "c1"}}), permutations=-1, seed=1, design=r"^c\d+$")


def test_reading_a_layout_with_a_missing_label_fails(tmp_path) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["Plate", "Well", "Condition_ID"])
    sheet.append([1, "A1", "MPOB_001"])
    sheet.append([1, "A2", None])
    path = tmp_path / "layout.xlsx"
    workbook.save(path)
    with pytest.raises(ValueError, match="row 3"):
        layout.read_layout(path)
