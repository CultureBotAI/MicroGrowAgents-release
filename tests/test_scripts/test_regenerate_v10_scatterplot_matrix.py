"""The v10 scatterplot matrix's labels and layers (#693).

Five defects were found in this one main-text figure by eye, none catchable by a test
because the module executed everything at import. #693 refactored it; these are the
properties each of those defects violated, so the next one is caught by a test rather
than by someone looking at a 5365-pixel render.
"""

from __future__ import annotations

import hashlib
import json
import tarfile
from dataclasses import replace

import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")

from scripts import regenerate_v10_scatterplot_matrix as grid

FACTORS = ["Total_Phosphate", "(NH4)2SO4", "CoCl2"]


@pytest.fixture
def design_dir(tmp_path):
    """A miniature design with the same shape as the real one."""
    rows = [(1.0, 10.0, 0.01), (2.0, 20.0, 0.02), (3.0, 30.0, 0.03)]
    pd.DataFrame(rows, columns=FACTORS).to_csv(tmp_path / "design_matrix_v10.csv", index=False)
    pd.DataFrame(
        [
            {"Condition_ID": f"MPOB_{c:03d}", "Block": b, "Type": "experimental"}
            for b in (1, 2, 3)
            for c in (1, 2, 3)
        ]
        + [{"Condition_ID": "ctrl", "Block": 1, "Type": "control"}]
    ).to_csv(tmp_path / "block_assignments_v10.csv", index=False)
    pd.DataFrame(
        [(0.5, 5.0, 0.005), (1.5, 15.0, 0.015), (2.5, 25.0, 0.025), (3.5, 35.0, 0.035)],
        columns=["Total_Phosphate_mM", "(NH4)2SO4_mM", "CoCl2"],
    ).to_csv(tmp_path / "candidate_points_v10.csv", index=False)
    (tmp_path / "factors_v10.json").write_text(
        json.dumps([{"name": f, "unit": "mM"} for f in FACTORS])
    )
    return tmp_path


@pytest.fixture
def figure(design_dir):
    fig = grid.build_figure(grid.load_design(design_dir))
    yield fig
    matplotlib.pyplot.close(fig)


def test_the_module_does_not_render_on_import():
    """#693's premise. If importing draws the figure, nothing here is testable."""
    assert callable(grid.build_figure)
    assert callable(grid.load_design)
    assert matplotlib.pyplot.get_fignums() == []


def test_only_experimental_wells_are_merged(design_dir):
    data = grid.load_design(design_dir)
    assert len(data.merged) == 9  # 3 conditions x 3 plates; the control row is excluded
    assert "ctrl" not in set(data.merged["Condition_ID"])
    assert data.factor_names == FACTORS


def test_the_upper_triangle_is_blank_and_the_lower_is_not(figure):
    """#594: a full pairs grid drew every projection twice."""
    n = len(FACTORS)
    axes = figure.axes[: n * n]
    for i in range(n):
        for j in range(n):
            ax = axes[i * n + j]
            if j > i:
                assert not ax.axison, f"[{i},{j}] above the diagonal should be blank"
            else:
                assert ax.axison, f"[{i},{j}] should be drawn"


def test_every_diagonal_reads_count_including_the_top_left(figure):
    """#594: [0,0] was labelled 'Total_Phosphate' over a count axis, alone among six."""
    n = len(FACTORS)
    for i in range(n):
        assert figure.axes[i * n + i].get_ylabel() == "Count"


def test_outer_labels_carry_the_declared_unit(figure):
    """#594: no axis carried a unit on a grid spanning orders of magnitude."""
    n = len(FACTORS)
    for j in range(n):  # bottom row x-labels
        assert figure.axes[(n - 1) * n + j].get_xlabel().endswith("(mM)")
    for i in range(1, n):  # left column y-labels, diagonal excepted
        assert figure.axes[i * n].get_ylabel().endswith("(mM)")


def test_a_factor_with_no_declared_unit_is_labelled_without_one():
    assert grid.axis_label("PQQ", {"PQQ": "mM"}) == "PQQ (mM)"
    assert grid.axis_label("PQQ", {}) == "PQQ"


