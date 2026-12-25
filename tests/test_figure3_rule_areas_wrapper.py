"""The wrapper for Figure 3 with rule-drawn black areas (request of 2026-12-05).

``scripts/adhoc/render_figure3_rule_areas_micromolar_20261205.py`` runs the manuscript
session's rule-areas renderer with the µM axes and the print layout of the 4 December
wrapper. These tests cover what the script itself adds: the renderer's arguments, the
comparison of the distance grids with the 4 December grids, and the table of black areas.
The renderer is not in this repository, so the draw itself is not tested here.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "adhoc"))

import render_figure3_rule_areas_micromolar_20261205 as wrapper  # noqa: E402

PAIRS = [(i, j) for i in range(6) for j in range(i + 1, 6)]


def grids(folder: Path, name: str, *, kind: str, change: tuple[int, int] | None = None,
          leave_out: tuple[int, int] | None = None) -> Path:
    """A small grids file with 15 distance arrays, named as the old ('hull') or new ('allowed') renderer names them."""
    arrays: dict[str, Any] = {"grid_axis": np.linspace(0, 1, 5)}
    for i, j in PAIRS:
        if (i, j) == leave_out:
            continue
        distance: np.ndarray = np.arange(25, dtype=float).reshape(5, 5) * (i + 1) + j
        if (i, j) == change:
            distance[2, 3] = np.nextafter(distance[2, 3], np.inf)  # one value, one unit in the last place
        arrays[f"pair_{i}_{j}_distance"] = distance
        arrays[f"pair_{i}_{j}_inside_{kind}"] = np.ones((5, 5), dtype=bool)
    path = folder / name
    np.savez_compressed(path, **arrays)
    return path


def test_the_renderer_gets_the_pass_share(tmp_path: Path) -> None:
    arguments = wrapper.renderer_arguments(tmp_path / "r.py", tmp_path / "mga", tmp_path / "out", 0.05)
    assert arguments[-2:] == ["--min-pass-share", "0.05"]
    assert arguments[1:5] == ["--mga-root", str(tmp_path / "mga"), "--output-dir", str(tmp_path / "out")]


@pytest.mark.parametrize("share", [-0.01, 1.0, float("nan")])
def test_a_pass_share_outside_its_range_is_refused(tmp_path: Path, share: float) -> None:
    with pytest.raises(SystemExit, match="min-pass-share"):
        wrapper.renderer_arguments(tmp_path / "r.py", tmp_path / "mga", tmp_path / "out", share)


def test_equal_distance_grids_are_reported_equal(tmp_path: Path) -> None:
    new = grids(tmp_path, "new.npz", kind="allowed")
    old = grids(tmp_path, "old.npz", kind="hull")
    result = wrapper.compare_distances(new, old)
    assert result == {"pairs_compared": 15, "pairs_equal": 15, "pairs_differing": [], "grid_axis_equal": True}


def test_one_changed_value_is_found(tmp_path: Path) -> None:
    new = grids(tmp_path, "new.npz", kind="allowed", change=(1, 4))
    old = grids(tmp_path, "old.npz", kind="hull")
    result = wrapper.compare_distances(new, old)
    assert result["pairs_equal"] == 14 and result["pairs_differing"] == ["pair_1_4_distance"]


def test_a_missing_distance_grid_stops_the_comparison(tmp_path: Path) -> None:
    new = grids(tmp_path, "new.npz", kind="allowed", leave_out=(3, 4))
    old = grids(tmp_path, "old.npz", kind="hull")
    with pytest.raises(SystemExit, match="pair_3_4_distance"):
        wrapper.compare_distances(new, old)


def test_the_run_stops_when_a_distance_grid_differs(tmp_path: Path) -> None:
    new = grids(tmp_path, "new.npz", kind="allowed", change=(0, 1))
    old = grids(tmp_path, "old.npz", kind="hull")
    with pytest.raises(SystemExit, match="pair_0_1_distance"):
        wrapper.stop_unless_distances_equal(wrapper.compare_distances(new, old))
    wrapper.stop_unless_distances_equal(wrapper.compare_distances(old, old))


def panel(i: int, j: int, **values: Any) -> dict[str, Any]:
    """One panel of the renderer's grid checks, with no black area unless values say so."""
    names = ("Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ")
    return {"key": f"pair_{i}_{j}", "factor_row_y": names[i], "factor_column_x": names[j], "grid_nodes": 40401,
            "inside_allowed_nodes": 40401, "black_nodes": 0, "minimum_pass_share_on_grid": 0.4,
            "candidates_in_black_area": 0, "delivered_in_black_area": 0, "allowed_area_normalized": 1.0} | values


