"""The Pareto scripts must name the biomass column by its RESOLVED wavelength (#306),
and must do so BIOMASS-ONLY (#310): a Nd_uM/Abs590 value read from a legacy OD600
STORAGE placeholder must still be emitted under its semantic name, not OD600.
"""

import pandas as pd
import pytest

from scripts.three_way_pareto_round2 import _load_endpoint_mean
from scripts.mc_pareto_round2 import _load_endpoint


def _write(tmp_path, name, cols: dict) -> str:
    p = tmp_path / name
    pd.DataFrame({"Condition_ID": ["MPOB_001"], **cols}).to_csv(p, sep="\t", index=False)
    return str(p)


# ---- three_way _load_endpoint_mean ----------------------------------------


def test_3way_od600_request_abs740_file_names_abs740(tmp_path):
    path = _write(tmp_path, "biolog.tsv", {"Abs740_t2_absolute_mean": [0.24]})
    _, col = _load_endpoint_mean(path, "OD600", timepoint="t2")
    assert col == "Abs740_endpoint"  # 740 value, not mislabeled OD600


def test_3way_od600_request_od600_file_stays_od600(tmp_path):
    path = _write(tmp_path, "samewell.tsv", {"OD600_t2_absolute_mean": [0.12]})
    _, col = _load_endpoint_mean(path, "OD600", timepoint="t2")
    assert col == "OD600_endpoint"  # genuine 600 nm


def test_3way_nd_legacy_od600_fallback_stays_semantic(tmp_path):
    # Nd stored under the legacy OD600 placeholder must still be Nd_uM_endpoint, not OD600.
    path = _write(tmp_path, "nd.tsv", {"OD600_t2_absolute_mean": [2.0]})
    _, col = _load_endpoint_mean(path, "Nd_uM", timepoint="t2", fallback="OD600")
    assert col == "Nd_uM_endpoint"


def test_3way_nd_never_resolves_to_abs740(tmp_path):
    # Abs740 is a biomass-only fallback (#310): a Nd request against an Abs740-only file
    # must NOT resolve to Abs740 (it would emit Abs740_endpoint for a Nd axis) — it raises.
    path = _write(tmp_path, "weird.tsv", {"Abs740_t2_absolute_mean": [0.2]})
    with pytest.raises(KeyError):
        _load_endpoint_mean(path, "Nd_uM", timepoint="t2", fallback="OD600")


# ---- mc_pareto _load_endpoint (mean + std) --------------------------------


def test_mc_od600_request_abs740_file_names_abs740(tmp_path):
    path = _write(tmp_path, "biolog.tsv",
                  {"Abs740_t2_absolute_mean": [0.24], "Abs740_t2_absolute_std": [0.01]})
    df, prefix = _load_endpoint(path, "OD600", timepoint="t2")
    assert prefix == "Abs740"
    assert {"Abs740_mean", "Abs740_std"} <= set(df.columns)


def test_mc_samewell_stays_od600(tmp_path):
    path = _write(tmp_path, "samewell.tsv",
                  {"OD600_t2_absolute_mean": [0.12], "OD600_t2_absolute_std": [0.01]})
    df, prefix = _load_endpoint(path, "OD600", timepoint="t2")
    assert prefix == "OD600"
    assert {"OD600_mean", "OD600_std"} <= set(df.columns)


def test_mc_nd_legacy_od600_fallback_stays_semantic(tmp_path):
    path = _write(tmp_path, "nd.tsv",
                  {"OD600_t2_absolute_mean": [2.0], "OD600_t2_absolute_std": [0.1]})
    df, prefix = _load_endpoint(path, "Nd_uM", timepoint="t2", fallback="OD600")
    assert prefix == "Nd_uM"  # not OD600
    assert {"Nd_uM_mean", "Nd_uM_std"} <= set(df.columns)


def test_mc_nd_never_resolves_to_abs740(tmp_path):
    path = _write(tmp_path, "weird.tsv",
                  {"Abs740_t2_absolute_mean": [0.2], "Abs740_t2_absolute_std": [0.01]})
    with pytest.raises(KeyError):
        _load_endpoint(path, "Nd_uM", timepoint="t2", fallback="OD600")


def test_nd_output_name_never_abs740_even_via_fallback(tmp_path):
    # A (nonsensical) caller-supplied fallback='Abs740' must NOT make a Nd axis emit
    # Abs740_* — the output name is gated on measurement=='OD600' (#310).
    path = _write(tmp_path, "weird.tsv",
                  {"Abs740_t2_absolute_mean": [0.2], "Abs740_t2_absolute_std": [0.01]})
    _, prefix = _load_endpoint(path, "Nd_uM", timepoint="t2", fallback="Abs740")
    assert prefix == "Nd_uM"

    path2 = _write(tmp_path, "weird2.tsv", {"Abs740_t2_absolute_mean": [0.2]})
    _, col = _load_endpoint_mean(path2, "Nd_uM", timepoint="t2", fallback="Abs740")
    assert col == "Nd_uM_endpoint"