def test_the_title_names_the_sampler_that_was_actually_used(figure):
    """#593/#594: it said 'Latin Hypercube', which produced no reported design."""
    title = figure._suptitle.get_text()
    assert "Sobol" in title and "MaxPro" in title
    assert "Latin" not in title
    assert "\\n" not in title  # a literal backslash-n once rendered in the title


def test_the_title_does_not_advertise_a_legend_the_figure_lacks(figure):
    """#692: the marker-shape legend went with the overlay it described."""
    title = figure._suptitle.get_text()
    assert "○" not in title and "□" not in title and "△" not in title


def test_the_selected_points_are_drawn_on_top_and_not_covered(figure):
    """#692: three plate overlays at identical coordinates hid the black layer.

    The selected-points layer is the one the figure exists to show, so the off-diagonal
    panels must carry exactly two collections -- candidates then selected -- with nothing
    painted over them.
    """
    n = len(FACTORS)
    off_diagonal = figure.axes[1 * n + 0]  # [1,0], always below the diagonal
    assert len(off_diagonal.collections) == 2, "candidates + selected, and nothing on top"
    candidates, selected = off_diagonal.collections
    assert selected.get_zorder() > candidates.get_zorder()
    assert len(selected.get_offsets()) == 3  # the three design points, once each
    assert len(candidates.get_offsets()) == 4


def test_the_scatter_legend_is_actually_drawn(figure):
    """#692: the labels were assigned on this panel and no legend call existed."""
    n = len(FACTORS)
    legend = figure.axes[1 * n + 0].get_legend()
    assert legend is not None
    texts = [t.get_text() for t in legend.get_texts()]
    assert any("Sobol candidates" in t for t in texts)
    assert any("Selected design points" in t for t in texts)


def test_plate_vocabulary_is_consistent_between_title_and_legend(figure):
    """#692: the title said 'blocks', the legend said 'Plate'."""
    diagonal_legend = figure.axes[0].get_legend()
    labels = [t.get_text() for t in diagonal_legend.get_texts()]
    assert labels == list(grid.PLATE_LABELS)
    title = figure._suptitle.get_text()
    assert "plates" in title
    assert "blocks" not in title


def test_a_missing_design_directory_is_a_clear_error(tmp_path):
    assert grid.main(["--design-dir", str(tmp_path / "nope"), "--quiet"]) == 2


def test_end_to_end_writes_both_assets(design_dir):
    # --coordinates planned is explicit since #725 made delivered the default; without
    # it this reached past the fixture to the repository's real delivered table.
    assert grid.main(["--design-dir", str(design_dir), "--coordinates", "planned", "--quiet"]) == 0
    stem = "lhs_scatterplot_matrix_v10_maxprooptblock_long"
    assert (design_dir / f"{stem}.png").stat().st_size > 0
    assert (design_dir / f"{stem}.pdf").stat().st_size > 0


def test_factor_order_comes_from_the_design_not_from_this_file(design_dir):
    """The old hardcoded order disagreed with the design AND with the caption.

    design_matrix_v10.csv, factors_v10.json and the figure caption all order the real
    design Succinate-then-Methanol; the script's hardcoded list said Methanol-then-
    Succinate, so the axes did not follow the caption enumerating them.
    """
    reordered = list(reversed(FACTORS))
    (design_dir / "factors_v10.json").write_text(
        json.dumps([{"name": f, "unit": "mM"} for f in reordered])
    )
    assert grid.load_design(design_dir).factor_names == reordered


def test_a_declaration_that_disagrees_with_the_data_is_refused(design_dir):
    """Silently reordering axes is exactly the failure this replaced."""
    (design_dir / "factors_v10.json").write_text(json.dumps([{"name": "NotAFactor", "unit": "mM"}]))
    with pytest.raises(ValueError, match="refusing to guess"):
        grid.load_design(design_dir)


def test_without_a_declaration_the_column_order_is_used(design_dir):
    (design_dir / "factors_v10.json").unlink()
    assert grid.load_design(design_dir).factor_names == FACTORS


# --- delivered vs planned coordinates (#725) --------------------------------
#
# The delivered coordinates match an earlier archive, not the later planned matrix.
# Use real, small archives plus their source manifests to exercise the same hash and
# coordinate checks as the retained campaign inputs (#929).


