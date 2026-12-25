"""Independently probe #1462 notice-association refusal boundaries; 2026-10-19.

Inputs: the reviewed producer and canonical packet, read without modification.
Outputs: mutated copies and a review receipt in a new owned tmp directory.
No source acquisition, retained candidate execution or licence determination.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path
from typing import Any

RECEIPT_SHA = "39f64a740332c3d27653cd07270d5a61a041dab26ec1bb8df72c2a587b221583"
HELPER_SHA = "c475d46fc6ec5b8ec84997cff5db466204e9f0933165f835d97cc79be012efc1"
CASES = (
    "receipt-symlink", "payload-symlink", "ancestor-symlink", "missing-material",
    "extra-material", "truncated-material", "coordinated-substitution",
    "malformed-receipt", "duplicate-receipt-key", "traversal-member",
    "changed-evidence", "symlink-evidence",
)


def sha(raw: bytes) -> str:
    """Hash bytes without normalization."""
    return hashlib.sha256(raw).hexdigest()


def inventory(root: Path) -> dict[str, str]:
    """Inventory every packet file, including ignored and hidden names."""
    return {
        path.relative_to(root).as_posix(): sha(path.read_bytes())
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def load_helper(path: Path) -> Any:
    """Load only the independently pinned ordinary development helper."""
    if sha(path.read_bytes()) != HELPER_SHA:
        raise ValueError("producer differs from the reviewed checkpoint")
    spec = importlib.util.spec_from_file_location("reviewed_notice_associations", path)
    if spec is None or spec.loader is None:
        raise ValueError("producer cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


def probe(module: Any, repo: Path, canonical: Path, output: Path, case: str) -> dict[str, str]:
    """Refuse one real copied-packet mutation or minimal consumed-input fixture."""
    scratch = output / case
    scratch.mkdir()
    packet = scratch / "packet"
    shutil.copytree(canonical, packet)
    notice = packet / "notices/highway/LICENSE.txt"
    receipt = packet / "receipt.json"
    trusted = RECEIPT_SHA
    evidence_action: tuple[Path, str] | None = None
    if case in ("receipt-symlink", "payload-symlink"):
        target = receipt if case == "receipt-symlink" else notice
        equivalent = scratch / "byte-identical-outside-packet"
        equivalent.write_bytes(target.read_bytes())
        target.unlink()
        target.symlink_to(equivalent.absolute())
    elif case == "ancestor-symlink":
        linked = scratch / "linked-packet"
        linked.symlink_to(packet.absolute(), target_is_directory=True)
        packet = linked
    elif case == "missing-material":
        notice.unlink()
    elif case == "extra-material":
        (packet / ".unlisted").write_bytes(b"unlisted\n")
    elif case == "truncated-material":
        notice.write_bytes(notice.read_bytes()[:-1])
    elif case == "coordinated-substitution":
        record = json.loads((packet / "associations.json").read_bytes())
        record["associations"][0]["component_coverage"] = "complete"
        raw = module.json_bytes(record)
        (packet / "associations.json").write_bytes(raw)
        changed = json.loads(receipt.read_bytes())
        changed["files"]["associations.json"] = {"bytes": len(raw), "sha256": sha(raw)}
        receipt.write_bytes(module.json_bytes(changed))
    elif case == "malformed-receipt":
        receipt.write_bytes(b'{"files":')
        trusted = sha(receipt.read_bytes())
    elif case == "duplicate-receipt-key":
        receipt.write_bytes(b'{"approval":"pending","approval":"approved"}')
        trusted = sha(receipt.read_bytes())
    elif case == "traversal-member":
        changed = json.loads(receipt.read_bytes())
        changed["files"]["../outside"] = {"bytes": 0, "sha256": sha(b"")}
        receipt.write_bytes(module.json_bytes(changed))
        trusted = sha(receipt.read_bytes())
    elif case in ("changed-evidence", "symlink-evidence"):
        source = scratch / "source.json"
        original = b'{"value":"original"}\n'
        source.write_bytes(original)
        if case == "changed-evidence":
            source.write_bytes(b'{"value":"changed"}\n')
        else:
            equivalent = scratch / "equivalent.json"
            equivalent.write_bytes(original)
            source.unlink()
            source.symlink_to(equivalent.absolute())
        evidence_action = (source, sha(original))
    else:
        raise ValueError("unknown review case")
    try:
        if evidence_action is None:
            module.verify_retained(repo, packet, trusted)
        else:
            source, digest = evidence_action
            module.Evidence(scratch).read(source.name, digest)
    except (ValueError, OSError, KeyError, TypeError) as error:
        return {"case": case, "status": "refused", "exception": type(error).__name__}
    raise AssertionError(f"mutation accepted: {case}")


def main() -> None:
    """Run one canary or all refusal cases and preserve an independently pinned receipt."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    output = args.output.absolute()
    try:
        name = output.relative_to(repo).as_posix()
    except ValueError as error:
        raise ValueError("review output must be owned repository scratch") from error
    if not name.startswith("tmp/") or ".." in output.parts:
        raise ValueError("review output must be canonical owned tmp")
    if any(path.is_symlink() for path in (output, *output.parents)):
        raise ValueError("review output symlink refused")
    output.mkdir(parents=True, exist_ok=False)
    helper = repo / "scripts/adhoc/build_numerical_notice_associations_20261019.py"
    canonical = repo / "provenance/license_audit/20261019/numerical-notice-associations/packet"
    before = inventory(canonical)
    if before["receipt.json"] != RECEIPT_SHA:
        raise ValueError("canonical packet differs from reviewed receipt")
    module = load_helper(helper)
    baseline = module.verify_retained(repo, canonical, RECEIPT_SHA)
    cases = [args.case] if args.case else list(CASES)
    results = [probe(module, repo, canonical, output, case) for case in cases]
    after = inventory(canonical)
    if after != before or sha(helper.read_bytes()) != HELPER_SHA:
        raise ValueError("reviewed producer or original packet changed")
    result = {
        "issue": 1462, "producer_sha256": HELPER_SHA, "reviewed_receipt_sha256": RECEIPT_SHA,
        "baseline": baseline, "cases": results, "original_packet_hashes": before,
        "original_packet_unchanged": True, "candidate_executed": False,
        "limits": "Offline reviewed-record integrity; no archive reread or legal determination.",
    }
    (output / "review.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"refused": len(results), "original_packet_unchanged": True}))


if __name__ == "__main__":
    main()
