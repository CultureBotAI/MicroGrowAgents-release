"""Tests for plate layout utilities.

Tests plate layout generation for 96-well plates with control placement.
"""

import numpy as np
import pandas as pd
import pytest

from microgrowagents.utils.plate_layout import (
    PlateLayoutGenerator,
    assign_to_96well_plates,
    format_well_position,
    parse_well_position,
)


class TestWellPositionFormatting:
    """Test well position formatting and parsing."""

    def test_format_well_position(self):
        """Test formatting row/col to well position."""
        assert format_well_position(0, 0) == "A1"
        assert format_well_position(0, 11) == "A12"
        assert format_well_position(7, 0) == "H1"
        assert format_well_position(7, 11) == "H12"
        assert format_well_position(3, 5) == "D6"

    def test_parse_well_position(self):
        """Test parsing well position to row/col."""
        assert parse_well_position("A1") == (0, 0)
        assert parse_well_position("A12") == (0, 11)
        assert parse_well_position("H1") == (7, 0)
        assert parse_well_position("H12") == (7, 11)
        assert parse_well_position("D6") == (3, 5)

    def test_format_parse_roundtrip(self):
        """Test that format and parse are inverses."""
        for row in range(8):
            for col in range(12):
                well = format_well_position(row, col)
                parsed_row, parsed_col = parse_well_position(well)
                assert parsed_row == row
                assert parsed_col == col

    def test_parse_invalid_well(self):
        """Test parsing invalid well positions."""
        with pytest.raises(ValueError):
            parse_well_position("Z1")  # Invalid row
        with pytest.raises(ValueError):
            parse_well_position("A13")  # Invalid column
        with pytest.raises(ValueError):
            parse_well_position("A0")  # Column must be 1-12


