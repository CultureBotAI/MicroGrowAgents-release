"""Historical runtime-input installation regression coverage (#1070, #985)."""

from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
PROVENANCE = Path("provenance/ingredient_cofactor_mapping")
DESTINATION = Path("data/processed/ingredient_cofactor_mapping.csv")
PIN = "0b14a14b63e27056f5417b2239242cf59d4bdae352df6506b8b6e6bd187b9270"
PAYLOAD = (
    b"Component,CHEBI_ID,Cofactors_Provided,Cofactor_IDs,Bioavailability,Notes\r\n"
    b"FeSO4,CHEBI:29033,iron_ion,CHEBI:18248,Variable,Provides: iron_ion\r\n"
)


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """Create a real minimal tracked payload and its independent hash record."""
    source = tmp_path / PROVENANCE
    source.mkdir(parents=True)
    (source / "ingredient_cofactor_mapping.csv").write_bytes(PAYLOAD)
    (source / "manifest.json").write_text(json.dumps({
        "schema_version": 1,
        "artifact": {
            "source_path": (PROVENANCE / "ingredient_cofactor_mapping.csv").as_posix(),
            "destination": DESTINATION.as_posix(),
            "sha256": hashlib.sha256(PAYLOAD).hexdigest(),
            "size_bytes": len(PAYLOAD),
        },
    }))
    return tmp_path


def install(root: Path) -> int:
    """Use the public installer without initializing database-backed agents."""
    from microgrowagents.utils.ingredient_cofactor_data import install_ingredient_cofactor_mapping

    return install_ingredient_cofactor_mapping(root)