def test_the_black_area_table_gives_percent_of_the_panel() -> None:
    checks = {"panels": [panel(i, j) for i, j in PAIRS]}
    checks["panels"][7] = panel(1, 4, black_nodes=2474, inside_allowed_nodes=37927, candidates_in_black_area=2,
                                allowed_area_normalized=0.94251, minimum_pass_share_on_grid=0.0)
    table = wrapper.black_areas(checks)
    assert len(table["panels"]) == 15
    row = table["panels"]["pair_1_4"]
    assert row == {"panel": "(NH4)2SO4 / Methanol", "black_percent_of_panel": 5.749, "black_nodes": 2474,
                   "candidates_in_black_area": 2, "delivered_in_black_area": 0, "minimum_pass_share_on_grid": 0.0}
    assert table["panels_with_black"] == ["pair_1_4"]
    assert table["candidates_in_black_area_total"] == 2 and table["delivered_in_black_area_total"] == 0


def test_nodes_that_do_not_add_up_stop_the_table() -> None:
    checks = {"panels": [panel(i, j) for i, j in PAIRS]}
    checks["panels"][0] = panel(0, 1, black_nodes=201)  # inside_allowed_nodes still says all 40,401
    with pytest.raises(SystemExit, match="pair_0_1"):
        wrapper.black_areas(checks)


