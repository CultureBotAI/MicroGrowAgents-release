"""Source-bound selection for remaining native notice drafts (#1462)."""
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

SPEC = importlib.util.spec_from_file_location("remaining_notices", Path(__file__).parents[1] / "scripts/adhoc/build_remaining_native_notices_20261019.py")
assert SPEC and SPEC.loader
notice = importlib.util.module_from_spec(SPEC)
with pytest.MonkeyPatch.context() as import_paths:
    import_paths.syspath_prepend(str(Path(__file__).parents[1] / "scripts/adhoc"))
    SPEC.loader.exec_module(notice)


def fixture(tmp_path: Path) -> tuple[Path, Path, Path, dict[str, Any]]:
    """Build actual wheels/tar members, independently pinned by a minimal ledger."""
    repo, evidence = tmp_path / "repo", tmp_path / "evidence"
    repo.mkdir()
    evidence.mkdir()
    source = evidence / "fixture.tar.xz"
    with tarfile.open(source, "w:xz") as archive:
        for name, raw in {"LICENSE": b"complete source grant\r\n", "header.h": b"// special exception\nint x;\n"}.items():
            member = tarfile.TarInfo(name)
            member.size = len(raw)
            archive.addfile(member, io.BytesIO(raw))
    wheels, bindings = [], []
    for index, (platform, prefix) in enumerate(notice.WHEEL_ROOTS.items()):
        path = evidence / prefix / f"fixture-1.0-{platform}.whl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as wheel:
            wheel.writestr("fixture.dist-info/licenses/LICENSE", b"root grant\n")
            wheel.writestr("fixture.dist-info/licenses/THIRD_PARTY_NOTICES.md", b"component grant\n")
        wheels.append({"name": path.name, "hash": notice.collector.file_digest(path), "platform": platform})
        bindings.append({"platform": platform, "filename_pointer": f"/wheels/{index}/name", "sha256_pointer": f"/wheels/{index}/hash", "required_notices": ["fixture.dist-info/licenses/LICENSE", "fixture.dist-info/licenses/THIRD_PARTY_NOTICES.md"]})
    ledger = {"package": "fixture", "version": "1.0", "wheels": wheels,
              "source": {"sha256": notice.collector.file_digest(source), "grant": notice.collector.digest(b"complete source grant\r\n")},
              "component": {"license_expression": "MIT OR Apache-2.0", "roles": ["host-build-dependency"]}}
    (repo / "ledger.json").write_text(json.dumps(ledger))
    selection = {"schema_version": 1, "issue": 1462, "status": "draft", "approval": "pending", "delivery_route": "undecided", "incorporation_complete": False,
                 "packages": [{"name": "fixture", "version": "1.0", "ledger": "ledger.json", "wheels": bindings}],
                 "sources": [{"id": "fixture-source", "package_names": ["fixture"], "root": "evidence", "path": "fixture.tar.xz", "kind": "tar", "ledger": "ledger.json", "sha256_pointer": "/source/sha256", "members": [{"member": "LICENSE", "sha256_pointer": "/source/grant", "selection": {"kind": "whole"}}, {"member": "header.h", "selection": {"kind": "lines", "start": 1, "end": 1}}]}],
                 "source_components": [{"id": "fixture-generator", "package_names": ["fixture"], "source_ids": ["fixture-source"], "role": "host-generator-source", "ledger": "ledger.json", "facts": [{"pointer": "/component/license_expression", "value": "MIT OR Apache-2.0"}, {"pointer": "/component/roles", "value": ["host-build-dependency"]}], "applicability": "Host generator source; emitted target material remains unresolved.", "evidence_locators": ["ledger.json:/component"], "open_actions": ["Review generated output and delivery."]}]}
    path = repo / "selection.json"
    path.write_text(json.dumps(selection))
    return repo, evidence, path, selection


def test_full_third_party_notices_xz_root_members_and_exact_exception(tmp_path: Path) -> None:
    repo, evidence, path, _ = fixture(tmp_path)
    result = notice.build(path, repo, evidence, tmp_path / "out")
    assert result["artifact_count"] == 2
    assert result["material_count"] == 6
    recipe = json.loads((tmp_path / "out/recipe.json").read_bytes())
    assert sum("THIRD_PARTY_NOTICES.md" in item["member"] for item in recipe["materials"]) == 2
    assert (tmp_path / "out/payload/notices/fixture-source--LICENSE.txt").read_bytes() == b"complete source grant\r\n"
    excerpt = next(item for item in recipe["materials"] if item["selection"]["kind"] == "lines")
    assert (tmp_path / "out/payload" / excerpt["output"]).read_bytes() == b"// special exception\n"
    assert result["all_observed_inputs_unchanged"] is True