class TestPlateLayoutGenerator:
    """Test PlateLayoutGenerator class."""

    def test_initialization(self):
        """Test generator initialization."""
        gen = PlateLayoutGenerator(wells_per_plate=96, controls_per_plate=4)
        assert gen.wells_per_plate == 96
        assert gen.controls_per_plate == 4
        assert gen.conditions_per_plate == 92

    def test_default_control_positions(self):
        """Test default control positions are corners."""
        gen = PlateLayoutGenerator()
        controls = gen.get_default_controls()

        assert "A1" in controls
        assert "A12" in controls
        assert "H1" in controls
        assert "H12" in controls
        assert len(controls) == 4

    def test_custom_control_positions(self):
        """Test custom control positions."""
        custom_controls = {
            "A1": {"type": "negative", "description": "Blank"},
            "B1": {"type": "positive", "description": "Max growth"}
        }
        gen = PlateLayoutGenerator(controls_per_plate=2)
        gen.set_custom_controls(custom_controls)

        assert gen.controls == custom_controls

    def test_generate_single_plate(self):
        """Test generating layout for single plate."""
        gen = PlateLayoutGenerator()

        # Create test design
        design = pd.DataFrame({
            "X": [0.1, 0.2, 0.3, 0.4],
            "Y": [1.0, 2.0, 3.0, 4.0]
        })

        plates = gen.generate_plate_layouts(design, plate_prefix="Test")

        assert len(plates) == 1
        plate = plates[0]
        assert plate["plate_id"] == "Test_1"
        assert len(plate["layout"]) == 4  # 4 conditions
        assert len(plate["controls"]) == 4  # 4 controls

    def test_generate_multiple_plates(self):
        """Test generating layouts for multiple plates."""
        gen = PlateLayoutGenerator()

        # Create large design (needs 3 plates)
        n_conditions = 240
        design = pd.DataFrame({
            "X": np.random.rand(n_conditions),
            "Y": np.random.rand(n_conditions)
        })

        plates = gen.generate_plate_layouts(design, plate_prefix="MaxPro")

        assert len(plates) == 3
        assert plates[0]["plate_id"] == "MaxPro_1"
        assert plates[1]["plate_id"] == "MaxPro_2"
        assert plates[2]["plate_id"] == "MaxPro_3"

        # First two plates should be full
        assert len(plates[0]["layout"]) == 92
        assert len(plates[1]["layout"]) == 92

        # Third plate has remainder
        assert len(plates[2]["layout"]) == 56

    def test_well_assignment_order(self):
        """Test that wells are assigned in correct order."""
        gen = PlateLayoutGenerator()

        design = pd.DataFrame({
            "X": [1.0, 2.0, 3.0, 4.0, 5.0]
        })

        plates = gen.generate_plate_layouts(design)
        plate = plates[0]

        # Controls are in corners
        assert "A1" in plate["controls"]
        assert "A12" in plate["controls"]
        assert "H1" in plate["controls"]
        assert "H12" in plate["controls"]

        # Conditions start at A2
        assert "A2" in plate["layout"]
        assert plate["layout"]["A2"]["condition_id"] == "Condition_001"

    def test_block_labels_preserved(self):
        """Test that block labels are preserved in layout."""
        gen = PlateLayoutGenerator()

        design = pd.DataFrame({
            "X": [1.0, 2.0, 3.0, 4.0]
        })
        block_labels = [1, 1, 2, 2]

        plates = gen.generate_plate_layouts(
            design,
            block_labels=block_labels,
            plate_prefix="Blocked"
        )

        plate = plates[0]
        # Check that block labels are in layout
        for well, details in plate["layout"].items():
            cond_num = int(details["condition_id"].split("_")[1])
            expected_block = block_labels[cond_num - 1]
            assert details.get("block") == expected_block

    def test_export_to_csv(self):
        """Test exporting plate layout to CSV."""
        import tempfile
        from pathlib import Path

        gen = PlateLayoutGenerator()
        design = pd.DataFrame({"X": [1.0, 2.0, 3.0]})
        plates = gen.generate_plate_layouts(design)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "layout.csv"
            gen.export_plate_csv(plates[0], output_path)

            # Check file exists
            assert output_path.exists()

            # Load and verify
            df = pd.read_csv(output_path, index_col=0)
            assert df.shape == (8, 12)  # 8 rows, 12 columns
            assert df.index.tolist() == list("ABCDEFGH")
            # Columns are read as strings from CSV
            assert df.columns.tolist() == [str(i) for i in range(1, 13)]

            # Check controls are in corners
            assert "CTRL_NEGATIVE" in df.iloc[0, 0]  # A1
            assert "CTRL_NEGATIVE" in df.iloc[0, 11]  # A12
            assert "CTRL_MEDIA" in df.iloc[7, 0]  # H1
            assert "CTRL_MEDIA" in df.iloc[7, 11]  # H12


class TestAssignTo96WellPlates:
    """Test standalone assign_to_96well_plates function."""

    def test_basic_assignment(self):
        """Test basic plate assignment."""
        design = pd.DataFrame({
            "X": [0.1, 0.2, 0.3],
            "Y": [1.0, 2.0, 3.0]
        })

        plates = assign_to_96well_plates(design)

        assert len(plates) == 1
        assert len(plates[0]["layout"]) == 3
        assert len(plates[0]["controls"]) == 4

    def test_with_block_labels(self):
        """Test assignment with block labels."""
        design = pd.DataFrame({
            "X": [0.1, 0.2, 0.3, 0.4]
        })
        block_labels = [1, 1, 2, 2]

        plates = assign_to_96well_plates(
            design,
            block_labels=block_labels,
            plate_prefix="Test"
        )

        plate = plates[0]
        for well, details in plate["layout"].items():
            assert "block" in details

    def test_custom_controls(self):
        """Test assignment with custom controls."""
        design = pd.DataFrame({"X": [1.0, 2.0]})
        custom_controls = {
            "A1": {"type": "blank", "description": "No bacteria"}
        }

        plates = assign_to_96well_plates(
            design,
            controls=custom_controls,
            controls_per_plate=1
        )

        assert len(plates[0]["controls"]) == 1
        assert "A1" in plates[0]["controls"]
