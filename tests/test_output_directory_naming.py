"""
Tests for output directory naming schema.

Validates that experimental analysis outputs follow the naming pattern:
{output_base}/{source_data_id}_experimental_analysis_{mode}/
All generated checksums stay beside the temporary test inputs (#983).
"""

import subprocess
import tempfile
from pathlib import Path

# Get absolute path to scripts directory
SCRIPT_DIR = Path(__file__).parent.parent / "scripts"


def test_directory_naming_pattern_absolute():
    """
    Test that absolute mode creates directories with correct naming pattern.

    Expected pattern: {source_data_id}_experimental_analysis_absolute/
    """
    # Use a temporary directory for testing
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)

        # Create mock experimental data
        test_data_dir = tmpdir_path / "plate_designs_test_v1_results"
        test_data_dir.mkdir()

        # Create minimal plate data files
        for i in [1, 2, 3]:
            plate_file = test_data_dir / f"plate{i}.tsv"
            with open(plate_file, "w") as f:
                # Header
                f.write("Condition_ID\tWell\tReplicate\tOD600_t1\tOD600_t2\tOD600_t3\t")
                f.write("Total_Phosphate_mM\t(NH4)2SO4_mM\tCoCl2\tSuccinate_mM\tMethanol_mM\tPQQ\tPlate\n")

                # Control wells
                for j in range(4):
                    f.write(f"ctrl_media\tA{j+1}\t{j}\t0.1\t0.2\t0.3\t")
                    f.write("0.0\t0.0\t0.0\t0.0\t0.0\t0.0\tPlate_{i}\n")

                # Test condition
                for j in range(4):
                    f.write(f"TEST_001\tB{j+1}\t{j+1}\t0.2\t0.4\t0.6\t")
                    f.write("1.0\t2.0\t0.001\t5.0\t10.0\t0.001\tPlate_{i}\n")

        # Run analysis in absolute mode
        output_base = tmpdir_path / "outputs"
        cmd = [
            "uv", "run", "python", str(SCRIPT_DIR / "analyze_plate_replicates.py"),
            str(test_data_dir),
            "--output-dir", str(output_base / "experimental_analysis"),
            "--mode", "absolute",
            "--checksum-manifest", str(tmpdir_path / "checksums.txt"),
        ]

        # Run from project directory (for uv environment), use absolute paths
        result = subprocess.run(cmd, capture_output=True, text=True)

        # Should succeed
        assert result.returncode == 0, f"Analysis failed: {result.stderr}"
        assert (tmpdir_path / "checksums.txt").is_file()

        # Check that output directory follows naming pattern
        expected_dir_name = "plate_designs_test_v1_results_experimental_analysis_absolute"
        expected_dir_path = output_base / expected_dir_name

        assert expected_dir_path.exists(), f"Expected directory not found: {expected_dir_path}"

        # Verify it contains the expected files
        # Note: file prefix has "plate_designs_" removed from source_data_id
        expected_files = [
            "test_v1_results_processed_data_absolute.tsv",
            "test_v1_results_replicate_statistics_absolute.tsv",
            "test_v1_results_control_statistics.tsv",
        ]

        for expected_file in expected_files:
            file_path = expected_dir_path / expected_file
            assert file_path.exists(), f"Expected file not found: {file_path}"


