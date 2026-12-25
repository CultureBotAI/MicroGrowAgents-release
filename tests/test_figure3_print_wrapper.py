"""Figure 3's print changes: text and stroke floors and the plate palette (review of 2026-12-04).

``scripts/adhoc/render_figure3_square_micromolar_20261204.py`` runs the manuscript session's
renderer, which needs untracked inputs, so these tests build a small real figure with the
producer's plate colours, small text and thin lines, and check what ``for_print`` does to it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402
from matplotlib.colors import to_hex, to_rgba  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "adhoc"))

import render_figure3_square_micromolar_20261204 as wrapper  # noqa: E402


def small_figure(colours: tuple[str, ...] = wrapper.PLATE_COLORS) -> Figure:
    """Two panels: overlapping translucent histograms per plate, and a thin line, all in small text."""
    figure, (left, right) = plt.subplots(1, 2, figsize=(3, 1.5))
    for index, colour in enumerate(colours):
        left.hist([index, index + 1, index + 1], bins=[0, 1, 2, 3, 4, 5], alpha=0.6, color=colour,
                  edgecolor="white", linewidth=0.22, label=f"Plate {index + 1}")
    left.set_ylabel("Count", fontsize=5)
    left.tick_params(labelsize=4.3)
    right.plot([0, 1], [0, 1], linewidth=0.25)
    right.set_title("A / B", fontsize=4.65)
    figure.legend(*left.get_legend_handles_labels(), fontsize=5.5)
    return figure


def bar_heights(axis: Axes) -> list[float]:
    return [patch.get_height() for patch in axis.patches if isinstance(patch, Rectangle)]


def test_text_and_strokes_reach_the_floors_and_the_plates_take_the_palette() -> None:
    figure = small_figure()
    heights = bar_heights(figure.axes[0])
    counts = wrapper.for_print(figure)
    figure.canvas.draw()
    left, right = figure.axes
    assert counts["plate_patches"] > 0 and counts["strokes"] > 0 and counts["texts"] > 0
    assert min(label.get_fontsize() for label in left.get_xticklabels()) >= wrapper.TEXT_FLOOR_PT
    assert left.yaxis.label.get_fontsize() >= wrapper.TEXT_FLOOR_PT
    assert right.title.get_fontsize() >= wrapper.TEXT_FLOOR_PT
    assert right.lines[0].get_linewidth() >= wrapper.STROKE_FLOOR_PT
    faces = {to_hex(to_rgba(p.get_facecolor())[:3]) for p in left.patches}
    assert faces == {c.lower() for c in wrapper.PLATE_PALETTE}
    assert {round(to_rgba(p.get_facecolor())[3], 6) for p in left.patches} == {0.6}  # alpha kept
    assert bar_heights(left) == heights
    legend_faces = {to_hex(to_rgba(h.get_facecolor())[:3]) for h in figure.legends[0].legend_handles
                    if isinstance(h, Patch)}
    assert legend_faces == {c.lower() for c in wrapper.PLATE_PALETTE}
    plt.close(figure)


def test_a_second_pass_is_refused_so_the_hook_must_run_it_once() -> None:
    """After one pass no producer colour is left; the save hook therefore calls it on the first save only."""
    figure = small_figure()
    wrapper.for_print(figure)
    with pytest.raises(SystemExit, match="no plate-coloured bar"):
        wrapper.for_print(figure)
    plt.close(figure)


def test_a_figure_without_the_producer_colours_is_refused() -> None:
    figure = small_figure(colours=("#000000",))
    with pytest.raises(SystemExit, match="no plate-coloured bar"):
        wrapper.for_print(figure)
    plt.close(figure)


@pytest.mark.parametrize(("value", "label"), [(0.0, "0"), (0.025, "25"), (0.0049, "4.9"), (0.1, "100")])
def test_millimolar_ticks_print_in_micromolar(value: float, label: str) -> None:
    assert wrapper.micromolar_label(value) == label


def grid_figure(size: int = 3) -> Figure:
    """A small pair grid like the renderer's: histograms on the diagonal, titled panels above it, two legends."""
    figure, axes = plt.subplots(size, size, figsize=(4.5, 4.5))
    figure.subplots_adjust(top=0.72, wspace=0.6, hspace=0.8)
    for i in range(size):
        for j in range(size):
            axis = axes[i][j]
            axis.tick_params(labelsize=4.3)
            if i == j:
                axis.hist([1, 2, 2], bins=[0, 1, 2, 3], color=wrapper.PLATE_COLORS[0], edgecolor="white", linewidth=0.22)
                axis.set_ylabel("Count", fontsize=5)
            elif i < j:
                axis.set_title(f"Factor {i} / Factor {j}", fontsize=4.65)
            else:
                axis.set(xlim=(0, 100), ylim=(0, 100))
    points = [plt.Line2D([], [], linestyle="none", marker="o", markersize=3) for _ in range(2)]
    figure.legend(points, ["Archived candidates (9)", "Delivered conditions (3)"], loc="upper center",
                  bbox_to_anchor=(0.5, 0.92), ncol=2, frameon=False, fontsize=6.2)
    figure.legend([Patch(facecolor=c) for c in wrapper.PLATE_COLORS[:2]], ["Plate 1", "Plate 2"], loc="upper center",
                  bbox_to_anchor=(0.5, 0.87), ncol=2, frameon=False, fontsize=6.1)
    return figure