def pin_test_source(directory, archive_path, manifest_path):
    """Freeze a miniature source bundle; only fixture configuration is substituted."""
    members = {}
    with tarfile.open(archive_path, "w:gz") as archive:
        for name in ("candidate_points_v10.csv", "design_matrix_v10.csv", "factors_v10.json"):
            member = f"plate_designs_v10_maxprooptblock_long/{name}"
            archive.add(directory / name, arcname=member)
            members[name] = {"member": member, "sha256": hashlib.sha256((directory / name).read_bytes()).hexdigest()}
    manifest_path.write_text(json.dumps({
        "version": "test-january-matched-source", "factor_names": FACTORS,
        "candidate_count": len(pd.read_csv(directory / "candidate_points_v10.csv")),
        "selected_count": len(pd.read_csv(directory / "design_matrix_v10.csv")),
        "archive": {"filename": archive_path.name, "sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest()},
        "members": members,
    }))


@pytest.fixture
def delivered_csv(design_dir, tmp_path, monkeypatch):
    """Delivered coordinates match the archived selection, not the later planned one."""
    rows = [
        {"condition": "MPOB_001", "Total_Phosphate": 1.1, "(NH4)2SO4": 11.0, "CoCl2": 0.011,
         "n_reps": 4, "AUC_740_mean": 0.5},
        {"condition": "MPOB_002", "Total_Phosphate": 2.2, "(NH4)2SO4": 22.0, "CoCl2": 0.022,
         "n_reps": 4, "AUC_740_mean": 0.6},
        # outside the later pool, but included in the matching archive
        {"condition": "MPOB_003", "Total_Phosphate": 30.0, "(NH4)2SO4": 33.0, "CoCl2": 0.033,
         "n_reps": 4, "AUC_740_mean": 0.7},
        {"condition": "ctrl_media", "Total_Phosphate": 0.0, "(NH4)2SO4": 0.0, "CoCl2": 0.0,
         "n_reps": 4, "AUC_740_mean": 0.1},
    ]
    path = tmp_path / "condition_design_outputs_merged.csv"
    pd.DataFrame(rows).to_csv(path, index=False, float_format="%.9f")
    matched = tmp_path / "matching_design"
    matched.mkdir()
    selected = pd.DataFrame(rows[:3])[FACTORS]
    selected.to_csv(matched / "design_matrix_v10.csv", index=False)
    pd.concat([pd.DataFrame([[0.5, 5.0, 0.005]], columns=FACTORS), selected]).rename(
        columns={"Total_Phosphate": "Total_Phosphate_mM", "(NH4)2SO4": "(NH4)2SO4_mM"}
    ).to_csv(matched / "candidate_points_v10.csv", index=False)
    (matched / "factors_v10.json").write_bytes((design_dir / "factors_v10.json").read_bytes())
    archive_path = tmp_path / "matching.tar.gz"
    manifest_path = tmp_path / "source.json"
    pin_test_source(matched, archive_path, manifest_path)
    monkeypatch.setattr(grid, "DEFAULT_DELIVERED_ARCHIVE", archive_path)
    monkeypatch.setattr(grid, "DELIVERED_SOURCE_MANIFEST", manifest_path)
    return path


@pytest.fixture
def executed_csv(delivered_csv, tmp_path):
    """Four executed plates with unequal membership, unlike the three planned blocks."""
    levels = pd.read_csv(delivered_csv).rename(columns={"condition": "Condition_ID"})
    rows = []
    for i, row in levels.iterrows():
        for plate in ([1, 1, 2, 4] if i == 0 else [1, 2, 3, 4]):
            rows.append({**row.to_dict(), "Plate": plate, "Well": f"A{len(rows) + 1}"})
    path = tmp_path / "executed.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def test_delivered_histograms_use_executed_wells(design_dir, delivered_csv, executed_csv):
    data = grid.load_delivered(None, delivered_csv, executed_csv)
    assert data.merged.groupby("Block").size().to_dict() == {1: 4, 2: 3, 3: 2, 4: 3}
    fig = grid.build_figure(data, no_title=True)
    try:
        assert fig._suptitle is None
        ax = fig.axes[0]
        assert [t.get_text() for t in ax.get_legend().get_texts()] == [
            "Plate 1", "Plate 2", "Plate 3", "Plate 4"
        ]
        assert [sum(p.get_height() for p in bars) for bars in ax.containers] == [4, 3, 2, 3]
    finally:
        matplotlib.pyplot.close(fig)


@pytest.mark.parametrize("defect", ["planned", "duplicate_well", "missing_condition", "wrong_level", "wrong_count"])
def test_delivered_refuses_mismatched_execution_source(
    design_dir, delivered_csv, executed_csv, defect
):
    wells = pd.read_csv(executed_csv)
    if defect == "planned":
        wells = pd.read_csv(design_dir / "block_assignments_v10.csv")
    elif defect == "duplicate_well":
        wells = pd.concat([wells, wells.iloc[[0]]])
    elif defect == "missing_condition":
        wells = wells[wells.Condition_ID != "MPOB_001"]
    elif defect == "wrong_level":
        wells.loc[0, "CoCl2"] += 0.001
    else:
        wells = wells.iloc[1:]
    wells.to_csv(executed_csv, index=False)
    with pytest.raises(ValueError, match="executed"):
        grid.load_delivered(None, delivered_csv, executed_csv)


def test_six_decimal_execution_rounding_is_allowed(design_dir, delivered_csv, executed_csv):
    wells = pd.read_csv(executed_csv)
    wells.loc[0, "CoCl2"] += 0.49e-6
    wells.to_csv(executed_csv, index=False)
    assert len(grid.load_delivered(None, delivered_csv, executed_csv).merged) == 12


def test_delivered_rejects_the_incompatible_later_pool(design_dir, delivered_csv, executed_csv):
    """#929: widening the axes cannot repair a background from another design version."""
    with pytest.raises(ValueError, match="candidate source"):
        grid.load_delivered(design_dir, delivered_csv, executed_csv)


def test_later_1402_candidate_pool_is_rejected(design_dir, delivered_csv, executed_csv):
    later = pd.read_csv(design_dir / "candidate_points_v10.csv")
    pd.concat([later] * 351, ignore_index=True).iloc[:1402].to_csv(
        design_dir / "candidate_points_v10.csv", index=False
    )
    with pytest.raises(ValueError, match="candidate source hash mismatch"):
        grid.load_delivered(design_dir, delivered_csv, executed_csv)


def test_matching_archive_and_extracted_members_are_equivalent(delivered_csv, executed_csv):
    archived = grid.load_delivered(None, delivered_csv, executed_csv)
    extracted = grid.load_delivered(delivered_csv.parent / "matching_design", delivered_csv, executed_csv)
    pd.testing.assert_frame_equal(archived.design, extracted.design)
    pd.testing.assert_frame_equal(archived.candidates, extracted.candidates)
    assert archived.source_provenance["selected_exact_candidate_members"] == 3
    assert archived.source_provenance["archive"]["verified"]
    assert not extracted.source_provenance["archive"]["verified"]
    assert all(count == 0 for count, _, _ in grid.outside_candidate_envelope(archived).values())


def test_missing_archive_never_falls_back_to_later_directory(delivered_csv, executed_csv, tmp_path):
    with pytest.raises(FileNotFoundError, match="restore the retained January archive"):
        grid.load_delivered(None, delivered_csv, executed_csv, archive_path=tmp_path / "missing.tar.gz")


def test_changed_archive_is_refused(delivered_csv, executed_csv):
    with grid.DEFAULT_DELIVERED_ARCHIVE.open("ab") as archive:
        archive.write(b"changed")
    with pytest.raises(ValueError, match="archive hash mismatch"):
        grid.load_delivered(None, delivered_csv, executed_csv)


def test_selected_membership_is_checked_across_all_factors(delivered_csv, executed_csv):
    directory = delivered_csv.parent / "matching_design"
    selected = pd.read_csv(directory / "design_matrix_v10.csv")
    selected.loc[0, "CoCl2"] = selected.loc[1, "CoCl2"]
    selected.to_csv(directory / "design_matrix_v10.csv", index=False)
    pin_test_source(directory, grid.DEFAULT_DELIVERED_ARCHIVE, grid.DELIVERED_SOURCE_MANIFEST)
    with pytest.raises(ValueError, match="exact candidate members"):
        grid.load_delivered(None, delivered_csv, executed_csv)


def test_delivered_coordinate_mismatch_is_refused(delivered_csv, executed_csv):
    frame = pd.read_csv(delivered_csv, dtype=str)
    frame.loc[0, "CoCl2"] = "0.011001000"
    frame.to_csv(delivered_csv, index=False)
    with pytest.raises(ValueError, match="beyond reported decimal precision"):
        grid.load_delivered(None, delivered_csv, executed_csv)


def test_equivalent_plate_spellings_cannot_hide_a_duplicate_well(delivered_csv, executed_csv):
    """Adversarial check: plate 1 and plate 1.0 identify the same physical plate."""
    wells = pd.read_csv(executed_csv, dtype=str)
    wells.loc[1, "Plate"] = "1.0"
    wells.loc[1, "Well"] = wells.loc[0, "Well"]
    wells.to_csv(executed_csv, index=False)
    with pytest.raises(ValueError, match="unique"):
        grid.load_delivered(None, delivered_csv, executed_csv)


def test_delivered_scatter_legend_does_not_cover_data_panels(delivered_csv, executed_csv):
    """The empty upper triangle can hold the legend without covering selected points."""
    fig = grid.build_figure(grid.load_delivered(None, delivered_csv, executed_csv), no_title=True)
    try:
        fig.canvas.draw()
        legend = fig.axes[len(FACTORS)].get_legend().get_window_extent()
        assert not any(legend.overlaps(ax.get_window_extent()) for ax in fig.axes if ax.axison)
        assert all(ax.get_position().width > 0.5 / len(FACTORS) for ax in fig.axes if ax.axison)
    finally:
        matplotlib.pyplot.close(fig)


def test_rounding_at_the_pool_edge_and_two_successive_roundings(delivered_csv, executed_csv):
    directory = delivered_csv.parent / "matching_design"
    for filename in ("design_matrix_v10.csv", "candidate_points_v10.csv"):
        frame = pd.read_csv(directory / filename, dtype=str)
        phosphate = "Total_Phosphate" if filename.startswith("design") else "Total_Phosphate_mM"
        ammonium = "(NH4)2SO4" if filename.startswith("design") else "(NH4)2SO4_mM"
        frame.loc[frame[phosphate].astype(float) == 30, phosphate] = "30.000000072"
        frame.loc[frame[ammonium].astype(float) == 11, ammonium] = "11.234567451"
        frame.to_csv(directory / filename, index=False)
    pin_test_source(directory, grid.DEFAULT_DELIVERED_ARCHIVE, grid.DELIVERED_SOURCE_MANIFEST)
    delivered = pd.read_csv(delivered_csv, dtype=str)
    delivered.loc[delivered.condition == "MPOB_003", "Total_Phosphate"] = "30.0000001"
    delivered.loc[delivered.condition == "MPOB_001", "(NH4)2SO4"] = "11.2345675"
    delivered.to_csv(delivered_csv, index=False)
    wells = pd.read_csv(executed_csv, dtype=str)
    wells.loc[wells.Condition_ID == "MPOB_001", "(NH4)2SO4"] = "11.234568"
    wells.to_csv(executed_csv, index=False)
    data = grid.load_delivered(None, delivered_csv, executed_csv)
    assert data.design.Total_Phosphate.max() > data.candidates.Total_Phosphate.max()
    assert grid.outside_candidate_envelope(data)["Total_Phosphate"][0] == 0
    assert data.source_provenance["coordinate_checks"]["well_cells_requiring_combined_allowance"] == 4
    # Just beyond the documented half-unit must fail, without a broad epsilon.
    wells.loc[wells.Condition_ID == "MPOB_001", "(NH4)2SO4"] = "11.2345680001"
    wells.to_csv(executed_csv, index=False)
    with pytest.raises(ValueError, match="beyond six-decimal rounding"):
        grid.load_delivered(None, delivered_csv, executed_csv)


class TestDeliveredCoordinates:
    def test_delivered_is_the_default_mode(self):
        assert grid.parse_args([]).coordinates == "delivered"

    def test_delivered_mode_plots_the_as_dispensed_values_not_the_planned_ones(
        self, design_dir, delivered_csv, executed_csv
    ):
        data = grid.load_delivered(None, delivered_csv, executed_csv)
        planned = grid.load_design(design_dir).design
        assert sorted(data.design["Total_Phosphate"]) == [1.1, 2.2, 30.0]
        assert sorted(planned["Total_Phosphate"]) == [1.0, 2.0, 3.0]

    def test_the_non_designed_control_is_excluded(self, design_dir, delivered_csv, executed_csv):
        data = grid.load_delivered(None, delivered_csv, executed_csv)
        assert "ctrl_media" not in set(data.design["Condition_ID"])
        assert len(data.design) == 3

    def test_a_delivered_point_outside_the_planned_envelope_is_not_cropped_away(
        self, design_dir, delivered_csv, executed_csv
    ):
        """The planned candidate pool tops out at 3.5; a delivered point sits at 30.
        Axis limits must come from what is plotted, or the finding is invisible."""
        data = grid.load_delivered(None, delivered_csv, executed_csv)
        # Exercise plotting bounds independently of the source guard: a future caller
        # may construct DesignData directly with a point beyond its candidate envelope.
        candidates = grid.load_design(design_dir).candidates
        fig = grid.build_figure(replace(data, candidates=candidates))
        try:
            axes = fig.get_axes()
            scatter_axes = [ax for ax in axes if ax.collections]
            assert scatter_axes, "no scatter panel found"
            for ax in scatter_axes:
                for coll in ax.collections:
                    pts = coll.get_offsets()
                    if len(pts) == 0:
                        continue
                    x0, x1 = sorted(ax.get_xlim())
                    y0, y1 = sorted(ax.get_ylim())
                    assert pts[:, 0].max() <= x1 and pts[:, 0].min() >= x0
                    assert pts[:, 1].max() <= y1 and pts[:, 1].min() >= y0
        finally:
            matplotlib.pyplot.close(fig)

    def test_the_title_says_which_coordinates_are_plotted(self, design_dir, delivered_csv, executed_csv):
        delivered = grid.build_figure(grid.load_delivered(None, delivered_csv, executed_csv))
        planned = grid.build_figure(grid.load_design(design_dir))
        try:
            assert "as-dispensed" in delivered._suptitle.get_text().lower()
            assert "as-dispensed" not in planned._suptitle.get_text().lower()
        finally:
            matplotlib.pyplot.close(delivered)
            matplotlib.pyplot.close(planned)


class TestPlannedMatrixIsRefusedAsDelivered:
    """The silent failure #725 records: handed the planned matrix, the generator
    produced a plausible figure of a design that was never executed."""

    def test_a_design_matrix_handed_in_as_delivered_is_refused(self, design_dir):
        with pytest.raises(ValueError, match="planned design matrix"):
            grid.load_delivered(design_dir, design_dir / "design_matrix_v10.csv")

    def test_the_error_names_the_file_and_what_was_expected(self, design_dir):
        with pytest.raises(ValueError) as excinfo:
            grid.load_delivered(design_dir, design_dir / "design_matrix_v10.csv")
        assert "design_matrix_v10.csv" in str(excinfo.value)
        assert "condition_design_outputs_merged.csv" in str(excinfo.value)


class TestOutputsDoNotCollide:
    """#741's lesson: a bare run must never overwrite the placed asset."""

    def test_the_two_modes_write_different_stems(self):
        assert grid.output_stem("planned") == "lhs_scatterplot_matrix_v10_maxprooptblock_long"
        assert grid.output_stem("delivered") != grid.output_stem("planned")
        assert "delivered" in grid.output_stem("delivered")

    def test_delivered_mode_does_not_write_into_the_frozen_design_dir(
        self, design_dir, delivered_csv, executed_csv, tmp_path
    ):
        out = tmp_path / "coverage_out"
        assert grid.main([
            "--source-archive", str(grid.DEFAULT_DELIVERED_ARCHIVE), "--delivered-csv", str(delivered_csv),
            "--output-dir", str(out), "--executed-csv", str(executed_csv), "--no-title", "--dpi", "200", "--quiet",
        ]) == 0
        stem = grid.output_stem("delivered")
        assert (out / f"{stem}.png").stat().st_size > 0
        metadata = json.loads((out / f"{stem}_render.json").read_text())
        assert metadata["source"]["selected_exact_candidate_members"] == 3
        assert metadata["source"]["coordinate_checks"]["well_cells_checked"] == 36
        assert metadata["wells_per_plate"] == {"1": 4, "2": 3, "3": 2, "4": 3}
        for filename, expected_hash in metadata["outputs"].items():
            assert hashlib.sha256((out / filename).read_bytes()).hexdigest() == expected_hash
        assert not (design_dir / f"{stem}.png").exists()
        # the placed planned asset is untouched by a delivered run
        assert not (design_dir / "lhs_scatterplot_matrix_v10_maxprooptblock_long.png").exists()

    def test_superseded_output_directory_cannot_be_overwritten(self, delivered_csv, executed_csv, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        old = tmp_path / "outputs/round2_design_coverage_delivered"
        old.mkdir(parents=True)
        artifact = old / (grid.output_stem("delivered") + ".png")
        artifact.write_bytes(b"preserved historical output")
        assert grid.main([
            "--delivered-csv", str(delivered_csv), "--executed-csv", str(executed_csv),
            "--output-dir", str(old), "--quiet",
        ]) == 2
        assert artifact.read_bytes() == b"preserved historical output"


class TestDeliveredLegendDoesNotClaimSelection:
    """Distinguish reported delivered coordinates from full-precision archived ones."""

    def _legend_texts(self, fig):
        return [
            t.get_text()
            for ax in fig.get_axes()
            if ax.get_legend() is not None
            for t in ax.get_legend().get_texts()
        ]

    def test_delivered_legend_says_as_dispensed_and_never_selected(self, design_dir, delivered_csv, executed_csv):
        fig = grid.build_figure(grid.load_delivered(None, delivered_csv, executed_csv))
        try:
            texts = self._legend_texts(fig)
            assert any("As-dispensed" in t for t in texts), texts
            assert not any("Selected design points" in t for t in texts), texts
            assert any("Archived Sobol candidates" in t for t in texts), texts
        finally:
            matplotlib.pyplot.close(fig)

    def test_planned_legend_is_unchanged(self, design_dir):
        fig = grid.build_figure(grid.load_design(design_dir))
        try:
            texts = self._legend_texts(fig)
            assert any("Selected design points" in t for t in texts), texts
            assert any(t == "Sobol candidates" for t in texts), texts
        finally:
            matplotlib.pyplot.close(fig)


class TestTheOverflowLabelNamesWhatItMeasured:
    """#747: the count was rendered as 'the planned Methanol envelope' while it was
    measured against the Sobol candidate pool. Three plausible bounds disagree on the
    real data (pool max 149.98 -> 45; design matrix max 149.28 -> 46; 150.0 -> 45), so
    the bound has to travel with the number."""

    def test_the_bound_is_returned_beside_the_count(self, design_dir, delivered_csv, executed_csv):
        data = grid.load_delivered(None, delivered_csv, executed_csv)
        data = replace(data, candidates=grid.load_design(design_dir).candidates)
        count, lo, hi = grid.outside_candidate_envelope(data)["Total_Phosphate"]
        assert count == 1  # the 30.0 point, against a pool topping out at 3.5
        assert hi == 3.5 and lo == 0.5

    def test_the_title_quotes_the_pool_bound(self, design_dir, delivered_csv, executed_csv):
        data = grid.load_delivered(None, delivered_csv, executed_csv)
        fig = grid.build_figure(replace(data, candidates=grid.load_design(design_dir).candidates))
        try:
            title = fig._suptitle.get_text()
            assert "Sobol candidate pool" in title
            # The exact bound, not a rounded one: .4g turned the real pool max 149.984
            # into "150", which reads as the round 150 mM ceiling -- the ambiguity #747
            # exists to remove. The fixture pool tops out at 3.5.
            assert "pool max 3.50" in title
        finally:
            matplotlib.pyplot.close(fig)

    def test_a_delivered_set_inside_the_pool_is_not_announced_as_the_defect(
        self, delivered_csv, executed_csv
    ):
        """Reachable whenever a delivered set sits inside the pool: the old title read
        '0 of N ... fall outside the planned  envelope -- the planned matrix is NOT what
        was executed', contradicting the number beside it and naming no factor."""
        fig = grid.build_figure(grid.load_delivered(None, delivered_csv, executed_csv))
        try:
            title = fig._suptitle.get_text()
            assert "fall inside the archived" in title
            assert "NOT what was executed" not in title
            assert "fall outside" not in title
        finally:
            matplotlib.pyplot.close(fig)
