"""Pinned matched-culture inputs install without changing existing artifacts (#1138)."""

import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

import pytest

from microgrowagents.utils import frozen_distribution
from scripts import setup_collaborator


CONTRACT = Path("provenance/replay_inputs/matched_culture_pareto.json")
ARCHIVE = "matched_culture_replay_inputs.tar.gz"
MEMBERSHIP = "outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv"


def _hash(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _fixture(root: Path) -> dict[str, bytes]:
    """Build small real tables and sidecars through the public seven-member shape."""
    payload = {MEMBERSHIP: b"Condition_ID\tp_frontier\nMPOB_001\t0.5\n"}
    for suffix, modality, prefix in (
        ("asezuran_samewell_od600", "mod:r2_arsenazo_od600", "OD600"),
        ("asezuran", "mod:r2_nd", "Nd_uM"),
    ):
        stem = f"v10_maxprooptblock_long__round2_results_{suffix}"
        directory = f"outputs/plate_designs_{stem}_experimental_analysis_absolute"
        payload[f"{directory}/{stem}_replicate_statistics_absolute.tsv"] = (
            f"Condition_ID\t{prefix}_t2_mean\t{prefix}_t2_std\nMPOB_001\t1\t0.1\n"
        ).encode()
        payload[f"{directory}/measurement_modality.redacted.yaml"] = (
            f"modality_id: {modality}\ncolumn_prefix_after_postprocess: {prefix}\n"
            f"wavelength_nm: {'600' if prefix == 'OD600' else 'null'}\n"
        ).encode()
    payload["outputs/replay_inputs/matched_culture/NOTICE.md"] = b"Synthetic test notice.\n"
    payload["outputs/replay_inputs/matched_culture/DERIVATION.json"] = b'{"synthetic": true}\n'
    metadata = {
        "schema_version": 1, "archive": {},
        "members": [{"path": name, "sha256": _hash(value), "size_bytes": len(value)}
                    for name, value in payload.items()],
    }
    manifest = root / CONTRACT
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps(metadata))
    reports = root / "provenance/frozen_distribution/report_only_directories.json"
    reports.parent.mkdir(parents=True)
    reports.write_text(json.dumps({"schema_version": 1, "directories": []}))
    # These authoritative files must not become install targets or be repinned.
    for name in ("frozen_baseline.json", "input_data_manifest.json", "round2_primary_data_manifest.json"):
        (root / name).write_text('{"unchanged": true}\n')
    return payload


def _archive(root: Path, payload: dict[str, bytes], extra: tarfile.TarInfo | None = None) -> Path:
    path = root / "data/raw" / ARCHIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(path, "w:gz") as stream:
        for name, value in payload.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(value)
            stream.addfile(entry, io.BytesIO(value))
        if extra is not None:
            stream.addfile(extra, io.BytesIO(b""))
    metadata = json.loads((root / CONTRACT).read_text())
    metadata["archive"] = {"local_name": ARCHIVE, "sha256": _hash(path.read_bytes()),
                           "size_bytes": path.stat().st_size}
    (root / CONTRACT).write_text(json.dumps(metadata))
    return path


def _inventory(root: Path) -> dict[str, tuple]:
    entries = {}
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            path = Path(directory) / name
            st = path.lstat()
            content = (os.readlink(path) if path.is_symlink()
                       else path.read_bytes() if path.is_file() else None)
            entries[path.relative_to(root).as_posix()] = (
                st.st_mode, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, content,
            )
    return entries


def _install(archive: Path, root: Path) -> int:
    return frozen_distribution.install_matched_culture_inputs(archive, root)


