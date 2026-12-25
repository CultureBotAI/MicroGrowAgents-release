"""
Tests for extract_plate_sheets_to_tsv script.
"""

from pathlib import Path

import pandas as pd
import pytest

# Import the function from the script
import sys

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from extract_plate_sheets_to_tsv import extract_plate_sheets


@pytest.fixture
def sample_excel_file(tmp_path):
    """Create a sample Excel file with plate sheets for testing."""
    excel_path = tmp_path / "test_plates.xlsx"

    # Create sample data for three plates
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        # Create plate sheets
        for plate_num in range(1, 4):
            df = pd.DataFrame(
                {
                    "Well": [f"{row}{col}" for row in "ABCDEFGH" for col in range(1, 13)],
                    "Condition_ID": [f"COND_{i:03d}" for i in range(96)],
                    "OD600": [0.1 + i * 0.01 for i in range(96)],
                }
            )
            df.to_excel(writer, sheet_name=f"plate{plate_num}", index=False)

        # Create a non-plate sheet (should be ignored)
        pd.DataFrame({"A": [1, 2, 3]}).to_excel(
            writer, sheet_name="metadata", index=False
        )

    return excel_path


def test_extract_plate_sheets_basic(sample_excel_file, tmp_path):
    """Test basic extraction of plate sheets."""
    output_dir = tmp_path / "output"

    result = extract_plate_sheets(sample_excel_file, output_dir)

    # Should find 3 plate sheets
    assert len(result) == 3
    assert "plate1" in result
    assert "plate2" in result
    assert "plate3" in result

    # Check files were created
    for sheet_name, file_path in result.items():
        assert file_path.exists()
        assert file_path.suffix == ".tsv"

        # Verify content
        df = pd.read_csv(file_path, sep="\t")
        assert len(df) == 96
        assert "Well" in df.columns
        assert "Condition_ID" in df.columns
        assert "OD600" in df.columns


def test_extract_plate_sheets_no_output_dir(sample_excel_file):
    """Test extraction to same directory as input file."""
    result = extract_plate_sheets(sample_excel_file, output_dir=None)

    # Files should be in same directory as input
    input_dir = Path(sample_excel_file).parent

    assert len(result) == 3

    for sheet_name, file_path in result.items():
        assert file_path.parent == input_dir
        assert file_path.exists()

        # Clean up
        file_path.unlink()


def test_extract_plate_sheets_custom_pattern(tmp_path):
    """Test extraction with custom sheet name pattern."""
    excel_path = tmp_path / "test_custom.xlsx"

    # Create Excel with custom sheet names
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        pd.DataFrame({"A": [1, 2, 3]}).to_excel(writer, sheet_name="Sheet1", index=False)
        pd.DataFrame({"B": [4, 5, 6]}).to_excel(writer, sheet_name="Sheet2", index=False)
        pd.DataFrame({"C": [7, 8, 9]}).to_excel(writer, sheet_name="Other", index=False)

    result = extract_plate_sheets(excel_path, tmp_path / "output", sheet_pattern="sheet")

    # Should find 2 sheets
    assert len(result) == 2
    assert "Sheet1" in result
    assert "Sheet2" in result
    assert "Other" not in result


def test_extract_plate_sheets_file_not_found():
    """Test error handling for missing file."""
    with pytest.raises(FileNotFoundError):
        extract_plate_sheets("nonexistent_file.xlsx")


def test_extract_plate_sheets_no_matching_sheets(tmp_path):
    """Test when no sheets match the pattern."""
    excel_path = tmp_path / "test_nomatch.xlsx"

    # Create Excel with no matching sheets
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        pd.DataFrame({"A": [1, 2, 3]}).to_excel(writer, sheet_name="data", index=False)

    result = extract_plate_sheets(excel_path, tmp_path / "output", sheet_pattern="plate")

    # Should return empty dict
    assert len(result) == 0


def test_extract_all_sheets(sample_excel_file, tmp_path):
    """Test extracting all sheets with --all flag."""
    output_dir = tmp_path / "output_all"

    result = extract_plate_sheets(sample_excel_file, output_dir, extract_all=True)

    # Should find all 4 sheets (3 plates + 1 metadata)
    assert len(result) == 4
    assert "plate1" in result
    assert "plate2" in result
    assert "plate3" in result
    assert "metadata" in result

    # Check files were created
    for sheet_name, file_path in result.items():
        assert file_path.exists()
        assert file_path.suffix == ".tsv"


def test_extract_all_sheets_vs_pattern(sample_excel_file, tmp_path):
    """Test that extract_all=True overrides pattern matching."""
    output_dir = tmp_path / "output_compare"

    # Extract with pattern (should get 3 plate sheets)
    result_pattern = extract_plate_sheets(
        sample_excel_file, output_dir / "pattern", sheet_pattern="plate", extract_all=False
    )

    # Extract all (should get 4 sheets)
    result_all = extract_plate_sheets(
        sample_excel_file, output_dir / "all", extract_all=True
    )

    assert len(result_pattern) == 3
    assert len(result_all) == 4
    assert "metadata" not in result_pattern
    assert "metadata" in result_all
