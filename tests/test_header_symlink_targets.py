"""Archive-only Debian link resolution and retained target-byte integrity for #1457."""

from __future__ import annotations

import copy
import gzip
import hashlib
import importlib.util
import io
import json
import sys
import tarfile
from collections import UserDict
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).parents[1]
HELPER = ROOT / "scripts/adhoc/review_header_symlink_targets_20261019.py"
PACKET = ROOT / "provenance/license_audit/20261019/header-symlink-targets"
EXPECTED_HASHES = {
    "bitsperlong.h": "84fc9dd6bb62530cda94516a8cc023483dcfc29ba55566c0a551b98159da400e",
    "errno.h": "4ee384515a4325315992e61dd957f0fa91f3858fe7c079de59f56edded51de86",
    "hwcap.h": "30bf5e8db4af18d4f8bda6032ff767378423e6fa79cae8ed2dbacb6143c86638",
    "posix_types.h": "ef6ce264aa33309c5b69ad09c2bd293c9bb79a6fc2c3cd22f34dbbd8f5acfb1f",
    "sigcontext.h": "12fc70741a549e2763bd25e24b570063db360d07c275ba6190ed592249b2796d",
    "sve_context.h": "ee682f949d8280869a987cce776c5ef11dad366755eed9e35d018d830b7988b1",
    "types.h": "b6bdcd528bce555b2ecb58e8a1624e3e13e09312c31318023c4e86b957e2b01f",
}


