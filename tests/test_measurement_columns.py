"""Tests for name-agnostic measurement-column resolution — issue #84.

Every analysis output is written under a generic `OD600_*` name and renamed afterwards by
`postprocess_measurement_data.py` to the real quantity. So a statistics file may carry
either name, and five consumers grew their own copy of the same fallback logic.

One of those paths was wrong rather than merely ambiguous: the round-2 Biolog growth
adapter never declared its measurement type, so its columns say `OD600` while holding
**740 nm**. Fixing that means renaming a column on the path that produces Figure 8 and
Table 1, so these tests defend the property that makes the rename safe — a consumer asks
for the QUANTITY and gets whichever name the file uses.
"""

from __future__ import annotations

import pandas as pd
import pytest

from microgrowagents.analysis.columns import (
    LEGACY_PREFIX,
    MeasurementColumnError,
    candidate_prefixes,
    declared_measurement_type,
    endpoint_columns,
    find_column,
)


def _stats(prefix: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Condition_ID": ["MPOB_001"],
            f"{prefix}_t2_absolute_mean": [0.5],
            f"{prefix}_t2_absolute_std": [0.01],
        }
    )


# --------------------------------------------------------------------------
# The same request resolves against either naming state
# --------------------------------------------------------------------------


def test_canonical_name_is_found():
    df = _stats("Abs740")
    assert find_column(df, "biomass_740", "t2_absolute_mean") == "Abs740_t2_absolute_mean"


def test_legacy_placeholder_is_found_for_the_same_request():
    """A file postprocess never touched must still resolve — that is the whole point."""
    df = _stats(LEGACY_PREFIX)
    assert find_column(df, "biomass_740", "t2_absolute_mean") == "OD600_t2_absolute_mean"


def test_canonical_wins_when_both_are_present():
    df = _stats("Abs740")
    df["OD600_t2_absolute_mean"] = [9.9]
    assert find_column(df, "biomass_740", "t2_absolute_mean") == "Abs740_t2_absolute_mean"


def test_nd_and_od590_resolve_to_their_own_names():
    assert find_column(_stats("Nd_uM"), "nd_remaining", "t2_absolute_mean").startswith("Nd_uM")
    assert find_column(_stats("Abs590"), "od_590", "t2_absolute_mean").startswith("Abs590")
    # legacy alias still resolves for old find_column CALLERS (not sidecars, which carry the
    # modality id mod:r2_redox_590 and must be regenerated — see columns.py / test_measurement_modality)
    assert find_column(_stats("Abs590"), "redox_590", "t2_absolute_mean").startswith("Abs590")


def test_endpoint_columns_returns_mean_and_std_together():
    mean, std = endpoint_columns(_stats("Abs740"), "biomass_740")
    assert mean.endswith("mean") and std.endswith("std")


# --------------------------------------------------------------------------
# Failures are loud and say what was tried
# --------------------------------------------------------------------------


def test_missing_column_raises_rather_than_returning_none():
    """A silent miss becomes a KeyError deep in an analysis, or a wrong-column fallback."""
    with pytest.raises(MeasurementColumnError) as exc:
        find_column(_stats("Abs740"), "biomass_740", "t9_absolute_mean")
    assert "Tried" in str(exc.value)


def test_error_lists_the_candidates_and_what_is_present():
    with pytest.raises(MeasurementColumnError) as exc:
        find_column(_stats("Abs740"), "nd_remaining", "t2_absolute_mean")
    msg = str(exc.value)
    assert "Nd_uM_t2_absolute_mean" in msg
    assert "Abs740_t2_absolute_mean" in msg, "must show what IS there, not only what is not"


def test_unknown_quantity_raises_with_the_declared_set():
    with pytest.raises(MeasurementColumnError, match="unknown quantity"):
        candidate_prefixes("no_such_quantity")


# --------------------------------------------------------------------------
# The directory marker orders the candidates
# --------------------------------------------------------------------------


def test_declared_marker_is_read_when_present(tmp_path):
    (tmp_path / ".measurement_type").write_text("Abs590\n")
    assert declared_measurement_type(tmp_path) == "Abs590"


def test_absent_marker_is_none_not_od600(tmp_path):
    """Its absence means EITHER 'really OD600' OR 'nobody declared it'.

    Collapsing that ambiguity to "OD600" is precisely how 740 nm data ended up under a
    600 nm name, so the reader must see the ambiguity rather than a default.
    """
    assert declared_measurement_type(tmp_path) is None


def test_empty_marker_is_none(tmp_path):
    (tmp_path / ".measurement_type").write_text("   \n")
    assert declared_measurement_type(tmp_path) is None


def test_declared_marker_is_tried_before_the_static_table(tmp_path):
    """The file is better evidence about its own columns than a static mapping."""
    (tmp_path / ".measurement_type").write_text("Abs740")
    order = candidate_prefixes("biomass_740", tmp_path)
    assert order[0] == "Abs740"


def test_legacy_is_always_a_last_resort():
    """OD600 is correct for round-1 growth and wrong for the Biolog, so it never wins."""
    for quantity in ("biomass_740", "od_590", "nd_remaining"):
        order = candidate_prefixes(quantity)
        assert order[-1] == LEGACY_PREFIX, (quantity, order)
