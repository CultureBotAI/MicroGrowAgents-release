"""Independently probe bounded Ubuntu inspection for #1457; 2026-10-19.

Inputs: reviewed producer/packet, synthetic OCI/tar data and copied packet files.
Outputs: review receipt and mutation copies in new owned repository scratch.
No registry traffic, container loading or retained native-code execution.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile
from typing import Any, Callable
from urllib.request import Request

HELPER_SHA = "5b88590829cbe79c4b5eb44f7ea42bdd5359253ad032bdb90b94ace7f51132a9"
RECEIPT_SHA = "4186ec204c7b58b7edd0bb7ff1243bef1c803743a70abe87d8754c1b1e318f78"


def sha(raw: bytes) -> str:
    """Hash exact bytes."""
    return hashlib.sha256(raw).hexdigest()


def load(path: Path) -> Any:
    """Import only the pinned ordinary development inspector."""
    if sha(path.read_bytes()) != HELPER_SHA:
        raise ValueError("reviewed producer hash differs")
    spec = importlib.util.spec_from_file_location("reviewed_ubuntu_inspector", path)
    if spec is None or spec.loader is None:
        raise ValueError("cannot load producer")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


def inventory(root: Path) -> dict[str, str]:
    """Include every regular packet file, without gitignore filtering."""
    return {p.relative_to(root).as_posix(): sha(p.read_bytes())
            for p in sorted(root.rglob("*")) if p.is_file()}


def archive_case(case: str) -> tuple[bytes, bytes, list[str]]:
    """Construct real tar headers with duplicate, overlay and link edge cases."""
    stream = io.BytesIO()
    selected = ["alias"]
    with tarfile.open(fileobj=stream, mode="w") as archive:
        member = tarfile.TarInfo("usr/lib/member")
        member.size = 6
        archive.addfile(member, io.BytesIO(b"sample"))
        alias = tarfile.TarInfo("alias")
        alias.type = tarfile.SYMTYPE
        alias.linkname = "usr/lib/member"
        if case == "link-escape":
            alias.linkname = "../../outside"
        elif case == "link-cycle":
            alias.linkname = "alias"
        elif case == "link-growth-cycle":
            alias.linkname = "alias/next"
        elif case == "hardlink":
            alias.type = tarfile.LNKTYPE
        archive.addfile(alias)
        if case in ("normalized-duplicate", "whiteout", "opaque-whiteout", "absolute", "traversal"):
            name = {
                "normalized-duplicate": "./usr/lib/member",
                "whiteout": "usr/lib/.wh.member",
                "opaque-whiteout": "usr/lib/.wh..wh..opq",
                "absolute": "/outside",
                "traversal": "../outside",
            }[case]
            extra = tarfile.TarInfo(name)
            extra.size = 1
            archive.addfile(extra, io.BytesIO(b"x"))
        if case == "duplicate-selection":
            selected.append("alias")
    plain = stream.getvalue()
    return gzip.compress(plain, mtime=0), plain, selected


def main() -> None:
    """Verify the control, test refusal cases and recheck original byte identities."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    output = args.output.absolute()
    if not output.is_relative_to(repo / "tmp") or ".." in output.parts:
        raise ValueError("review output must be canonical owned scratch")
    if any(p.is_symlink() for p in (output, *output.parents)):
        raise ValueError("review output symlink refused")
    output.mkdir(parents=True, exist_ok=False)
    helper = repo / "scripts/adhoc/inspect_ubuntu_runtime_base_20261019.py"
    packet = repo / "provenance/license_audit/20261019/ubuntu-runtime-base-lineage/packet"
    before = inventory(packet)
    module = load(helper)
    assert before["receipt.json"] == RECEIPT_SHA
    control = module.verify_packet(packet, RECEIPT_SHA)
    results: list[dict[str, str]] = []

    def refuses(name: str, action: Callable[[], Any]) -> None:
        try:
            action()
        except (ValueError, OSError, KeyError, TypeError) as error:
            results.append({"case": name, "status": "refused", "exception": type(error).__name__})
        else:
            raise AssertionError("mutation accepted: " + name)

    for case in ("link-escape", "link-cycle", "link-growth-cycle", "normalized-duplicate",
                 "whiteout", "opaque-whiteout", "absolute", "traversal", "duplicate-selection"):
        compressed, plain, names = archive_case(case)
        refuses(case, lambda: module.layer_members(compressed, sha(compressed), sha(plain), names))
    compressed, plain, names = archive_case("hardlink")
    assert module.layer_members(compressed, sha(compressed), sha(plain), names)["alias"]["data"] == b"sample"
    refuses("compressed-mismatch", lambda: module.layer_members(compressed, "0" * 64, sha(plain), names))
    refuses("diff-id-mismatch", lambda: module.layer_members(compressed, sha(compressed), "0" * 64, names))
    for case in ("receipt-link", "notice-link", "missing", "extra", "truncated", "coordinated"):
        target = output / case
        shutil.copytree(packet, target)
        material = target / ("receipt.json" if case == "receipt-link" else "notices/libgcc-s1-copyright.txt")
        if case in ("receipt-link", "notice-link"):
            equivalent = output / (case + "-equivalent")
            equivalent.write_bytes(material.read_bytes())
            material.unlink()
            material.symlink_to(equivalent)
        elif case == "missing":
            material.unlink()
        elif case == "extra":
            (target / ".unlisted").write_bytes(b"extra")
        elif case == "truncated":
            material.write_bytes(material.read_bytes()[:-1])
        else:
            material.write_bytes(b"replacement")
            receipt = json.loads((target / "receipt.json").read_bytes())
            receipt["materials"][material.relative_to(target).as_posix()] = {
                "bytes": material.stat().st_size, "sha256": sha(material.read_bytes()),
            }
            (target / "receipt.json").write_bytes(module.encoded(receipt))
        refuses(case, lambda: module.verify_packet(target, RECEIPT_SHA))
    request = Request("https://registry-1.docker.io/v2/library/ubuntu/blobs/sha256:sample",
                      headers={"Authorization": "Bearer synthetic-review-marker", "Accept": "sample"})
    redirect = module.RegistryRedirect()
    cross = redirect.redirect_request(request, None, 307, "temporary", {}, "https://cdn.example/blob?secret=sample")
    assert cross.get_header("Authorization") is None and cross.get_header("Accept") == "sample"
    same = redirect.redirect_request(request, None, 307, "temporary", {}, "https://registry-1.docker.io/next")
    assert same.get_header("Authorization") == "Bearer synthetic-review-marker"
    for url in ("http://cdn.example/blob", "https://user:password@cdn.example/blob"):
        refuses("unsafe-redirect", lambda: redirect.redirect_request(request, None, 307, "temporary", {}, url))
    assert module.portable_url("https://user:password@cdn.example/blob?secret=sample#fragment") == "https://cdn.example/blob"
    refuses("duplicate-json", lambda: module.parsed(b'{"x":1,"x":2}'))
    if inventory(packet) != before or sha(helper.read_bytes()) != HELPER_SHA:
        raise ValueError("reviewed bytes changed")
    result = {
        "issue": 1457, "helper_sha256": HELPER_SHA, "reviewed_receipt_sha256": RECEIPT_SHA,
        "baseline": control, "cases": results, "original_packet_hashes": before,
        "original_packet_unchanged": True, "hardlink_control": "passed",
        "cross_host_bearer_removed": True, "same_host_bearer_preserved": True,
        "portable_url_excludes_credentials_query_fragment": True,
        "network_used": False, "candidate_executed": False,
        "limits": "Synthetic structural checks and pinned packet integrity, not historical source or final-runtime proof.",
    }
    (output / "review.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"refused": len(results), "original_packet_unchanged": True}))


if __name__ == "__main__":
    main()