@pytest.mark.parametrize("problem", ["missing_platform", "duplicate_platform", "wrong_version", "source_hash", "member_hash", "source_as_wheel", "promoted_role", "altered_expression", "unknown_pointer", "cross_package", "duplicate_source", "relabelled_platform"])
def test_bad_semantic_and_byte_bindings_fail_before_output(tmp_path: Path, problem: str) -> None:
    repo, evidence, path, selected = fixture(tmp_path)
    ledger_path = repo / "ledger.json"
    ledger = json.loads(ledger_path.read_bytes())
    if problem == "missing_platform":
        selected["packages"][0]["wheels"].pop()
    elif problem == "duplicate_platform":
        selected["packages"][0]["wheels"][1] = copy.deepcopy(selected["packages"][0]["wheels"][0])
    elif problem == "wrong_version":
        selected["packages"][0]["version"] = "2.0"
    elif problem == "source_hash":
        ledger["source"]["sha256"] = "0" * 64
    elif problem == "member_hash":
        ledger["source"]["grant"] = "0" * 64
    elif problem == "source_as_wheel":
        selected["sources"][0]["kind"] = "zip"
    elif problem == "promoted_role":
        selected["source_components"][0]["role"] = "verified-historical-runtime"
    elif problem == "altered_expression":
        selected["source_components"][0]["facts"][0]["value"] = "MIT"
    elif problem == "unknown_pointer":
        selected["sources"][0]["sha256_pointer"] = "/missing"
    elif problem == "cross_package":
        selected["source_components"][0]["package_names"] = ["other"]
    elif problem == "duplicate_source":
        selected["sources"].append(copy.deepcopy(selected["sources"][0]))
    elif problem == "relabelled_platform":
        selected["packages"][0]["wheels"][0]["filename_pointer"] = "/wheels/1/name"
        selected["packages"][0]["wheels"][0]["sha256_pointer"] = "/wheels/1/hash"
        mac = evidence / notice.WHEEL_ROOTS["macos-arm64-cp313"] / ledger["wheels"][1]["name"]
        (evidence / notice.WHEEL_ROOTS["linux-aarch64-cp313"] / mac.name).write_bytes(mac.read_bytes())
    ledger_path.write_text(json.dumps(ledger))
    path.write_text(json.dumps(selected))
    with pytest.raises((ValueError, KeyError)):
        notice.build(path, repo, evidence, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_missing_explicit_third_party_notice_fails_even_with_root_license(tmp_path: Path) -> None:
    repo, evidence, path, _ = fixture(tmp_path)
    ledger_path = repo / "ledger.json"
    ledger = json.loads(ledger_path.read_bytes())
    wheel = evidence / next(iter(notice.WHEEL_ROOTS.values())) / ledger["wheels"][0]["name"]
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("fixture.dist-info/licenses/LICENSE", b"root grant\n")
    ledger["wheels"][0]["hash"] = notice.collector.file_digest(wheel)
    ledger_path.write_text(json.dumps(ledger))
    with pytest.raises(ValueError, match="required notice"):
        notice.build(path, repo, evidence, tmp_path / "out")


def test_changed_input_during_read_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, evidence, path, _ = fixture(tmp_path)
    original = notice.collector.read_member
    changed = False

    def alter(file: Path, source: dict[str, Any], material: dict[str, Any]) -> bytes:
        nonlocal changed
        raw: bytes = original(file, source, material)
        if source["kind"] == "tar" and not changed:
            changed = True
            with file.open("ab") as handle:
                handle.write(b"changed")
        return raw

    monkeypatch.setattr(notice.collector, "read_member", alter)
    with pytest.raises(ValueError, match="changed|hash"):
        notice.build(path, repo, evidence, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("problem", ["promoted_host", "unselected_lock_entry"])
def test_cargo_roles_are_bound_to_selected_graph(tmp_path: Path, problem: str) -> None:
    repo, evidence, path, selection = fixture(tmp_path)
    ledger_path = repo / "ledger.json"
    ledger = json.loads(ledger_path.read_bytes())
    ledger["component"]["selected_for_targets"] = {"aarch64-apple-darwin": {"roles": ["host-build-dependency"]}, "aarch64-unknown-linux-gnu": {"roles": ["host-build-dependency"]}}
    if problem == "unselected_lock_entry":
        ledger["component"]["selected_for_targets"] = {}
    else:
        selection["source_components"][0]["role"] = "selected-source-graph"
    selection["source_components"][0]["scope_binding"] = {"kind": "cargo-selected-targets", "pointer": "/component/selected_for_targets"}
    ledger_path.write_text(json.dumps(ledger))
    path.write_text(json.dumps(selection))
    with pytest.raises(ValueError, match="Cargo|host"):
        notice.build(path, repo, evidence, tmp_path / "out")


def test_removing_authored_cargo_role_binding_cannot_promote_host_source(tmp_path: Path) -> None:
    repo, evidence, path, selection = fixture(tmp_path)
    ledger_path = repo / "ledger.json"
    ledger = json.loads(ledger_path.read_bytes())
    ledger["package_components"] = [{"source_archive_sha256": ledger["source"]["sha256"], "license_expression": "MIT OR Apache-2.0", "selected_for_targets": {"aarch64-apple-darwin": {"roles": ["host-build-dependency"]}}}]
    selection["sources"][0]["sha256_pointer"] = "/package_components/0/source_archive_sha256"
    selection["source_components"][0]["role"] = "selected-source-graph"
    ledger_path.write_text(json.dumps(ledger))
    path.write_text(json.dumps(selection))
    with pytest.raises(ValueError, match="Cargo|host"):
        notice.build(path, repo, evidence, tmp_path / "out")


def test_platform_specific_source_does_not_attach_to_other_wheel(tmp_path: Path) -> None:
    repo, evidence, path, selection = fixture(tmp_path)
    selection["source_components"][0]["platforms"] = ["macos-arm64-cp313"]
    path.write_text(json.dumps(selection))
    notice.build(path, repo, evidence, tmp_path / "out")
    recipe = json.loads((tmp_path / "out/recipe.json").read_bytes())
    component = next(c for c in recipe["components"] if c["id"] == "fixture-generator")
    assert component["artifact_ids"] == ["fixture-macos"]


def test_committed_packet_binds_current_sources_artifacts_and_reviewed_helpers() -> None:
    repo = Path(__file__).parents[1]
    packet = repo / "provenance/license_audit/20261019/remaining-native-notices"
    recipe = notice.collector.read_recipe(packet / "recipe.json")
    notice.collector.verify(packet / "recipe.json", packet / "payload", {})
    selection = json.loads((packet / "selection.json").read_bytes())
    expected = {"pillow", "highspy", "pydantic-core", "rpds-py"}
    assert {a["package"] for a in recipe["artifacts"]} == expected
    assert len(recipe["artifacts"]) == 8
    components = {item["id"]: item for item in recipe["components"]}
    for source in ("pillow-source-xau", "pillow-source-zlibng"):
        assert components[source]["artifact_ids"] == ["pillow-macos"]
    for source in ("pillow-source-zstd", "pillow-source-bzip2", "pillow-linux-xau-correspondence"):
        assert components[source]["artifact_ids"] == ["pillow-linux"]
    for package in selection["packages"]:
        record = json.loads((repo / package["ledger"]).read_bytes())
        actual = {a["platform"]: (a["filename"], a["sha256"]) for a in recipe["artifacts"] if a["package"] == package["name"]}
        assert actual == {w["platform"]: (notice.pointer(record, w["filename_pointer"]), notice.pointer(record, w["sha256_pointer"])) for w in package["wheels"]}
        assert all(notice.wheel_platform(record, w) == w["platform"] for w in package["wheels"])
    source_index = {source["id"]: source for source in recipe["sources"]}
    for source in selection["sources"]:
        record = json.loads((repo / source["ledger"]).read_bytes())
        assert source_index[source["id"]]["sha256"] == notice.pointer(record, source["sha256_pointer"])
    build = json.loads((packet / "build-receipt.json").read_bytes())
    assert build["artifact_count"] == len(recipe["artifacts"])
    assert build["source_count"] == len(recipe["sources"])
    assert build["material_count"] == len(recipe["materials"])
    assert build["recipe_sha256"] == notice.collector.file_digest(packet / "recipe.json")
    helper_file = notice.__file__
    assert helper_file is not None
    assert build["helper_sha256"] == notice.collector.file_digest(Path(helper_file))
    assert build["collector_sha256"] == notice.collector.file_digest(Path(notice.collector.__file__))
    assert build["source_selector_sha256"] == notice.collector.file_digest(Path(notice.select_recipe.__code__.co_filename))
    for item in build["inputs"]:
        if item["root"] == "repo":
            assert notice.collector.file_digest(repo / item["path"]) == item["sha256"]
    expected_files = {"README.md", "selection.json", "recipe.json", "build-receipt.json", "payload/receipt.json"}
    expected_files.update("payload/" + material["output"] for material in recipe["materials"])
    assert {path.relative_to(packet).as_posix() for path in packet.rglob("*") if path.is_file()} == expected_files
