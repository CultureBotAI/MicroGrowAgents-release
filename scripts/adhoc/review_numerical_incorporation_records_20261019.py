#!/usr/bin/env python3
"""Independently review numerical F1-F3 corrections (#1457/#1461, 2026-10-19).

Inputs: tracked ledgers, corrected receipts, original retained source archives.
Output: new JSON review. Reads only archive/file bytes; no candidate execution.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import tarfile


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    checks = []
    base = args.worktree / "provenance/license_audit/20261019/incorporation"
    for package in ("numpy", "scipy", "scikit-learn"):
        ledger_path = base / f"{package}-linux.json"
        ledger = json.loads(ledger_path.read_bytes())
        receipt = ledger["build_receipt"]
        compressed = (base / ledger["details"]["file"]).read_bytes()
        assert sha(compressed) == ledger["details"]["sha256"]
        payload = gzip.decompress(compressed)
        assert sha(payload) == ledger["details"]["uncompressed_sha256"]
        details = json.loads(payload)
        corrected = args.worktree / "tmp/incorporation-numerical/corrected" / package
        for name, expected in receipt["detail_hashes"].items():
            raw = (corrected / name).read_bytes()
            assert sha(raw) == expected
            assert details[name] == json.loads(raw)
        source_archive = args.retained_root / "sources" / receipt["source"]["url"].rsplit("/", 1)[1]
        assert sha(source_archive.read_bytes()) == receipt["source"]["sha256"]
        source_index = {}
        with tarfile.open(source_archive) as archive:
            for member in archive:
                if member.isfile():
                    stream = archive.extractfile(member)
                    assert stream is not None
                    relative = member.name.split("/", 1)[1]
                    assert relative not in source_index
                    source_index[relative] = sha(stream.read())
        member_count = 0
        for row in details["inputs.json"]:
            assert "source_archive_sha256" not in row
            if "source_archive_member" not in row:
                continue
            expected = source_index.get(row["source_archive_member"])
            assert row["source_archive_member_sha256"] == expected
            expected_state = "not-in-sdist" if expected is None else "equal" if expected == row["sha256"] else "differs"
            assert row["source_comparison"] == expected_state
            member_count += 1
        kinds: Counter[str] = Counter()
        for unit in details["compilation_database_entries.json"]:
            output = unit["output"]
            if output["sha256"] is not None:
                kinds[output["kind"]] += 1
                original = args.retained_root / Path(output["path"]).relative_to("/work")
                assert original.resolve().is_relative_to(args.retained_root.resolve())
                with original.open("rb") as stream:
                    magic = stream.read(32)
                if output["kind"] == "native-object":
                    assert magic.startswith(b"\x7fELF")
                    assert int.from_bytes(magic[16:18], "little") == 1
                elif output["kind"] == "generated-source":
                    assert original.suffix in {".c", ".cpp", ".cxx", ".h", ".hpp"}
                    assert not magic.startswith(b"\x7fELF")
        assert dict(kinds) == receipt["present_output_kinds"]
        if package == "scikit-learn":
            notice, = next(row for row in ledger["components"] if row["name"] == "libsvm")["notice_records"]
            assert notice["path"] == "sklearn/svm/src/libsvm/svm.cpp"
            source_dir = source_archive.name.removesuffix(".tar.gz")
            data = (args.retained_root / "sources" / source_dir / notice["path"]).read_bytes()
            assert sha(data) == notice["sha256"]
            assert b"Redistribution and use in source and binary forms" in data[:6000]
        checks.append({"package": package, "ledger_sha256": sha(ledger_path.read_bytes()),
                       "source_member_identities_independently_verified": member_count,
                       "physical_output_kinds": dict(kinds), "status": "pass"})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump({"checks": checks, "reviewer_script_sha256": sha(Path(__file__).read_bytes())}, stream, indent=2)
        stream.write("\n")
    print(json.dumps(checks))


if __name__ == "__main__":
    main()
