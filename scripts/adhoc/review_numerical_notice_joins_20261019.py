"""Independently probe numerical notice joins for #1457/#1462, 2026-10-19.

Inputs: owned producer and pinned lineage reports; output: exclusive JSON review.
No producer edits, candidate execution, downloads, or historical equality claims.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fixture(reverse: bool) -> dict[str, Any]:
    source = "/work/sources/demo-1/src/input.pyx"
    output = "/work/demo-build/generated.c"
    edges = [
        ("source-edge", {"output_input_record": output, "direct": [source]}),
        ("unrelated-edge", {"output_input_record": output, "direct": ["/unrelated.c"]}),
    ]
    if reverse:
        edges.reverse()
    return {
        "package": "demo",
        "inputs": {source: {"source_archive_member": "src/input.pyx", "sha256": "a" * 64,
                            "source_archive_member_sha256": "a" * 64, "source_comparison": "equal"}},
        "generated_input_edges": dict(edges),
        "compiled_objects": {
            "direct.o": {"source": source, "dependencies": [], "output": {"sha256": "b" * 64}},
            "generated.o": {"source": output, "dependencies": [], "output": {"sha256": "c" * 64}},
        },
        "shared_targets": {
            "result.so": {"direct_object_inputs": ["direct.o", "generated.o"], "archive_object_candidates": []},
        },
        "archives": {}, "wheel_payload_lineage": [],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    root = Path(__file__).resolve().parents[2]
    producer = root / "scripts/adhoc/build_numerical_source_notices_20261019.py"
    spec = importlib.util.spec_from_file_location("reviewed_numerical_notice_producer", producer)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    index_path = root / module.BASE / "link-lineage/index.json"
    index_raw = index_path.read_bytes()
    if digest(index_raw) != module.INDEX_SHA:
        raise ValueError("independent lineage index pin mismatch")
    records = []
    for package, row in json.loads(index_raw)["packages"].items():
        packed = (index_path.parent / row["file"]).read_bytes()
        raw = gzip.decompress(packed)
        if digest(packed) != row["compressed_sha256"] or digest(raw) != row["uncompressed_sha256"]:
            raise ValueError("independent lineage report hash mismatch")
        report = json.loads(raw)
        identities: dict[str, list[str]] = {}
        for key, edge in report["generated_input_edges"].items():
            identities.setdefault(edge["output_input_record"], []).append(key)
        records.append({"package": package, "duplicates": {k: v for k, v in identities.items() if len(v) > 1}})
    probes: list[dict[str, Any]] = []
    for reverse in (False, True):
        try:
            roles = module.source_roles(fixture(reverse), "src/input.pyx", "a" * 64, "demo-1")
        except ValueError as exc:
            probes.append({"reverse": reverse, "status": "rejected", "error": str(exc)})
        else:
            probes.append({"reverse": reverse, "status": "accepted", "objects": [r["object"] for r in roles]})
    result = {"producer_sha256": digest(producer.read_bytes()), "review_helper_sha256": digest(Path(__file__).read_bytes()),
              "pinned_reports": records, "duplicate_generation_probes": probes,
              "scope": "Join ambiguity probe and actual pinned-report identity scan; no candidate execution."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