def test_raising_text_keeps_the_ticks_the_renderer_drew() -> None:
    """#1937: matplotlib picks fewer ticks for larger labels, so the ticks are pinned before any size changes."""
    figure = grid_figure()
    before = wrapper.ticks(figure)
    assert len(before["axes 3 y"]) > 3
    wrapper.for_print(figure, text_floor=9.0)
    assert wrapper.ticks(figure) == before
    plt.close(figure)


def test_unpinned_ticks_would_have_moved() -> None:
    """The control for the test above: without the pin, the same change drops ticks."""
    figure = grid_figure()
    before = wrapper.ticks(figure)
    for axis in figure.axes:
        axis.tick_params(labelsize=9.0)
    assert wrapper.ticks(figure) != before
    plt.close(figure)


def test_the_floors_can_be_set_for_another_placed_width() -> None:
    figure = grid_figure()
    wrapper.for_print(figure, text_floor=6.85, stroke_floor=0.57)
    figure.canvas.draw()
    assert min(text.get_fontsize() for text in wrapper.drawn_texts(figure)) >= 6.85
    assert min(patch.get_linewidth() for patch in figure.axes[0].patches) >= 0.57
    plt.close(figure)


def test_only_the_first_histogram_keeps_its_count_label() -> None:
    figure = grid_figure()
    assert wrapper.first_count_label_only(figure, grid=3) == 2
    assert [figure.axes[i * 3 + i].get_ylabel() for i in range(3)] == ["Count", "", ""]
    plt.close(figure)


def test_a_grid_whose_diagonal_is_not_labelled_count_is_refused() -> None:
    figure = grid_figure()
    figure.axes[4].set_ylabel("Frequency")
    with pytest.raises(SystemExit, match="Count"):
        wrapper.first_count_label_only(figure, grid=3)
    plt.close(figure)


def test_upper_titles_break_into_two_lines_at_the_slash() -> None:
    figure = grid_figure()
    assert wrapper.two_line_titles(figure) == 3
    assert figure.axes[1].get_title() == "Factor 0 /\nFactor 1"
    assert figure.axes[0].get_title() == ""
    plt.close(figure)


