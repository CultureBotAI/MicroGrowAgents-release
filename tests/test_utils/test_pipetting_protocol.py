"""Tests for pipetting protocol generator.

Tests generation of liquid handling instructions for experimental designs.
"""

import pandas as pd

from microgrowagents.utils.pipetting_protocol import (
    PipettingProtocolGenerator,
    generate_pipetting_protocol,
    create_data_collection_template,
)


class TestPipettingProtocolGenerator:
    """Test PipettingProtocolGenerator class."""

    def test_initialization(self):
        """Test generator initialization."""
        gen = PipettingProtocolGenerator()
        assert gen is not None

    def test_generate_basic_protocol(self):
        """Test generating basic pipetting protocol."""
        gen = PipettingProtocolGenerator()

        design = pd.DataFrame({
            "Methanol": [100.0, 200.0, 300.0],
            "Succinate": [10.0, 20.0, 30.0]
        })

        plates = [
            {
                "plate_id": "Plate_1",
                "layout": {
                    "A2": {"condition_id": "Condition_001"},
                    "A3": {"condition_id": "Condition_002"},
                    "A4": {"condition_id": "Condition_003"}
                },
                "controls": {
                    "A1": {"type": "negative", "description": "Blank"}
                }
            }
        ]

        protocol = gen.generate_protocol(design, plates)

        assert len(protocol) == 3  # 3 conditions
        assert protocol[0]["Plate"] == "Plate_1"
        assert protocol[0]["Well"] == "A2"
        assert protocol[0]["Condition_ID"] == "Condition_001"
        assert protocol[0]["Methanol"] == 100.0
        assert protocol[0]["Succinate"] == 10.0

    def test_protocol_with_units(self):
        """Test protocol generation with units."""
        gen = PipettingProtocolGenerator(include_units=True)

        design = pd.DataFrame({
            "Methanol": [100.0],
            "PQQ": [500.0]
        })

        units = {
            "Methanol": "mM",
            "PQQ": "nM"
        }

        plates = [
            {
                "plate_id": "Plate_1",
                "layout": {
                    "A2": {"condition_id": "Condition_001"}
                },
                "controls": {}
            }
        ]

        protocol = gen.generate_protocol(design, plates, units=units)

        assert protocol[0]["Methanol"] == "100.0 mM"
        assert protocol[0]["PQQ"] == "500.0 nM"

    def test_protocol_with_block_labels(self):
        """Test protocol with block assignments."""
        gen = PipettingProtocolGenerator()

        design = pd.DataFrame({
            "X": [1.0, 2.0, 3.0, 4.0]
        })

        plates = [
            {
                "plate_id": "Plate_1",
                "layout": {
                    "A2": {"condition_id": "Condition_001", "block": 1},
                    "A3": {"condition_id": "Condition_002", "block": 1},
                    "A4": {"condition_id": "Condition_003", "block": 2},
                    "A5": {"condition_id": "Condition_004", "block": 2}
                },
                "controls": {}
            }
        ]

        protocol = gen.generate_protocol(design, plates)

        assert protocol[0]["Block"] == 1
        assert protocol[1]["Block"] == 1
        assert protocol[2]["Block"] == 2
        assert protocol[3]["Block"] == 2

    def test_protocol_sorted_by_well(self):
        """Test that protocol is sorted by plate and well."""
        gen = PipettingProtocolGenerator()

        design = pd.DataFrame({
            "X": [1.0, 2.0, 3.0]
        })

        plates = [
            {
                "plate_id": "Plate_1",
                "layout": {
                    "B3": {"condition_id": "Condition_002"},
                    "A5": {"condition_id": "Condition_001"},
                    "C2": {"condition_id": "Condition_003"}
                },
                "controls": {}
            }
        ]

        protocol = gen.generate_protocol(design, plates)

        # Should be sorted: A5, B3, C2
        assert protocol[0]["Well"] == "A5"
        assert protocol[1]["Well"] == "B3"
        assert protocol[2]["Well"] == "C2"

    def test_export_to_csv(self):
        """Test exporting protocol to CSV."""
        import tempfile
        from pathlib import Path

        gen = PipettingProtocolGenerator()

        design = pd.DataFrame({"X": [1.0, 2.0]})

        plates = [
            {
                "plate_id": "Plate_1",
                "layout": {
                    "A2": {"condition_id": "Condition_001"},
                    "A3": {"condition_id": "Condition_002"}
                },
                "controls": {}
            }
        ]

        protocol = gen.generate_protocol(design, plates)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "protocol.csv"
            gen.export_to_csv(protocol, output_path)

            assert output_path.exists()

            # Load and verify
            df = pd.read_csv(output_path)
            assert len(df) == 2
            assert "Plate" in df.columns
            assert "Well" in df.columns
            assert "Condition_ID" in df.columns
            assert "X" in df.columns

    def test_multiple_plates(self):
        """Test protocol generation for multiple plates."""
        gen = PipettingProtocolGenerator()

        design = pd.DataFrame({
            "X": [1.0, 2.0, 3.0, 4.0]
        })

        plates = [
            {
                "plate_id": "Plate_1",
                "layout": {
                    "A2": {"condition_id": "Condition_001"},
                    "A3": {"condition_id": "Condition_002"}
                },
                "controls": {}
            },
            {
                "plate_id": "Plate_2",
                "layout": {
                    "A2": {"condition_id": "Condition_003"},
                    "A3": {"condition_id": "Condition_004"}
                },
                "controls": {}
            }
        ]

        protocol = gen.generate_protocol(design, plates)

        assert len(protocol) == 4
        assert protocol[0]["Plate"] == "Plate_1"
        assert protocol[2]["Plate"] == "Plate_2"


