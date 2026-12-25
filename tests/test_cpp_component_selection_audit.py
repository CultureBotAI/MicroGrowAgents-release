"""Checks that source evidence cannot silently accept changed or ambiguous bytes."""
import importlib.util
import io
import json
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest


def load_helper(monkeypatch):
    directory = Path(__file__).resolve().parents[1] / "scripts/adhoc"
    monkeypatch.syspath_prepend(str(directory))
    spec = importlib.util.spec_from_file_location("cpp_selection_audit", directory / "summarize_cpp_component_selection_20261019.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def create_archive(path, names):
    with tarfile.open(path, "w") as archive:
        for name in names:
            payload = b"source evidence"
            item = tarfile.TarInfo(name)
            item.size = len(payload)
            archive.addfile(item, io.BytesIO(payload))


def test_source_bytes_checked_before_reading_members(tmp_path, monkeypatch):
    module = load_helper(monkeypatch)
    source = tmp_path / "source.tar"
    create_archive(source, ["pkg/source.c"])
    with pytest.raises(ValueError, match="checksum"):
        module.archive_files(source, "0" * 64)
    assert module.archive_files(source, module.sha(source.read_bytes())) == {"source.c": b"source evidence"}


def test_ambiguous_duplicate_archive_member_refused(tmp_path, monkeypatch):
    module = load_helper(monkeypatch)
    source = tmp_path / "source.tar"
    create_archive(source, ["pkg/source.c", "pkg/source.c"])
    with pytest.raises(ValueError, match="duplicate"):
        module.archive_files(source, module.sha(source.read_bytes()))


def test_traversal_archive_member_refused_without_extraction(tmp_path, monkeypatch):
    module = load_helper(monkeypatch)
    source = tmp_path / "source.tar"
    create_archive(source, ["pkg/../source.c"])
    with pytest.raises(ValueError, match="unsafe"):
        module.archive_files(source, module.sha(source.read_bytes()))
    assert not (tmp_path / "source.c").exists()


def test_notice_scan_includes_arbitrary_names_and_binary_members(tmp_path, monkeypatch):
    module = load_helper(monkeypatch)
    wheel = tmp_path / "test.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("arbitrary-name", b"The FreeType Project LICENSE")
        archive.writestr("payload.so", b"\x00Qhull is free software\x00")
    with zipfile.ZipFile(wheel) as archive:
        found = module.wheel_notice_markers(archive, "matplotlib")
    assert found["member_count"] == 2
    assert found["markers"]["freetype-ftl"] == ["arbitrary-name"]
    assert found["markers"]["qhull-notice"] == ["payload.so"]


@pytest.mark.parametrize("profiles", [[], [{"profile": "linux-aarch64-cp313"}],
    [{"profile": "linux-aarch64-cp313"}, {"profile": "linux-aarch64-cp313"}],
    [{"profile": "linux-aarch64-cp313"}, {"profile": "unknown"}]])
def test_missing_or_ambiguous_platform_coverage_is_refused_before_source_work(tmp_path, monkeypatch, profiles):
    module = load_helper(monkeypatch)
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "receipt.json").write_text(json.dumps({"package": "duckdb", "binary_profiles": profiles}))
    monkeypatch.setattr(sys, "argv", ["audit", "--package", "duckdb", "--raw", str(raw),
        "--evidence-root", str(tmp_path), "--output", str(tmp_path / "out.json"),
        "--derived-dir", str(tmp_path / "derived")])
    with pytest.raises(ValueError, match="both retained platform profiles"):
        module.main()
    assert not (tmp_path / "out.json").exists()