def test_another_renderer_is_refused(tmp_path: Path) -> None:
    other = tmp_path / "render.py"
    other.write_text("STEM = 'x'\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="SHA-256"):
        wrapper.render(other, tmp_path, tmp_path / "out", tmp_path / "ref.npz", min_pass_share=0.05)


def test_the_layout_functions_are_the_4_december_wrapper_s() -> None:
    import render_figure3_square_micromolar_20261204 as square

    assert wrapper.lay_out is square.lay_out and wrapper.to_micromolar is square.to_micromolar
    assert wrapper.INPUT_SHA256 is square.INPUT_SHA256
    assert wrapper.RENDERER_SHA256 != square.RENDERER_SHA256


def expected_and_run(**change: Any) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """A one-panel run, its gap checks, and expected values equal to it unless change says otherwise."""
    record = {"min_pass_share": 0.05, "versions": {"numpy": "2"}, "black_areas": {"panels": {"pair_1_4": {
        "panel": "(NH4)2SO4 / Methanol", "black_percent_of_panel": 5.749, "black_nodes": 2474,
        "candidates_in_black_area": 2, "delivered_in_black_area": 0, "minimum_pass_share_on_grid": 0.0}}}}
    gaps = {"panels": {"pair_1_4": [{"edge_touching": True}, {"edge_touching": False}, {"edge_touching": True}]}}
    want = {"panel": "(NH4)2SO4 / Methanol", "black_area_pct": 5.749, "black_nodes": 2474, "min_share": 0.0,
            "candidates_in_black": 2, "delivered_in_black": 0, "gaps": 3, "edge_touching_gaps": 2} | change
    return record, gaps, {"versions": {"numpy": "2.5"}, "thresholds": {"0.05": {"pair_1_4": want}}}


def test_a_run_equal_to_the_expected_values_has_no_differences() -> None:
    import compare_figure3_rule_areas_with_expected_20261205 as compare

    result = compare.differences(*expected_and_run())
    assert result["values_compared"] == 7 and result["values_differing"] == []


@pytest.mark.parametrize(("field", "value"), [("black_nodes", 2475), ("gaps", 4), ("edge_touching_gaps", 1),
                                               ("black_area_pct", 5.751), ("candidates_in_black", 0)])
def test_each_differing_value_is_named(field: str, value: float) -> None:
    import compare_figure3_rule_areas_with_expected_20261205 as compare

    result = compare.differences(*expected_and_run(**{field: value}))
    assert [(d["panel"], d["value"], d["expected"]) for d in result["values_differing"]] == [("pair_1_4", field, value)]


def test_a_pass_share_without_expected_values_stops() -> None:
    import compare_figure3_rule_areas_with_expected_20261205 as compare

    record, gaps, expected = expected_and_run()
    record["min_pass_share"] = 0.1
    with pytest.raises(SystemExit, match="0.1"):
        compare.differences(record, gaps, expected)


def test_a_missing_grid_axis_stops_with_a_message(tmp_path: Path) -> None:
    """#1954."""
    old = grids(tmp_path, "old.npz", kind="hull")
    with np.load(old) as arrays:
        kept = {name: arrays[name] for name in arrays.files if name != "grid_axis"}
    new = tmp_path / "new.npz"
    np.savez_compressed(new, **kept)
    with pytest.raises(SystemExit, match="grid_axis"):
        wrapper.compare_distances(new, old)


def test_the_run_stops_when_the_renderer_used_another_pass_share() -> None:
    """#1952: the record must name the share the renderer used, not only the one it was asked for."""
    provenance = {"rule_area": {"min_pass_share": 0.05}}
    assert wrapper.pass_share_used(provenance, 0.05) == 0.05
    with pytest.raises(SystemExit, match="0.05"):
        wrapper.pass_share_used(provenance, 0.0)
    with pytest.raises(SystemExit, match="rule_area"):
        wrapper.pass_share_used({}, 0.05)


def test_the_comparison_names_the_expected_fields_it_did_not_compare() -> None:
    """#1956: the expected file holds values a run does not write."""
    import compare_figure3_rule_areas_with_expected_20261205 as compare

    record, gaps, expected = expected_and_run(polygon_vertices=8, max_abs_share_difference_from_monte_carlo=0.0097)
    result = compare.differences(record, gaps, expected)
    assert result["values_compared"] == 7 and result["values_expected"] == 9
    assert result["expected_fields_not_compared"] == ["max_abs_share_difference_from_monte_carlo", "polygon_vertices"]


def test_the_lowest_share_is_compared_to_the_precision_it_is_given_at() -> None:
    """#1956: expected to 5 decimals, so a difference of 0.00002 is a difference."""
    import compare_figure3_rule_areas_with_expected_20261205 as compare

    record, gaps, expected = expected_and_run(min_share=0.04932)
    record["black_areas"]["panels"]["pair_1_4"]["minimum_pass_share_on_grid"] = 0.049321627
    assert compare.differences(record, gaps, expected)["values_differing"] == []
    record["black_areas"]["panels"]["pair_1_4"]["minimum_pass_share_on_grid"] = 0.04934
    assert [d["value"] for d in compare.differences(record, gaps, expected)["values_differing"]] == ["min_share"]


def test_an_expected_panel_without_a_field_stops_with_a_message() -> None:
    """#1956."""
    import compare_figure3_rule_areas_with_expected_20261205 as compare

    record, gaps, expected = expected_and_run()
    del expected["thresholds"]["0.05"]["pair_1_4"]["gaps"]
    with pytest.raises(SystemExit, match="pair_1_4.*gaps"):
        compare.differences(record, gaps, expected)


def test_the_reference_is_checked_before_the_draw(tmp_path: Path) -> None:
    """#1957: a missing, incomplete or self-referring reference stops the run before anything is drawn."""
    out = tmp_path / "out"
    out.mkdir()
    wrapper.check_reference(grids(tmp_path, "old.npz", kind="hull"), out)
    with pytest.raises(SystemExit, match="not a file"):
        wrapper.check_reference(tmp_path / "absent.npz", out)
    with pytest.raises(SystemExit, match="pair_2_3_distance"):
        wrapper.check_reference(grids(tmp_path, "short.npz", kind="hull", leave_out=(2, 3)), out)
    with pytest.raises(SystemExit, match="output folder"):
        wrapper.check_reference(grids(out, "sampling_gap_grids.npz", kind="allowed"), out)


def test_a_check_that_fails_after_the_draw_is_recorded_in_the_folder(tmp_path: Path) -> None:
    """#1957."""
    with wrapper.failures_recorded_in(tmp_path):
        pass
    assert not (tmp_path / wrapper.FAILED_NAME).exists()
    with pytest.raises(SystemExit, match="grids differ"), wrapper.failures_recorded_in(tmp_path):
        raise SystemExit("the distance grids differ from the reference run")
    assert "the distance grids differ" in (tmp_path / wrapper.FAILED_NAME).read_text(encoding="utf-8")


def test_a_delivered_condition_in_a_black_area_stops_the_run() -> None:
    """#1957."""
    checks = {"panels": [panel(i, j) for i, j in PAIRS]}
    wrapper.stop_if_delivered_in_black(wrapper.black_areas(checks))
    checks["panels"][14] = panel(3, 4, black_nodes=5079, inside_allowed_nodes=35322, delivered_in_black_area=1)
    with pytest.raises(SystemExit, match="pair_3_4"):
        wrapper.stop_if_delivered_in_black(wrapper.black_areas(checks))


def test_the_record_says_which_gap_outlines_the_floor_widened() -> None:
    """#1958: the checks file holds the renderer's own widths, not the drawn ones."""
    widths = wrapper.gap_outline_widths({"interior_linewidth_pt": 0.25, "edge_linewidth_pt": 0.8}, stroke_floor=0.57)
    assert widths["recorded_by_the_renderer_pt"] == {"interior": 0.25, "edge_touching": 0.8}
    assert widths["drawn_pt"] == {"interior": 0.57, "edge_touching": 0.8}
    assert widths["widened_to_the_stroke_floor"] == ["interior"]


def test_a_changed_or_missing_tracked_input_is_named(tmp_path: Path) -> None:
    """#1959: the renderer imports one tracked script and reads one tracked record; both are pinned too."""
    assert set(wrapper.ALL_INPUT_SHA256) == set(wrapper.INPUT_SHA256) | {
        "scripts/regenerate_v10_scatterplot_matrix.py", "provenance/v10_delivered_source.json"}
    assert wrapper.changed_inputs(tmp_path) == sorted(wrapper.ALL_INPUT_SHA256)  # nothing is there
    present = tmp_path / "checkout"
    for name in wrapper.TRACKED_INPUT_SHA256:
        (present / name).parent.mkdir(parents=True, exist_ok=True)
        (present / name).write_bytes(b"another file")
    assert wrapper.changed_inputs(present) == sorted(wrapper.ALL_INPUT_SHA256)  # present, but not the pinned bytes
