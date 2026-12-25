"""Lossless, non-destructive checksum-log derivative coverage (#1026)."""

import hashlib
import importlib.util
import os
import json
import subprocess
import sys
from pathlib import Path

import pytest

from microgrowagents.utils.checksums import append_to_central_manifest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/filter_checksum_log.py"


def record(path: Path, directory: str) -> bytes:
    """Create the historical format with its actual writer."""
    append_to_central_manifest(
        {
            "timestamp": "2026-01-01T00:00:00+00:00",
            "data_dir": directory,
            "total_files": 1,
            "total_size_bytes": 4,
            "checksums": {"input.tsv": {"size_bytes": 4, "sha256": "a" * 64}},
        },
        path,
    )
    return path.read_bytes()


def run_filter(source: Path, *args: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(source), *(str(arg) for arg in args)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_real_writer_canary_preserves_kept_blocks_and_original(tmp_path):
    stable = record(tmp_path / "stable.txt", "/srv/project/data")
    temporary = record(tmp_path / "temporary.txt", "/tmp/pytest-run/data")
    ambiguous = record(tmp_path / "ambiguous.txt", "data/experimental")
    source = tmp_path / "historical.txt"
    original = stable + temporary + ambiguous
    source.write_bytes(original)
    before = source.stat()
    paths = set(tmp_path.iterdir())

    preview = run_filter(source)
    assert preview.returncode == 0, preview.stderr
    assert set(tmp_path.iterdir()) == paths
    assert json.loads(preview.stdout)["counts"] == {
        "total": 3, "excluded_temporary": 1, "retained": 2, "retained_for_review": 1
    }
    output = tmp_path / "filtered.txt"
    created = run_filter(source, "--output", output)
    assert created.returncode == 0, created.stderr
    assert output.read_bytes() == stable + ambiguous
    provenance = json.loads(output.with_name(output.name + ".provenance.json").read_text())
    assert provenance["source_sha256"] == hashlib.sha256(original).hexdigest()
    assert provenance["derivative_sha256"] == hashlib.sha256(stable + ambiguous).hexdigest()
    assert [r["disposition"] for r in provenance["records"]] == [
        "retained", "excluded_temporary", "retained_for_review"
    ]
    for entry in provenance["records"]:
        start, end = entry["source_byte_range"]
        assert hashlib.sha256(original[start:end]).hexdigest() == entry["sha256"]
        if entry["output_byte_range"] is not None:
            first, last = entry["output_byte_range"]
            assert output.read_bytes()[first:last] == original[start:end]
    assert source.read_bytes() == original
    assert source.stat().st_mtime_ns == before.st_mtime_ns


@pytest.fixture
def utility():
    spec = importlib.util.spec_from_file_location("checksum_filter", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("directory", "disposition"),
    [
        ("/tmp", "excluded_temporary"),
        ("/private/tmp/a", "excluded_temporary"),
        ("/var/folders/aa/bbbb/T/test/data", "excluded_temporary"),
        ("/private/var/folders/aa/bbbb/T", "excluded_temporary"),
        ("/tmp/child/../data", "excluded_temporary"),
        ("/tmp/../data", "retained"),
        ("/tmp-production/data", "retained"),
        ("/srv/tmp/project/test-data", "retained"),
        ("/var/folders/aa/bbbb/Temporary", "retained"),
        ("/var/folders/aa/bbbb/T/../../data", "retained"),
        ("data/tmp/pytest", "retained_for_review"),
        ("../tmp/run", "retained_for_review"),
        ("", "retained_for_review"),
        ("//tmp/shared", "retained_for_review"),
        ("C:/tmp/data", "retained_for_review"),
    ],
)
def test_only_complete_normalized_temp_roots_are_removed(tmp_path, directory, disposition):
    source = tmp_path / "source.txt"
    original = record(source, directory)
    output = tmp_path / "view.txt"
    result = run_filter(source, "--output", output)
    assert result.returncode == 0, result.stderr
    provenance = json.loads(output.with_name(output.name + ".provenance.json").read_text())
    assert provenance["records"][0]["disposition"] == disposition
    assert output.read_bytes() == (b"" if disposition == "excluded_temporary" else original)


@pytest.mark.parametrize("directory", [b"/tmp/invalid\xff", b"/tmp/nul\x00value"])
def test_unreadable_directory_is_retained_for_review(tmp_path, directory):
    source = tmp_path / "source.txt"
    raw = record(source, "REPLACE").replace(b"REPLACE", directory)
    source.write_bytes(raw)
    output = tmp_path / "view.txt"
    result = run_filter(source, "--output", output)
    assert result.returncode == 0, result.stderr
    provenance = json.loads(output.with_name(output.name + ".provenance.json").read_text())
    assert provenance["records"][0]["disposition"] == "retained_for_review"
    assert output.read_bytes() == raw


def test_duplicate_crlf_records_and_missing_final_newline_are_lossless(tmp_path):
    source = tmp_path / "source.txt"
    block = record(source, "data/retained").replace(b"\n", b"\r\n")
    raw = block + b"\r\n" + block.rstrip(b"\r\n")
    source.write_bytes(raw)
    output = tmp_path / "view.txt"
    result = run_filter(source, "--output", output)
    assert result.returncode == 0, result.stderr
    assert output.read_bytes() == raw
    provenance = json.loads(output.with_name(output.name + ".provenance.json").read_text())
    assert len(provenance["records"]) == 2
    assert provenance["records"][0]["source_line_range"] == [1, 10]
    assert provenance["records"][1]["source_line_range"] == [11, 19]


def test_empty_log_has_empty_derivative(tmp_path):
    source = tmp_path / "empty.txt"
    source.write_bytes(b"")
    output = tmp_path / "view.txt"
    result = run_filter(source, "--output", output)
    assert result.returncode == 0, result.stderr
    assert output.read_bytes() == b""
    assert json.loads(result.stdout)["counts"]["total"] == 0


@pytest.mark.parametrize("damage", ["truncated", "prefix", "missing_header", "missing_separator", "missing_body", "wrong_count"])
def test_bad_framing_refuses_all_output_without_quoting_records(tmp_path, damage):
    source = tmp_path / "source.txt"
    raw = record(source, "/srv/SENSITIVE_PATH")
    if damage == "truncated":
        raw = raw.rsplit(b"=" * 80, 1)[0]
    elif damage == "prefix":
        raw = b"junk\n" + raw
    elif damage == "missing_header":
        raw = raw.replace(b"Data Directory: ", b"Invalid Header: ")
    elif damage == "missing_body":
        raw = raw.replace(b"input.tsv (4 bytes):\n  SHA256: " + b"a" * 64 + b"\n", b"")
    elif damage == "wrong_count":
        raw = raw.replace(b"Total Files: 1", b"Total Files: 2")
    else:
        raw = raw.replace(b"-" * 80, b"-" * 79)
    source.write_bytes(raw)
    output = tmp_path / "view.txt"
    paths = set(tmp_path.iterdir())
    result = run_filter(source, "--output", output)
    assert result.returncode == 1
    assert "SENSITIVE_PATH" not in result.stdout + result.stderr
    assert set(tmp_path.iterdir()) == paths
    assert source.read_bytes() == raw


@pytest.mark.parametrize("occupied", ["output", "sidecar", "symlink", "dangling", "hardlink", "source", "directory"])
def test_existing_destinations_and_aliases_are_preserved(tmp_path, occupied):
    source = tmp_path / "source.txt"
    original = record(source, "data/retained")
    output = tmp_path / "view.txt"
    sidecar = output.with_name(output.name + ".provenance.json")
    if occupied == "source":
        output = source
    elif occupied == "sidecar":
        sidecar.write_bytes(b"existing provenance")
    elif occupied == "symlink":
        output.symlink_to(source)
    elif occupied == "dangling":
        output.symlink_to(tmp_path / "missing")
    elif occupied == "hardlink":
        os.link(source, output)
    elif occupied == "directory":
        output.mkdir()
    else:
        output.write_bytes(b"existing derivative")
    paths = set(tmp_path.iterdir())
    result = run_filter(source, "--output", output)
    assert result.returncode == 1
    assert set(tmp_path.iterdir()) == paths
    assert source.read_bytes() == original
    if occupied == "sidecar":
        assert sidecar.read_bytes() == b"existing provenance"
    if occupied == "output":
        assert output.read_bytes() == b"existing derivative"
    if occupied in {"symlink", "dangling"}:
        assert output.is_symlink()


def test_source_symlink_is_refused(tmp_path):
    source = tmp_path / "source.txt"
    original = record(source, "data/retained")
    alias = tmp_path / "alias.txt"
    alias.symlink_to(source)
    assert run_filter(alias).returncode == 1
    assert source.read_bytes() == original


def test_concurrent_output_creation_is_never_overwritten(tmp_path, utility, monkeypatch):
    source = tmp_path / "source.txt"
    original = record(source, "data/retained")
    output = tmp_path / "view.txt"
    sidecar = output.with_name(output.name + ".provenance.json")
    real_link = os.link

    def race_link(src, dst):
        if Path(dst) == output:
            output.write_bytes(b"concurrent owner")
        real_link(src, dst)

    monkeypatch.setattr(utility.os, "link", race_link)
    assert utility.main([str(source), "--output", str(output)]) == 1
    assert output.read_bytes() == b"concurrent owner"
    assert source.read_bytes() == original
    assert sidecar.is_file()  # complete, exclusively published provenance is retained
    assert set(tmp_path.iterdir()) == {source, output, sidecar}


def test_non_regular_source_is_refused_without_blocking(tmp_path):
    source = tmp_path / "pipe"
    os.mkfifo(source)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(source)],
        capture_output=True, text=True, timeout=1, check=False,
    )
    assert result.returncode == 1
    assert "regular file" in result.stderr
