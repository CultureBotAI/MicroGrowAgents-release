"""Fail-closed Debian archive and source-identity checks for #1457 and #1463."""
import importlib.util
import io
import json
from pathlib import Path
import tarfile

import pytest


def helper():
    path = Path(__file__).resolve().parents[1] / "scripts/adhoc/recover_debian_header_records_20261019.py"
    spec = importlib.util.spec_from_file_location("debian_header_recovery", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ar_bytes(members):
    data = b"!<arch>\n"
    for name, payload in members:
        data += f"{name + '/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(payload):<10}`\n".encode()
        data += payload + (b"\n" if len(payload) % 2 else b"")
    return data


def test_ar_reader_requires_complete_unambiguous_members():
    audit = helper()
    valid = ar_bytes([("debian-binary", b"2.0\n"), ("control.tar.xz", b"control")])
    assert audit.ar_members(valid)["control.tar.xz"] == b"control"
    with pytest.raises(ValueError, match="truncated"):
        audit.ar_members(valid[:-2])
    with pytest.raises(ValueError, match="duplicate"):
        audit.ar_members(ar_bytes([("x", b"a"), ("x", b"b")]))


def test_package_identity_does_not_accept_other_version_or_architecture():
    audit = helper()
    fields = {"Package": "libclang-common-19-dev", "Version": "1:19.1.7-3+b1", "Architecture": "arm64", "Source": "llvm-toolchain-19 (1:19.1.7-3)"}
    assert audit.check_identity(fields, "libclang-common-19-dev", "1:19.1.7-3+b1", "arm64") == ("llvm-toolchain-19", "1:19.1.7-3")
    with pytest.raises(ValueError, match="identity"):
        audit.check_identity(fields, "libclang-common-19-dev", "1:19.1.7-3", "arm64")
    with pytest.raises(ValueError, match="identity"):
        audit.check_identity(fields, "libclang-common-19-dev", "1:19.1.7-3+b1", "amd64")


def test_binary_selection_rejects_duplicate_or_missing_architecture():
    audit = helper()
    entry = {"architecture": "arm64", "hash": "a" * 40}
    assert audit.select_binary({"result": [entry]}, "arm64") == "a" * 40
    with pytest.raises(ValueError, match="one binary"):
        audit.select_binary({"result": [entry, entry]}, "arm64")
    with pytest.raises(ValueError, match="one binary"):
        audit.select_binary({"result": []}, "arm64")


def test_tar_paths_cannot_escape_or_hide_duplicates():
    audit = helper()
    assert audit.safe_member("./usr/include/stdio.h") == "usr/include/stdio.h"
    with pytest.raises(ValueError, match="unsafe"):
        audit.safe_member("usr/../../private")
    with pytest.raises(ValueError, match="unsafe"):
        audit.safe_member("/usr/include/stdio.h")


def source_fixture():
    audit = helper()
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:xz") as archive:
        payload = b"Source-specific licence notice\n"
        member = tarfile.TarInfo("debian/copyright")
        member.size = len(payload)
        archive.addfile(member, io.BytesIO(payload))
    archive_data = output.getvalue()
    name = "glibc_2.41-12+deb13u4.debian.tar.xz"
    original = "glibc_2.41.orig.tar.xz"
    dsc = (f"Format: 3.0 (quilt)\nSource: glibc\nVersion: 2.41-12+deb13u4\n"
           f"Checksums-Sha256:\n {'1' * 64} 99 {original}\n {audit.sha(archive_data)} {len(archive_data)} {name}\n").encode()
    records = [{"name": "glibc_2.41-12+deb13u4.dsc", "bytes": len(dsc), "snapshot_sha1": "a" * 40},
               {"name": name, "bytes": len(archive_data), "snapshot_sha1": "b" * 40},
               {"name": original, "bytes": 99, "snapshot_sha1": "c" * 40}]
    return audit, dsc, archive_data, records


@pytest.mark.parametrize("mutation", ["empty", "duplicate", "wrong-name", "no-patch", "no-original", "wrong-original"])
def test_source_selection_requires_exact_unique_source_descriptor_and_patch(mutation):
    audit, _, _, records = source_fixture()
    if mutation == "empty":
        records = []
    elif mutation == "duplicate":
        records.append(records[1])
    elif mutation == "wrong-name":
        records[0]["name"] = "unrelated_9.9.dsc"
    elif mutation == "no-patch":
        records.pop(1)
    elif mutation == "no-original":
        records.pop(2)
    else:
        records[2]["name"] = "unrelated_9.9.orig.tar.xz"
    with pytest.raises(ValueError, match="source"):
        audit.select_sources(records, "glibc", "2.41-12+deb13u4")


@pytest.mark.parametrize("mutation", ["source", "version", "duplicate-checksum", "empty-checksum"])
def test_dsc_requires_source_version_and_unique_sha256_entries(mutation):
    audit, dsc, _, _ = source_fixture()
    if mutation == "source":
        dsc = dsc.replace(b"Source: glibc", b"Source: unrelated")
    elif mutation == "version":
        dsc = dsc.replace(b"Version: 2.41-12+deb13u4", b"Version: 9.9")
    elif mutation == "duplicate-checksum":
        dsc += dsc.splitlines(keepends=True)[-1]
    else:
        dsc = dsc.split(b"Checksums-Sha256:")[0] + b"Checksums-Sha256:\n"
    with pytest.raises(ValueError, match="DSC"):
        audit.verify_dsc(dsc, "glibc", "2.41-12+deb13u4")


def test_verified_source_notice_requires_archive_binding_and_actual_notice():
    audit, dsc, payload, records = source_fixture()
    descriptor, patch = audit.select_sources(records, "glibc", "2.41-12+deb13u4")
    checksums = audit.verify_dsc(dsc, "glibc", "2.41-12+deb13u4")
    audit.bind_source_files(records, descriptor["name"], checksums)
    assert audit.verify_source_payload(payload, patch["name"], checksums)["debian/copyright"]
    with pytest.raises(ValueError, match="SHA256"):
        audit.verify_source_payload(payload + b"drift", patch["name"], checksums)
    records[-1]["bytes"] += 1
    with pytest.raises(ValueError, match="DSC"):
        audit.bind_source_files(records, descriptor["name"], checksums)
    no_notice = io.BytesIO()
    with tarfile.open(fileobj=no_notice, mode="w:xz"):
        pass
    checksums[patch["name"]] = {"sha256": audit.sha(no_notice.getvalue()), "bytes": len(no_notice.getvalue())}
    with pytest.raises(ValueError, match="copyright"):
        audit.verify_source_payload(no_notice.getvalue(), patch["name"], checksums)


@pytest.mark.parametrize("filename", ["../../escaped-file.txt", "/absolute", "sub/file", "sub\\file", ".", ".."])
def test_download_filename_cannot_escape_before_network_or_write(tmp_path, monkeypatch, filename):
    audit = helper()
    def unexpected_network(*args, **kwargs):
        pytest.fail("unsafe metadata filename reached network access")
    monkeypatch.setattr(audit, "urlopen", unexpected_network)
    with pytest.raises(ValueError, match="filename"):
        audit.Downloads(tmp_path).fetch("https://snapshot.debian.org/file/unread", filename)
    assert list(tmp_path.iterdir()) == []


def test_offline_recovery_rehashes_cache_and_never_falls_back_to_network(tmp_path, monkeypatch):
    audit = helper()
    cache = tmp_path / "cache"
    (cache / "downloads").mkdir(parents=True)
    payload = b"retained source metadata"
    cached = cache / "downloads" / "source.json"
    cached.write_bytes(payload)
    url = "https://snapshot.debian.org/mr/fixture"
    receipt = {"downloads": [{"url": url, "resolved_url": url, "file": "downloads/source.json",
                              "bytes": len(payload), "sha256": audit.sha(payload)}]}
    (cache / "receipt.json").write_text(json.dumps(receipt))
    def unexpected_network(*args, **kwargs):
        pytest.fail("offline recovery reached network access")
    monkeypatch.setattr(audit, "urlopen", unexpected_network)
    downloads = audit.Downloads(tmp_path / "replay", cache)
    assert downloads.fetch(url, "source.json") == payload
    assert downloads.receipts[0]["acquisition"] == "verified-offline-copy"
    with pytest.raises(ValueError, match="network fallback forbidden"):
        downloads.fetch(url + "-missing", "missing.json")
    cached.write_bytes(payload + b"tampered")
    with pytest.raises(ValueError, match="checksum/size"):
        downloads.fetch(url, "source-again.json")
    assert not (tmp_path / "replay/downloads/source-again.json").exists()