def test_the_two_legends_share_one_row_without_touching() -> None:
    figure = grid_figure()
    wrapper.one_legend_row(figure)
    figure.canvas.draw()
    points, plates = (legend.get_window_extent() for legend in figure.legends)
    assert abs(points.y1 - plates.y1) < 1.0
    assert points.x1 < plates.x0
    assert points.x0 > 0 and plates.x1 < figure.bbox.width
    plt.close(figure)


def test_clearances_find_text_that_touches_and_skip_ticks_that_are_not_drawn() -> None:
    figure, axis = plt.subplots(figsize=(3, 2))
    axis.set_xticks([-50, 0, 5, 10])
    axis.set(xlim=(0, 10), ylim=(0, 10))  # the tick at -50 is now outside the view and is not drawn
    figure.text(0.5, 0.5, "first label", ha="center", va="center", fontsize=8)
    figure.text(0.5, 0.5, "second label", ha="center", va="center", fontsize=8)
    figure.canvas.draw()
    assert "-50" not in {text.get_text().replace("\N{MINUS SIGN}", "-") for text in wrapper.drawn_texts(figure)}
    found = wrapper.clearances(figure, placed_width_in=3.0)
    assert found["smallest_text_gap_pt"] < 0
    assert ["first label", "second label"] in [pair["texts"] for pair in found["text_pairs_under_limit"]]
    assert found["words_measured"]["label"] == 2 and found["words_measured"]["first"] == 1
    assert sum(found["words_measured"].values()) == sum(len(text.get_text().split()) for text in wrapper.drawn_texts(figure))
    plt.close(figure)


def test_clearances_pass_a_figure_with_room() -> None:
    figure = grid_figure()
    wrapper.for_print(figure)
    figure.canvas.draw()
    found = wrapper.clearances(figure, placed_width_in=4.5)
    assert found["text_pairs_under_limit"] == [] and found["smallest_text_gap_pt"] >= wrapper.MIN_TEXT_GAP_PT
    plt.close(figure)


def test_the_layout_options_apply_together_and_the_key_row_centres_on_the_broken_titles() -> None:
    """#1942: the keys are placed after the titles are broken, since the row centres on what lies below it."""
    figure = grid_figure()
    before = wrapper.ticks(figure)
    done = wrapper.lay_out(figure, count_labels="first", title_lines=2, legend_rows=1, grid=3, placed_width_in=4.5)
    row = done["layout_changes"]["key_row"]
    assert done["layout_changes"]["count_labels_removed"] == 2 and done["layout_changes"]["titles_broken"] == 3
    assert abs(row["clear_above_drawn_pt"] - row["clear_below_drawn_pt"]) <= 0.02
    titles_top = max(axis.title.get_window_extent().y1 for axis in figure.axes)
    keys_bottom = min(text.get_window_extent().y0 for legend in figure.legends for text in legend.get_texts())
    assert abs((keys_bottom - titles_top) * 72 / figure.dpi - row["clear_below_drawn_pt"]) <= 0.02
    assert wrapper.ticks(figure) == before
    assert done["clearances"]["placed_width_in"] == 4.5
    plt.close(figure)


def test_the_default_options_change_no_layout() -> None:
    figure = grid_figure()
    done = wrapper.lay_out(figure, grid=3, placed_width_in=4.5)
    assert done["layout_changes"] == {} and done["print_changes"]["plate_patches"] > 0
    assert [figure.axes[i * 3 + i].get_ylabel() for i in range(3)] == ["Count"] * 3
    plt.close(figure)


def test_a_grid_with_another_number_of_slash_titles_is_refused() -> None:
    figure = grid_figure()
    figure.axes[1].set_title("No slash here")
    with pytest.raises(SystemExit, match="upper-panel titles"):
        wrapper.lay_out(figure, title_lines=2, grid=3)
    plt.close(figure)


