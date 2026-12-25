"""Passive Ubuntu descriptor/member guard regressions for #1457."""
from __future__ import annotations

import copy
import gzip
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile
from typing import Any
from urllib.request import Request

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts/adhoc"
sys.path.insert(0, str(SCRIPTS))
try:
    spec = importlib.util.spec_from_file_location(
        "ubuntu_runtime_base", SCRIPTS / "inspect_ubuntu_runtime_base_20261019.py"
    )
    assert spec is not None and spec.loader is not None
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
finally:
    sys.path.pop(0)


def dump(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True).encode()


def fixture_chain() -> tuple[bytes, bytes, bytes, str]:
    layer_sha = "1" * 64
    config = dump({"architecture": "arm64", "os": "linux",
                   "rootfs": {"type": "layers", "diff_ids": ["sha256:" + "2" * 64]}})
    manifest = dump({
        "schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
        "config": {"digest": "sha256:" + audit.sha(config), "size": len(config)},
        "layers": [{"digest": "sha256:" + layer_sha, "size": 123,
                    "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip"}],
    })
    index = dump({
        "schemaVersion": 2, "mediaType": "application/vnd.oci.image.index.v1+json",
        "manifests": [{"digest": "sha256:" + audit.sha(manifest), "size": len(manifest),
                       "platform": {"architecture": "arm64", "os": "linux", "variant": "v8"}}],
    })
    return index, manifest, config, layer_sha


def test_exact_digest_platform_and_single_layer_chain() -> None:
    """Do not select by a mutable tag, descriptor label alone, or partial layer set."""
    index, manifest, config, layer = fixture_chain()
    assert audit.chain(index, manifest, config, audit.sha(index), layer)["diff_id"] == "2" * 64
    with pytest.raises(ValueError):
        audit.chain(index, manifest + b" ", config, audit.sha(index), layer)
    for mutation in ("duplicate", "platform", "layers", "config"):
        i, m, c = json.loads(index), json.loads(manifest), json.loads(config)
        if mutation == "duplicate":
            i["manifests"].append(copy.deepcopy(i["manifests"][0]))
        elif mutation == "platform":
            i["manifests"][0]["platform"]["architecture"] = "amd64"
        elif mutation == "layers":
            m["layers"].append(copy.deepcopy(m["layers"][0]))
        else:
            c["architecture"] = "amd64"
        cr = dump(c)
        m["config"] = {"digest": "sha256:" + audit.sha(cr), "size": len(cr)}
        mr = dump(m)
        for row in i["manifests"]:
            row.update({"digest": "sha256:" + audit.sha(mr), "size": len(mr)})
        ir = dump(i)
        with pytest.raises(ValueError):
            audit.chain(ir, mr, cr, audit.sha(ir), layer)


def tar_fixture(extra: str | None = None) -> tuple[bytes, bytes]:
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        regular = tarfile.TarInfo("usr/lib/libgcc_s.so.1")
        regular.size = 6
        archive.addfile(regular, io.BytesIO(b"native"))
        link = tarfile.TarInfo("lib")
        link.type, link.linkname = tarfile.SYMTYPE, "usr/lib"
        archive.addfile(link)
        if extra:
            bad = tarfile.TarInfo(extra)
            bad.size = 1
            archive.addfile(bad, io.BytesIO(b"x"))
    plain = stream.getvalue()
    return gzip.compress(plain, mtime=0), plain


def test_layer_digest_diffid_links_duplicates_and_whiteouts() -> None:
    """Resolve links only in the archive and reject incomplete-overlay interpretations."""
    raw, plain = tar_fixture()
    records = audit.layer_members(raw, audit.sha(raw), audit.sha(plain), ["lib/libgcc_s.so.1"])
    assert records["lib/libgcc_s.so.1"]["data"] == b"native"
    assert records["lib/libgcc_s.so.1"]["resolved_member"] == "usr/lib/libgcc_s.so.1"
    with pytest.raises(ValueError):
        audit.layer_members(raw, audit.sha(raw), "0" * 64, ["lib/libgcc_s.so.1"])
    for extra in ("usr/lib/libgcc_s.so.1", "usr/lib/.wh.libgcc_s.so.1", "../escape"):
        bad, unpacked = tar_fixture(extra)
        with pytest.raises(ValueError):
            audit.layer_members(bad, audit.sha(bad), audit.sha(unpacked), ["lib/libgcc_s.so.1"])


