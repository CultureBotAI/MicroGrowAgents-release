"""Integrity and exact-byte provenance for the draft #1462 notice collection."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import tarfile
import zipfile
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("notice_collection", Path(__file__).parents[1] / "scripts/adhoc/assemble_notice_collection_1462.py")
assert SPEC is not None and SPEC.loader is not None
notice = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(notice)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fixture(tmp_path: Path) -> tuple[Path, dict[str, Path], bytes]:
    raw = b"Copyright \xa9 upstream\r\nGrant retained\r\ncode follows\n"
    archive = tmp_path / "source.tar"
    with tarfile.open(archive, "w") as tar:
        member = tarfile.TarInfo("source/LICENSE")
        member.size = len(raw)
        tar.addfile(member, io.BytesIO(raw))
    recipe = {
        "schema_version": 1, "issue": 1462, "status": "draft", "approval": "pending",
        "delivery_route": "undecided", "incorporation_complete": False,
        "artifacts": [{"id": "wheel", "package": "example", "version": "1", "platform": "linux", "filename": "example.whl", "sha256": sha(b"wheel")}],
        "sources": [{"id": "source", "kind": "tar", "filename": archive.name, "sha256": sha(archive.read_bytes())}],
        "materials": [{"id": "license", "output": "notices/license.txt", "source_id": "source", "member": "source/LICENSE", "member_sha256": sha(raw), "selection": {"kind": "lines", "start": 1, "end": 2}, "sha256": sha(b"".join(raw.splitlines(keepends=True)[:2])), "bytes": len(b"".join(raw.splitlines(keepends=True)[:2]))}],
        "components": [{"id": "component", "artifact_ids": ["wheel"], "material_ids": ["license"], "evidence_locators": ["source/LICENSE"], "applicability": "proposed", "open_actions": ["review"]}],
    }
    path = tmp_path / "recipe.json"
    path.write_text(json.dumps(recipe))
    return path, {"source": archive}, raw


def edit_recipe(path: Path, change: object) -> None:
    recipe = json.loads(path.read_bytes())
    assert callable(change)
    change(recipe)
    path.write_text(json.dumps(recipe))


def test_preserves_selected_bytes_and_deterministic_receipt(tmp_path: Path) -> None:
    recipe, inputs, raw = fixture(tmp_path)
    out = tmp_path / "out"
    notice.assemble(recipe, out, inputs)
    assert (out / "notices/license.txt").read_bytes() == b"".join(raw.splitlines(keepends=True)[:2])
    notice.verify(recipe, out, {})
    second = tmp_path / "second"
    notice.assemble(recipe, second, inputs)
    assert (out / "receipt.json").read_bytes() == (second / "receipt.json").read_bytes()
    with pytest.raises(FileExistsError):
        notice.assemble(recipe, out, inputs)


def test_whole_file_preserves_non_utf8(tmp_path: Path) -> None:
    recipe, inputs, raw = fixture(tmp_path)
    edit_recipe(recipe, lambda r: r["materials"][0].update(selection={"kind": "whole"}, sha256=sha(raw), bytes=len(raw)))
    notice.assemble(recipe, tmp_path / "out", inputs)
    assert (tmp_path / "out/notices/license.txt").read_bytes() == raw


@pytest.mark.parametrize("problem", ["changed", "missing", "symlink"])
def test_bad_source_refuses_before_output(tmp_path: Path, problem: str) -> None:
    recipe, inputs, _ = fixture(tmp_path)
    source = inputs["source"]
    if problem == "changed":
        source.write_bytes(b"changed")
    elif problem == "missing":
        source.unlink()
    else:
        target = tmp_path / "actual.tar"
        source.rename(target)
        source.symlink_to(target)
    with pytest.raises((ValueError, OSError)):
        notice.assemble(recipe, tmp_path / "out", inputs)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("problem", ["traversal", "absolute", "duplicate", "member_hash", "range", "unknown_artifact", "unknown_material", "approved"])
def test_bad_recipe_refuses_before_output(tmp_path: Path, problem: str) -> None:
    recipe, inputs, _ = fixture(tmp_path)
    data = json.loads(recipe.read_bytes())
    material = data["materials"][0]
    if problem in ("traversal", "absolute"):
        material["output"] = "../escape" if problem == "traversal" else "/escape"
    elif problem == "duplicate":
        data["materials"].append(dict(material, id="duplicate"))
    elif problem == "member_hash":
        material["member_sha256"] = "0" * 64
    elif problem == "range":
        material["selection"]["end"] = 999
    elif problem == "unknown_artifact":
        data["components"][0]["artifact_ids"] = ["unbound"]
    elif problem == "unknown_material":
        data["components"][0]["material_ids"] = ["unbound"]
    else:
        data["approval"] = "approved"
    recipe.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        notice.assemble(recipe, tmp_path / "out", inputs)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("problem", ["changed", "missing", "extra", "symlink", "receipt", "recipe"])
def test_verifier_rejects_changed_payload_or_bindings(tmp_path: Path, problem: str) -> None:
    recipe, inputs, _ = fixture(tmp_path)
    out = tmp_path / "out"
    notice.assemble(recipe, out, inputs)
    material = out / "notices/license.txt"
    if problem == "changed":
        material.write_bytes(b"changed")
    elif problem == "missing":
        material.unlink()
    elif problem == "extra":
        (out / "extra.txt").write_text("unlisted")
    elif problem == "symlink":
        original = material.read_bytes()
        material.unlink()
        target = tmp_path / "elsewhere"
        target.write_bytes(original)
        material.symlink_to(target)
    elif problem == "receipt":
        record = json.loads((out / "receipt.json").read_bytes())
        record["components"][0]["artifact_ids"] = ["unbound"]
        (out / "receipt.json").write_text(json.dumps(record))
    else:
        edit_recipe(recipe, lambda r: r["artifacts"][0].update(version="2"))
    with pytest.raises((ValueError, OSError)):
        notice.verify(recipe, out, {})


def test_optional_artifact_binding_rejects_another_wheel(tmp_path: Path) -> None:
    recipe, inputs, _ = fixture(tmp_path)
    out = tmp_path / "out"
    notice.assemble(recipe, out, inputs)
    wheel = tmp_path / "example.whl"
    wheel.write_bytes(b"wheel")
    notice.verify(recipe, out, {"wheel": wheel})
    wheel.write_bytes(b"different release")
    with pytest.raises(ValueError, match="hash"):
        notice.verify(recipe, out, {"wheel": wheel})


def test_duplicate_archive_member_is_ambiguous(tmp_path: Path) -> None:
    recipe, inputs, raw = fixture(tmp_path)
    with tarfile.open(inputs["source"], "a") as tar:
        member = tarfile.TarInfo("source/LICENSE")
        member.size = len(raw)
        tar.addfile(member, io.BytesIO(raw))
    edit_recipe(recipe, lambda r: r["sources"][0].update(sha256=sha(inputs["source"].read_bytes())))
    with pytest.raises(ValueError, match="member"):
        notice.assemble(recipe, tmp_path / "out", inputs)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("kind", ["zip", "file"])
def test_wheel_and_standalone_notice_source(tmp_path: Path, kind: str) -> None:
    recipe, inputs, raw = fixture(tmp_path)
    source = tmp_path / ("example.whl" if kind == "zip" else "COPYRIGHT")
    if kind == "zip":
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("source/LICENSE", raw)
    else:
        source.write_bytes(raw)
    data = json.loads(recipe.read_bytes())
    data["sources"][0].update(kind=kind, filename=source.name, sha256=sha(source.read_bytes()))
    if kind == "file":
        del data["materials"][0]["member"]
    recipe.write_text(json.dumps(data))
    notice.assemble(recipe, tmp_path / "out", {"source": source})
    notice.verify(recipe, tmp_path / "out", {})


@pytest.mark.parametrize("kind", ["tar", "zip"])
def test_archive_symlink_refuses(tmp_path: Path, kind: str) -> None:
    recipe, inputs, _ = fixture(tmp_path)
    source = inputs["source"]
    if kind == "tar":
        with tarfile.open(source, "w") as archive:
            member = tarfile.TarInfo("source/LICENSE")
            member.type = tarfile.SYMTYPE
            member.linkname = "/etc/passwd"
            archive.addfile(member)
    else:
        with zipfile.ZipFile(source, "w") as archive:
            member_zip = zipfile.ZipInfo("source/LICENSE")
            member_zip.create_system = 3
            member_zip.external_attr = 0o120777 << 16
            archive.writestr(member_zip, b"/etc/passwd")
    edit_recipe(recipe, lambda r: r["sources"][0].update(kind=kind, sha256=sha(source.read_bytes())))
    with pytest.raises(ValueError, match="member"):
        notice.assemble(recipe, tmp_path / "out", inputs)
    assert not (tmp_path / "out").exists()


def test_committed_draft_preserves_reviewed_bindings_and_payload() -> None:
    root = Path(__file__).parents[1]
    audit = root / "provenance/license_audit/20261019"
    collection = audit / "notice-collection"
    recipe_path = collection / "recipe.json"
    recipe = notice.read_recipe(recipe_path)
    result = notice.verify(recipe_path, collection / "payload", {})
    assert result["status"] == "draft-integrity-verified"
    assert result["approval"] == "pending"
    selection = json.loads((collection / "selection.json").read_bytes())
    assert recipe["components"] == selection["components"]
    bindings = json.loads((audit / "notice-review/evidence-bindings.json").read_bytes())
    assert {(a["package"], a["platform"], a["sha256"]) for a in recipe["artifacts"]} == {
        (w["package"], w["profile"], w["sha256"]) for w in bindings["wheels"]
    }
    source_hashes = {s["sha256"] for s in recipe["sources"]}
    assert set(bindings["source_archives"].values()) <= source_hashes
    member_hashes = {m["member_sha256"] for m in recipe["materials"]}
    assert {m["sha256"] for m in bindings["members"]} <= member_hashes
    sources = {s["id"]: s for s in recipe["sources"]}
    for artifact in recipe["artifacts"]:
        source = sources[artifact["id"]]
        assert source["kind"] == "zip"
        assert source["sha256"] == artifact["sha256"]
        assert source["filename"] == artifact["filename"]