class TestGeneratePipettingProtocol:
    """Test standalone generate_pipetting_protocol function."""

    def test_basic_generation(self):
        """Test basic protocol generation."""
        design = pd.DataFrame({
            "A": [1.0, 2.0],
            "B": [10.0, 20.0]
        })

        plates = [
            {
                "plate_id": "Test",
                "layout": {
                    "A2": {"condition_id": "Condition_001"},
                    "A3": {"condition_id": "Condition_002"}
                },
                "controls": {}
            }
        ]

        protocol = generate_pipetting_protocol(design, plates)

        assert len(protocol) == 2
        assert isinstance(protocol, list)
        assert all(isinstance(row, dict) for row in protocol)


class TestDataCollectionTemplate:
    """Test data collection template generation."""

    def test_create_template(self):
        """Test creating data collection template."""
        plates = [
            {
                "plate_id": "Plate_1",
                "layout": {
                    "A2": {"condition_id": "Condition_001"},
                    "A3": {"condition_id": "Condition_002"}
                },
                "controls": {
                    "A1": {"type": "negative", "description": "Blank"}
                }
            }
        ]

        timepoints = ["8h", "24h", "32h"]
        template = create_data_collection_template(plates, timepoints=timepoints)

        # Should have 3 wells × 3 timepoints = 9 rows
        assert len(template) == 9

        # Check structure
        assert all("Plate" in row for row in template)
        assert all("Well" in row for row in template)
        assert all("Timepoint" in row for row in template)
        assert all("OD600" in row for row in template)

        # Check that each well appears 3 times (once per timepoint)
        wells = [row["Well"] for row in template]
        assert wells.count("A1") == 3
        assert wells.count("A2") == 3
        assert wells.count("A3") == 3

    def test_template_default_timepoints(self):
        """Test template with default timepoints."""
        plates = [
            {
                "plate_id": "Test",
                "layout": {"A2": {"condition_id": "Condition_001"}},
                "controls": {}
            }
        ]

        template = create_data_collection_template(plates)

        # Default should be 3 timepoints
        assert len(template) == 3
        assert set(row["Timepoint"] for row in template) == {"8h", "24h", "32h"}

    def test_template_custom_measurements(self):
        """Test template with custom measurement columns."""
        plates = [
            {
                "plate_id": "Test",
                "layout": {"A2": {"condition_id": "Condition_001"}},
                "controls": {}
            }
        ]

        measurement_cols = ["OD600", "Fluorescence", "pH"]
        template = create_data_collection_template(
            plates,
            timepoints=["24h"],
            measurement_cols=measurement_cols
        )

        assert len(template) == 1
        assert "OD600" in template[0]
        assert "Fluorescence" in template[0]
        assert "pH" in template[0]

    def test_export_template_to_csv(self):
        """Test exporting template to CSV."""
        import tempfile
        from pathlib import Path

        plates = [
            {
                "plate_id": "Test",
                "layout": {"A2": {"condition_id": "Condition_001"}},
                "controls": {}
            }
        ]

        template = create_data_collection_template(plates, timepoints=["24h"])

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "template.csv"
            df = pd.DataFrame(template)
            df.to_csv(output_path, index=False)

            assert output_path.exists()

            # Load and verify
            loaded = pd.read_csv(output_path)
            assert len(loaded) == 1
            assert "Plate" in loaded.columns
            assert "Timepoint" in loaded.columns