def test_directory_naming_pattern_relative():
    """
    Test that relative mode creates directories with correct naming pattern.

    Expected pattern: {source_data_id}_experimental_analysis_relative/
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)

        # Create mock experimental data
        test_data_dir = tmpdir_path / "plate_designs_test_v2_results"
        test_data_dir.mkdir()

        # Create minimal plate data files
        for i in [1, 2, 3]:
            plate_file = test_data_dir / f"plate{i}.tsv"
            with open(plate_file, "w") as f:
                f.write("Condition_ID\tWell\tReplicate\tOD600_t1\tOD600_t2\tOD600_t3\t")
                f.write("Total_Phosphate_mM\t(NH4)2SO4_mM\tCoCl2\tSuccinate_mM\tMethanol_mM\tPQQ\tPlate\n")

                # Control wells
                for j in range(4):
                    f.write(f"ctrl_media\tA{j+1}\t{j}\t0.1\t0.2\t0.3\t")
                    f.write("0.0\t0.0\t0.0\t0.0\t0.0\t0.0\tPlate_{i}\n")

                # Test condition
                for j in range(4):
                    f.write(f"TEST_001\tB{j+1}\t{j+1}\t0.2\t0.4\t0.6\t")
                    f.write("1.0\t2.0\t0.001\t5.0\t10.0\t0.001\tPlate_{i}\n")

        # Run analysis in relative mode
        output_base = tmpdir_path / "outputs"
        cmd = [
            "uv", "run", "python", str(SCRIPT_DIR / "analyze_plate_replicates.py"),
            str(test_data_dir),
            "--output-dir", str(output_base / "experimental_analysis"),
            "--mode", "relative",
            "--checksum-manifest", str(tmpdir_path / "checksums.txt"),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        assert result.returncode == 0, f"Analysis failed: {result.stderr}"

        # Check directory naming
        expected_dir_name = "plate_designs_test_v2_results_experimental_analysis_relative"
        expected_dir_path = output_base / expected_dir_name

        assert expected_dir_path.exists(), f"Expected directory not found: {expected_dir_path}"

        # Verify expected files
        # Note: file prefix has "plate_designs_" removed from source_data_id
        expected_files = [
            "test_v2_results_processed_data_relative.tsv",
            "test_v2_results_replicate_statistics_relative.tsv",
        ]

        for expected_file in expected_files:
            file_path = expected_dir_path / expected_file
            assert file_path.exists(), f"Expected file not found: {file_path}"


def test_source_data_id_extraction():
    """
    Test that source_data_id is correctly extracted from directory name.

    The source_data_id should be the directory name, used for:
    1. Output directory naming
    2. Output file prefixing
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)

        # Test with a long, realistic directory name
        test_data_dir = tmpdir_path / "plate_designs_v10_maxprooptblock_long__results"
        test_data_dir.mkdir()

        # Create minimal plate data
        for i in [1, 2, 3]:
            plate_file = test_data_dir / f"plate{i}.tsv"
            with open(plate_file, "w") as f:
                f.write("Condition_ID\tWell\tReplicate\tOD600_t1\tOD600_t2\tOD600_t3\t")
                f.write("Total_Phosphate_mM\t(NH4)2SO4_mM\tCoCl2\tSuccinate_mM\tMethanol_mM\tPQQ\tPlate\n")
                for j in range(4):
                    f.write(f"ctrl_media\tA{j+1}\t{j}\t0.1\t0.2\t0.3\t0.0\t0.0\t0.0\t0.0\t0.0\t0.0\tPlate_{i}\n")

        output_base = tmpdir_path / "outputs"
        cmd = [
            "uv", "run", "python", str(SCRIPT_DIR / "analyze_plate_replicates.py"),
            str(test_data_dir),
            "--output-dir", str(output_base / "experimental_analysis"),
            "--mode", "absolute",
            "--checksum-manifest", str(tmpdir_path / "checksums.txt"),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        assert result.returncode == 0

        # Verify directory name includes full source_data_id
        output_base = tmpdir_path / "outputs"
        expected_dir = output_base / "plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute"

        assert expected_dir.exists(), f"Directory with full source_data_id not found: {expected_dir}"


def test_dual_analysis_directory_naming():
    """
    Test that run_dual_analysis.py creates both directories with correct naming.

    Both absolute and relative directories should include source_data_id prefix.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)

        # Create test data
        test_data_dir = tmpdir_path / "plate_designs_dual_test_results"
        test_data_dir.mkdir()

        for i in [1, 2, 3]:
            plate_file = test_data_dir / f"plate{i}.tsv"
            with open(plate_file, "w") as f:
                f.write("Condition_ID\tWell\tReplicate\tOD600_t1\tOD600_t2\tOD600_t3\t")
                f.write("Total_Phosphate_mM\t(NH4)2SO4_mM\tCoCl2\tSuccinate_mM\tMethanol_mM\tPQQ\tPlate\n")
                # Control wells
                for j in range(4):
                    f.write(f"ctrl_media\tA{j+1}\t{j}\t0.1\t0.2\t0.3\t0.0\t0.0\t0.0\t0.0\t0.0\t0.0\tPlate_{i}\n")
                # Test condition 1
                for j in range(2):
                    f.write(f"TEST_001\tB{j+1}\t{j+1}\t0.2\t0.4\t0.6\t1.0\t2.0\t0.001\t5.0\t10.0\t0.001\tPlate_{i}\n")
                # Test condition 2 (different values for PCA)
                for j in range(2):
                    f.write(f"TEST_002\tC{j+1}\t{j+1}\t0.15\t0.35\t0.55\t2.0\t1.0\t0.002\t10.0\t5.0\t0.002\tPlate_{i}\n")

        output_base = tmpdir_path / "outputs"
        cmd = [
            "uv", "run", "python", str(SCRIPT_DIR / "run_dual_analysis.py"),
            str(test_data_dir),
            "--output-base", str(output_base),
            "--checksum-manifest", str(tmpdir_path / "checksums.txt"),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        assert result.returncode == 0, f"Dual analysis failed: {result.stderr}"
        assert (tmpdir_path / "checksums.txt").read_text().count("Data Directory:") == 2

        # Check both directories exist with correct naming
        expected_abs_dir = output_base / "plate_designs_dual_test_results_experimental_analysis_absolute"
        expected_rel_dir = output_base / "plate_designs_dual_test_results_experimental_analysis_relative"
        expected_abs_cluster = output_base / "plate_designs_dual_test_results_experimental_analysis_clustering_absolute"
        expected_rel_cluster = output_base / "plate_designs_dual_test_results_experimental_analysis_clustering_relative"

        assert expected_abs_dir.exists(), f"Absolute analysis directory not found: {expected_abs_dir}"
        assert expected_rel_dir.exists(), f"Relative analysis directory not found: {expected_rel_dir}"
        assert expected_abs_cluster.exists(), f"Absolute clustering directory not found: {expected_abs_cluster}"
        assert expected_rel_cluster.exists(), f"Relative clustering directory not found: {expected_rel_cluster}"
