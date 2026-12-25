"""A generated plate layout never puts two runs in one well (#1272).

The v10, v11, v12 and v16 generators, and the template derived from v11, drew each plate's
wells in sorted plate order and assigned the joined list to the design rows by position. The
rows cycle through the plates, so most rows received a well drawn for another plate, and
wells repeated within a plate: v10's protocol puts 288 runs on 197 plate-wells.

The historical generators stay unchanged: the round-1 replay compares their regenerated
outputs with the recorded ones. These tests pin four things:

- each historical copy still draws its recorded wells, in order;
- the template draws the same wells as before but gives each plate's draws to that plate's
  own rows;
- the design validation can check that no plate-well holds two runs, and its default report
  is the one the historical generators recorded;
- the library's own fallback well assignment refuses a layout that would put two runs in
  one well, and keeps every layout that never did (#1300).
"""

import hashlib
import importlib

import numpy as np
import pandas as pd
import pytest

from microgrowagents.utils.pipetting_protocol import generate_v6_style_pipetting_protocol
from microgrowagents.utils.schema_validation import validate_design_output
from scripts.TEMPLATE_generate_vXX_maxpro_design_long import assign_randomized_wells

# The control positions that every generator's seed-42 draw gives, as recorded in
# control_mapping_v10.csv and control_mapping_v16.csv.
CONTROLS = ["G02", "G06", "G09", "H11"]
ALL_WELLS = [f"{row}{col:02d}" for row in "ABCDEFGH" for col in range(1, 13)]
FACTORS = {
    "Total_Phosphate": 25.0,
    "(NH4)2SO4": 50.0,
    "CoCl2": 0.05,
    "Succinate": 75.0,
    "Methanol": 150.0,
    "PQQ": 0.001,
}


def round_robin_design(n_conditions: int, n_replicates: int, n_plates: int) -> pd.DataFrame:
    """Runs ordered by condition and replicate, with run i on plate (i mod n_plates) + 1.

    This is how ``MaxProOptBlockAgent._distribute_replicates_across_plates`` spreads the
    replicated design over plates before a generator assigns wells.
    """
    rows: list[dict[str, object]] = []
    for condition in range(1, n_conditions + 1):
        for replicate in range(1, n_replicates + 1):
            i = len(rows)
            rows.append(
                {
                    "Condition_ID": f"MPOB_{condition:03d}",
                    "MPOB_Condition_Number": condition,
                    "Replicate": replicate,
                    "Plate": f"Plate_{i % n_plates + 1}",
                    **FACTORS,
                }
            )
    return pd.DataFrame(rows)


def runs_in_used_plate_wells(layout: pd.DataFrame) -> int:
    """How many runs share a plate-well with an earlier run."""
    return int(layout.duplicated(subset=["Plate", "Well"]).sum())


# v10-v12 shape (69 conditions x 4 replicates on 3 plates) and v16 shape (70 x 4 on 4).
SHAPES = [(69, 4, 3), (70, 4, 4)]
V10_WELLS_SHA256 = "f2294d7f1196aeeb6b424d49e41eb324b402cd66a67ff7560b049aafcd5e8c25"
V16_WELLS_SHA256 = "968c7f045f7d3d3376eff2034b4e8b3f09d54c4663a0578a8de52aa7856bc61d"


@pytest.mark.parametrize(
    ("version", "shape", "distinct", "wells_sha256"),
    [
        ("10", SHAPES[0], 185, V10_WELLS_SHA256),
        ("11", SHAPES[0], 185, V10_WELLS_SHA256),
        ("12", SHAPES[0], 185, V10_WELLS_SHA256),
        ("16", SHAPES[1], 209, V16_WELLS_SHA256),
    ],
)
def test_frozen_copies_still_draw_their_recorded_wells(version, shape, distinct, wells_sha256):
    """Each historical function keeps its defect; its recorded outputs depend on it.

    With the recorded controls and seed 42, each copy reproduces its recorded replicate
    mapping's wells in order. The digest is the sha256 of the comma-joined Well column of
    replicate_mapping_v10.csv (also v11's and v12's) and of replicate_mapping_v16.csv, checked
    against those files on 2026-10-08 (#1306). They put 276 runs on 185 plate-wells, and 280
    on 209, the counts #1272 records.
    """
    module = importlib.import_module(f"scripts.generate_v{version}_maxpro_design_long")
    layout = module.assign_randomized_wells(round_robin_design(*shape), CONTROLS, seed=42)
    assert layout["Well"].tolist()[:4] == ["B05", "A01", "A04", "B03"]
    assert hashlib.sha256(",".join(layout["Well"]).encode()).hexdigest() == wells_sha256
    assert len(layout) - runs_in_used_plate_wells(layout) == distinct


