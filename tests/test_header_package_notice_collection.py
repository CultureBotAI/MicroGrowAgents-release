"""Bindings for the passive nine-package notice adapter (#1462)."""
from __future__ import annotations

import copy
import importlib.util
import io
import json
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import pytest

SPEC = importlib.util.spec_from_file_location(
    "header_notices", Path(__file__).parents[1] / "scripts/adhoc/build_header_package_notices_20261019.py"
)
assert SPEC is not None and SPEC.loader is not None
notice = importlib.util.module_from_spec(SPEC)
with pytest.MonkeyPatch.context() as import_paths:
    import_paths.syspath_prepend(str(Path(__file__).parents[1] / "scripts/adhoc"))
    SPEC.loader.exec_module(notice)


def fixture(tmp_path: Path) -> tuple[Path, Path, Path, dict[str, Any]]:
    """Create real minimal archives and independent ledger/metadata bindings."""
    repo, evidence = tmp_path / "repo", tmp_path / "evidence"
    repo.mkdir()
    evidence.mkdir()
    archive = evidence / notice.ARCHIVE_ROOT / "fixture-1.0.tar.gz"
    archive.parent.mkdir(parents=True)
    with tarfile.open(archive, "w:gz") as handle:
        for name, raw in {"LICENSE": b"complete grant\r\n", "header.h": b"// exact grant\r\ncode\n"}.items():
            member = tarfile.TarInfo("fixture-1.0/" + name)
            member.size = len(raw)
            handle.addfile(member, io.BytesIO(raw))
    metadata = evidence / "metadata.json"
    metadata.write_text(json.dumps({"archive_path": archive.relative_to(evidence).as_posix(), "archive_sha256": notice.collector.file_digest(archive)}))
    profiles = []
    for platform, root in notice.WHEEL_ROOTS.items():
        wheel = evidence / root / f"fixture-1.0-{platform}.whl"
        wheel.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(wheel, "w") as handle:
            handle.writestr("fixture.dist-info/LICENSE", b"wheel notice\r\n")
            handle.writestr("fixture/COPYRIGHTS.txt", b"additional notice\n")
        profiles.append({"profile": platform, "wheel": wheel.name, "wheel_sha256": notice.collector.file_digest(wheel)})
    ledger = repo / "fixture.json"
    ledger.write_text(json.dumps({"package": "fixture", "version": "1.0", "source_archive": {"metadata_record": "metadata.json", "metadata_sha256": notice.collector.file_digest(metadata), "sha256": notice.collector.file_digest(archive)}, "binary_profiles": profiles}))
    selection = {
        "schema_version": 1, "issue": 1462, "status": "draft", "approval": "pending",
        "delivery_route": "undecided", "incorporation_complete": False,
        "packages": [{"name": "fixture", "version": "1.0", "ledger": "fixture.json", "members": [{"member": "LICENSE", "selection": {"kind": "whole"}}, {"member": "header.h", "selection": {"kind": "lines", "start": 1, "end": 1}}]}],
        "supplemental_sources": [],
        "source_components": [{"id": "fixture-grant", "package_names": ["fixture"], "role": "correlated-source", "material_ids": ["fixture-source--LICENSE", "fixture-source--header.h--lines-1-1"], "applicability": "Correlated source, no original build assertion.", "evidence_locators": ["fixture.json:source_archive"], "open_actions": ["Review delivery."]}],
    }
    path = repo / "selection.json"
    path.write_text(json.dumps(selection))
    return repo, evidence, path, selection


def test_real_archives_keep_full_wheel_notices_and_literal_source_bytes(tmp_path: Path) -> None:
    repo, evidence, path, _ = fixture(tmp_path)
    output = tmp_path / "out"
    result = notice.build(path, repo, evidence, output)
    assert result["artifact_count"] == 2
    assert result["all_observed_inputs_unchanged"] is True
    recipe = json.loads((output / "recipe.json").read_bytes())
    assert len(recipe["materials"]) == 6
    assert {a["platform"] for a in recipe["artifacts"]} == set(notice.WHEEL_ROOTS)
    assert (output / "payload/notices/fixture-source--LICENSE.txt").read_bytes() == b"complete grant\r\n"
    excerpt = next(m for m in recipe["materials"] if m["id"].endswith("--lines-1-1"))
    assert excerpt["member_sha256"] != excerpt["sha256"]
    assert (output / "payload" / excerpt["output"]).read_bytes() == b"// exact grant\r\n"
    assert notice.collector.verify(output / "recipe.json", output / "payload", {})["approval"] == "pending"


