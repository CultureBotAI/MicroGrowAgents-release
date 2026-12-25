"""Regression tests for the v16 Nd³⁺ serialization path (#278 / #290).

The original serializer read ``row.get('Nd3+_mM', row.get('Nd3+', 0.0)) * 1000``
off ``combined_protocol``, which carries **neither** ``Nd3+_mM`` nor ``Nd3+`` —
only the already-µM ``Nd3+_uM`` column that :func:`attach_nd3` injects. Both
``.get`` lookups fell through to ``0.0``, so **every well** serialized as Nd = 0
in ``complete_formulations_v16.json`` while the pipetting protocol carried the
real values (#278). These tests pin the producer/consumer agreement and assert
the two fail-loud guards so the zero-fill class cannot return **on the production
(with-Nd) path** — v16 always supplies an ``Nd3+`` factor, so the no-Nd branch of
:func:`attach_nd3` (which legitimately writes ``0.0`` for a frame with no Nd
factor) is never taken:

- :func:`build_formulation` reads ``Nd3+_uM`` directly, raising ``KeyError`` on a
  missing **column** rather than defaulting to zero (#290);
- :func:`attach_nd3` raises on a missing or duplicate ``(Plate, Well)`` **key**
  whenever the source carries ``Nd3+``, so a lookup miss cannot silently write
  ``Nd3+_uM = 0`` upstream (#296).

These are function-level tests of the serialization path — they do not invoke
``main()`` or write/read the JSON file on disk.
"""

import pandas as pd
import pytest

from scripts.generate_v16_maxpro_design_long import attach_nd3, build_formulation


def _protocol_row(**overrides) -> pd.Series:
    """A realistic ``combined_protocol`` row with every column build_formulation reads."""
    base = {
        "Condition_ID": "MPOB_058",
        "MPOB_Condition_Number": 58,
        "Replicate": 1,
        "Plate": "P1",
        "Well": "A1",
        "Type": "experimental",
        "Volume_ml": 0.5,
        "Transfer_ml": 0.48,
        "Total_Phosphate_mM": 2.35,
        "K2HPO4_mM": 1.3,
        "NaH2PO4_mM": 1.05,
        "(NH4)2SO4_mM": 13.17,
        "CoCl2_uM": 75.0,
        "Succinate_mM": 7.73,
        "Methanol_mM": 141.4,
        "PQQ_nM": 362.0,
        "Nd3+_uM": 15.0,
        "Citrate_mM": 0.0456,
    }
    base.update(overrides)
    return pd.Series(base)


# ---- attach_nd3: mM (design/controls) -> µM (protocol) --------------------


def test_attach_nd3_converts_mM_to_uM():
    prot = pd.DataFrame({"Plate": ["P1", "P1"], "Well": ["A1", "B2"]})
    src = pd.DataFrame(
        {"Plate": ["P1", "P1"], "Well": ["A1", "B2"], "Nd3+": [0.015, 0.030]}
    )
    out = attach_nd3(prot, src)
    assert out["Nd3+_uM"].tolist() == [15.0, 30.0]


def test_attach_nd3_zero_when_source_has_no_nd_column():
    prot = pd.DataFrame({"Plate": ["P1"], "Well": ["A1"]})
    src = pd.DataFrame({"Plate": ["P1"], "Well": ["A1"]})  # no 'Nd3+'
    out = attach_nd3(prot, src)
    assert out["Nd3+_uM"].tolist() == [0.0]


def test_attach_nd3_does_not_mutate_input():
    prot = pd.DataFrame({"Plate": ["P1"], "Well": ["A1"]})
    src = pd.DataFrame({"Plate": ["P1"], "Well": ["A1"], "Nd3+": [0.015]})
    attach_nd3(prot, src)
    assert "Nd3+_uM" not in prot.columns


