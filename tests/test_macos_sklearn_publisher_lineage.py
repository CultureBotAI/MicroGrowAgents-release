"""Bind the macOS wheel to publisher metadata before following source claims."""
from __future__ import annotations

import base64
import importlib.util
import io
import json
from pathlib import Path
import struct
import tarfile
import zipfile

import pytest


SPEC = importlib.util.spec_from_file_location("mac_publisher", Path(__file__).parents[1] / "scripts/adhoc/recover_macos_sklearn_publisher_20261019.py")
assert SPEC is not None and SPEC.loader is not None
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def provenance() -> dict:
    statement = {"subject": [{"name": audit.WHEEL, "digest": {"sha256": audit.WHEEL_SHA256}}],
                 "predicateType": "https://docs.pypi.org/attestations/publish/v1", "predicate": {}}
    return {"attestation_bundles": [{"publisher": {"kind": "GitHub", "repository": "scikit-learn/scikit-learn"},
            "attestations": [{"envelope": {"statement": base64.b64encode(json.dumps(statement).encode()).decode()}}]}]}


def test_expected_subject_is_bound_without_claiming_signature_verification() -> None:
    result = audit.preflight(provenance())
    assert result["statement_subject_verified"] is True
    assert result["signature_independently_verified"] is False
    assert result["expected_repository"] == "https://github.com/scikit-learn/scikit-learn"


@pytest.mark.parametrize("change", ["hash", "publisher", "empty"])
def test_wrong_or_empty_attestation_refuses_success(change: str) -> None:
    value = provenance()
    if change == "hash":
        attestation = value["attestation_bundles"][0]["attestations"][0]
        statement = json.loads(base64.b64decode(attestation["envelope"]["statement"]))
        statement["subject"][0]["digest"]["sha256"] = "0" * 64
        attestation["envelope"]["statement"] = base64.b64encode(json.dumps(statement).encode()).decode()
    elif change == "publisher":
        value["attestation_bundles"][0]["publisher"]["repository"] = "untrusted/project"
    else:
        value["attestation_bundles"] = []
    with pytest.raises(ValueError):
        audit.preflight(value)


@pytest.mark.parametrize("url", ["http://pypi.org/", "https://example.invalid/file", "https://secret@pypi.org/file"])
def test_fetch_scope_refuses_unapproved_or_credentialed_urls(url: str) -> None:
    with pytest.raises(ValueError):
        audit.validate_url(url)


def test_certificate_claim_decoding_preserves_exact_string_and_rejects_truncation() -> None:
    assert audit.decode_claim(b"\x0c\x03abc") == "abc"
    assert audit.decode_claim(b"\x0c\x81\x80" + b"x" * 128) == "x" * 128
    assert audit.decode_claim(b"plain legacy value") == "plain legacy value"
    with pytest.raises(ValueError, match="length mismatch"):
        audit.decode_claim(b"\x0c\x04abc")


def test_metadata_inspection_limits_run_fields_and_refuses_truncated_tree() -> None:
    result = audit.metadata_summary({"id": 123, "head_sha": "abc", "actor": {"email": "private"}, "head_commit": {"author": "private"}})
    assert result == {"id": 123, "head_sha": "abc"}
    with pytest.raises(ValueError, match="truncated"):
        audit.metadata_summary({"tree": [], "truncated": True})
    with pytest.raises(ValueError, match="Unrecognized"):
        audit.metadata_summary({"private": "value"})


def test_package_selection_requires_exact_unique_path() -> None:
    exact = {"basename": audit.OPENMP_PACKAGE, "sha256": "", "md5": "a" * 32}
    other = {"basename": "osx-64/llvm-openmp-11.1.0-other.tar.bz2"}
    assert audit.select_distribution({"distributions": [other, exact]}, audit.OPENMP_PACKAGE) == exact
    with pytest.raises(ValueError, match="exactly one"):
        audit.select_distribution({"distributions": [other]}, audit.OPENMP_PACKAGE)
    with pytest.raises(ValueError, match="exactly one"):
        audit.select_distribution({"distributions": [exact, exact]}, audit.OPENMP_PACKAGE)


def conda_archive(members: list[tuple[str, bytes]]) -> bytes:
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:bz2") as archive:
        for name, body in members:
            member = tarfile.TarInfo(name)
            member.size = len(body)
            archive.addfile(member, io.BytesIO(body))
    return stream.getvalue()


