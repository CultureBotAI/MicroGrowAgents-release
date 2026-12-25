"""Pinned taxonomy installation must preserve existing bytes (#985)."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile

import pytest
import yaml

from scripts import taxonomy_sources as taxonomy


def record(tmp_path: Path, content: bytes = b"genome\ttaxonomy\n") -> taxonomy.Source:
    """Use a real gzip file as an offline upstream fixture."""
    archive = tmp_path / "source.tsv.gz"
    archive.write_bytes(gzip.compress(content, mtime=0))
    return taxonomy.Source(
        key="gtdb_ar53",
        filename="ar53_taxonomy_r226.tsv",
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        distribution="upstream",
        url=archive.as_uri(),
        reason="",
    )


def test_install_canary_and_identical_rerun(tmp_path: Path) -> None:
    source = record(tmp_path)
    root = tmp_path / "clone"
    assert taxonomy.install(source, root) == "installed"
    target = root / "data/taxonomy" / source.filename
    assert target.read_bytes() == b"genome\ttaxonomy\n"
    original_stat = target.stat()
    (tmp_path / "source.tsv.gz").unlink()
    assert taxonomy.install(source, root) == "already matching"
    assert target.stat().st_mtime_ns == original_stat.st_mtime_ns
    assert list(target.parent.iterdir()) == [target]


def test_differing_existing_bytes_never_overwritten(tmp_path: Path) -> None:
    source = record(tmp_path)
    root = tmp_path / "clone"
    target = root / "data/taxonomy" / source.filename
    target.parent.mkdir(parents=True)
    target.write_bytes(b"keep this local file")
    (tmp_path / "source.tsv.gz").unlink()  # Refuse before contacting upstream.
    with pytest.raises(FileExistsError, match="different"):
        taxonomy.install(source, root)
    assert target.read_bytes() == b"keep this local file"


@pytest.mark.parametrize("failure", ["digest", "oversize", "corrupt", "absent"])
def test_bad_download_installs_nothing(tmp_path: Path, failure: str) -> None:
    source = record(tmp_path)
    archive = tmp_path / "source.tsv.gz"
    if failure == "digest":
        archive.write_bytes(gzip.compress(b"xxxxxx\txxxxxxxx\n", mtime=0))
    elif failure == "oversize":
        archive.write_bytes(gzip.compress(b"x" * (source.size_bytes + 1), mtime=0))
    elif failure == "corrupt":
        archive.write_bytes(b"not a gzip file")
    else:
        archive.unlink()
    root = tmp_path / "clone"
    with pytest.raises((OSError, ValueError)):
        taxonomy.install(source, root)
    assert not list((root / "data/taxonomy").iterdir())


@pytest.mark.parametrize("kind", ["dangling", "matching", "parent"])
def test_symlinks_are_not_install_destinations(tmp_path: Path, kind: str) -> None:
    source = record(tmp_path)
    root = tmp_path / "clone"
    target = root / "data/taxonomy" / source.filename
    external = tmp_path / "external"
    external.mkdir()
    if kind == "parent":
        root.mkdir()
        (root / "data").symlink_to(external, target_is_directory=True)
    else:
        target.parent.mkdir(parents=True)
        other = external / "target"
        if kind == "matching":
            other.write_bytes(b"genome\ttaxonomy\n")
        target.symlink_to(other)
    with pytest.raises(FileExistsError, match="symlink"):
        taxonomy.install(source, root)
    assert not (external / "taxonomy").exists()
    assert sorted(p.name for p in external.iterdir()) == (["target"] if kind == "matching" else [])


def test_target_created_during_fetch_is_preserved(tmp_path: Path, monkeypatch) -> None:
    source = record(tmp_path)
    root = tmp_path / "clone"
    target = root / "data/taxonomy" / source.filename
    original = taxonomy.urlopen

    def racing_open(*args, **kwargs):
        target.write_bytes(b"concurrent local content")
        return original(*args, **kwargs)

    monkeypatch.setattr(taxonomy, "urlopen", racing_open)
    with pytest.raises(FileExistsError):
        taxonomy.install(source, root)
    assert target.read_bytes() == b"concurrent local content"
    assert list(target.parent.iterdir()) == [target]


def test_local_ncbi_install_checks_pin_before_installing(tmp_path: Path) -> None:
    upstream = tmp_path / "nodes.tsv"
    content = b"id\tname\nNCBITaxon:1\troot\n"
    upstream.write_bytes(content)
    source = taxonomy.Source("ncbi", "ncbitaxon_nodes.tsv", len(content),
                             hashlib.sha256(content).hexdigest(), "bundle", None, "")
    root = tmp_path / "clone"
    assert taxonomy.install(source, root, local_file=upstream) == "installed"
    assert upstream.read_bytes() == content
    upstream.write_bytes(b"newer build")
    with pytest.raises(ValueError, match="mismatch"):
        taxonomy.install(source, tmp_path / "other", local_file=upstream)
    assert not list((tmp_path / "other/data/taxonomy").iterdir())


def test_withheld_source_has_no_install_path(tmp_path: Path) -> None:
    source = taxonomy.Source("lpsn", "lpsn.csv", 3, "0" * 64, "withheld", None,
                             "Not distributed by project decision")
    with pytest.raises(ValueError, match="withheld"):
        taxonomy.install(source, tmp_path / "clone", local_file=tmp_path / "private.csv")
    assert not (tmp_path / "clone").exists()


def test_record_verification_distinguishes_withheld_missing_drift_and_complete(tmp_path: Path) -> None:
    sources = taxonomy.load_manifest()
    report = taxonomy.verify(tmp_path, sources)
    assert report["run_of_record_matches"] is False
    assert report["complete_pinned_sources"] == []
    assert {item["key"]: item["state"] for item in report["files"]} == {
        "gtdb_ar53": "missing", "gtdb_bac120": "missing", "lpsn": "withheld", "ncbi": "missing"
    }
    assert "not distributed" in next(i["reason"] for i in report["files"] if i["key"] == "lpsn").lower()
    target = tmp_path / "data/taxonomy/ncbitaxon_nodes.tsv"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"newer build")
    assert next(i for i in taxonomy.verify(tmp_path, sources)["files"] if i["key"] == "ncbi")["state"] == "drifted"


def test_one_complete_source_is_not_the_full_run_of_record(tmp_path: Path) -> None:
    content = b"a\tb\n"
    digest = hashlib.sha256(content).hexdigest()
    sources = [taxonomy.Source(key, name, len(content), digest, distribution, None, "not distributed")
               for key, name, distribution in [
                   ("gtdb_ar53", "ar53.tsv", "upstream"),
                   ("gtdb_bac120", "bac120.tsv", "upstream"),
                   ("lpsn", "lpsn.csv", "withheld"),
                   ("ncbi", "nodes.tsv", "bundle")]]
    folder = tmp_path / "data/taxonomy"
    folder.mkdir(parents=True)
    (folder / "ar53.tsv").write_bytes(content)
    assert taxonomy.verify(tmp_path, sources)["complete_pinned_sources"] == []
    (folder / "bac120.tsv").write_bytes(content)
    report = taxonomy.verify(tmp_path, sources)
    assert report["complete_pinned_sources"] == ["GTDB"]
    assert report["run_of_record_matches"] is False
    for name in ("lpsn.csv", "nodes.tsv"):
        (folder / name).write_bytes(content)
    assert taxonomy.verify(tmp_path, sources)["run_of_record_matches"] is True


def test_cli_missing_record_returns_failure_and_json(tmp_path: Path, capsys) -> None:
    assert taxonomy.main(["verify", "--root", str(tmp_path)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["run_of_record_matches"] is False


def test_manifest_preserves_four_authorized_pins_and_immutable_urls() -> None:
    sources = taxonomy.load_manifest()
    assert {s.key: s.sha256 for s in sources} == {
        "gtdb_ar53": "6b380c92451ff6679da15255ccdec194951ad4e4911a9591f4ee112545fbb00b",
        "gtdb_bac120": "66dc9cf2270d0c729ef416eb3a2552b92a1b0f54cbfb35b03faf9f2f40fc2dce",
        "lpsn": "9dc2a59562bf89ef8cd02b2c0e65277383bbe91e04da37321e4ef3a1566460d7",
        "ncbi": "af0dcf6a3ec150ea48d00f178ae7a789053506d44a5981120a4e0a771b1b9c93",
    }
    for source in sources:
        if source.distribution == "upstream":
            assert source.url == ("https://data.gtdb.ecogenomic.org/releases/release226/226.0/"
                                  + source.filename + ".gz")
        else:
            assert source.url is None


def ncbi_bundle(tmp_path: Path, monkeypatch, *, variant: str = "valid") -> tuple[Path, bytes, bytes]:
    """Use a real two-file archive and a separate trusted synthetic manifest."""
    nodes = b"id\tname\nNCBITaxon:1\troot\n"
    notice = b"Synthetic NCBI source notice.\n"
    data = json.loads(taxonomy.MANIFEST.read_text())
    ncbi = next(source for source in data["sources"] if source["key"] == "ncbi")
    ncbi.update(size_bytes=len(nodes), sha256=hashlib.sha256(nodes).hexdigest())
    payload = {"ncbitaxon_nodes.tsv": nodes, "SOURCES_AND_LICENSES.txt": notice}
    if variant == "wrong_notice":
        payload["SOURCES_AND_LICENSES.txt"] = b"x" * len(notice)
    elif variant == "wrong_nodes":
        payload["ncbitaxon_nodes.tsv"] = b"x" * len(nodes)
    elif variant == "extra":
        payload["ncbitaxon_edges.tsv"] = b"not distributed"
    elif variant == "missing":
        payload.pop("SOURCES_AND_LICENSES.txt")
    archive = tmp_path / "ncbi.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        for name, content in payload.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(content)
            if variant == "symlink" and name == "SOURCES_AND_LICENSES.txt":
                entry.type = tarfile.SYMTYPE
                entry.linkname = "outside"
                entry.size = 0
            stream.addfile(entry, io.BytesIO(content))
        if variant == "duplicate":
            entry = tarfile.TarInfo("ncbitaxon_nodes.tsv")
            entry.size = len(nodes)
            stream.addfile(entry, io.BytesIO(nodes))
    data["ncbi_bundle"] = {
        "archive_size_bytes": archive.stat().st_size,
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "notice_member": "SOURCES_AND_LICENSES.txt",
        "notice_filename": "NCBI_NOTICE.txt",
        "notice_size_bytes": len(notice),
        "notice_sha256": hashlib.sha256(notice).hexdigest(),
    }
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps(data))
    monkeypatch.setattr(taxonomy, "MANIFEST", manifest)
    return archive, nodes, notice


def test_ncbi_bundle_installs_exact_pinned_nodes_and_notice(tmp_path: Path, monkeypatch) -> None:
    archive, nodes, notice = ncbi_bundle(tmp_path, monkeypatch)
    root = tmp_path / "clone"
    before = archive.read_bytes()
    assert taxonomy.install_ncbi_bundle(archive, root) == {
        "ncbitaxon_nodes.tsv": "installed", "NCBI_NOTICE.txt": "installed"
    }
    folder = root / "data/taxonomy"
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == {
        "ncbitaxon_nodes.tsv": nodes, "NCBI_NOTICE.txt": notice
    }
    times = {path.name: path.stat().st_mtime_ns for path in folder.iterdir()}
    assert taxonomy.install_ncbi_bundle(archive, root) == {
        "ncbitaxon_nodes.tsv": "already matching", "NCBI_NOTICE.txt": "already matching"
    }
    assert {path.name: path.stat().st_mtime_ns for path in folder.iterdir()} == times
    assert archive.read_bytes() == before


@pytest.mark.parametrize("variant", ["wrong_notice", "wrong_nodes", "extra", "missing", "duplicate", "symlink"])
def test_invalid_ncbi_member_contract_creates_no_output(tmp_path: Path, monkeypatch, variant: str) -> None:
    archive, _, _ = ncbi_bundle(tmp_path, monkeypatch, variant=variant)
    root = tmp_path / "clone"
    with pytest.raises(ValueError, match="member|SHA256"):
        taxonomy.install_ncbi_bundle(archive, root)
    assert not root.exists()


@pytest.mark.parametrize("kind", ["changed_archive", "archive_symlink", "destination_notice", "destination_nodes", "notice_symlink"])
def test_ncbi_bundle_refuses_existing_drift_before_installing(tmp_path: Path, monkeypatch, kind: str) -> None:
    archive, _, _ = ncbi_bundle(tmp_path, monkeypatch)
    root = tmp_path / "clone"
    if kind == "changed_archive":
        archive.write_bytes(archive.read_bytes() + b"x")
    elif kind == "archive_symlink":
        link = tmp_path / "link.tar.gz"
        link.symlink_to(archive)
        archive = link
    else:
        folder = root / "data/taxonomy"
        folder.mkdir(parents=True)
        target = folder / ("ncbitaxon_nodes.tsv" if kind == "destination_nodes" else "NCBI_NOTICE.txt")
        if kind == "notice_symlink":
            target.symlink_to(tmp_path / "absent")
        else:
            target.write_bytes(b"retained differing bytes")
    before = {str(path.relative_to(root)): ("link" if path.is_symlink() else path.read_bytes())
              for path in root.rglob("*") if path.is_file() or path.is_symlink()}
    with pytest.raises((ValueError, FileExistsError)):
        taxonomy.install_ncbi_bundle(archive, root)
    after = {str(path.relative_to(root)): ("link" if path.is_symlink() else path.read_bytes())
             for path in root.rglob("*") if path.is_file() or path.is_symlink()}
    assert after == before
    if kind in {"changed_archive", "archive_symlink"}:
        assert not root.exists()


def test_ncbi_bundle_cli_retains_local_file_install_compatibility(tmp_path: Path, monkeypatch, capsys) -> None:
    archive, nodes, _ = ncbi_bundle(tmp_path, monkeypatch)
    root = tmp_path / "clone"
    assert taxonomy.main(["install-ncbi", "--root", str(root), "--bundle", str(archive)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ncbitaxon_nodes.tsv"] == "installed"
    local = tmp_path / "nodes.tsv"
    local.write_bytes(nodes)
    assert taxonomy.main(["install-ncbi", "--root", str(root), "--file", str(local)]) == 0


def test_published_ncbi_bundle_and_notice_are_bound_to_their_reviewed_bytes() -> None:
    root = Path(__file__).resolve().parents[2]
    manifest = json.loads(taxonomy.MANIFEST.read_text())
    bundle = manifest["ncbi_bundle"]
    assert bundle["archive_size_bytes"] == 13263095
    assert bundle["archive_sha256"] == "9fb855fe4edb140f80606cb4dd6ae673670607779d78ee137a512b97ea9136cd"
    notice = (root / "provenance/taxonomy/NCBI_NOTICE.txt").read_bytes()
    assert len(notice) == bundle["notice_size_bytes"]
    assert hashlib.sha256(notice).hexdigest() == bundle["notice_sha256"]
    assert yaml.safe_load((root / "download_taxonomy.yaml").read_text()) == [{
        "url": "gdrive:1LWbOMc0xAsfWaAjK_VAr9VQ8QXQzH72X",
        "local_name": "ncbitaxon-nodes-20260108__sha256-af0dcf6a3ec1.tar.gz",
    }]