def test_strict_clearance_stops_on_text_that_is_too_close_and_the_default_reports_it() -> None:
    def crowded() -> Figure:
        figure = grid_figure()
        figure.text(0.5, 0.97, "first label", ha="center", va="center", fontsize=8)
        figure.text(0.5, 0.97, "second label", ha="center", va="center", fontsize=8)
        return figure

    reported = wrapper.lay_out(crowded(), grid=3, placed_width_in=4.5)
    assert reported["clearances"]["text_pairs_under_limit"]
    with pytest.raises(SystemExit, match="clearances are under the limits"):
        wrapper.lay_out(crowded(), grid=3, placed_width_in=4.5, strict_clearance=True)
    plt.close("all")


def test_a_moved_panel_or_tick_is_caught_after_the_layout_options() -> None:
    """#1941: the comparison runs on the finished figure, not only after the text and strokes were raised."""
    figure = grid_figure()
    state = wrapper.data_state(figure)
    wrapper.stop_if_changed(figure, state, "nothing was done")
    figure.axes[0].set_position((0.1, 0.1, 0.2, 0.2))
    with pytest.raises(SystemExit, match="moved a panel"):
        wrapper.stop_if_changed(figure, state, "a test")
    figure = grid_figure()
    state = wrapper.data_state(figure)
    figure.axes[3].set_yticks([0, 50, 100])
    with pytest.raises(SystemExit, match="ticks"):
        wrapper.stop_if_changed(figure, state, "a test")
    plt.close("all")


def test_the_key_row_reports_the_position_it_applied() -> None:
    """#1941."""
    figure = grid_figure()
    row = wrapper.one_legend_row(figure, grid=3)
    figure.canvas.draw()
    for legend in figure.legends:
        assert abs(legend.get_bbox_to_anchor().y0 / figure.bbox.height - row["top"]) < 1e-4
    plt.close(figure)


def test_a_colour_bar_that_takes_its_shape_on_the_first_draw_is_not_a_moved_panel() -> None:
    """Matplotlib narrows a colour bar with an arrow end when it is first drawn; the baseline is taken after that."""
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import BoundaryNorm, ListedColormap

    figure = grid_figure()
    bar = figure.add_axes((0.2, 0.95, 0.4, 0.012))
    levels = [0, 0.02, 0.08, 0.1]
    colours = ListedColormap(["#404040", "#b8b8b8", "#ffffff"])
    figure.colorbar(ScalarMappable(norm=BoundaryNorm(levels, colours.N), cmap=colours), cax=bar,
                    orientation="horizontal", boundaries=levels, ticks=levels, extend="max", spacing="proportional")
    undrawn = bar.get_position().bounds
    done = wrapper.lay_out(figure, grid=3, placed_width_in=4.5)
    assert bar.get_position().bounds != undrawn  # the control: the first draw did reshape the bar
    assert done["layout_changes"] == {}
    plt.close(figure)


def test_a_tick_label_whose_text_changes_is_caught() -> None:
    """#1949: tick locations can stay put while the labels' text changes, so the text is compared as well."""
    from matplotlib.ticker import FuncFormatter

    figure = grid_figure()
    figure.canvas.draw()
    labels = wrapper.tick_labels(figure)
    assert labels["axes 3 y"] and all(label.isdigit() for label in labels["axes 3 y"])
    wrapper.stop_if_labels_changed(figure, labels, "nothing was done")
    figure.axes[3].yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.2f}"))
    figure.canvas.draw()
    with pytest.raises(SystemExit, match="tick labels"):
        wrapper.stop_if_labels_changed(figure, labels, "a test")
    plt.close(figure)


def test_the_layout_keeps_every_tick_label_as_it_was() -> None:
    """#1949, on the whole path: after the print changes and all layout options, the labels read as before."""
    figure = grid_figure()
    figure.canvas.draw()
    labels = wrapper.tick_labels(figure)
    wrapper.lay_out(figure, count_labels="first", title_lines=2, legend_rows=1, grid=3, placed_width_in=4.5)
    assert wrapper.tick_labels(figure) == labels
    plt.close(figure)