def test_redirect_drops_bearer_and_refuses_cleartext() -> None:
    """A registry blob redirect must never receive the registry's bearer token."""
    request = Request("https://registry-1.docker.io/v2/library/ubuntu/blobs/sha256:abc",
                      headers={"Authorization": "Bearer unit-test-token", "Accept": "x"})
    handler = audit.RegistryRedirect()
    redirected = handler.redirect_request(
        request, None, 307, "temporary", {}, "https://production.cloudflare.docker.com/blob"
    )
    assert redirected.get_header("Authorization") is None
    assert redirected.get_header("Accept") == "x"
    with pytest.raises(ValueError):
        handler.redirect_request(request, None, 307, "temporary", {}, "http://example.com/blob")


def test_retained_packet_requires_reviewed_pin_and_exact_inventory(tmp_path: Path) -> None:
    """A self-consistent changed payload/receipt cannot replace the separately reviewed identity."""
    packet = tmp_path / "packet"
    packet.mkdir()
    payload = b"full notice\n"
    (packet / "notice.txt").write_bytes(payload)
    helper_file = audit.__file__
    assert helper_file is not None
    receipt = {
        "helper_sha256": audit.sha(Path(helper_file).read_bytes()),
        "candidate_executed": False, "legal_clearance": False, "utility_sha256": {},
        "materials": {"notice.txt": {"sha256": audit.sha(payload), "bytes": len(payload)}},
    }
    raw = dump(receipt)
    (packet / "receipt.json").write_bytes(raw)
    pin = audit.sha(raw)
    assert audit.verify_packet(packet, pin)["layer_bytes_rechecked"] is False
    (packet / "unexpected.txt").write_bytes(b"extra")
    with pytest.raises(ValueError):
        audit.verify_packet(packet, pin)
    (packet / "unexpected.txt").unlink()
    (packet / "notice.txt").write_bytes(b"altered")
    receipt["materials"]["notice.txt"] = {"sha256": audit.sha(b"altered"), "bytes": 7}
    (packet / "receipt.json").write_bytes(dump(receipt))
    with pytest.raises(ValueError):
        audit.verify_packet(packet, pin)


def test_base_package_identity_cannot_become_final_runtime_identity() -> None:
    """Two exact package records and notice matches still leave historical native equality open."""
    native = b"\x7fELF\x02\x01" + b"\0" * 12 + (183).to_bytes(2, "little")
    notice = b"complete package notice\n"
    selected: dict[str, Any] = {
        "var/lib/dpkg/status": {
            "data": "\n\n".join(
                f"Package: {p}\nVersion: {audit.VERSION}\nArchitecture: arm64\n"
                "Status: install ok installed\nSource: gcc-14"
                for p in audit.PACKAGES
            ).encode()
        }
    }
    old_notices = []
    for package in audit.PACKAGES:
        path = audit.NATIVES[package]
        selected[path] = {"data": native, "resolved_member": path, "sha256": audit.sha(native)}
        selected[f"usr/share/doc/{package}/copyright"] = {
            "data": notice, "resolved_member": "usr/share/doc/gcc-14-base/copyright",
            "sha256": audit.sha(notice),
        }
        selected[f"var/lib/dpkg/info/{package}:arm64.md5sums"] = {
            "data": (audit.hashlib.md5(native).hexdigest() + "  " + path + "\n").encode()
        }
        selected[f"var/lib/dpkg/info/{package}:arm64.list"] = {"data": ("/" + path + "\n").encode()}
        old_notices.append({"package": package, "version": audit.VERSION, "sha256": audit.sha(notice)})
    old = {
        "linux/aarch64/runtime-system-license-manifest.json": dump(old_notices),
        "linux/aarch64/runtime-system-packages.txt": "".join(
            f"{p}:arm64\t{audit.VERSION}\n" for p in audit.PACKAGES
        ).encode(),
    }
    rows, materials = audit.package_report(selected, old)
    assert len(rows) == 2 and len(materials) == 8
    assert all(row["comparisons"]["final_tested_runtime_native_bytes"] == "unverified" for row in rows)
    assert all(row["comparisons"]["unmodified_upstream_gcc_source"] == "not-established" for row in rows)
    changed = copy.deepcopy(selected)
    changed["var/lib/dpkg/status"]["data"] = changed["var/lib/dpkg/status"]["data"].replace(
        b"Architecture: arm64", b"Architecture: amd64"
    )
    with pytest.raises(ValueError):
        audit.package_report(changed, old)
    changed = copy.deepcopy(selected)
    changed[audit.NATIVES["libgcc-s1"]]["data"] += b"changed"
    with pytest.raises(ValueError):
        audit.package_report(changed, old)


