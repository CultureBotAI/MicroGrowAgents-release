"""Plate layout utilities for 96-well experimental designs.

Provides utilities for converting experimental designs to 96-well plate layouts
with control placement, compatible with existing LHS output formats.

Author: MicroGrowAgents Team
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd


def format_well_position(row: int, col: int) -> str:
    """
    Format row and column indices to well position (e.g., A1, H12).

    Args:
        row: Row index (0-7)
        col: Column index (0-11)

    Returns:
        Well position string (e.g., "A1", "H12")

    Examples:
        >>> format_well_position(0, 0)
        'A1'
        >>> format_well_position(7, 11)
        'H12'
    """
    if not (0 <= row < 8):
        raise ValueError(f"Row must be 0-7, got {row}")
    if not (0 <= col < 12):
        raise ValueError(f"Column must be 0-11, got {col}")

    row_letter = chr(ord('A') + row)
    col_number = col + 1
    return f"{row_letter}{col_number}"


def parse_well_position(well: str) -> Tuple[int, int]:
    """
    Parse well position string to row and column indices.

    Args:
        well: Well position string (e.g., "A1", "H12")

    Returns:
        Tuple of (row_index, col_index)

    Examples:
        >>> parse_well_position("A1")
        (0, 0)
        >>> parse_well_position("H12")
        (7, 11)
    """
    if len(well) < 2 or len(well) > 3:
        raise ValueError(f"Invalid well position: {well}")

    row_letter = well[0].upper()
    col_str = well[1:]

    if row_letter < 'A' or row_letter > 'H':
        raise ValueError(f"Invalid row letter: {row_letter} (must be A-H)")

    row = ord(row_letter) - ord('A')

    try:
        col_number = int(col_str)
    except ValueError:
        raise ValueError(f"Invalid column number: {col_str}")

    if col_number < 1 or col_number > 12:
        raise ValueError(f"Invalid column number: {col_number} (must be 1-12)")

    col = col_number - 1

    return row, col


class PlateLayoutGenerator:
    """
    Generator for 96-well plate layouts with control placement.

    Converts experimental designs to plate layouts compatible with existing
    LHS output formats. Supports blocked designs and custom control placement.

    Attributes:
        wells_per_plate: Total wells per plate (default: 96)
        controls_per_plate: Number of control wells (default: 4, corners)
        conditions_per_plate: Experimental conditions per plate

    Examples:
        >>> gen = PlateLayoutGenerator()
        >>> design = pd.DataFrame({"X": [1.0, 2.0, 3.0]})
        >>> plates = gen.generate_plate_layouts(design, plate_prefix="MaxPro")
        >>> len(plates)
        1
        >>> plates[0]["plate_id"]
        'MaxPro_1'
    """

    def __init__(
        self,
        wells_per_plate: int = 96,
        controls_per_plate: int = 4
    ):
        """
        Initialize PlateLayoutGenerator.

        Args:
            wells_per_plate: Total wells per plate (default: 96)
            controls_per_plate: Number of control wells (default: 4)
        """
        self.wells_per_plate = wells_per_plate
        self.controls_per_plate = controls_per_plate
        self.conditions_per_plate = wells_per_plate - controls_per_plate

        # Default control positions (corners)
        self.controls = self.get_default_controls()

    def get_default_controls(self) -> Dict[str, Dict[str, str]]:
        """
        Get default control positions (4 corners of 96-well plate).

        Returns:
            Dictionary mapping well positions to control metadata

        Examples:
            >>> gen = PlateLayoutGenerator()
            >>> controls = gen.get_default_controls()
            >>> "A1" in controls
            True
            >>> controls["A1"]["type"]
            'negative'
        """
        return {
            "A1": {"type": "negative", "description": "No inoculum"},
            "A12": {"type": "negative", "description": "No inoculum"},
            "H1": {"type": "media", "description": "Standard MP medium"},
            "H12": {"type": "media", "description": "Standard MP medium"}
        }

    def set_custom_controls(self, controls: Dict[str, Dict[str, str]]) -> None:
        """
        Set custom control positions and metadata.

        Args:
            controls: Dictionary mapping well positions to control metadata

        Examples:
            >>> gen = PlateLayoutGenerator()
            >>> custom = {"A1": {"type": "blank", "description": "No bacteria"}}
            >>> gen.set_custom_controls(custom)
        """
        self.controls = controls
        self.controls_per_plate = len(controls)
        self.conditions_per_plate = self.wells_per_plate - self.controls_per_plate

    def generate_plate_layouts(
        self,
        design: pd.DataFrame,
        block_labels: Optional[List[int]] = None,
        plate_prefix: str = "Plate",
        start_condition_id: int = 1
    ) -> List[Dict[str, Any]]:
        """
        Generate plate layouts from experimental design.

        Args:
            design: Design matrix as DataFrame
            block_labels: Optional block assignments for each design point
            plate_prefix: Prefix for plate IDs (default: "Plate")
            start_condition_id: Starting condition number (default: 1)

        Returns:
            List of plate dictionaries with layout and control information

        Examples:
            >>> gen = PlateLayoutGenerator()
            >>> design = pd.DataFrame({"X": [1.0, 2.0, 3.0]})
            >>> plates = gen.generate_plate_layouts(design)
            >>> len(plates[0]["layout"])
            3
            >>> len(plates[0]["controls"])
            4
        """
        n_conditions = len(design)
        n_plates = (n_conditions + self.conditions_per_plate - 1) // self.conditions_per_plate

        plates = []

        for plate_num in range(n_plates):
            plate: Dict[str, Any] = {
                "plate_id": f"{plate_prefix}_{plate_num + 1}",
                "layout": {},
                "controls": self.controls.copy()
            }

            # Calculate condition range for this plate
            start_idx = plate_num * self.conditions_per_plate
            end_idx = min(start_idx + self.conditions_per_plate, n_conditions)

            # Assign conditions to wells
            condition_idx = 0
            for row in range(8):
                for col in range(12):
                    well = format_well_position(row, col)

                    # Skip control wells
                    if well in self.controls:
                        continue

                    global_idx = start_idx + condition_idx
                    if global_idx < end_idx:
                        # Create condition metadata
                        condition_id = f"Condition_{start_condition_id + global_idx:03d}"
                        well_data = {
                            "condition_id": condition_id,
                            "design_row": global_idx
                        }

                        # Add block label if provided
                        if block_labels is not None:
                            well_data["block"] = int(block_labels[global_idx])

                        plate["layout"][well] = well_data
                        condition_idx += 1

            plates.append(plate)

        return plates

    def export_plate_csv(
        self,
        plate: Dict[str, Any],
        output_path: Path
    ) -> None:
        """
        Export plate layout to CSV file (8×12 grid format).

        Args:
            plate: Plate dictionary with layout and controls
            output_path: Output file path

        Examples:
            >>> gen = PlateLayoutGenerator()
            >>> design = pd.DataFrame({"X": [1.0]})
            >>> plates = gen.generate_plate_layouts(design)
            >>> # gen.export_plate_csv(plates[0], Path("layout.csv"))
        """
        # Create 8×12 DataFrame
        layout_df = pd.DataFrame(index=list('ABCDEFGH'), columns=range(1, 13))

        # Fill in conditions
        for well, details in plate["layout"].items():
            row, col = parse_well_position(well)
            row_letter = chr(ord('A') + row)
            col_number = col + 1
            layout_df.loc[row_letter, col_number] = details["condition_id"]

        # Fill in controls
        for well, details in plate["controls"].items():
            row, col = parse_well_position(well)
            row_letter = chr(ord('A') + row)
            col_number = col + 1
            layout_df.loc[row_letter, col_number] = f"CTRL_{details['type'].upper()}"

        # Export
        layout_df.to_csv(output_path)


def assign_to_96well_plates(
    design: pd.DataFrame,
    block_labels: Optional[List[int]] = None,
    plate_prefix: str = "Plate",
    controls: Optional[Dict[str, Dict[str, str]]] = None,
    controls_per_plate: int = 4
) -> List[Dict[str, Any]]:
    """
    Assign experimental design to 96-well plates (convenience function).

    Args:
        design: Design matrix as DataFrame
        block_labels: Optional block assignments
        plate_prefix: Prefix for plate IDs
        controls: Custom control positions (optional)
        controls_per_plate: Number of controls per plate

    Returns:
        List of plate dictionaries

    Examples:
        >>> design = pd.DataFrame({"X": [1.0, 2.0]})
        >>> plates = assign_to_96well_plates(design, plate_prefix="Test")
        >>> len(plates)
        1
        >>> plates[0]["plate_id"]
        'Test_1'
    """
    gen = PlateLayoutGenerator(controls_per_plate=controls_per_plate)

    if controls is not None:
        gen.set_custom_controls(controls)

    return gen.generate_plate_layouts(
        design=design,
        block_labels=block_labels,
        plate_prefix=plate_prefix
    )
