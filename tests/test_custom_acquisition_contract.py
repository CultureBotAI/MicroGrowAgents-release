"""Keep the exact custom-artifact planning contract non-installable and bounded."""

import copy
import hashlib
import json
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest

from scripts.adhoc.build_custom_acquisition_contract_20261019 import (
    ARTIFACTS,
    check_profile,
    inspect_wheel,
    load_bundle,
    require_installable,
    validate_contract,
)


def environment(**changes: Any) -> dict[str, Any]:
    result: dict[str, Any] = {"implementation": "cpython", "python": [3, 13], "abi": "cp313",
                              "system": "linux", "machine": "aarch64", "libc_family": "glibc", "libc_version": [2, 39]}
    result.update(changes)
    return result


def test_supported_profile_floors_are_explicit_without_new_validation_claim() -> None:
    assert check_profile(environment()) == "linux-aarch64-cp313"
    assert check_profile(environment(system="darwin", machine="arm64", macos_version=[26, 0])) == "macos-arm64-cp313"


@pytest.mark.parametrize("changes", [
    {"implementation": "pypy"}, {"python": [3, 12]}, {"python": [3, 14]}, {"abi": "cp313t"},
    {"abi": "cp313d"}, {"system": "win32"}, {"machine": "x86_64"}, {"machine": "arm64"},
    {"libc_family": "musl"}, {"libc_version": [2, 38]}, {"libc_version": []},
    {"system": "darwin", "machine": "arm64", "macos_version": [25, 9]},
])
def test_unsupported_profiles_refuse(changes: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        check_profile(environment(**changes))


def wheel_fixture(directory: Path, *, name: str = "requests", version: str = "2.34.2+mga.truststore1",
                  tags: tuple[str, ...] = ("py3-none-any",), duplicate: bool = False) -> tuple[Path, dict[str, Any]]:
    directory.mkdir()
    path = directory / ARTIFACTS["requests"]["filename"]
    prefix = "requests-2.34.2+mga.truststore1.dist-info/"
    metadata = f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\nRequires-Python: >=3.10\nRequires-Dist: truststore>=0.10.4\n\n"
    wheel = "Wheel-Version: 1.0\nRoot-Is-Purelib: true\n" + "".join("Tag: " + tag + "\n" for tag in tags)
    with ZipFile(path, "w") as archive:
        archive.writestr(prefix + "METADATA", metadata)
        archive.writestr(prefix + "WHEEL", wheel)
        if duplicate:
            archive.writestr("another-1.0.dist-info/METADATA", metadata)
    row = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "size": path.stat().st_size}
    return path, row


def test_wheel_metadata_and_hash_are_both_bound(tmp_path: Path) -> None:
    path, row = wheel_fixture(tmp_path / "good")
    result = inspect_wheel(path, row, ARTIFACTS["requests"])
    assert result["distribution"] == "requests"
    assert result["version"] == "2.34.2+mga.truststore1"
    assert result["wheel_tags"] == ["py3-none-any"]
    assert result["requires_dist"] == ["truststore>=0.10.4"]
    path.write_bytes(path.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="identity"):
        inspect_wheel(path, row, ARTIFACTS["requests"])


@pytest.mark.parametrize("changes", [
    {"name": "other"}, {"version": "2.34.2"}, {"tags": ("cp313-cp313-linux_aarch64",)}, {"duplicate": True},
])
def test_self_consistent_wrong_metadata_refuses(tmp_path: Path, changes: dict[str, Any]) -> None:
    path, row = wheel_fixture(tmp_path / "wrong", **changes)
    with pytest.raises(ValueError):
        inspect_wheel(path, row, ARTIFACTS["requests"])


def test_renamed_artifact_and_symlink_refuse(tmp_path: Path) -> None:
    path, row = wheel_fixture(tmp_path / "original")
    renamed = path.with_name("requests-2.34.2-py3-none-any.whl")
    path.rename(renamed)
    with pytest.raises(ValueError):
        inspect_wheel(renamed, row, ARTIFACTS["requests"])
    path.symlink_to(renamed)
    with pytest.raises(ValueError, match="symlink"):
        inspect_wheel(path, row, ARTIFACTS["requests"])