@pytest.mark.parametrize("shape", SHAPES)
def test_template_gives_every_run_its_own_well(shape):
    design = round_robin_design(*shape)
    layout = assign_randomized_wells(design, CONTROLS, seed=42)

    assert runs_in_used_plate_wells(layout) == 0
    assert not layout["Well"].isin(CONTROLS).any()
    assert layout["Well"].isin(ALL_WELLS).all()
    pd.testing.assert_frame_equal(layout.drop(columns="Well"), design)


@pytest.mark.parametrize("shape", SHAPES)
def test_template_keeps_the_draws_and_gives_each_plate_its_own(shape):
    """Each plate's k-th run takes the k-th well drawn for that plate, in the old order."""
    design = round_robin_design(*shape)
    layout = assign_randomized_wells(design, CONTROLS, seed=42)

    np.random.seed(42 + 100)
    available = [w for w in ALL_WELLS if w not in CONTROLS]
    for plate in sorted(design["Plate"].unique()):
        on_plate = layout["Plate"] == plate
        drawn = np.random.choice(available, size=int(on_plate.sum()), replace=False).tolist()
        assert layout.loc[on_plate, "Well"].tolist() == drawn


def test_template_layout_is_reproducible():
    design = round_robin_design(69, 4, 3)
    first = assign_randomized_wells(design, CONTROLS, seed=7)
    np.random.seed(0)
    second = assign_randomized_wells(design, CONTROLS, seed=7)
    pd.testing.assert_frame_equal(first, second)


def test_template_refuses_a_plate_with_more_runs_than_free_wells():
    design = round_robin_design(93, 1, 1)
    with pytest.raises(ValueError, match="Not enough available wells on Plate_1"):
        assign_randomized_wells(design, CONTROLS, seed=42)


def protocol_rows(plate_wells):
    """A minimal protocol that passes every other check of the design validation."""
    return pd.DataFrame(
        [
            {
                "Plate": plate,
                "Well": well,
                "Condition_ID": f"MPOB_{i + 1:03d}",
                "Type": "experimental",
                "Replicate": 1,
                "Volume_ml": 0.5,
                "Transfer_ml": 0.48,
                "Total_Phosphate_mM": 25.0,
                "K2HPO4_mM": 14.1,
                "NaH2PO4_mM": 10.9,
                "(NH4)2SO4_mM": 50.0,
                "CoCl2_uM": 50.0,
                "Succinate_mM": 75.0,
                "Methanol_mM": 150.0,
                "PQQ_nM": 1000.0,
            }
            for i, (plate, well) in enumerate(plate_wells)
        ]
    )


METADATA = {
    "design_id": "vXX",
    "design_method": "MAXPRO_OPTIMAL",
    "n_unique_conditions": 3,
    "n_replicates": 1,
    "n_total_runs": 3,
    "n_plates": 2,
}
UNIQUE = [("Plate_1", "A01"), ("Plate_2", "A01"), ("Plate_1", "A02")]
REUSED = [("Plate_1", "A01"), ("Plate_2", "A01"), ("Plate_1", "A01")]


def test_validation_passes_unique_plate_wells_when_asked():
    result = validate_design_output(protocol_rows(UNIQUE), METADATA, check_unique_wells=True)
    assert result["status"] == "PASS", result["errors"]
    assert result["validated_columns"]["Plate+Well"] == "✓ 3/3 unique"


def test_validation_fails_a_reused_plate_well_when_asked():
    result = validate_design_output(protocol_rows(REUSED), METADATA, check_unique_wells=True)
    assert result["status"] == "FAIL"
    assert result["errors"] == ["Plate+Well: Plate_1 A01 holds 2 runs (rows 0, 2)"]
    assert result["validated_columns"]["Plate+Well"] == "✗ 2/3 unique"


@pytest.mark.parametrize(
    "missing",
    [np.nan, None, pd.NA],
    ids=["float-nan", "none", "pd-na"],
)
def test_validation_reports_runs_without_a_well_on_their_own(missing):
    """A missing well is never grouped as a shared well, whatever its type (#1306)."""
    rows = protocol_rows([("Plate_1", "A01"), ("Plate_1", "A02"), ("Plate_1", "A03")])
    rows["Well"] = pd.Series(["A01", missing, missing], dtype=object)
    result = validate_design_output(rows, METADATA, check_unique_wells=True)
    unique_errors = [error for error in result["errors"] if error.startswith("Plate+Well")]
    assert unique_errors == ["Plate+Well: 2 runs have no plate or no well"]
    assert result["validated_columns"]["Plate+Well"] == "✗ 1/3 unique"


