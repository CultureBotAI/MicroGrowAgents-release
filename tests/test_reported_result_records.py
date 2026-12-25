"""Tracked records of reported results whose inputs or outputs are not in the repository.

scripts/adhoc/record_reported_results_20261203.py writes both JSON records. CI has no campaign
data, so it checks each record against itself, against tracked files and, for counts that no
tracked file gives, against the values written here. Where the data is present (set MGA_DATA_ROOT
to a checkout that holds it), the records are recomputed.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest
from scipy import stats
from statsmodels.stats.multitest import multipletests

from scripts.adhoc import record_reported_results_20261203 as recorder

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("MGA_DATA_ROOT", ROOT))
GROWTH = ROOT / "provenance/reproduction/round2_48well_growth_2026-12-03.json"
COUNTS = ROOT / "provenance/reproduction/reported_counts_2026-12-03.json"
FIGURE = ROOT / "provenance/sensitivity/round2_shared_control_auc_od_h.png"
TAGGED = ROOT / "provenance/ablation_prereg_v1/det_md_baseline.py.txt"
#: Percent changes of MPOB_008 against ctrl_media, and of ctrl_media against MP.
METRICS = {"auc_above_first": (24.9, 161.2), "auc_blank_corrected": (22.1, 110.8), "peak_robust": (23.2, 76.7)}
#: Hours between reads of the 48-well run.
STEP = 1 / 3


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check_family(contrasts: list[dict], conditions: dict[str, dict]) -> None:
    """Six contrasts whose statistics follow from the recorded means, SDs and well counts."""
    assert len(contrasts) == 6
    for row in contrasts:
        a, b = conditions[row["condition"]], conditions[row["reference"]]
        assert row["percent_change"] == pytest.approx(100 * (a["mean"] / b["mean"] - 1), abs=1e-3)
        p = stats.ttest_ind_from_stats(a["mean"], a["sd"], a["n"], b["mean"], b["sd"], b["n"], equal_var=False).pvalue
        assert row["p"] == pytest.approx(p, rel=1e-3)
    holm = multipletests([row["p"] for row in contrasts], method="holm")[1]
    assert [row["p_holm"] for row in contrasts] == pytest.approx(list(holm), rel=1e-4)


@pytest.mark.parametrize("metric", METRICS)
def test_growth_record_is_self_consistent(metric: str) -> None:
    result = load(GROWTH)["metrics"][metric]
    assert len(result["conditions"]) == 7 and {c["n"] for c in result["conditions"].values()} == {3}
    check_family(result["contrasts"], result["conditions"])
    change = {row["condition"]: row["percent_change"] for row in result["contrasts"]}
    assert (change["MPOB_008"], change["ctrl_media"]) == pytest.approx(METRICS[metric], abs=0.05)


def test_growth_record_names_the_deposited_data() -> None:
    record = load(GROWTH)
    scope = load(ROOT / "provenance/deposit/release_scope_2026-11-16.json")
    text = json.dumps(load(ROOT / scope["deposit_candidate"]["current"]))
    assert record["input"]["sha256"] in text and record["input"]["path"] in text


def test_each_spike_variant_follows_from_its_replaced_reads_and_keeps_every_call() -> None:
    """The check exists to say whether a single high read changes an AUC conclusion at p < 0.05."""
    record = load(GROWTH)
    baseline = record["metrics"]["auc_above_first"]
    calls = {row["condition"]: row["p_holm"] < 0.05 for row in baseline["contrasts"]}
    variants = record["single_read_rises"]["variants"]
    assert len(variants) == 3
    assert record["single_read_rises"]["raw_peak"]["comparisons_below_holm_0.05"] == {
        "as_measured": 0, "every_such_read_replaced": 6}
    for variant in variants:
        assert variant["replaced_reads"]
        check_family(variant["contrasts"], variant["conditions"])
        assert {row["condition"]: row["p_holm"] < 0.05 for row in variant["contrasts"]} == calls
        # Replacing an interior read changes the well's area by one time step times the difference.
        change = dict.fromkeys(baseline["conditions"], 0.0)
        for read in variant["replaced_reads"]:
            change[read["condition"]] += STEP * (read["neighbour_mean"] - read["od"]) / 3
        for name, expected in change.items():
            found = variant["conditions"][name]["mean"] - baseline["conditions"][name]["mean"]
            assert found == pytest.approx(expected, abs=1e-4)


def test_counts_record_holds_the_reported_counts() -> None:
    record = load(COUNTS)
    det_md = record["det_md_baseline"]
    assert (det_md["organisms_in_the_15_genera"], det_md["of_these_linked_to_any_medium"]) == (3116, 79)
    assert det_md["selected_entries"] == {
        "Det-MD-A": {"total": 37, "media": 37, "solutions": 0, "templates": 0},
        "Det-MD-B": {"total": 301, "media": 149, "solutions": 151, "templates": 1},
    }
    assert det_md["det_md_b_entries_matching_only_tris_buffer_names"] == 8
    nd = record["round2_nd_below_lowest_standard"]
    assert (nd["sample_wells"], nd["below"]) == (292, {"t1": 87, "t2": 63, "t3": 16})
    design = record["design_archive_2026-01-29"]
    assert design["maxpro_criterion"] == pytest.approx(0.665, abs=5e-4)
    assert (design["candidate_points"], design["optimization_iterations"]) == (1147, 15)
    assert design["optimization_seconds"] == pytest.approx(122.17, abs=5e-3)


def test_counts_record_names_the_tracked_source_identities() -> None:
    record = load(COUNTS)
    snapshot = (ROOT / "docs/DATABASE_SNAPSHOT.md").read_text(encoding="utf-8")
    baseline = (ROOT / "frozen_baseline.json").read_text(encoding="utf-8")
    assert record["det_md_baseline"]["source"]["sha256"] in snapshot
    assert record["design_archive_2026-01-29"]["source"]["sha256"] in baseline
    assert record["round2_nd_below_lowest_standard"]["source"]["sha256"] in baseline


def test_benchmark_intervals_recompute_from_the_tracked_predictions() -> None:
    assert recorder.benchmark_intervals() == load(COUNTS)["held_out_benchmark_590"]


def test_counts_record_names_only_relative_paths() -> None:
    for path in (GROWTH, COUNTS):
        text = path.read_text(encoding="utf-8")
        assert "/Users/" not in text and "/home/" not in text and "agent-work" not in text


def test_released_figure_and_tagged_script_keep_their_bytes() -> None:
    assert hashlib.sha256(FIGURE.read_bytes()).hexdigest() == recorder.FIGURE_SHA256
    data = TAGGED.read_bytes()
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()
    assert blob == "6011b557b808e560c048d27a6770608d4057738a"  # ablation-prereg-v1:scripts/ablation/det_md_baseline.py


@pytest.mark.skipif(not (DATA_ROOT / recorder.GROWTH_INPUT).is_file(), reason="campaign data is not in the repository")
def test_growth_record_recomputes_from_the_data() -> None:
    assert recorder.growth_record(DATA_ROOT) == load(GROWTH)


def test_counts_record_recomputes_from_its_sources() -> None:
    missing = [path for path in recorder.COUNT_SOURCES if not (DATA_ROOT / path).is_file()]
    if missing:
        pytest.skip(f"not in this checkout: {', '.join(missing)}")
    if recorder.sha256(DATA_ROOT / recorder.DATABASE) != load(COUNTS)["det_md_baseline"]["source"]["sha256"]:
        pytest.skip("the database here is not the frozen one")
    assert recorder.counts_record(DATA_ROOT) == load(COUNTS)