def test_bundle_receipt_is_an_independent_pin(tmp_path: Path) -> None:
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps([{"path": "a", "sha256": "0" * 64, "size": 1}]))
    with pytest.raises(ValueError, match="bundle"):
        load_bundle(path)


def canonical() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[1] / "provenance/license_audit/20261019/custom-acquisition-contract/manifest.json"
    return json.loads(path.read_bytes())


def test_draft_cannot_be_used_for_installation() -> None:
    contract = canonical()
    validate_contract(contract)
    with pytest.raises(ValueError, match="non-installable"):
        require_installable(contract)


@pytest.mark.parametrize("mutation", ["missing-artifact", "platform-relabel", "url", "publisher", "release", "installable", "upstream-fallback"])
def test_contract_refuses_changed_scope_or_false_release_approval(mutation: str) -> None:
    contract = copy.deepcopy(canonical())
    if mutation == "missing-artifact":
        contract["artifacts"].pop()
    elif mutation == "platform-relabel":
        contract["artifacts"][0]["profiles"] = ["windows-x86_64"]
    elif mutation == "url":
        contract["artifacts"][0]["download_url"] = "https://example.org/wheel"
    elif mutation == "publisher":
        contract["publication"]["publisher"] = "unapproved"
    elif mutation == "release":
        contract["publication"]["release_approval"] = True
    elif mutation == "installable":
        contract["installable"] = True
    else:
        contract["refusal_policy"]["upstream_substitution"] = "allow"
    with pytest.raises(ValueError):
        validate_contract(contract)


def test_committed_contract_and_receipt_match_independent_review_pins() -> None:
    import scripts.adhoc.build_custom_acquisition_contract_20261019 as helper

    root = Path(__file__).resolve().parents[1]
    packet = root / "provenance/license_audit/20261019/custom-acquisition-contract"
    manifest = (packet / "manifest.json").read_bytes()
    receipt = (packet / "receipt.json").read_bytes()
    assert hashlib.sha256(manifest).hexdigest() == "c9a73e5f575bb4452358768e204e97cb09e86125c2919a64ac49e5cea0486a79"
    assert hashlib.sha256(receipt).hexdigest() == "affa3a49d987f1b59260fd69bf9dd8184de0cdf948e1eb424c0688f8299b8549"
    record = json.loads(receipt)
    contract = json.loads(manifest)
    helper_file = helper.__file__
    assert helper_file is not None
    assert record["helper_sha256"] == hashlib.sha256(Path(helper_file).read_bytes()).hexdigest()
    assert record["reader_sha256"] == hashlib.sha256(Path(helper_file).with_name("assemble_notice_collection_1462.py").read_bytes()).hexdigest()
    assert record["manifest_sha256"] == hashlib.sha256(manifest).hexdigest()
    assert record["input_hashes_unchanged_after_inspection"] is True
    assert record["mode"] == "full" and record["artifact_count"] == 5
    assert record["candidate_code_executed"] is False and record["network_accessed"] is False
    assert record["inputs"][str(helper.BUNDLE_PATH)]["sha256"] == helper.BUNDLE_SHA
    assert hashlib.sha256((root / helper.BUNDLE_PATH).read_bytes()).hexdigest() == helper.BUNDLE_SHA
    assert record["inputs"]["provenance/license_audit/20261019/custom-acquisition-plan.md"]["sha256"] == helper.PLAN_SHA
    for artifact in contract["artifacts"]:
        assert record["inputs"][artifact["source_member"]] == {"sha256": artifact["sha256"], "bytes": artifact["bytes"]}
        assert artifact["metadata_members"]["METADATA"]["bytes"] > 0
        assert artifact["metadata_members"]["WHEEL"]["bytes"] > 0
    validate_contract(contract)