def test_extract_only_installs_tracked_mapping_without_downloads(checkout: Path) -> None:
    """The documented extractor must adopt the mapping even without data/raw."""
    script = checkout / "scripts/setup_collaborator.py"
    script.parent.mkdir()
    shutil.copy2(ROOT / "scripts/setup_collaborator.py", script)
    result = subprocess.run(
        [sys.executable, str(script), "--extract-only"], cwd=checkout,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (checkout / DESTINATION).read_bytes() == PAYLOAD
    assert not (checkout / "data/raw").exists()


def test_install_and_repeat_preserve_bytes_and_timestamp(checkout: Path) -> None:
    """A second install verifies the actual file and performs no rewrite."""
    assert install(checkout) == 1
    target = checkout / DESTINATION
    before = target.stat()
    assert install(checkout) == 0
    assert target.read_bytes() == PAYLOAD
    assert target.stat().st_mtime_ns == before.st_mtime_ns
    assert target.stat().st_ino == before.st_ino
    assert sorted(p.name for p in target.parent.iterdir()) == [target.name]


@pytest.mark.parametrize("obstacle", ["different", "same_size", "directory", "symlink", "dangling"])
def test_existing_destination_is_preserved(checkout: Path, obstacle: str) -> None:
    """No differing file or link is an available installation slot."""
    target = checkout / DESTINATION
    target.parent.mkdir(parents=True)
    retained = checkout / "retained.csv"
    original = PAYLOAD if obstacle == "symlink" else b"retained bytes"
    if obstacle == "same_size":
        original = b"!" * len(PAYLOAD)
    if obstacle in {"symlink", "dangling"}:
        if obstacle == "symlink":
            retained.write_bytes(original)
        target.symlink_to(retained)
    elif obstacle == "directory":
        target.mkdir()
    else:
        target.write_bytes(original)
    with pytest.raises(FileExistsError):
        install(checkout)
    if obstacle in {"symlink", "dangling"}:
        assert target.is_symlink()
        if obstacle == "symlink":
            assert retained.read_bytes() == original
        else:
            assert not retained.exists()
    elif obstacle == "directory":
        assert target.is_dir()
    else:
        assert target.read_bytes() == original
    assert sorted(p.name for p in target.parent.iterdir()) == [target.name]


@pytest.mark.parametrize("relative", ["data", "data/processed"])
def test_symlinked_destination_parent_is_refused(checkout: Path, relative: str) -> None:
    """Installing cannot escape through either destination directory."""
    outside = checkout / "retained-directory"
    outside.mkdir()
    link = checkout / relative
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(FileExistsError, match="symlink|directory"):
        install(checkout)
    assert list(outside.iterdir()) == []
    assert link.is_symlink()


@pytest.mark.parametrize("corruption", ["bytes", "size", "source_path", "destination", "schema"])
def test_invalid_tracked_payload_fails_before_data_creation(checkout: Path, corruption: str) -> None:
    """Corrupt source bytes and path redirection cannot silently install."""
    manifest_path = checkout / PROVENANCE / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if corruption == "bytes":
        (checkout / PROVENANCE / "ingredient_cofactor_mapping.csv").write_bytes(b"!" * len(PAYLOAD))
    elif corruption == "schema":
        manifest["schema_version"] = 2
    elif corruption == "size":
        manifest["artifact"]["size_bytes"] += 1
    else:
        manifest["artifact"][corruption] = "../outside.csv"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        install(checkout)
    assert not (checkout / "data").exists()


@pytest.mark.parametrize("name", ["manifest.json", "ingredient_cofactor_mapping.csv"])
def test_tracked_source_symlinks_are_refused(checkout: Path, name: str) -> None:
    """A matching external file is still not the tracked source."""
    path = checkout / PROVENANCE / name
    retained = checkout / name
    path.rename(retained)
    path.symlink_to(retained)
    with pytest.raises(FileExistsError, match="symlink"):
        install(checkout)
    assert not (checkout / "data").exists()


@pytest.mark.parametrize("competing", [PAYLOAD, b"concurrent local data"])
def test_destination_created_at_publication_is_never_replaced(
    checkout: Path, monkeypatch: pytest.MonkeyPatch, competing: bytes,
) -> None:
    """Use a real competing file at the exclusive-publication boundary."""
    from microgrowagents.utils import ingredient_cofactor_data

    real_link = os.link
    target = checkout / DESTINATION

    def competing_link(*args, **kwargs):
        target.write_bytes(competing)
        return real_link(*args, **kwargs)

    monkeypatch.setattr(ingredient_cofactor_data.os, "link", competing_link)
    if competing == PAYLOAD:
        assert install(checkout) == 0
    else:
        with pytest.raises(FileExistsError):
            install(checkout)
    assert target.read_bytes() == competing
    assert sorted(p.name for p in target.parent.iterdir()) == [target.name]


@pytest.mark.parametrize("boundary", ["existing_read", "competing_link"])
def test_identical_destination_in_moved_directory_is_not_success(
    checkout: Path, monkeypatch: pytest.MonkeyPatch, boundary: str,
) -> None:
    """A valid held descriptor cannot stand in for the canonical path (#1073)."""
    from microgrowagents.utils import ingredient_cofactor_data

    target = checkout / DESTINATION
    target.parent.mkdir(parents=True)
    retained = target.parent.with_name("retained")

    def replace_parent() -> None:
        target.parent.rename(retained)
        target.parent.mkdir()

    if boundary == "existing_read":
        target.write_bytes(PAYLOAD)
        real_open = os.open

        def moved_open(path, flags, *args, **kwargs):
            descriptor = real_open(path, flags, *args, **kwargs)
            if path == target.name:
                replace_parent()
            return descriptor

        monkeypatch.setattr(ingredient_cofactor_data.os, "open", moved_open)
    else:
        real_link = os.link

        def moved_link(*args, **kwargs):
            replace_parent()
            (retained / target.name).write_bytes(PAYLOAD)
            return real_link(*args, **kwargs)

        monkeypatch.setattr(ingredient_cofactor_data.os, "link", moved_link)

    with pytest.raises(FileExistsError, match="directory changed"):
        install(checkout)
    assert not target.exists()
    assert (retained / target.name).read_bytes() == PAYLOAD
    assert sorted(p.name for p in retained.iterdir()) == [target.name]


@pytest.mark.parametrize("boundary", ["existing_read", "created_link"])
def test_destination_replaced_without_moving_parent_is_not_success(
    checkout: Path, monkeypatch: pytest.MonkeyPatch, boundary: str,
) -> None:
    """A stale matching leaf cannot certify a different canonical file (#1073)."""
    from microgrowagents.utils import ingredient_cofactor_data

    target = checkout / DESTINATION
    target.parent.mkdir(parents=True)
    retained = target.with_name("retained.csv")
    competing = b"concurrent replacement"

    def replace_leaf() -> None:
        target.rename(retained)
        target.write_bytes(competing)

    if boundary == "existing_read":
        target.write_bytes(PAYLOAD)
        real_open = os.open

        def replaced_open(path, flags, *args, **kwargs):
            descriptor = real_open(path, flags, *args, **kwargs)
            if path == target.name and not retained.exists():
                replace_leaf()
            return descriptor

        monkeypatch.setattr(ingredient_cofactor_data.os, "open", replaced_open)
    else:
        real_link = os.link

        def replaced_link(*args, **kwargs):
            result = real_link(*args, **kwargs)
            replace_leaf()
            return result

        monkeypatch.setattr(ingredient_cofactor_data.os, "link", replaced_link)

    with pytest.raises(FileExistsError):
        install(checkout)
    assert target.read_bytes() == competing
    assert retained.read_bytes() == PAYLOAD
    assert sorted(p.name for p in target.parent.iterdir()) == [target.name, retained.name]


def test_historical_payload_pin_and_actual_runtime_loading(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The actual historical artifact supplies real existing-medium coverage."""
    from microgrowagents.agents.cofactor_media_agent import CofactorMediaAgent, CofactorRequirement

    source = ROOT / PROVENANCE
    shutil.copytree(source, tmp_path / PROVENANCE)
    assert install(tmp_path) == 1
    raw = (tmp_path / DESTINATION).read_bytes()
    assert len(raw) == 1259 and hashlib.sha256(raw).hexdigest() == PIN
    monkeypatch.chdir(tmp_path)
    # Only these real CSV/matching methods are under test; constructing the unrelated
    # genome/literature/database agents would defeat the isolated data contract.
    agent = object.__new__(CofactorMediaAgent)
    agent.ingredient_cofactor_map = agent._load_ingredient_cofactor_mapping()
    assert len(agent.ingredient_cofactor_map) == 12
    requirement = CofactorRequirement(
        cofactor_id="CHEBI:18248", cofactor_key="iron_ion", cofactor_name="iron",
        category="metals", biosynthesis_status="requires_external",
        biosynthesis_completeness=0.0, acquisition_mechanism="transporter",
        acquisition_evidence=[], external_supply_needed=True, confidence=1.0,
        evidence_sources=["test"],
    )
    mapped = agent.map_ingredients_to_cofactors([requirement])
    assert len(mapped["existing"]) == 1
    assert mapped["existing"][0].ingredient_name == "FeSO₄·7H₂O"
    assert mapped["existing"][0].database_id == "CHEBI:75832"
    assert mapped["new"] == []
    with (tmp_path / DESTINATION).open() as stream:
        rows = list(csv.DictReader(stream))
    assert next(row for row in rows if row["Cofactors_Provided"] == "molybdenum_cofactor")["Cofactor_IDs"] == "CHEBI:25374"


def test_git_conversions_preserve_historical_payload(tmp_path: Path) -> None:
    """Repository attributes must preserve the pin even with CRLF conversion enabled."""
    if not shutil.which("git"):
        pytest.skip("git is needed to exercise repository byte preservation")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    attributes = ROOT / ".gitattributes"
    if attributes.exists():
        shutil.copy2(attributes, tmp_path / ".gitattributes")
    source = PROVENANCE / "ingredient_cofactor_mapping.csv"
    raw = (ROOT / source).read_bytes()
    git = ["git", "-C", str(tmp_path), "-c", "core.autocrlf=true"]
    stored = subprocess.run(
        [*git, "hash-object", "-w", "--stdin", f"--path={source.as_posix()}"],
        input=raw, capture_output=True, check=True,
    ).stdout.decode().strip()
    blob = subprocess.run([*git, "cat-file", "blob", stored], capture_output=True, check=True).stdout
    checked_out = subprocess.run(
        [*git, "cat-file", "--filters", f"--path={source.as_posix()}", stored],
        capture_output=True, check=True,
    ).stdout
    assert blob == raw and checked_out == raw
    assert hashlib.sha256(blob).hexdigest() == PIN