def test_package_payload_requires_registry_md5_and_size() -> None:
    payload = b"minimal fixture"
    import hashlib

    assert audit.verify_package_payload(payload, hashlib.md5(payload).hexdigest(), len(payload))["sha256"] == audit.sha(payload)
    with pytest.raises(ValueError, match="MD5"):
        audit.verify_package_payload(payload, "0" * 32, len(payload))
    with pytest.raises(ValueError, match="size"):
        audit.verify_package_payload(payload, hashlib.md5(payload).hexdigest(), len(payload) + 1)


def test_archive_inspection_preserves_all_hashes_and_refuses_ambiguous_paths() -> None:
    value = audit.archive_members(conda_archive([("info/recipe/meta.yaml", b"recipe"), ("lib/libomp.dylib", b"runtime")]))
    assert value["lib/libomp.dylib"] == b"runtime"
    assert value["info/recipe/meta.yaml"] == b"recipe"
    for members in [[("../escape", b"bad")], [("/absolute", b"bad")], [("x", b"one"), ("x", b"two")]]:
        with pytest.raises(ValueError, match="Unsafe|Duplicate"):
            audit.archive_members(conda_archive(members))


def macho_fixture(body: bytes, install_name: bytes) -> bytes:
    section_offset = 256
    segment = struct.pack("<II16sQQQQiiII", 0x19, 152, b"__TEXT", 0, 4096, 0, section_offset + len(body), 7, 5, 1, 0)
    section = struct.pack("<16s16sQQIIIIIIII", b"__text", b"__TEXT", section_offset, len(body), section_offset, 2, 0, 0, 0x80000400, 0, 0, 0)
    dylib = struct.pack("<IIIIII", 0xD, 56, 24, 0, 1, 1) + install_name.ljust(32, b"\0")
    header = struct.pack("<IiiIIIII", 0xFEEDFACF, 0x100000C, 0, 6, 2, len(segment + section + dylib), 0, 0)
    return (header + segment + section + dylib).ljust(section_offset, b"\0") + body


def test_macho_comparison_separates_load_metadata_from_changed_section_bytes() -> None:
    before = macho_fixture(b"instruction bytes", b"@rpath/libomp.dylib")
    repaired = macho_fixture(b"instruction bytes", b"@loader_path/libomp.dylib")
    result = audit.compare_macho(before, repaired)
    assert result["all_file_backed_sections_identical"] is True
    assert result["whole_files_identical"] is False
    assert result["different_load_command_types"] == [13]
    changed = audit.compare_macho(before, macho_fixture(b"different payload", b"@rpath/libomp.dylib"))
    assert changed["all_file_backed_sections_identical"] is False
    with pytest.raises(ValueError, match="section"):
        audit.macho_layout(before[:-1])
    with pytest.raises(ValueError, match="Mach-O"):
        audit.macho_layout(b"not Mach-O")


def test_openmp_archive_binding_rejects_replaced_receipt_and_archive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import hashlib

    runtime = macho_fixture(b"arbitrary payload", b"@rpath/libomp.dylib")
    payload = conda_archive([("lib/libomp.dylib", runtime)])
    receipt = {"package_identity": {"md5": hashlib.md5(payload).hexdigest(), "sha256": audit.sha(payload), "bytes": len(payload)}}
    (tmp_path / "receipt.json").write_text(json.dumps(receipt))
    (tmp_path / Path(audit.OPENMP_PACKAGE).name).write_bytes(payload)
    wheel_path = tmp_path / audit.WHEEL_DIRECTORY / audit.WHEEL
    wheel_path.parent.mkdir(parents=True)
    with zipfile.ZipFile(wheel_path, "w") as archive:
        archive.writestr(audit.LIBOMP, runtime)
    monkeypatch.setattr(audit, "bind_inputs", lambda *args: {})
    with pytest.raises(ValueError, match="independently pinned"):
        audit.compare_recovered_runtime(tmp_path / "receipt.json", tmp_path, tmp_path, tmp_path)


def test_source_recipe_identity_requires_fixed_release_hash_and_patch() -> None:
    recipe = b"source:\n  url: https://github.com/llvm/llvm-project/releases/download/llvmorg-11.1.0/openmp-11.1.0.src.tar.xz\n  sha256: d187483b75b39acb3ff8ea1b7d98524d95322e3cb148842957e9b0fbb866052e\n  patches: [darwin_arm64.patch]\n"
    assert audit.source_recipe_identity(recipe)["patches"] == ["darwin_arm64.patch"]
    with pytest.raises(ValueError, match="pinned source"):
        audit.source_recipe_identity(recipe.replace(b"11.1.0", b"12.0.0"))
