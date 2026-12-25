"""Exact wheel/native identity regressions for the October 19 binary audit."""

import hashlib
import json
from pathlib import Path
import zipfile

import pytest

from scripts.adhoc.audit_macos_wheel_identity_20261019 import (
    AUDIT_PATH,
    METADATA_DIR,
    compare_wheel,
    matching_candidates,
    run,
)


MACHO = b"\xcf\xfa\xed\xfe" + b"synthetic native fixture"


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def make_wheel(path: Path, files: dict[str, bytes]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def expected(path: str = "pkg/core.so", content: bytes = MACHO) -> list[dict]:
    return [{"path": path, "sha256": digest(content), "distribution": "sample"}]


def test_native_membership_requires_exact_hashes_missing_and_extra(tmp_path):
    wheel = tmp_path / "sample.whl"
    make_wheel(wheel, {"pkg/core.so": MACHO, "pkg/helper": MACHO, "readme.txt": b"text"})
    result = compare_wheel(wheel, expected() + expected("pkg/absent.dylib"))
    assert result["matched_native_files"] == ["pkg/core.so"]
    assert result["missing_native_files"] == ["pkg/absent.dylib"]
    assert result["extra_native_files"] == ["pkg/helper"]
    assert result["identity_matches"] is False


def test_changed_native_content_is_not_a_match(tmp_path):
    wheel = tmp_path / "sample.whl"
    make_wheel(wheel, {"pkg/core.so": MACHO + b"changed"})
    result = compare_wheel(wheel, expected())
    assert result["hash_mismatches"][0]["path"] == "pkg/core.so"
    assert result["identity_matches"] is False


def test_unlisted_static_archives_prevent_complete_inventory_claim(tmp_path):
    """The original native audit omitted NumPy's two shipped static archives."""
    wheel = tmp_path / "sample.whl"
    make_wheel(wheel, {
        "pkg/core.so": MACHO,
        "numpy/_core/lib/libnpymath.a": b"!<arch>\nmath fixture",
        "numpy/random/lib/libnpyrandom.a": b"!<arch>\nrandom fixture",
    })
    result = compare_wheel(wheel, expected())
    assert result["matched_native_files"] == ["pkg/core.so"]
    assert result["hash_mismatches"] == []
    assert result["extra_native_files"] == [
        "numpy/_core/lib/libnpymath.a", "numpy/random/lib/libnpyrandom.a",
    ]
    assert result["identity_matches"] is False


@pytest.mark.parametrize("name,content", [
    ("pkg/extensionless", b"!<thin>\narchive reference"),
    ("pkg/coff.obj", b"\x64\x86coff object"),
    ("pkg/coff.lib", b"\x64\x86coff library"),
    ("pkg/coff.o", b"\x64\x86coff object"),
])
def test_unlisted_thin_archives_and_object_files_cannot_pass(tmp_path, name, content):
    wheel = tmp_path / "sample.whl"
    make_wheel(wheel, {"pkg/core.so": MACHO, name: content})
    result = compare_wheel(wheel, expected())
    assert result["extra_native_files"] == [name]
    assert result["identity_matches"] is False


def test_wheel_relocation_and_notice_inventory(tmp_path):
    wheel = tmp_path / "sample.whl"
    make_wheel(wheel, {
        "sample-1.0.data/platlib/pkg/core.so": MACHO,
        "sample-1.0.dist-info/licenses/LICENSE": b"notice",
        "sample-1.0.dist-info/METADATA": b"Name: sample\nVersion: 1.0\n",
    })
    result = compare_wheel(wheel, expected())
    assert result["identity_matches"] is True
    assert result["notices"][0]["sha256"] == digest(b"notice")
    assert result["metadata"][0]["member"].endswith("METADATA")


def test_duplicate_installed_paths_refused(tmp_path):
    wheel = tmp_path / "sample.whl"
    make_wheel(wheel, {"pkg/core.so": MACHO, "sample-1.data/platlib/pkg/core.so": MACHO})
    with pytest.raises(ValueError, match="Duplicate installed path"):
        compare_wheel(wheel, expected())


def test_matching_candidates_validates_metadata_and_target_tags():
    def entry(name):
        return {"filename": name, "packagetype": "bdist_wheel"}

    metadata = {"info": {"name": "sample", "version": "1.0"}, "urls": [
        entry("sample-1.0-cp313-cp313-macosx_11_0_arm64.whl"),
        entry("sample-1.0-cp313-cp313-macosx_11_0_universal2.whl"),
        entry("sample-1.0-cp313-cp313-macosx_11_0_x86_64.whl"),
        entry("sample-1.0-cp312-cp312-macosx_11_0_arm64.whl"),
        entry("sample-1.0-cp313-cp313-manylinux_2_28_aarch64.whl"),
        entry("sample-2.0-cp313-cp313-macosx_11_0_arm64.whl"),
    ]}
    names = [row["filename"] for row in matching_candidates(metadata, "sample", "1.0")]
    assert len(names) == 2
    assert names[0].endswith("arm64.whl")
    with pytest.raises(ValueError, match="metadata identity"):
        matching_candidates(metadata, "sample", "2.0")


def stage_evidence(root: Path) -> Path:
    wheel = root / "tmp/publication-upstream-review-20261015/wheels/sample-1.0-cp313-cp313-macosx_11_0_arm64.whl"
    make_wheel(wheel, {"pkg/core.so": MACHO, "sample-1.dist-info/LICENSE": b"notice"})
    audit = root / AUDIT_PATH
    audit.parent.mkdir(parents=True)
    audit.write_text(json.dumps({"packages": [{"name": "sample", "version": "1.0"}], "native": expected()}))
    metadata = root / METADATA_DIR / "sample-1.0.json"
    metadata.parent.mkdir(parents=True)
    metadata.write_text(json.dumps({"info": {"name": "sample", "version": "1.0"}, "urls": [{
        "filename": wheel.name, "packagetype": "bdist_wheel",
        "url": "https://files.pythonhosted.org/synthetic/sample.whl",
        "digests": {"sha256": digest(wheel.read_bytes())},
    }]}))
    return wheel


def test_offline_receipt_accounts_for_inputs_and_outputs_without_source_changes(tmp_path):
    root = tmp_path / "evidence"
    stage_evidence(root)
    before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    out = tmp_path / "result"
    result = run(root, out, selected="sample", offline=True)
    assert result["all_selected_native_identities_matched"] is True
    assert result["static_source_completeness_asserted"] is False
    assert result["packages"][0]["trials"][0]["acquisition"] == "retained exact filename and SHA256"
    receipt = json.loads((out / "receipt.json").read_text())
    for name, sha in receipt["outputs"].items():
        assert digest((out / name).read_bytes()) == sha
    assert all(digest(Path(name).read_bytes()) == sha for name, sha in receipt["inputs"].items())
    assert before == {path: path.read_bytes() for path in before}
    assert list((out / "notices").rglob("*.txt"))


def test_corrupt_retained_wheel_refused_without_replacement(tmp_path):
    root = tmp_path / "evidence"
    wheel = stage_evidence(root)
    wheel.write_bytes(wheel.read_bytes() + b"drift")
    with pytest.raises(ValueError, match="SHA256"):
        run(root, tmp_path / "result", offline=True)
    assert wheel.read_bytes().endswith(b"drift")


def test_empty_audit_cannot_claim_success(tmp_path):
    root = tmp_path / "evidence"
    stage_evidence(root)
    (root / AUDIT_PATH).write_text(json.dumps({"packages": [], "native": []}))
    with pytest.raises(ValueError, match="empty"):
        run(root, tmp_path / "result", offline=True)


def test_previously_downloaded_wheel_can_be_rechecked_offline(tmp_path):
    root = tmp_path / "evidence"
    wheel = stage_evidence(root)
    cache = tmp_path / "owned-prior-result/wheels"
    cache.mkdir(parents=True)
    cached = cache / wheel.name
    wheel.rename(cached)
    result = run(root, tmp_path / "result", offline=True, wheel_cache=cache)
    assert result["all_selected_native_identities_matched"] is True
    assert result["packages"][0]["trials"][0]["retained_path"] == str(cached)


def test_existing_output_and_dangling_symlink_refused(tmp_path):
    root = tmp_path / "evidence"
    stage_evidence(root)
    output = tmp_path / "existing"
    output.mkdir()
    (output / "keep").write_bytes(b"untouched")
    with pytest.raises(FileExistsError):
        run(root, output, offline=True)
    assert (output / "keep").read_bytes() == b"untouched"
    output = tmp_path / "link"
    output.symlink_to(tmp_path / "missing")
    with pytest.raises(FileExistsError):
        run(root, output, offline=True)
    assert output.is_symlink()