@pytest.fixture
def helper(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(HELPER.parent))
    spec = importlib.util.spec_from_file_location("review_header_symlink_targets", HELPER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def member(name: str, target: str | None = None, hardlink: bool = False) -> tarfile.TarInfo:
    result = tarfile.TarInfo(name)
    if target is not None:
        result.type = tarfile.LNKTYPE if hardlink else tarfile.SYMTYPE
        result.linkname = target
    return result


@pytest.mark.parametrize("target", ["../lib/second.h", "/usr/lib/second.h"])
def test_symlink_chains_resolve_only_from_archive_members(helper: ModuleType, target: str) -> None:
    members = {
        "usr/include/first.h": member("usr/include/first.h", target),
        "usr/lib/second.h": member("usr/lib/second.h", "target.h"),
        "usr/lib/target.h": member("usr/lib/target.h"),
    }
    resolved, chain = helper.resolve(members, "usr/include/first.h")
    assert resolved == "usr/lib/target.h"
    assert [row["member"] for row in chain] == ["usr/include/first.h", "usr/lib/second.h"]


def test_hardlink_is_relative_to_archive_root(helper: ModuleType) -> None:
    members = {
        "usr/include/first.h": member("usr/include/first.h", "usr/lib/target.h", hardlink=True),
        "usr/lib/target.h": member("usr/lib/target.h"),
    }
    resolved, chain = helper.resolve(members, "usr/include/first.h")
    assert resolved == "usr/lib/target.h"
    assert chain[0]["kind"] == "hardlink"


def test_linked_directory_preserves_remaining_path(helper: ModuleType) -> None:
    members = {
        "usr/include": member("usr/include", "lib"),
        "usr/lib/asm/target.h": member("usr/lib/asm/target.h"),
    }
    assert helper.resolve(members, "usr/include/asm/target.h")[0] == "usr/lib/asm/target.h"


def test_parent_component_is_processed_after_interior_symlink(helper: ModuleType) -> None:
    members = {
        "usr/start.h": member("usr/start.h", "alias/../target.h"),
        "usr/alias": member("usr/alias", "lib/nested"),
        "usr/lib/target.h": member("usr/lib/target.h"),
        "usr/target.h": member("usr/target.h"),
    }
    assert helper.resolve(members, "usr/start.h")[0] == "usr/lib/target.h"


def test_expanding_link_cycle_refuses_without_unbounded_growth(helper: ModuleType) -> None:
    class BoundedInventory(UserDict[str, tarfile.TarInfo]):
        reads = 0

        def __getitem__(self, key: str) -> tarfile.TarInfo:
            self.reads += 1
            if self.reads > 20:
                raise RuntimeError("test stopped nonterminating resolver")
            return super().__getitem__(key)

    members = BoundedInventory({"loop": member("loop", "loop/subdir")})
    with pytest.raises(ValueError, match="cycle"):
        helper.resolve(members, "loop/target.h")


@pytest.mark.parametrize("target", ["../../../escape.h", "../../../../escape.h", "..\\outside.h"])
def test_unsafe_target_refuses(helper: ModuleType, target: str) -> None:
    with pytest.raises(ValueError, match="escapes|unsafe"):
        helper.resolve({"usr/include/start.h": member("usr/include/start.h", target)}, "usr/include/start.h")


def test_link_cycle_refuses(helper: ModuleType) -> None:
    members = {"a.h": member("a.h", "b.h"), "b.h": member("b.h", "a.h")}
    with pytest.raises(ValueError, match="cycle"):
        helper.resolve(members, "a.h")


def test_missing_archive_target_does_not_fall_back_to_real_host_file(
    helper: ModuleType, tmp_path: Path,
) -> None:
    host = tmp_path / "host.h"
    host.write_bytes(b"not an archive member")
    with pytest.raises(ValueError, match="not an archive regular member"):
        helper.resolve({"start.h": member("start.h", str(host))}, "start.h")
    assert host.read_bytes() == b"not an archive member"


def test_directory_target_is_not_classified_as_header_bytes(helper: ModuleType) -> None:
    directory = member("target")
    directory.type = tarfile.DIRTYPE
    with pytest.raises(ValueError, match="not an archive regular member"):
        helper.resolve({"start.h": member("start.h", "target"), "target": directory}, "start.h")


def test_committed_target_bytes_and_receipt_remain_bound(helper: ModuleType) -> None:
    record = json.loads((PACKET / "review.json").read_text())
    assert record["helper_sha256"] == hashlib.sha256(HELPER.read_bytes()).hexdigest()
    assert record["inputs"]["deb_sha256"] == helper.PACKAGE_SHA
    receipt = ROOT / "provenance/license_audit/20261019/debian-headers/linux-libc-dev/receipt.json"
    assert record["inputs"]["receipt_sha256"] == hashlib.sha256(receipt.read_bytes()).hexdigest()
    receipt_headers = {row["path"]: row for row in json.loads(receipt.read_text())["matched_external_headers"]}
    crosswalk = ROOT / "provenance/license_audit/20261019/header-crosswalk/crosswalk.json.gz"
    assert record["inputs"]["crosswalk_sha256"] == hashlib.sha256(crosswalk.read_bytes()).hexdigest()
    assert record["binary_package"] == "linux-libc-dev"
    assert record["binary_version"] == "6.12.111-1"
    assert record["declared_source"] == ["linux", "6.12.111-1"]
    assert record["architecture"] == "all"
    assert record["resolved_count"] == len(record["results"]) == 7
    assert record["canary"] is False
    assert record["archive_resolution_only"] is True
    assert record["host_filesystem_link_following"] is False
    assert {item.name for item in (PACKET / "targets").iterdir()} == set(EXPECTED_HASHES)
    assert {row["path"] for row in record["results"]} == helper.EXPECTED
    for row in record["results"]:
        assert row["consumers"] == receipt_headers[row["path"]]["consumers"]
        name = Path(row["path"]).name
        target = "usr/lib/linux/uapi/arm64/asm/" + name
        assert row["target_member"] == target
        assert row["chain"] == [{"member": row["path"].lstrip("/"), "kind": "symlink",
                                  "target": "../../../lib/linux/uapi/arm64/asm/" + name,
                                  "resolved": target}]
        assert row["saved_as"] == "targets/" + name
        path = PACKET / row["saved_as"]
        assert not path.is_symlink()
        content = path.read_bytes()
        assert len(content) == row["bytes"]
        assert hashlib.sha256(content).hexdigest() == row["target_sha256"] == EXPECTED_HASHES[name]
        assert row["historical_installed_byte_equality"] == "unverified"
        assert row["final_machine_code_survival"] == "unverified"


def test_include_wrappers_remain_literal_without_invented_file_notices() -> None:
    for name in ("errno.h", "types.h"):
        assert (PACKET / "targets" / name).read_bytes() == f"#include <asm-generic/{name}>\n".encode()


@pytest.mark.parametrize("mutation", ["consumer", "receipt"])
def test_crosswalk_consumer_cannot_replace_pinned_receipt_attribution(
    helper: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str,
) -> None:
    def tar_payload(rows: list[tuple[tarfile.TarInfo, bytes]]) -> bytes:
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:xz") as archive:
            for info, content in rows:
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
        return buffer.getvalue()

    headers = []
    data_rows = []
    for path in sorted(helper.EXPECTED):
        name = Path(path).name
        target = "../../../lib/linux/uapi/arm64/asm/" + name
        headers.append({"path": path, "link_target": target, "consumers": ["scipy"],
                        "debian_package": "linux-libc-dev", "status": "package-symlink-unresolved"})
        data_rows += [(member(path.lstrip("/"), target), b""),
                      (member("usr/lib/linux/uapi/arm64/asm/" + name), b"header bytes")]
    control = b"Package: linux-libc-dev\nVersion: 6.12.111-1\nArchitecture: all\nSource: linux\n"
    package = bytearray(b"!<arch>\n")
    for name, data in (("control.tar.xz", tar_payload([(member("control"), control)])),
                       ("data.tar.xz", tar_payload(data_rows))):
        package.extend(f"{name + '/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode())
        package.extend(data)
        if len(data) % 2:
            package.extend(b"\n")
    package_path = tmp_path / "fixture.deb"
    package_path.write_bytes(package)
    digest = hashlib.sha256(package).hexdigest()
    monkeypatch.setattr(helper, "PACKAGE_SHA", digest)
    receipt = {"binary": {"file": package_path.name, "sha256": digest, "bytes": len(package)},
               "matched_external_headers": copy.deepcopy(headers)}
    monkeypatch.setattr(helper, "RECEIPT_SHA", hashlib.sha256(json.dumps(receipt).encode()).hexdigest())
    headers[0]["consumers"] = ["invented-consumer"]
    if mutation == "receipt":
        receipt["matched_external_headers"] = copy.deepcopy(headers)
    crosswalk_path = tmp_path / "crosswalk.json.gz"
    crosswalk_path.write_bytes(gzip.compress(json.dumps({"headers": headers}).encode()))
    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(receipt))
    output = tmp_path / "output"
    monkeypatch.setattr(sys, "argv", [str(HELPER), "--crosswalk", str(crosswalk_path),
                                     "--receipt", str(receipt_path), "--deb", str(package_path),
                                     "--output", str(output)])
    with pytest.raises(ValueError, match="consumer|receipt identity"):
        helper.main()
    assert not output.exists()