def test_attach_nd3_missing_key_fails_loud():
    """#296: a protocol well absent from the Nd source must raise, not zero-fill."""
    prot = pd.DataFrame({"Plate": ["P1", "P1"], "Well": ["A1", "Z9"]})
    src = pd.DataFrame({"Plate": ["P1"], "Well": ["A1"], "Nd3+": [0.015]})  # Z9 absent
    with pytest.raises(KeyError):
        attach_nd3(prot, src)


def test_attach_nd3_duplicate_key_fails_loud():
    """#296: duplicate source keys make the lookup ambiguous — raise."""
    prot = pd.DataFrame({"Plate": ["P1"], "Well": ["A1"]})
    src = pd.DataFrame(
        {"Plate": ["P1", "P1"], "Well": ["A1", "A1"], "Nd3+": [0.015, 0.030]}
    )
    with pytest.raises(ValueError):
        attach_nd3(prot, src)


# ---- build_formulation: reads Nd3+_uM directly (the #278 regression) -------


def test_build_formulation_reads_nd_uM_not_zero():
    """The exact #278 scenario: a row with Nd3+_uM but no Nd3+_mM / Nd3+."""
    row = _protocol_row()
    assert "Nd3+_mM" not in row.index and "Nd3+" not in row.index
    formulation = build_formulation(0, row)
    # The old code returned 0.0 here; the fix must return the real value.
    assert formulation["concentrations"]["Nd3+_uM"] == 15.0


def test_build_formulation_variable_nd_per_well():
    for dose in (0.235, 15.0, 29.907):
        formulation = build_formulation(0, _protocol_row(**{"Nd3+_uM": dose}))
        assert formulation["concentrations"]["Nd3+_uM"] == dose


def test_build_formulation_missing_nd_column_fails_loud():
    """#290: a missing Nd3+_uM must raise, not silently serialize 0."""
    row = _protocol_row().drop(labels=["Nd3+_uM"])
    with pytest.raises(KeyError):
        build_formulation(0, row)


def test_build_formulation_run_id_is_one_based():
    assert build_formulation(0, _protocol_row())["run_id"] == 1
    assert build_formulation(41, _protocol_row())["run_id"] == 42


def test_build_formulation_missing_citrate_uses_default():
    """Citrate is the one field with a documented default (0.0456 mM)."""
    row = _protocol_row().drop(labels=["Citrate_mM"])
    assert build_formulation(0, row)["concentrations"]["Citrate_mM"] == 0.0456


def test_build_formulation_control_defaults_zero():
    """Controls carry no MPOB_Condition_Number / Replicate — both default to 0."""
    row = _protocol_row(Type="ctrl_media").drop(labels=["MPOB_Condition_Number", "Replicate"])
    formulation = build_formulation(0, row)
    assert formulation["condition_number"] == 0
    assert formulation["replicate"] == 0
    assert formulation["type"] == "ctrl_media"


# ---- serialization consistency: attach_nd3 -> build_formulation ----------
# (function-level, not a full main()/JSON round-trip — see module docstring)


def test_attach_then_serialize_agree_experimental_and_control():
    protocol = pd.DataFrame(
        {
            "Plate": ["P1", "P1"],
            "Well": ["A1", "D6"],
            "Type": ["experimental", "ctrl_media"],
        }
    )
    # design/controls carry Nd³⁺ in mM: 30 µM experimental, 15 µM control.
    src = pd.DataFrame(
        {
            "Plate": ["P1", "P1"],
            "Well": ["A1", "D6"],
            "Nd3+": [0.030, 0.015],
        }
    )
    combined = attach_nd3(protocol, src)
    # fill the remaining columns build_formulation needs
    for col, val in _protocol_row().items():
        if col not in combined.columns:
            combined[col] = val

    for _, row in combined.iterrows():
        formulation = build_formulation(0, row)
        # the serialized value must equal the protocol's own Nd3+_uM column
        assert formulation["concentrations"]["Nd3+_uM"] == pytest.approx(row["Nd3+_uM"])

    # and the two wells must differ — proving it is not a constant zero-fill
    nds = [build_formulation(0, r)["concentrations"]["Nd3+_uM"] for _, r in combined.iterrows()]
    assert nds == [30.0, 15.0]
