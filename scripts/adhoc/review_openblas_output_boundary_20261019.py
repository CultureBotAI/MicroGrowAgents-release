#!/usr/bin/env python3
"""Reproduce OpenBLAS output-boundary risk; #1457, 2026-10-19.

Inputs: pinned retained build evidence and current inspector. Output: exclusive
scratch canary and receipt. Reconstructs only the exact former mkdir statement;
does not claim an archived whole pre-fix helper. Both sides stay in owned scratch.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).with_name("inspect_openblas_link_lineage_20261019.py")
    spec = importlib.util.spec_from_file_location("openblas_output_review", source)
    assert spec and spec.loader
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    audit.new_directory(args.output)
    real = args.output / "real"
    real.mkdir()
    link = args.output / "link"
    link.symlink_to("real", target_is_directory=True)
    guarded = audit.new_directory

    def original_boundary(path: Path) -> None:
        path.mkdir(parents=True, exist_ok=False)

    setattr(audit, "new_directory", original_boundary)
    report = audit.inspect(args.retained_root, link / "legacy-canary", "saxpy.o")
    setattr(audit, "new_directory", guarded)
    refusal = None
    try:
        audit.inspect(args.retained_root, link / "guarded-canary", "saxpy.o")
    except ValueError as error:
        refusal = str(error)
    evidence = {
        "scope": "reconstruction of prior output.mkdir boundary, not original whole-helper replay",
        "inspector_sha256": audit.reader.file_digest(source),
        "probe_sha256": audit.reader.file_digest(Path(__file__)),
        "reconstructed_statement": "path.mkdir(parents=True, exist_ok=False)",
        "legacy_wrote_through_symlink": (real / "legacy-canary/lineage.json").is_file(),
        "legacy_input_bytes_unchanged": report["input_bytes_unchanged"],
        "guarded_refusal": refusal,
        "guarded_created_target": (real / "guarded-canary").exists(),
        "side_effect_scope": "all output paths confined to this owned scratch directory",
    }
    (args.output / "review.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
