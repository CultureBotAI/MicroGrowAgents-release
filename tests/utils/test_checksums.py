"""Tests for checksums utility module.

Following TDD approach - write tests first, then implement functionality.
"""

import json
from pathlib import Path

import pytest

from microgrowagents.utils.checksums import (
    append_to_central_manifest,
    compute_directory_checksums,
    compute_paths_checksums,
    compute_sha256,
    save_checksums_manifest,
    verify_checksums,
    verify_paths_checksums,
)


class TestComputeSha256:
    """Test SHA256 computation for single files."""

    def test_compute_sha256_simple_file(self, tmp_path: Path) -> None:
        """Test SHA256 computation for a simple text file."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("Hello, world!\n")

        # Expected SHA256 for "Hello, world!\n" as written by Python write_text
        expected = "d9014c4624844aa5bac314773d6b689ad467fa4e1d1a50a1b8a99d5a95f72ff5"
        result = compute_sha256(test_file)

        assert result == expected

    def test_compute_sha256_empty_file(self, tmp_path: Path) -> None:
        """Test SHA256 computation for empty file."""
        test_file = tmp_path / "empty.txt"
        test_file.write_text("")

        # Expected SHA256 for empty string
        expected = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        result = compute_sha256(test_file)

        assert result == expected

    def test_compute_sha256_binary_file(self, tmp_path: Path) -> None:
        """Test SHA256 computation for binary file."""
        test_file = tmp_path / "binary.dat"
        test_file.write_bytes(b"\x00\x01\x02\x03\xff\xfe\xfd\xfc")

        result = compute_sha256(test_file)

        # Should return a valid SHA256 hex string
        assert len(result) == 64
        assert all(c in "0123456789abcdef" for c in result)

    def test_compute_sha256_large_file(self, tmp_path: Path) -> None:
        """Test SHA256 computation for large file (tests chunking)."""
        test_file = tmp_path / "large.txt"
        # Create a file larger than typical chunk size (4KB)
        content = "A" * 10000  # 10KB
        test_file.write_text(content)

        result = compute_sha256(test_file)

        # Should handle chunking correctly
        assert len(result) == 64
        assert all(c in "0123456789abcdef" for c in result)

    def test_compute_sha256_nonexistent_file(self, tmp_path: Path) -> None:
        """Test SHA256 computation raises error for nonexistent file."""
        nonexistent = tmp_path / "does_not_exist.txt"

        with pytest.raises(FileNotFoundError):
            compute_sha256(nonexistent)


class TestComputeDirectoryChecksums:
    """Test directory-level checksum computation."""

    def test_compute_directory_checksums_basic(self, tmp_path: Path) -> None:
        """Test computing checksums for directory with TSV and CSV files."""
        # Create test files
        (tmp_path / "plate1.tsv").write_text("col1\tcol2\n1\t2\n")
        (tmp_path / "plate2.tsv").write_text("col1\tcol2\n3\t4\n")
        (tmp_path / "data.csv").write_text("col1,col2\n5,6\n")
        (tmp_path / "ignore.txt").write_text("Should be ignored")

        result = compute_directory_checksums(tmp_path)

        # Should find 3 files (2 TSV + 1 CSV)
        assert len(result["checksums"]) == 3
        assert "plate1.tsv" in result["checksums"]
        assert "plate2.tsv" in result["checksums"]
        assert "data.csv" in result["checksums"]
        assert "ignore.txt" not in result["checksums"]

        # Check metadata structure
        for filename, metadata in result["checksums"].items():
            assert "sha256" in metadata
            assert "size_bytes" in metadata
            assert "mtime" in metadata
            assert len(metadata["sha256"]) == 64
            assert metadata["size_bytes"] > 0

    def test_compute_directory_checksums_empty_dir(self, tmp_path: Path) -> None:
        """Test computing checksums for empty directory."""
        result = compute_directory_checksums(tmp_path)

        assert result["checksums"] == {}
        assert result["data_dir"] == str(tmp_path)

    def test_compute_directory_checksums_nested(self, tmp_path: Path) -> None:
        """Test computing checksums includes nested directories."""
        # Create nested structure
        subdir = tmp_path / "subdir"
        subdir.mkdir()
        (tmp_path / "top.tsv").write_text("top level")
        (subdir / "nested.csv").write_text("nested level")

        result = compute_directory_checksums(tmp_path)

        # Should find files at all levels
        assert len(result["checksums"]) == 2
        assert "top.tsv" in result["checksums"]
        assert "subdir/nested.csv" in result["checksums"]

    def test_compute_directory_checksums_metadata(self, tmp_path: Path) -> None:
        """Test checksum metadata includes all required fields."""
        (tmp_path / "test.tsv").write_text("test data")

        result = compute_directory_checksums(tmp_path)

        assert "data_dir" in result
        assert "checksums" in result
        assert "total_files" in result
        assert "total_size_bytes" in result
        assert "timestamp" in result

        assert result["total_files"] == 1
        assert result["total_size_bytes"] > 0


class TestVerifyChecksums:
    """Test checksum verification."""

    def test_verify_checksums_valid(self, tmp_path: Path) -> None:
        """Test verification succeeds for matching checksums."""
        # Create test file
        test_file = tmp_path / "data.tsv"
        test_file.write_text("test data")

        # Compute checksums
        checksums = compute_directory_checksums(tmp_path)

        # Verification should succeed
        result = verify_checksums(tmp_path, checksums["checksums"])

        assert result["valid"] is True
        assert result["errors"] == []
        assert len(result["verified_files"]) == 1

    def test_verify_checksums_modified_file(self, tmp_path: Path) -> None:
        """Test verification fails for modified file."""
        # Create test file
        test_file = tmp_path / "data.tsv"
        test_file.write_text("original data")

        # Compute checksums
        checksums = compute_directory_checksums(tmp_path)

        # Modify file
        test_file.write_text("modified data")

        # Verification should fail
        result = verify_checksums(tmp_path, checksums["checksums"])

        assert result["valid"] is False
        assert len(result["errors"]) == 1
        assert "data.tsv" in result["errors"][0]
        assert "mismatch" in result["errors"][0].lower()

    def test_verify_checksums_missing_file(self, tmp_path: Path) -> None:
        """Test verification fails for missing file."""
        # Create test file
        test_file = tmp_path / "data.tsv"
        test_file.write_text("test data")

        # Compute checksums
        checksums = compute_directory_checksums(tmp_path)

        # Remove file
        test_file.unlink()

        # Verification should fail
        result = verify_checksums(tmp_path, checksums["checksums"])

        assert result["valid"] is False
        assert len(result["errors"]) == 1
        assert "data.tsv" in result["errors"][0]
        assert "not found" in result["errors"][0].lower()

    def test_verify_checksums_extra_file(self, tmp_path: Path) -> None:
        """Test verification with extra file (should warn but not fail)."""
        # Create test file
        test_file = tmp_path / "data.tsv"
        test_file.write_text("test data")

        # Compute checksums
        checksums = compute_directory_checksums(tmp_path)

        # Add extra file
        (tmp_path / "extra.csv").write_text("extra data")

        # Verification should succeed (extra files are OK)
        result = verify_checksums(tmp_path, checksums["checksums"])

        assert result["valid"] is True
        assert len(result["warnings"]) == 1
        assert "extra.csv" in result["warnings"][0]


class TestSaveChecksumsManifest:
    """Test saving checksums to JSON manifest."""

    def test_save_checksums_manifest_basic(self, tmp_path: Path) -> None:
        """Test saving checksums manifest to JSON file."""
        # Create test checksums
        checksums = {
            "checksums": {
                "test.tsv": {
                    "sha256": "abc123",
                    "size_bytes": 100,
                    "mtime": "2026-02-19T12:00:00",
                }
            },
            "data_dir": str(tmp_path),
            "total_files": 1,
            "total_size_bytes": 100,
            "timestamp": "2026-02-19T12:00:00",
        }

        output_file = tmp_path / "checksums.json"
        save_checksums_manifest(checksums, output_file)

        # Verify file created and readable
        assert output_file.exists()
        loaded = json.loads(output_file.read_text())

        assert loaded == checksums

    def test_save_checksums_manifest_pretty_print(self, tmp_path: Path) -> None:
        """Test manifest is pretty-printed for readability."""
        checksums = {
            "checksums": {"test.tsv": {"sha256": "abc", "size_bytes": 10}},
            "total_files": 1,
        }

        output_file = tmp_path / "checksums.json"
        save_checksums_manifest(checksums, output_file)

        content = output_file.read_text()

        # Should be indented (pretty-printed)
        assert "    " in content or "  " in content


class TestAppendToCentralManifest:
    """Test appending checksums to central manifest file."""

    def test_append_to_central_manifest_new_file(self, tmp_path: Path) -> None:
        """Test creating new central manifest file."""
        manifest_file = tmp_path / "checksums.txt"

        checksums = {
            "checksums": {
                "test.tsv": {
                    "sha256": "abc123",
                    "size_bytes": 100,
                    "mtime": "2026-02-19T12:00:00",
                }
            },
            "data_dir": "/path/to/data",
            "total_files": 1,
            "total_size_bytes": 100,
            "timestamp": "2026-02-19T12:00:00",
        }

        append_to_central_manifest(checksums, manifest_file)

        # Verify file created
        assert manifest_file.exists()
        content = manifest_file.read_text()

        # Should contain timestamp, data_dir, and checksum
        assert "2026-02-19T12:00:00" in content
        assert "/path/to/data" in content
        assert "test.tsv" in content
        assert "abc123" in content

    def test_append_to_central_manifest_append_mode(self, tmp_path: Path) -> None:
        """Test appending to existing central manifest file."""
        manifest_file = tmp_path / "checksums.txt"

        # Write initial content
        manifest_file.write_text("=" * 80 + "\n# Initial content\n")

        checksums = {
            "checksums": {"test.tsv": {"sha256": "abc123", "size_bytes": 100}},
            "data_dir": "/path/to/data",
            "total_files": 1,
            "total_size_bytes": 100,
            "timestamp": "2026-02-19T12:00:00",
        }

        append_to_central_manifest(checksums, manifest_file)

        content = manifest_file.read_text()

        # Should preserve initial content and add new entry
        assert "# Initial content" in content
        assert "test.tsv" in content
        assert "abc123" in content

    def test_append_to_central_manifest_format(self, tmp_path: Path) -> None:
        """Test central manifest format is human-readable."""
        manifest_file = tmp_path / "checksums.txt"

        checksums = {
            "checksums": {
                "plate1.tsv": {"sha256": "hash1", "size_bytes": 100},
                "plate2.tsv": {"sha256": "hash2", "size_bytes": 200},
            },
            "data_dir": "/path/to/data",
            "total_files": 2,
            "total_size_bytes": 300,
            "timestamp": "2026-02-19T12:00:00",
        }

        append_to_central_manifest(checksums, manifest_file)

        content = manifest_file.read_text()
        lines = content.strip().split("\n")

        # Should have separator lines
        assert any("=" in line for line in lines)
        # Should have timestamp
        assert any("2026-02-19" in line for line in lines)
        # Should list all files
        assert any("plate1.tsv" in line for line in lines)
        assert any("plate2.tsv" in line for line in lines)


class TestComputePathsChecksums:
    """Test curated-file-list checksum manifests (any extension, via globs)."""

    def _seed(self, root: Path) -> None:
        (root / "data").mkdir()
        (root / "data" / "main.csv").write_text("a,b\n1,2\n")
        (root / "data" / "schema.yaml").write_text("id: x\n")
        (root / "data" / "notes.txt").write_text("hello")
        (root / "data" / "ignored.bin").write_text("nope")

    def test_hashes_only_matched_patterns(self, tmp_path: Path) -> None:
        self._seed(tmp_path)
        manifest = compute_paths_checksums(
            ["data/*.csv", "data/*.yaml", "data/*.txt"], root=tmp_path
        )
        assert manifest["total_files"] == 3
        assert set(manifest["checksums"]) == {
            "data/main.csv",
            "data/schema.yaml",
            "data/notes.txt",
        }
        # The unmatched .bin file must not appear.
        assert "data/ignored.bin" not in manifest["checksums"]

    def test_combined_fingerprint_is_sha256_hex(self, tmp_path: Path) -> None:
        self._seed(tmp_path)
        manifest = compute_paths_checksums(["data/*.csv"], root=tmp_path)
        assert len(manifest["combined_sha256"]) == 64
        assert all(c in "0123456789abcdef" for c in manifest["combined_sha256"])

    def test_records_relative_paths_and_metadata(self, tmp_path: Path) -> None:
        self._seed(tmp_path)
        manifest = compute_paths_checksums(["data/*.csv"], root=tmp_path)
        entry = manifest["checksums"]["data/main.csv"]
        assert entry["sha256"] == compute_sha256(tmp_path / "data" / "main.csv")
        assert entry["size_bytes"] == (tmp_path / "data" / "main.csv").stat().st_size

    def test_deduplicates_overlapping_patterns(self, tmp_path: Path) -> None:
        self._seed(tmp_path)
        # Two patterns both match main.csv; it should be counted once.
        manifest = compute_paths_checksums(
            ["data/*.csv", "data/main.csv"], root=tmp_path
        )
        assert manifest["total_files"] == 1


class TestVerifyPathsChecksums:
    """Test verification of a curated-file manifest against current files."""

    def _seed_and_manifest(self, root: Path) -> dict:
        (root / "main.csv").write_text("a,b\n1,2\n")
        (root / "ref.yaml").write_text("id: x\n")
        return compute_paths_checksums(["*.csv", "*.yaml"], root=root)

    def test_valid_when_unchanged(self, tmp_path: Path) -> None:
        manifest = self._seed_and_manifest(tmp_path)
        result = verify_paths_checksums(manifest, root=tmp_path)
        assert result["valid"] is True
        assert result["combined_sha256_matches"] is True
        assert len(result["verified_files"]) == 2

    def test_detects_content_change(self, tmp_path: Path) -> None:
        manifest = self._seed_and_manifest(tmp_path)
        (tmp_path / "main.csv").write_text("a,b\n9,9\n")  # tamper
        result = verify_paths_checksums(manifest, root=tmp_path)
        assert result["valid"] is False
        assert "main.csv" in result["mismatched"]
        assert result["combined_sha256_matches"] is False

    def test_detects_missing_file(self, tmp_path: Path) -> None:
        manifest = self._seed_and_manifest(tmp_path)
        (tmp_path / "ref.yaml").unlink()  # remove a tracked input
        result = verify_paths_checksums(manifest, root=tmp_path)
        assert result["valid"] is False
        assert "ref.yaml" in result["missing"]

    def test_uses_manifest_root_by_default(self, tmp_path: Path) -> None:
        manifest = self._seed_and_manifest(tmp_path)
        # manifest["root"] points at tmp_path, so no explicit root needed.
        result = verify_paths_checksums(manifest)
        assert result["valid"] is True


# --------------------------------------------------------------------------
# Exclusions must survive the compute -> verify round trip (issue #93)
# --------------------------------------------------------------------------


def test_verify_honours_the_exclusions_the_manifest_was_built_with(tmp_path):
    """The latent bug that adding exclusions exposed.

    verify_paths_checksums recomputes the fingerprint by re-globbing `patterns`. Before
    the exclusions were persisted in the manifest, it re-included the files compute had
    left out, so an intact set reported `combined_sha256_matches: False` — a verifier
    crying wolf on data that had not changed. Caught by running `just verify-data-integrity`
    after the first exclusion landed, not by review.
    """
    (tmp_path / "delivered.csv").write_text("received from the wet lab")
    (tmp_path / ".measurement_type").write_text("Nd_uM")

    manifest = compute_paths_checksums(
        ["*", ".*"], root=tmp_path, exclude=[".measurement_type"]
    )
    assert sorted(manifest["checksums"]) == ["delivered.csv"]
    assert manifest["exclude"] == [".measurement_type"]

    result = verify_paths_checksums(manifest, root=tmp_path)
    assert result["valid"]
    assert result["combined_sha256_matches"], (
        "verify re-globbed without the manifest's exclusions and disagreed with itself"
    )


def test_touching_an_excluded_file_does_not_move_the_fingerprint(tmp_path):
    """The property the manifest is claiming: our own generated files cannot move it."""
    (tmp_path / "delivered.csv").write_text("received")
    (tmp_path / ".measurement_type").write_text("Nd_uM")
    first = compute_paths_checksums(["*", ".*"], root=tmp_path, exclude=[".measurement_type"])

    (tmp_path / ".measurement_type").write_text("Abs740")  # as if the adapter changed
    second = compute_paths_checksums(["*", ".*"], root=tmp_path, exclude=[".measurement_type"])
    assert first["combined_sha256"] == second["combined_sha256"]

    (tmp_path / "delivered.csv").write_text("corrupted")  # a real change must still show
    third = compute_paths_checksums(["*", ".*"], root=tmp_path, exclude=[".measurement_type"])
    assert third["combined_sha256"] != first["combined_sha256"]


def test_a_manifest_without_an_exclude_key_still_verifies(tmp_path):
    """Back-compat: manifests written before the key existed must not start failing."""
    (tmp_path / "a.csv").write_text("x")
    manifest = compute_paths_checksums(["*.csv"], root=tmp_path)
    del manifest["exclude"]
    assert verify_paths_checksums(manifest, root=tmp_path)["combined_sha256_matches"]


def test_checksum_log_refuses_existing_json(tmp_path: Path) -> None:
    """#1031: an explicit checksum destination cannot corrupt provenance JSON."""
    destination = tmp_path / "input_data_manifest.json"
    original = b'{"files": []}\n'
    destination.write_bytes(original)
    checksums = compute_directory_checksums(tmp_path)
    with pytest.raises(ValueError, match="checksum log"):
        append_to_central_manifest(checksums, destination)
    assert destination.read_bytes() == original


def test_checksum_cli_rejects_json_before_analysis(tmp_path: Path) -> None:
    """#1031: an invalid log destination must fail before any output is written."""
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[2]
    destination = tmp_path / "input_data_manifest.json"
    original = b'{"files": []}\n'
    destination.write_bytes(original)
    output = tmp_path / "analysis"
    result = subprocess.run(
        [sys.executable, str(root / "scripts/analyze_plate_replicates.py"),
         str(tmp_path / "absent-plates"), "--output-dir", str(output),
         "--checksum-manifest", str(destination)],
        cwd=tmp_path, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 2
    assert "--checksum-manifest" in result.stderr
    assert "not a checksum log" in result.stderr
    assert destination.read_bytes() == original
    assert not output.exists()