@pytest.mark.parametrize("problem", ["missing_profile", "duplicate_profile", "wrong_version", "wheel_hash", "source_hash", "metadata_hash", "duplicate_package", "unknown_material", "wheel_as_source", "promoted_candidate"])
def test_bad_bindings_refuse_before_output(tmp_path: Path, problem: str) -> None:
    repo, evidence, path, selection = fixture(tmp_path)
    ledger_path = repo / "fixture.json"
    ledger = json.loads(ledger_path.read_bytes())
    if problem == "missing_profile":
        ledger["binary_profiles"].pop()
    elif problem == "duplicate_profile":
        ledger["binary_profiles"].append(copy.deepcopy(ledger["binary_profiles"][0]))
    elif problem == "wrong_version":
        ledger["version"] = "2.0"
    elif problem == "wheel_hash":
        ledger["binary_profiles"][0]["wheel_sha256"] = "0" * 64
    elif problem == "source_hash":
        ledger["source_archive"]["sha256"] = "0" * 64
    elif problem == "metadata_hash":
        ledger["source_archive"]["metadata_sha256"] = "0" * 64
    elif problem == "duplicate_package":
        selection["packages"].append(copy.deepcopy(selection["packages"][0]))
    elif problem == "unknown_material":
        selection["source_components"][0]["material_ids"].append("absent")
    elif problem == "wheel_as_source":
        selection["source_components"][0]["material_ids"] = ["fixture-linux--fixture.dist-info--LICENSE"]
    elif problem == "promoted_candidate":
        selection["source_components"][0]["role"] = "verified-historical-source"
    ledger_path.write_text(json.dumps(ledger))
    path.write_text(json.dumps(selection))
    output = tmp_path / "out"
    with pytest.raises((ValueError, FileNotFoundError)):
        notice.build(path, repo, evidence, output)
    assert not output.exists()


def test_changed_source_during_read_is_refused_before_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, evidence, path, _ = fixture(tmp_path)
    original = notice.collector.read_member
    changed = False

    def alter(source_path: Path, source: dict[str, Any], material: dict[str, Any]) -> bytes:
        nonlocal changed
        raw: bytes = original(source_path, source, material)
        if source["kind"] == "tar" and not changed:
            changed = True
            with source_path.open("ab") as handle:
                handle.write(b"changed")
        return raw

    monkeypatch.setattr(notice.collector, "read_member", alter)
    with pytest.raises(ValueError, match="changed|hash"):
        notice.build(path, repo, evidence, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_archive_url_ledger_schema_still_binds_full_source_hash(tmp_path: Path) -> None:
    repo, evidence, path, _ = fixture(tmp_path)
    ledger_path = repo / "fixture.json"
    ledger = json.loads(ledger_path.read_bytes())
    expected = ledger["source_archive"]["sha256"]
    ledger["source_archive"] = {"archive_url": "https://files.pythonhosted.org/path/fixture-1.0.tar.gz", "archive_sha256": expected}
    ledger_path.write_text(json.dumps(ledger))
    notice.build(path, repo, evidence, tmp_path / "good")
    ledger["source_archive"]["archive_sha256"] = "0" * 64
    ledger_path.write_text(json.dumps(ledger))
    with pytest.raises(ValueError, match="hash"):
        notice.build(path, repo, evidence, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_committed_packet_keeps_exact_nine_package_and_ledger_bindings() -> None:
    repo = Path(__file__).parents[1]
    packet = repo / "provenance/license_audit/20261019/header-package-notices"
    recipe = notice.collector.read_recipe(packet / "recipe.json")
    notice.collector.verify(packet / "recipe.json", packet / "payload", {})
    selection = json.loads((packet / "selection.json").read_bytes())
    expected = {"charset-normalizer", "contourpy", "fonttools", "kiwisolver", "pandas", "pyyaml", "rapidfuzz", "statsmodels", "wrapt"}
    assert {a["package"] for a in recipe["artifacts"]} == expected
    assert len(recipe["artifacts"]) == 18
    for package in selection["packages"]:
        ledger = json.loads((repo / package["ledger"]).read_bytes())
        actual = {a["platform"]: (a["filename"], a["sha256"]) for a in recipe["artifacts"] if a["package"] == package["name"]}
        assert actual == {p["profile"]: (p["wheel"], p["wheel_sha256"]) for p in ledger["binary_profiles"]}
    build_record = json.loads((packet / "build-receipt.json").read_bytes())
    assert notice.__file__ is not None
    assert build_record["helper_sha256"] == notice.collector.file_digest(Path(notice.__file__))
    assert build_record["collector_sha256"] == notice.collector.file_digest(Path(notice.collector.__file__))
    assert build_record["source_selector_sha256"] == notice.collector.file_digest(Path(notice.select_recipe.__code__.co_filename))
    assert build_record["recipe_sha256"] == notice.collector.file_digest(packet / "recipe.json")
    repo_inputs = [item for item in build_record["inputs"] if item["root"] == "repo"]
    expected_paths = {package["ledger"] for package in selection["packages"]} | {(packet / "selection.json").relative_to(repo).as_posix()}
    assert {item["path"] for item in repo_inputs} == expected_paths
    for item in repo_inputs:
        assert notice.collector.file_digest(repo / item["path"]) == item["sha256"]
