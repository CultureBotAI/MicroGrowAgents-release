"""Canonical frozen recommendation delivery regression coverage (#1049, #1069)."""

import io
import os
from pathlib import Path
import tarfile

import pytest

from scripts import setup_collaborator


def make_download(root: Path, members: dict[str, bytes]) -> Path:
    """Create a real download retaining the publisher's recommendations directory."""
    archive = root / "data/raw/recommendations.tar.gz"
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as stream:
        directory = tarfile.TarInfo("recommendations")
        directory.type = tarfile.DIRTYPE
        stream.addfile(directory)
        for name, content in members.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            stream.addfile(member, io.BytesIO(content))
    return archive


@pytest.fixture
def install_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run the real extraction dispatcher in a disposable install root."""
    monkeypatch.setattr(setup_collaborator, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(setup_collaborator, "RAW_DIR", tmp_path / "data/raw")
    return tmp_path


def test_recommendations_reach_canonical_output_paths(install_root: Path) -> None:
    """Download bytes reach consumer paths; an old misrouted copy is left alone."""
    members = {
        "recommendations/recommendations_v14.yaml": b"frozen recommendation\n",
        "recommendations/v15/v15_concentration_plan.tsv": b"factor\tvalue\n",
    }
    archive = make_download(install_root, members)
    original = archive.read_bytes()
    old = install_root / "data/recommendations/recommendations_v14.yaml"
    old.parent.mkdir()
    old.write_bytes(b"retained old location")

    assert setup_collaborator.extract_tarballs() == 1

    for name, content in members.items():
        assert (install_root / "outputs" / name).read_bytes() == content
    assert old.read_bytes() == b"retained old location"
    assert archive.read_bytes() == original
    before = {p: p.stat().st_mtime_ns for p in (install_root / "outputs").rglob("*")}
    assert setup_collaborator.extract_tarballs() == 0
    assert {p: p.stat().st_mtime_ns for p in before} == before


def test_conflicting_recommendation_refuses_before_installing_any_file(install_root: Path) -> None:
    """A pre-existing result is never replaced, even when its size matches."""
    make_download(install_root, {
        "recommendations/new.yaml": b"new",
        "recommendations/retained.yaml": b"new",
    })
    retained = install_root / "outputs/recommendations/retained.yaml"
    retained.parent.mkdir(parents=True)
    retained.write_bytes(b"old")
    before = retained.stat().st_mtime_ns
    with pytest.raises(FileExistsError, match="[Rr]efus"):
        setup_collaborator.extract_tarballs()
    assert retained.read_bytes() == b"old"
    assert retained.stat().st_mtime_ns == before
    assert not (retained.parent / "new.yaml").exists()


@pytest.mark.parametrize("component", ["outputs", "outputs/recommendations", "outputs/recommendations/result.yaml"])
def test_destination_symlinks_are_never_followed(install_root: Path, component: str) -> None:
    """Both live and dangling symlink destinations must be preserved."""
    make_download(install_root, {"recommendations/result.yaml": b"frozen"})
    destination = install_root / component
    destination.parent.mkdir(parents=True, exist_ok=True)
    target = install_root / "elsewhere"
    destination.symlink_to(target)
    with pytest.raises(FileExistsError, match="symlink"):
        setup_collaborator.extract_tarballs()
    assert destination.is_symlink()
    assert not target.exists()


@pytest.mark.parametrize("name", ["../escaped.yaml", "/absolute.yaml", "other/result.yaml"])
def test_unexpected_member_paths_fail_before_installation(install_root: Path, name: str) -> None:
    """The recommendation archive may only install within its declared directory."""
    make_download(install_root, {"recommendations/valid.yaml": b"valid", name: b"unexpected"})
    with pytest.raises(ValueError, match="path"):
        setup_collaborator.extract_tarballs()
    assert not (install_root / "outputs/recommendations/valid.yaml").exists()


@pytest.mark.parametrize("reverse", [False, True])
def test_archive_file_parent_collision_installs_nothing(install_root: Path, reverse: bool) -> None:
    """Reject conflicting member types before publishing the first valid file."""
    pairs = [("recommendations/nested", b"file"), ("recommendations/nested/child.yaml", b"child")]
    if reverse:
        pairs.reverse()
    make_download(install_root, dict([("recommendations/first.yaml", b"first"), *pairs]))
    with pytest.raises(ValueError, match="parent"):
        setup_collaborator.extract_tarballs()
    assert not (install_root / "outputs").exists()


def test_late_parent_symlink_cannot_redirect_publication(
    install_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Publication must not follow a parent replaced after ordinary path checks."""
    make_download(install_root, {"recommendations/result.yaml": b"frozen"})
    destination = install_root / "outputs/recommendations"
    old = install_root / "data/recommendations"
    old.mkdir()
    real_link = os.link
    switched = False

    def replace_parent(src: object, dst: object, **kwargs: object) -> None:
        nonlocal switched
        if not switched:
            destination.rename(destination.with_name("retained"))
            destination.symlink_to(old)
            switched = True
        real_link(src, dst, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "link", replace_parent)
    try:
        setup_collaborator.extract_tarballs()
    except FileExistsError:
        pass
    assert switched
    assert list(old.iterdir()) == []


@pytest.mark.parametrize("replacement", [False, True])
def test_moved_parent_cannot_report_canonical_success(
    install_root: Path, monkeypatch: pytest.MonkeyPatch, replacement: bool,
) -> None:
    """A safe write through a held descriptor still fails if the canonical path moved."""
    make_download(install_root, {"recommendations/result.yaml": b"frozen"})
    destination = install_root / "outputs/recommendations"
    real_link = os.link

    def move_parent(src: object, dst: object, **kwargs: object) -> None:
        destination.rename(destination.with_name("retained"))
        if replacement:
            destination.mkdir()
        real_link(src, dst, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "link", move_parent)
    with pytest.raises(FileExistsError, match="changed"):
        setup_collaborator.extract_tarballs()
    assert not (destination / "result.yaml").exists()
