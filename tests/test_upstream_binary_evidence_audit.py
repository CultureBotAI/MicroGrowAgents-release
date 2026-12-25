"""Verify retained binary-evidence checks with small, real archive fixtures."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/adhoc/audit_upstream_binary_evidence_20261019.py"


def load_auditor():
    spec = importlib.util.spec_from_file_location("binary_evidence_audit", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def write_wheel(path: Path, members: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)


def test_matching_native_payload_is_verified(tmp_path):
    auditor = load_auditor()
    payload = b"\x7fELFretained native bytes"
    wheel = tmp_path / "minimal.whl"
    write_wheel(wheel, {"pkg/module.so": payload, "pkg/__init__.py": b""})
    result = auditor.inspect_wheel(wheel, [{"path": "pkg/module.so", "sha256": digest(payload)}])
    assert result["status"] == "pass"
    assert result["native_members"] == [{"path": "pkg/module.so", "sha256": digest(payload)}]


@pytest.mark.parametrize("name,payload", [
    ("pkg/hidden", b"\x7fELFnative"),
    ("pkg/hidden", b"\xcf\xfa\xed\xfenative"),
    ("pkg/archive", b"!<arch>\ncontents"),
    ("pkg/thin", b"!<thin>\ncontents"),
    ("pkg/native.obj", b"COFF object"),
    ("pkg/native.lib", b"COFF library"),
    ("pkg/lib.so.1", b"unknown"),
    ("pkg/module.pyd", b"MZnative"),
])
def test_unlisted_native_payload_fails(tmp_path, name, payload):
    auditor = load_auditor()
    wheel = tmp_path / "extra.whl"
    write_wheel(wheel, {name: payload})
    result = auditor.inspect_wheel(wheel, [])
    assert result["status"] == "fail"
    assert name in result["extra_native_members"]


@pytest.mark.parametrize("members", [{}, {"pkg/module.so": b"\x7fELFchanged"}])
def test_missing_or_changed_expected_native_bytes_fail(tmp_path, members):
    auditor = load_auditor()
    wheel = tmp_path / "bad.whl"
    write_wheel(wheel, members)
    result = auditor.inspect_wheel(wheel, [{"path": "pkg/module.so", "sha256": digest(b"original")}])
    assert result["status"] == "fail"
    assert result["missing_members"] or result["mismatched_members"]


def test_duplicate_native_members_are_rejected(tmp_path):
    auditor = load_auditor()
    wheel = tmp_path / "duplicate.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("pkg/module.so", b"\x7fELFfirst")
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.writestr("pkg/module.so", b"\x7fELFsecond")
    result = auditor.inspect_wheel(wheel, [])
    assert result["status"] == "fail"
    assert result["duplicate_members"] == ["pkg/module.so"]


@pytest.mark.parametrize("filename", ["../outside", "/absolute"])
def test_manifest_paths_cannot_escape_evidence_root(tmp_path, filename):
    auditor = load_auditor()
    with pytest.raises(ValueError, match="outside|relative"):
        auditor.evidence_path(tmp_path, filename)


def minimal_evidence(root: Path) -> Path:
    """Make an upstream wheel and sdist with original evidence-shaped records."""
    evidence = root / "provenance/license_alternatives/20261015-upstream-review"
    cache = root / "tmp/publication-upstream-review-20261015"
    (evidence / "sources").mkdir(parents=True)
    (evidence / "wheel-matches").mkdir()
    (evidence / "crates").mkdir()
    (cache / "wheels").mkdir(parents=True)
    (cache / "archives").mkdir()
    payload = b"\x7fELFtest retained payload"
    wheel = cache / "wheels/example-1.0.whl"
    write_wheel(wheel, {"example/module.so": payload})
    source = cache / "archives/example-1.0.tar.gz"
    source.write_bytes(b"recorded source archive bytes")
    records = {
        "scope.json": {"python_native_distributions": 1, "native_files": 1, "packages": [{
            "name": "example", "version": "1.0", "custom_build": False,
            "native_file_count": 1,
            "native_files": [{"distribution": "example", "path": "example/module.so", "sha256": digest(payload)}],
        }]},
        "sources/example.json": {"name": "example", "archive_path": str(source.relative_to(root)), "archive_sha256": digest(source.read_bytes())},
        "wheel-matches/example.json": {"trials": [{"filename": wheel.name, "sha256": digest(wheel.read_bytes())}]},
        "native-source-components.json": [],
        "crate-summary.json": {"locked_crate_versions": 0},
    }
    for name, value in records.items():
        (evidence / name).write_text(json.dumps(value))
    return wheel


def test_cli_records_verified_bytes_and_input_hashes_without_mutating_sources(tmp_path):
    auditor = load_auditor()
    wheel = minimal_evidence(tmp_path / "evidence")
    output = tmp_path / "output"
    before = wheel.read_bytes()
    assert auditor.main(["--evidence-root", str(tmp_path / "evidence"), "--output-dir", str(output)]) == 0
    summary = json.loads((output / "summary.json").read_text())
    assert summary["status"] == "pass"
    assert summary["counts"]["native_members_verified"] == 1
    assert summary["counts"]["native_members_detected"] == 1
    assert summary["counts"]["archive_hashes_verified"] == 2
    assert summary["static_source_completeness_established"] is False
    receipt = json.loads((output / "receipt.json").read_text())
    assert receipt["consumed_metadata"]
    assert all(len(row["sha256"]) == 64 for row in receipt["consumed_metadata"])
    assert wheel.read_bytes() == before
    assert (output / "verification-manifest.json").exists()


@pytest.mark.parametrize("mutation", ["missing", "changed", "extra"])
def test_cli_fails_on_missing_changed_or_unlisted_native_payload(tmp_path, mutation):
    auditor = load_auditor()
    root = tmp_path / "evidence"
    wheel = minimal_evidence(root)
    if mutation == "missing":
        wheel.unlink()
    elif mutation == "changed":
        wheel.write_bytes(b"changed")
    else:
        with zipfile.ZipFile(wheel, "a") as archive:
            archive.writestr("example/extra", b"\x7fELFunlisted")
        # Matching the new outer hash must not conceal incomplete native coverage.
        metadata = root / "provenance/license_alternatives/20261015-upstream-review/wheel-matches/example.json"
        metadata.write_text(json.dumps({"trials": [{"filename": wheel.name, "sha256": digest(wheel.read_bytes())}]}))
    output = tmp_path / "output"
    assert auditor.main(["--evidence-root", str(root), "--output-dir", str(output)]) == 1
    assert json.loads((output / "summary.json").read_text())["status"] == "fail"


def test_existing_output_is_untouched(tmp_path):
    auditor = load_auditor()
    minimal_evidence(tmp_path / "evidence")
    output = tmp_path / "output"
    output.mkdir()
    marker = output / "keep"
    marker.write_text("preserve")
    with pytest.raises(FileExistsError):
        auditor.main(["--evidence-root", str(tmp_path / "evidence"), "--output-dir", str(output)])
    assert marker.read_text() == "preserve"


def test_native_source_uses_retained_wrap_filename_not_url_basename(tmp_path):
    auditor = load_auditor()
    root = tmp_path / "evidence"
    minimal_evidence(root)
    archive = root / "tmp/publication-upstream-review-20261015/archives/renamed.tgz"
    archive.write_bytes(b"native source archive")
    review = root / "provenance/license_alternatives/20261015-upstream-review"
    (review / "native-source-components.json").write_text(json.dumps([{
        "name": "qhull", "parent": "matplotlib", "url": "https://example.org/archive.tar.gz",
        "sha256": digest(archive.read_bytes()),
    }]))
    wrap = review / "source-evidence/matplotlib/subprojects/qhull.wrap"
    wrap.parent.mkdir(parents=True)
    wrap.write_text("[wrap-file]\nsource_filename = renamed.tgz\nsource_hash = " + digest(archive.read_bytes()) + "\n")
    assert auditor.main(["--evidence-root", str(root), "--output-dir", str(tmp_path / "output")]) == 0


@pytest.mark.parametrize("mutation", ["none", "missing", "changed"])
def test_crate_archives_are_rehashed_and_missing_or_changed_bytes_fail(tmp_path, mutation):
    auditor = load_auditor()
    root = tmp_path / "evidence"
    minimal_evidence(root)
    review = root / "provenance/license_alternatives/20261015-upstream-review"
    (review / "crate-summary.json").write_text(json.dumps({"locked_crate_versions": 1}))
    (review / "crates/example-crate-1.json").write_text(json.dumps({
        "name": "example-crate", "version": "1", "parents": ["example"], "sha256": digest(b"crate"),
    }))
    archive = root / "tmp/publication-upstream-review-20261015/crates/example-crate-1.crate"
    archive.parent.mkdir()
    if mutation != "missing":
        archive.write_bytes(b"crate" if mutation == "none" else b"changed")
    exit_code = auditor.main(["--evidence-root", str(root), "--output-dir", str(tmp_path / "output")])
    assert exit_code == (0 if mutation == "none" else 1)


@pytest.mark.parametrize("extra_native", [False, True])
def test_custom_wheel_is_bound_to_preserved_bundle_hash(tmp_path, extra_native):
    auditor = load_auditor()
    root = tmp_path / "evidence"
    wheel = minimal_evidence(root)
    review = root / "provenance/license_alternatives/20261015-upstream-review"
    scope = json.loads((review / "scope.json").read_text())
    scope["packages"][0].update(custom_build=True, version="1.0+custom")
    (review / "scope.json").write_text(json.dumps(scope))
    destination = root / "tmp/candidate/linux/aarch64/wheels/example-1.0+custom-cp313.whl"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(wheel.read_bytes())
    if extra_native:
        with zipfile.ZipFile(destination, "a") as archive:
            archive.writestr("extra.a", b"!<arch>\nextra native archive")
    bundle = root / "provenance/license_alternatives/20261014-release-candidate/local-bundle.json"
    bundle.parent.mkdir(parents=True)
    bundle.write_text(json.dumps([{"path": str(destination.relative_to(root)), "sha256": digest(destination.read_bytes())}]))
    output = tmp_path / "output"
    assert auditor.main(["--evidence-root", str(root), "--output-dir", str(output)]) == int(extra_native)
    counts = json.loads((output / "summary.json").read_text())["counts"]
    assert counts["custom_wheel"] == 1
    assert counts["artifacts_failed"] == int(extra_native)
    assert counts["archive_hashes_verified"] == 2


def test_empty_scope_cannot_pass_vacuously(tmp_path):
    auditor = load_auditor()
    root = tmp_path / "evidence"
    minimal_evidence(root)
    scope = root / "provenance/license_alternatives/20261015-upstream-review/scope.json"
    scope.write_text(json.dumps({"python_native_distributions": 0, "native_files": 0, "packages": []}))
    output = tmp_path / "output"
    assert auditor.main(["--evidence-root", str(root), "--output-dir", str(output)]) == 1
    summary = json.loads((output / "summary.json").read_text())
    assert summary["errors"]
    assert summary["counts"]["artifacts_checked"] == 0
