"""Fail-closed source/native evidence collection and ledger verification (#1457)."""

from __future__ import annotations

import hashlib
import importlib
import io
import json
import tarfile
import zipfile
from pathlib import Path

import pytest


@pytest.fixture
def collector(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts/adhoc"))
    return importlib.import_module("collect_header_source_evidence_20261019")


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload))


def evidence_tree(tmp_path, collector, name, payload, *, extra=None):
    """Construct real minimal tar/zip inputs, avoiding candidate imports or network."""
    tmp_path.mkdir()
    archive = tmp_path / "source.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        content = b"raise RuntimeError('must not execute source')\n"
        member = tarfile.TarInfo("contourpy-1/setup.py")
        member.size = len(content)
        stream.addfile(member, io.BytesIO(content))
    write_json(tmp_path / collector.OLD / "sources/contourpy.json", {
        "archive_path": "source.tar.gz", "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "archive_url": "https://example.invalid/source.tar.gz", "upstream_version": "1",
    })
    native = [{"path": name, "sha256": hashlib.sha256(payload).hexdigest()}]
    trials = []
    for prefix, parent in (
        ("linux", tmp_path / "tmp/publication-upstream-review-20261015/wheels"),
        ("mac", tmp_path / collector.RAW / "mac-native-audit/wheels"),
    ):
        parent.mkdir(parents=True)
        path = parent / f"{prefix}.whl"
        with zipfile.ZipFile(path, "w") as stream:
            stream.writestr(name, payload)
            if extra:
                stream.writestr(*extra)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        trials.append({"filename": path.name, "sha256": digest, "wheel_sha256": digest,
                       "url": f"https://example.invalid/{path.name}", "native_members": native})
    write_json(tmp_path / collector.OLD / "scope.json", {"packages": [{"name": "contourpy", "native_files": native}]})
    write_json(tmp_path / collector.OLD / "wheel-summary.json", {"results": [{"name": "contourpy", "trials": trials[:1]}]})
    write_json(tmp_path / collector.RAW / "mac-native-audit-final/summary.json", {
        "packages": [{"name": "contourpy", "trials": trials[1:]}],
    })
    return tmp_path


@pytest.mark.parametrize("name,payload", [
    ("lib/libnative.so.1.2", b"\x7fELF\x02\x01\x01\x00"),
    ("lib/native", b"\x7fELF\x02\x01\x01\x00"),
    ("lib/archive", b"!<thin>\n"),
])
def test_native_identity_includes_versioned_and_magic_only_members(tmp_path, collector, name, payload):
    root = evidence_tree(tmp_path / "evidence", collector, name, payload)
    result = collector.inspect("contourpy", root, tmp_path / "output")
    assert all(profile["native_members"] == [{"member": name, "sha256": collector.digest(payload)}]
               for profile in result["binary_profiles"])


def test_unrecorded_extensionless_archive_fails(tmp_path, collector):
    root = evidence_tree(tmp_path / "evidence", collector, "lib/module.so", b"\x7fELF",
                         extra=("lib/unlisted", b"!<arch>\n"))
    with pytest.raises(ValueError, match="Unrecorded or mismatched native"):
        collector.inspect("contourpy", root, tmp_path / "output")


def test_existing_output_and_checksum_mismatch_are_refused(tmp_path, collector):
    path = tmp_path / "record"
    path.write_bytes(b"preserved")
    with pytest.raises(FileExistsError):
        collector.write_new(path, b"replacement")
    with pytest.raises(ValueError, match="SHA256 mismatch"):
        collector.checked_read(path, "0" * 64)
    assert path.read_bytes() == b"preserved"


@pytest.mark.parametrize("replacement", [[], [{"path": "lib/module.so", "sha256": "not-a-digest"}]])
def test_invalid_scope_inventory_fails_before_wheel_claims(tmp_path, collector, replacement):
    root = evidence_tree(tmp_path / "evidence", collector, "lib/module.so", b"\x7fELF")
    write_json(root / collector.OLD / "scope.json", {"packages": [{"name": "contourpy", "native_files": replacement}]})
    with pytest.raises(ValueError, match="Invalid expected native inventory"):
        collector.inspect("contourpy", root, tmp_path / "output")
