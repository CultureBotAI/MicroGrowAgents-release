"""Arm B of the deterministic baseline on media only, and the drawing of its factor selection.

scripts/adhoc/record_det_md_b_media_only_20261203.py writes the record. The database is not distributed, so
the record is recomputed only with MGA_DATA_ROOT set to a checkout that holds it. Its overlaps and the drawing
are checked from the record itself.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from scripts.adhoc import record_det_md_b_media_only_20261203 as recorder

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("MGA_DATA_ROOT", ROOT))
RECORD = json.loads((ROOT / "provenance/reproduction/det_md_b_media_only_2026-12-03.json").read_text(encoding="utf-8"))
COUNTS = json.loads((ROOT / "provenance/reproduction/reported_counts_2026-12-03.json").read_text(encoding="utf-8"))["det_md_baseline"]
RUNS = RECORD["runs"]


def test_entry_counts_match_the_earlier_record() -> None:
    selected = COUNTS["selected_entries"]
    assert RUNS["arm_a"]["entries"] == selected["Det-MD-A"]["total"]
    assert RUNS["arm_b_as_published"]["entries"] == selected["Det-MD-B"]["total"]
    assert RUNS["arm_b_media_only"]["entries"] == selected["Det-MD-B"]["media"]
    assert RECORD["source"]["sha256"] == COUNTS["source"]["sha256"]


def test_overlaps_follow_from_the_recorded_factors() -> None:
    import det_md_baseline as det_md

    for run in RUNS.values():
        metrics = det_md.compute_metrics(RECORD["historical_selection"], {"factors": run["factors"]})
        assert run["overlap_by_chemical_identity"] == {"shared": metrics["shared_factors"], "jaccard": metrics["M1_factor_jaccard"]}
        assert run["overlap_with_ammonium_grouped"] == {
            "shared": metrics["shared_functional_buckets"], "jaccard": metrics["M1_functional_bucket_jaccard"]}


def test_media_only_swaps_one_factor_and_keeps_the_other_ranges() -> None:
    before = {row["name"]: row for row in RUNS["arm_b_as_published"]["factors"]}
    after = {row["name"]: row for row in RUNS["arm_b_media_only"]["factors"]}
    assert (before.keys() - after.keys(), after.keys() - before.keys()) == ({"NaHCO3"}, {"CoCl2 x 6 H2O"})
    for name in before.keys() & after.keys():
        assert [before[name][key] for key in ("p25", "median", "p75")] == [after[name][key] for key in ("p25", "median", "p75")]


def test_cocl2_is_selected_only_because_of_trace_mixes() -> None:
    for arm in ("arm_a", "arm_b_media_only"):
        names = {factor["name"] for factor in RUNS[arm]["factors"]}
        without = {factor["name"] for factor in RUNS[f"{arm}_without_cocl2_from_trace_mixes"]["factors"]}
        assert names - without == {"CoCl2 x 6 H2O"}


def test_the_tracked_drawing_is_redrawn_from_the_record(tmp_path: Path) -> None:
    import det_md_baseline as det_md

    drawing = ROOT / RECORD["drawing"]["path"]
    assert recorder.sha256(drawing) == RECORD["drawing"]["sha256"]
    names = tmp_path / "factors.json"
    names.write_text(json.dumps([{"name": name} for name in RECORD["historical_selection"]]), encoding="utf-8")
    det_md.render_figure_s2(names, {"Det-MD-A": RUNS["arm_a"], "Det-MD-B": RUNS["arm_b_as_published"]}, tmp_path)
    # The plotting backend moves the layout by up to two pixels, so compare at a tenth of the size. One wrong cell differs by over 7.
    before, after = (np.asarray(Image.open(path).convert("L").resize((98, 79), Image.Resampling.BOX)).astype(int)
                     for path in (drawing, tmp_path / "figure_s2_factor_selection.png"))
    assert np.abs(before - after).mean() < 2


@pytest.mark.skipif(not (DATA_ROOT / recorder.DATABASE).is_file(), reason="the media database is not distributed")
def test_record_recomputes_from_the_database() -> None:
    assert recorder.record(DATA_ROOT) == RECORD