def test_validation_reports_runs_without_a_well_in_a_float_column():
    """An all-blank Well column reads back as float NaN; it is not three unique wells."""
    rows = protocol_rows(UNIQUE)
    rows["Well"] = np.nan
    result = validate_design_output(rows, METADATA, check_unique_wells=True)
    assert "Plate+Well: 3 runs have no plate or no well" in result["errors"]
    assert result["validated_columns"]["Plate+Well"] == "✗ 0/3 unique"


def test_validation_reports_a_single_run_without_a_well():
    rows = protocol_rows(UNIQUE)
    rows["Well"] = pd.Series(["A01", None, "A02"], dtype=object)
    result = validate_design_output(rows, METADATA, check_unique_wells=True)
    assert "Plate+Well: 1 run has no plate or no well" in result["errors"]


def test_validation_names_the_missing_column():
    rows = protocol_rows(UNIQUE).drop(columns="Well")
    result = validate_design_output(rows, METADATA, check_unique_wells=True)
    assert result["validated_columns"]["Plate+Well"] == "✗ missing Well"
    assert "Plate+Well: no Well column to check" in result["errors"]


# The report that validate_design_output gave before #1272 for the REUSED protocol, without
# its machine-specific schema_path. Historical generators call the validation without the
# check, and the round-1 replay compares their reports with the recorded ones.
RECORDED_DEFAULT_REPORT = {
    "status": "PASS",
    "design_id": "vXX",
    "n_runs_validated": 3,
    "n_errors": 0,
    "errors": [],
    "validated_columns": {
        "Plate": "✓ 3/3 valid",
        "Well": "✓ 3/3 valid",
        "Condition_ID": "✓ 3/3 valid",
        "Replicate": "✓ range 0-10",
        "CoCl2_uM": "✓ range 50.0000-50.00 µM",
        "PQQ_nM": "✓ range 1000.00-1000.00 nM",
        "Succinate_mM": "✓ range 75.00-75.00 mM",
    },
}


def test_validation_default_report_is_unchanged():
    """The default report equals the one the code gave before #1272, field for field (#1306)."""
    default = validate_design_output(protocol_rows(REUSED), METADATA)
    assert default == validate_design_output(
        protocol_rows(REUSED), METADATA, check_unique_wells=False
    )
    assert default.pop("schema_path").endswith("experimental_design_schema.yaml")
    assert default == RECORDED_DEFAULT_REPORT


def test_library_fallback_refuses_wells_that_would_be_reused():
    """Without a Well column the library numbers each plate's runs and assigns by position (#1300)."""
    design = round_robin_design(2, 4, 4)
    with pytest.raises(ValueError, match="would put more than one run in a well"):
        generate_v6_style_pipetting_protocol(design)


def test_library_fallback_keeps_layouts_that_never_reused_a_well():
    """The v9 shape (276 runs, 3 plates) never collided, so its wells stay as generated."""
    design = round_robin_design(69, 4, 3)
    protocol = generate_v6_style_pipetting_protocol(design)

    assert runs_in_used_plate_wells(protocol) == 0
    head = list(zip(protocol["Plate"], protocol["Well"]))[:4]
    assert head == [("Plate_1", "A01"), ("Plate_2", "A02"), ("Plate_3", "A03"), ("Plate_1", "A04")]


@pytest.mark.parametrize(
    ("n_plates", "runs_per_plate"),
    [(3, 92), (3, 23), (2, 45), (5, 19), (4, 70), (4, 74), (2, 92), (2, 4)],
)
def test_library_fallback_collides_exactly_when_the_counts_share_a_factor(
    n_plates, runs_per_plate
):
    """With equal plates in round-robin order, run j takes well j mod m of plate j mod p.

    Those pairs are all distinct exactly when p and m are coprime (#1306), so the guard
    accepts coprime shapes and refuses the rest.
    """
    design = round_robin_design(n_plates * runs_per_plate, 1, n_plates)
    if np.gcd(n_plates, runs_per_plate) == 1:
        assert runs_in_used_plate_wells(generate_v6_style_pipetting_protocol(design)) == 0
    else:
        with pytest.raises(ValueError, match="would put more than one run in a well"):
            generate_v6_style_pipetting_protocol(design)