def test_fresh_install_and_repeat_preserve_files_and_all_global_manifests(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    global_before = {name: (tmp_path / name).read_bytes() for name in (
        "frozen_baseline.json", "input_data_manifest.json", "round2_primary_data_manifest.json")}
    assert _install(archive, tmp_path) == 7
    assert all((tmp_path / name).read_bytes() == value for name, value in payload.items())
    assert not list((tmp_path / "outputs").rglob("measurement_modality.yaml"))
    before = _inventory(tmp_path)
    assert _install(archive, tmp_path) == 0
    assert _inventory(tmp_path) == before
    assert all((tmp_path / name).read_bytes() == value for name, value in global_before.items())


def test_last_target_conflict_refuses_all_bundle_writes(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    target = tmp_path / list(payload)[-1]
    target.parent.mkdir(parents=True)
    target.write_bytes(b"retained user bytes")
    before = _inventory(tmp_path)
    with pytest.raises(FileExistsError, match="differing"):
        _install(archive, tmp_path)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("kind", ["parent", "target", "root", "archive"])
def test_links_never_write_to_their_targets(tmp_path: Path, kind: str) -> None:
    root = tmp_path / "root"
    payload = _fixture(root)
    archive = _archive(root, payload)
    outside = tmp_path / "outside"
    outside.mkdir()
    if kind == "parent":
        (root / "outputs").symlink_to(outside, target_is_directory=True)
    elif kind == "target":
        target = root / MEMBERSHIP
        target.parent.mkdir(parents=True)
        target.symlink_to(outside / "absent")
    elif kind == "root":
        alias = tmp_path / "alias"
        alias.symlink_to(root, target_is_directory=True)
        root = alias
    else:
        alias = archive.with_name("alias.tar.gz")
        alias.symlink_to(archive)
        archive = alias
    before = _inventory(tmp_path)
    with pytest.raises(FileExistsError, match="symlink"):
        _install(archive, root)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("kind", ["payload", "compressed", "missing", "duplicate", "extra",
                                 "traversal", "absolute", "directory", "symlink", "hardlink", "sparse"])
def test_invalid_archive_is_rejected_before_output_creation(tmp_path: Path, kind: str) -> None:
    payload = _fixture(tmp_path)
    extra = None
    if kind == "payload":
        payload[MEMBERSHIP] = b"x" * len(payload[MEMBERSHIP])
    elif kind == "missing":
        payload.pop(MEMBERSHIP)
    elif kind in {"duplicate", "directory", "symlink", "hardlink", "sparse"}:
        extra = tarfile.TarInfo(MEMBERSHIP)
        extra.type = {"duplicate": tarfile.REGTYPE, "directory": tarfile.DIRTYPE,
                      "symlink": tarfile.SYMTYPE, "hardlink": tarfile.LNKTYPE,
                      "sparse": tarfile.GNUTYPE_SPARSE}[kind]
        extra.linkname = "elsewhere"
        if kind != "duplicate":
            payload.pop(MEMBERSHIP)
    else:
        if kind != "compressed":
            payload[{"extra": "outputs/unlisted", "traversal": "../escape",
                     "absolute": "/escape"}[kind]] = b"unlisted"
    archive = _archive(tmp_path, payload, extra)
    if kind == "compressed":
        archive.write_bytes(archive.read_bytes() + b"drift")
    before = _inventory(tmp_path)
    with pytest.raises(ValueError):
        _install(archive, tmp_path)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("kind", ["duplicate", "unsafe", "shape", "oversized", "wrong_name",
                                 "missing_sidecar", "unexpected_selection", "wrong_hash"])
def test_invalid_contract_cannot_choose_partial_or_unrelated_inputs(tmp_path: Path, kind: str) -> None:
    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    path = tmp_path / CONTRACT
    metadata = json.loads(path.read_text())
    if kind == "duplicate":
        metadata["members"].append(metadata["members"][0])
    elif kind == "unsafe":
        metadata["members"][0]["path"] = "../outside"
    elif kind == "shape":
        metadata["members"] = None
    elif kind == "oversized":
        metadata["members"][0]["size_bytes"] = 100 * 1024 * 1024
    elif kind == "wrong_name":
        metadata["archive"]["local_name"] = "other.tar.gz"
    elif kind == "missing_sidecar":
        metadata["members"] = [m for m in metadata["members"] if not m["path"].endswith("measurement_modality.redacted.yaml")]
    elif kind == "unexpected_selection":
        metadata["members"][0]["path"] = "data/processed/unrelated.csv"
    else:
        metadata["members"][0]["sha256"] = "not-a-digest"
    path.write_text(json.dumps(metadata))
    before = _inventory(tmp_path)
    with pytest.raises(ValueError):
        _install(archive, tmp_path)
    assert _inventory(tmp_path) == before


def test_installed_statistics_pass_the_unchanged_real_sidecar_audit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests import test_measurement_modality as audit

    payload = _fixture(tmp_path)
    archive = _archive(tmp_path, payload)
    assert _install(archive, tmp_path) == 7
    monkeypatch.setattr(audit, "REGISTRY_PATH", tmp_path / "schema/a/b/registry.yaml")
    audit.test_every_round2_adapter_output_has_a_sidecar_matching_its_columns()


def test_project_extraction_dispatches_replay_bundle_on_every_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = _fixture(tmp_path)
    _archive(tmp_path, payload)
    monkeypatch.setattr(setup_collaborator, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(setup_collaborator, "RAW_DIR", tmp_path / "data/raw")
    assert setup_collaborator.extract_tarballs() == 1
    before = _inventory(tmp_path)
    assert setup_collaborator.extract_tarballs() == 0
    assert _inventory(tmp_path) == before
    assert all((tmp_path / name).read_bytes() == value for name, value in payload.items())


def test_real_extract_only_cli_installs_and_preserves_repeat(tmp_path: Path) -> None:
    payload = _fixture(tmp_path)
    _archive(tmp_path, payload)
    source = Path(__file__).resolve().parents[1]
    script = tmp_path / "scripts/setup_collaborator.py"
    script.parent.mkdir()
    shutil.copy2(source / "scripts/setup_collaborator.py", script)
    shutil.copytree(source / "provenance/ingredient_cofactor_mapping", tmp_path / "provenance/ingredient_cofactor_mapping")
    env = {**os.environ, "PYTHONPATH": str(source / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    first = subprocess.run([sys.executable, str(script), "--extract-only"], cwd=tmp_path,
                           env=env, capture_output=True, text=True, check=False)
    assert first.returncode == 0, first.stderr
    assert "Extracted 1 archive(s)." in first.stdout
    assert all((tmp_path / name).read_bytes() == value for name, value in payload.items())
    before = _inventory(tmp_path)
    repeat = subprocess.run([sys.executable, str(script), "--extract-only"], cwd=tmp_path,
                            env=env, capture_output=True, text=True, check=False)
    assert repeat.returncode == 0, repeat.stderr
    assert "Extracted 0 archive(s)." in repeat.stdout
    assert _inventory(tmp_path) == before


def _delivered_sidecar(root: Path) -> Path:
    """Write selected synthetic bytes without depending on the installer under test."""
    payload = _fixture(root)
    _archive(root, payload)
    for name, data in payload.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return root / next(name for name in payload if name.endswith("measurement_modality.redacted.yaml"))


def _assert_consumers_read(sidecar: Path, root: Path, expected: float) -> None:
    from microgrowagents.analysis.wavelength_labels import declared_wavelength_for
    from scripts.postprocess_measurement_data import declared_wavelength

    assert declared_wavelength_for(sidecar.parent / "nested/grid.csv", stop=root) == expected
    assert declared_wavelength(sidecar.parent) == expected


def test_pinned_redacted_sidecar_reaches_both_real_wavelength_consumers(tmp_path: Path) -> None:
    sidecar = _delivered_sidecar(tmp_path)
    before = _inventory(tmp_path)
    _assert_consumers_read(sidecar, tmp_path, 600.0)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("original", ["valid", "malformed", "dangling_link", "link"])
def test_original_declaration_is_never_hidden_by_a_redacted_view(tmp_path: Path, original: str) -> None:
    from microgrowagents.analysis.wavelength_labels import declared_wavelength_for
    from scripts.postprocess_measurement_data import declared_wavelength

    sidecar = _delivered_sidecar(tmp_path)
    canonical = sidecar.with_name("measurement_modality.yaml")
    if original in {"dangling_link", "link"}:
        canonical.symlink_to(tmp_path / "missing" if original == "dangling_link" else sidecar)
    else:
        canonical.write_text("wavelength_nm: 740\n" if original == "valid" else "wavelength_nm: invalid\n")
    # A canonical declaration also wins over a corrupt sibling; no fallback is used.
    sidecar.write_text("invalid derivative bytes")
    before = _inventory(tmp_path)
    if original == "valid":
        _assert_consumers_read(sidecar, tmp_path, 740.0)
    elif original == "malformed":
        assert declared_wavelength_for(sidecar.parent / "stats.tsv", stop=tmp_path) is None
        assert declared_wavelength(sidecar.parent) is None
    else:
        with pytest.raises((FileExistsError, FileNotFoundError)):
            declared_wavelength_for(sidecar.parent / "stats.tsv", stop=tmp_path)
        with pytest.raises((FileExistsError, FileNotFoundError)):
            declared_wavelength(sidecar.parent)
    assert _inventory(tmp_path) == before


@pytest.mark.parametrize("change", ["bytes", "size", "undeclared", "missing_contract", "symlink",
                                   "parent_symlink", "contract_symlink", "bad_schema", "bad_wavelength",
                                   "boolean_wavelength", "unknown_modality"])
def test_untrusted_public_declaration_fails_closed_in_every_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str,
) -> None:
    from microgrowagents.analysis.wavelength_labels import declared_wavelength_for
    from scripts.postprocess_measurement_data import declared_wavelength
    from tests import test_measurement_modality as audit

    sidecar = _delivered_sidecar(tmp_path)
    contract = tmp_path / CONTRACT
    if change in {"bytes", "size"}:
        data = sidecar.read_bytes()
        sidecar.write_bytes(b"x" * len(data) if change == "bytes" else data + b"\n")
    elif change == "undeclared":
        new_parent = sidecar.parent.with_name("unlisted_round2_experimental_analysis_absolute")
        sidecar.parent.rename(new_parent)
        sidecar = new_parent / sidecar.name
    elif change == "missing_contract":
        contract.unlink()
    elif change in {"symlink", "contract_symlink"}:
        target = sidecar if change == "symlink" else contract
        held = target.with_suffix(".retained")
        target.rename(held)
        target.symlink_to(held)
    elif change == "parent_symlink":
        held = sidecar.parent.with_name("retained")
        sidecar.parent.rename(held)
        sidecar.parent.symlink_to(held, target_is_directory=True)
    else:
        replacements = {
            "bad_schema": "modality_id: []\n",
            "bad_wavelength": "modality_id: mod:r2_arsenazo_od600\ncolumn_prefix_after_postprocess: OD600\nwavelength_nm: nope\n",
            "boolean_wavelength": "modality_id: mod:r2_arsenazo_od600\ncolumn_prefix_after_postprocess: OD600\nwavelength_nm: true\n",
            "unknown_modality": "modality_id: mod:unknown\ncolumn_prefix_after_postprocess: OD600\nwavelength_nm: 600\n",
        }
        sidecar.write_text(replacements[change])
        metadata = json.loads(contract.read_text())
        for member in metadata["members"]:
            if member["path"] == sidecar.relative_to(tmp_path).as_posix():
                member.update(sha256=_hash(sidecar.read_bytes()), size_bytes=sidecar.stat().st_size)
        contract.write_text(json.dumps(metadata))
    monkeypatch.setattr(audit, "REGISTRY_PATH", tmp_path / "schema/a/b/registry.yaml")
    before = _inventory(tmp_path)
    for call in (
        lambda: declared_wavelength_for(sidecar.parent / "stats.tsv", stop=tmp_path),
        lambda: declared_wavelength(sidecar.parent),
        audit.test_every_round2_adapter_output_has_a_sidecar_matching_its_columns,
    ):
        with pytest.raises((ValueError, FileExistsError, FileNotFoundError)):
            call()
    assert _inventory(tmp_path) == before


def test_public_sidecar_still_requires_actual_column_agreement(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests import test_measurement_modality as audit

    sidecar = _delivered_sidecar(tmp_path)
    statistics = next(sidecar.parent.glob("*replicate_statistics_absolute.tsv"))
    statistics.write_text(statistics.read_text().replace("OD600_t", "Abs740_t"))
    monkeypatch.setattr(audit, "REGISTRY_PATH", tmp_path / "schema/a/b/registry.yaml")
    with pytest.raises(AssertionError, match="declares 'OD600' but columns are"):
        audit.test_every_round2_adapter_output_has_a_sidecar_matching_its_columns()


def test_malformed_original_still_fails_the_strict_audit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests import test_measurement_modality as audit

    sidecar = _delivered_sidecar(tmp_path)
    sidecar.with_name("measurement_modality.yaml").write_text("wavelength_nm: 740\n")
    monkeypatch.setattr(audit, "REGISTRY_PATH", tmp_path / "schema/a/b/registry.yaml")
    with pytest.raises(KeyError, match="column_prefix_after_postprocess"):
        audit.test_every_round2_adapter_output_has_a_sidecar_matching_its_columns()


def test_original_appearing_during_view_read_is_not_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sidecar = _delivered_sidecar(tmp_path)
    original_reader = frozen_distribution._tracked_notice_bytes

    def read_and_create_original(root, descriptor, relative, handles, pin=None):
        data = original_reader(root, descriptor, relative, handles, pin)
        if relative.name == sidecar.name:
            sidecar.with_name("measurement_modality.yaml").write_text("wavelength_nm: 740\n")
        return data

    monkeypatch.setattr(frozen_distribution, "_tracked_notice_bytes", read_and_create_original)
    with pytest.raises(FileExistsError, match="Original modality declaration appeared"):
        frozen_distribution.read_modality_sidecar(sidecar.parent, root=tmp_path)


def test_explicit_root_and_symlink_root_do_not_adopt_a_view(tmp_path: Path) -> None:
    sidecar = _delivered_sidecar(tmp_path / "real")
    with pytest.raises(ValueError, match="declared replay directory"):
        frozen_distribution.read_modality_sidecar(sidecar.parent, root=tmp_path)
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path / "real", target_is_directory=True)
    with pytest.raises(FileExistsError, match="symlink"):
        frozen_distribution.read_modality_sidecar(alias / sidecar.parent.relative_to(tmp_path / "real"), root=alias)


def test_original_replaced_by_symlink_at_open_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The last pre-open check cannot authorize a replacement symlink target."""
    sidecar = _delivered_sidecar(tmp_path)
    original = sidecar.with_name("measurement_modality.yaml")
    original.write_text("wavelength_nm: 740\n")
    outside = tmp_path / "untrusted.yaml"
    outside.write_text("wavelength_nm: 600\n")
    kept = original.with_name("retained-original.yaml")
    is_symlink = Path.is_symlink

    def replace_after_check(path: Path) -> bool:
        observed = is_symlink(path)
        if path == original and not observed:
            path.rename(kept)
            path.symlink_to(outside)
        return observed

    monkeypatch.setattr(Path, "is_symlink", replace_after_check)
    with pytest.raises(FileExistsError, match="symlink"):
        frozen_distribution.read_modality_sidecar(sidecar.parent, root=tmp_path)
    assert kept.read_text() == "wavelength_nm: 740\n"
    assert outside.read_text() == "wavelength_nm: 600\n"