def test_existing_or_symlink_output_refused_before_evidence_read(tmp_path: Path) -> None:
    """Never overwrite a scratch result or traverse its parent symlink."""
    output = tmp_path / "existing"
    output.mkdir()
    marker = output / "preserve.txt"
    marker.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        audit.run(output, tmp_path / "absent-evidence", None, True)
    assert marker.read_bytes() == b"keep"
    alias = tmp_path / "alias"
    alias.symlink_to(output, target_is_directory=True)
    with pytest.raises(ValueError):
        audit.run(alias / "new", tmp_path / "absent-evidence", None, True)


def test_committed_base_packet_is_bound_and_stays_historically_limited() -> None:
    """CI checks retained public metadata/notices; no layer or final runtime is executed."""
    packet = SCRIPTS.parents[1] / "provenance/license_audit/20261019/ubuntu-runtime-base-lineage/packet"
    receipt_sha = "4186ec204c7b58b7edd0bb7ff1243bef1c803743a70abe87d8754c1b1e318f78"
    assert audit.verify_packet(packet, receipt_sha)["layer_bytes_rechecked"] is False
    record = json.loads((packet / "receipt.json").read_bytes())
    chain = audit.chain(
        (packet / "registry/index.json").read_bytes(),
        (packet / "registry/arm64-manifest.json").read_bytes(),
        (packet / "registry/config.json").read_bytes(),
        audit.INDEX, audit.LAYER,
    )
    assert chain == record["chain"]
    assert chain["diff_id"] == audit.DIFF_ID
    assert {row["package"] for row in record["packages"]} == set(audit.PACKAGES)
    assert all(row["version"] == audit.VERSION for row in record["packages"])
    assert all(row["comparisons"]["final_tested_runtime_native_bytes"] == "unverified"
               for row in record["packages"])
    assert all(row["comparisons"]["unmodified_upstream_gcc_source"] == "not-established"
               for row in record["packages"])
    assert record["legal_clearance"] is False
    assert record["candidate_executed"] is False
    acquisition = packet / "registry/original-acquisition.json"
    assert audit.sha(acquisition.read_bytes()) == record["original_acquisition"]["sha256"]
    assert all(path.stat().st_size < 1024 * 1024 for path in packet.rglob("*") if path.is_file())


def test_historical_records_are_retained_exactly_and_tampering_refused(tmp_path: Path) -> None:
    """The portable packet must include the four previously private evidence records."""
    canonical = SCRIPTS.parents[1] / "provenance/license_audit/20261019/ubuntu-runtime-base-lineage/packet"
    for name, expected in audit.SOURCES.items():
        assert audit.sha((canonical / "historical-records" / name).read_bytes()) == expected
    record = json.loads((canonical / "receipt.json").read_bytes())
    assert {row["packet_path"] for row in record["retained_original_records"]} == {
        "historical-records/" + name for name in audit.SOURCES
    }
    copied = tmp_path / "packet"
    shutil.copytree(canonical, copied)
    receipt_sha = audit.sha((copied / "receipt.json").read_bytes())
    name = "historical-records/linux/aarch64/runtime-system-packages.txt"
    (copied / name).write_bytes((copied / name).read_bytes() + b"altered\n")
    with pytest.raises(ValueError):
        audit.verify_packet(copied, receipt_sha)
