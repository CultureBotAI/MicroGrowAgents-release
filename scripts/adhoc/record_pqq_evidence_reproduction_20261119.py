#!/usr/bin/env python3
"""Compare the ported PQQ evidence provenance outputs with the originals and write the record.

Purpose: release work package 7. ``scripts/figures/pqq_evidence_provenance.py`` is a port of the
generator the manuscript session wrote on 2026-11-16 for main-text Figure 4. This script
compares fresh runs of the port with that session's outputs and writes
``provenance/reproduction/pqq_evidence_provenance_2026-11-19.json``:

- the edge table, byte for byte;
- the PNG from a run in this repository's locked environment: byte comparison, and the count of
  differing pixels when the bytes differ;
- the PNG from a run with the manuscript session's library versions (matplotlib, numpy, Pillow),
  installed in an isolated environment, byte for byte;
- the PNG of the unchanged original generator run in the locked environment, against the port's,
  which separates a port defect from a library difference.

Inputs (read only): ``--run-dir`` (the port, locked environment), ``--matched-run-dir`` (the port,
the session's library versions), ``--original-dir`` (the session's outputs),
``--original-generator`` (hashed only) and ``--original-locked-png`` (the original generator's
PNG rendered in the locked environment; operator-supplied and recorded as such). The library
versions of each run are read from that run's own ``summary.json``, not supplied by the
operator (#1659). Output: the record JSON, written only to an absent path. No absolute path
is recorded.

Serves: release work package 7. Date: 2026-11-19.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
from typing import Any

import numpy as np
from PIL import Image

GENERATOR = "scripts/figures/pqq_evidence_provenance.py"
#: The port this compares, at commit b642aa53. The chart was redrawn on 2026-12-03.
PORT_SHA256 = "4f220418350d5177c4a1981efc0626686e7baa47f63ac25ad31433e406728be6"
EDGES = "edges_hatched.tsv"
PORT_FIGURE = "pqq_evidence_provenance_hatched.png"
ORIGINAL_FIGURE = "figure4_pqq_provenance_hatched.png"
PACKAGES = ("matplotlib", "numpy", "pillow")
SESSION_VERSIONS = {"matplotlib": "3.11.2", "numpy": "2.5.2", "pillow": "12.3.0"}
MATCHED_COMMAND = (
    "uv run --isolated --no-project --python 3.13 --with matplotlib==3.11.2 --with numpy==2.5.2 "
    "--with pillow==12.3.0 python scripts/figures/pqq_evidence_provenance.py --output-dir <dir>"
)


def sha256_file(path: Path) -> str:
    """Return the SHA-256 of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pixel_difference(a: Path, b: Path) -> dict[str, Any]:
    """Compare two PNGs pixel by pixel in RGBA; report size, differing pixels and largest channel gap."""
    image_a, image_b = Image.open(a), Image.open(b)
    if image_a.size != image_b.size:
        return {"same_size": False, "size_a": list(image_a.size), "size_b": list(image_b.size)}
    pixels_a = np.asarray(image_a.convert("RGBA"), dtype=np.int16)
    pixels_b = np.asarray(image_b.convert("RGBA"), dtype=np.int16)
    differing = np.any(pixels_a != pixels_b, axis=2)
    return {
        "same_size": True,
        "size_px": list(image_a.size),
        "pixels_differing": int(differing.sum()),
        "pixels_total": int(differing.size),
        "max_channel_difference": int(np.abs(pixels_a - pixels_b).max()),
        "software_text": [image_a.info.get("Software"), image_b.info.get("Software")],
    }


def _summary(run_dir: Path, generator_sha256: str) -> dict[str, Any]:
    summary: dict[str, Any] = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    if summary.get("generator_sha256") != generator_sha256:
        raise SystemExit(f"{run_dir.name}: not written by the current generator; rerun it before recording")
    if summary.get("bakta_full_table_checked") is not True:
        raise SystemExit(f"{run_dir.name}: the full Bakta table was not checked; run with it present")
    if not isinstance(summary.get("environment"), dict):  # #1667
        raise SystemExit(f"{run_dir.name}: the run summary records no environment; rerun the generator")
    return summary


def build_record(args: argparse.Namespace) -> dict[str, Any]:
    """Assemble the reproduction record."""
    generator_sha256 = sha256_file(args.repository / GENERATOR)
    if generator_sha256 != PORT_SHA256:
        raise SystemExit("the generator is no longer the port this compares; check out commit b642aa53")
    locked = _summary(args.run_dir, generator_sha256)
    matched = _summary(args.matched_run_dir, generator_sha256)
    if locked["inputs_sha256"] != matched["inputs_sha256"]:
        raise SystemExit("the two runs read different inputs")
    original_png = args.original_dir / ORIGINAL_FIGURE
    locked_png, matched_png = args.run_dir / PORT_FIGURE, args.matched_run_dir / PORT_FIGURE
    edges = args.run_dir / EDGES
    if edges.read_bytes() != (args.matched_run_dir / EDGES).read_bytes():
        raise SystemExit("the two runs wrote different edge tables")
    spec = importlib.util.spec_from_file_location("pqq_evidence_provenance", args.repository / GENERATOR)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {GENERATOR}")
    port = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(port)

    matched_env, locked_env = matched["environment"], locked["environment"]
    here = {"python": platform.python_version(), **{n: importlib.metadata.version(n) for n in PACKAGES}}
    if locked_env != here:  # #1667: the locked run must match this interpreter, run with `uv run`
        raise SystemExit(f"the locked run's environment {locked_env} differs from this one {here}")
    if {k: matched_env[k] for k in SESSION_VERSIONS} != SESSION_VERSIONS:
        raise SystemExit(f"the matched run did not use the session's versions: {matched_env}")
    record_json = json.loads((args.repository / port.INPUTS["json"][0]).read_text(encoding="utf-8"))
    drawn = {c for c, _, _ in port.COLUMNS} | {"REE_Chemistry"}
    not_drawn = {
        c: v["score"] for c, v in record_json["evidence_categories"].items() if c not in drawn
    }
    return {
        "schema_version": 1,
        "record_date": "2026-11-19",
        "display_item": "main-text Figure 4, as numbered on 2026-11-19",
        "generator": {"path": GENERATOR, "sha256": generator_sha256, "wrote_the_recorded_runs": True},
        "original_generator": {
            "location": "external manuscript repository, scripts/adhoc/build_figure4_pqq_provenance_20261116.py",
            "sha256": sha256_file(args.original_generator),
            "port_scope": (
                "The edge table, the coverage check and the drawing are unchanged, and assertions became "
                "explicit refusals. Input checks changed in two ways: the full Bakta table, which the "
                "original always required, is checked (hash and containment of the tracked excerpt) only "
                "when present, because the public clean tree does not carry it; and the excerpt must carry "
                "all four products the Bakta edge cites, where the original checked two. Inputs are read "
                "relative to the repository root. Left out: the 'unmarked' variant, the session's output "
                "path and the absolute checkout path."
            ),
        },
        "inputs": {
            **{key: {"path": rel, "sha256": digest} for key, (rel, digest) in port.INPUTS.items()},
            "bakta_full": {
                "path": port.BAKTA_FULL[0], "sha256": port.BAKTA_FULL[1], "tracked": False,
                "checked_in_recorded_runs": True,
            },
            "record_copies": "provenance/reproduction/pqq_evidence_record/record_hashes.json",
        },
        "score_check_scope": (
            "The TSV row and the JSON scores must agree for the 10 drawn columns. REE_Chemistry must be 0 "
            "in the TSV; its JSON score is not read (#1666). JSON categories that are not TSV columns are "
            "neither drawn nor checked."
        ),
        "json_ree_chemistry_score": record_json["evidence_categories"].get("REE_Chemistry", {}).get("score"),
        "json_categories_not_drawn": not_drawn,
        "json_summary_total_score": record_json.get("summary", {}).get("total_score"),
        "marked_categories": locked["marked_categories"],
        "marked_category_names": locked["marked_category_names"],
        "no_own_source_categories": sorted(port.NO_OWN_SOURCE),
        "edges": [
            {"component": c, "category": k, "style": s, "support": t} for c, k, s, t in port.EDGES
        ],
        "outputs": {
            EDGES: {
                "sha256": sha256_file(edges),
                "size_bytes": edges.stat().st_size,
                "original_sha256": sha256_file(args.original_dir / EDGES),
                "byte_identical": edges.read_bytes() == (args.original_dir / EDGES).read_bytes(),
            },
            PORT_FIGURE: {
                "original_name": ORIGINAL_FIGURE,
                "original_sha256": sha256_file(original_png),
                "original_size_bytes": original_png.stat().st_size,
                "locked_environment": {
                    "sha256": sha256_file(locked_png),
                    "size_bytes": locked_png.stat().st_size,
                    "byte_identical": locked_png.read_bytes() == original_png.read_bytes(),
                    "pixel_comparison_with_original": pixel_difference(locked_png, original_png),
                    "original_generator_same_environment_sha256": sha256_file(args.original_locked_png),
                    "original_generator_same_environment_source": (
                        "operator-supplied: the unchanged original generator run in the locked environment"
                    ),
                    "environment": locked_env,
                    "byte_identical_to_original_generator_same_environment": (
                        locked_png.read_bytes() == args.original_locked_png.read_bytes()
                    ),
                },
                "session_library_versions": {
                    "sha256": sha256_file(matched_png),
                    "size_bytes": matched_png.stat().st_size,
                    "byte_identical": matched_png.read_bytes() == original_png.read_bytes(),
                    "environment": matched_env,
                    "command": MATCHED_COMMAND,
                    "command_source": "stated by the operator who ran it; not captured from the run (#1667)",
                    "how": (
                        "an isolated environment with these three packages pinned and their dependencies "
                        "resolved by uv; uv.lock unchanged"
                    ),
                },
                "note": "PNG bytes depend on the matplotlib version, which the PNG also embeds as its Software text.",
            },
            PORT_FIGURE.replace(".png", ".pdf"): {
                "original_name": ORIGINAL_FIGURE.replace(".png", ".pdf"),
                "byte_identical": False,
                "note": "A PDF embeds its creation time, so its bytes differ between runs; not compared.",
            },
        },
        "environment": {
            "python": platform.python_version(),
            "platform": f"{platform.system()} {platform.machine()}",
            "locked": {name: importlib.metadata.version(name) for name in PACKAGES},
            "font": "DejaVu Sans, bundled with matplotlib",
        },
        "portability": (
            "The edge table is plain text and reproduces anywhere. The PNG reproduced byte for byte only "
            "with the session's library versions. With the repository's locked versions the port and the "
            "unchanged original generator write identical PNG bytes, which differ from the session's PNG in "
            "the pixels counted here; that difference is the library versions', not the port's."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Write the record to an absent output path."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--matched-run-dir", type=Path, required=True)
    parser.add_argument("--original-dir", type=Path, required=True)
    parser.add_argument("--original-generator", type=Path, required=True)
    parser.add_argument("--original-locked-png", type=Path, required=True)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    record = build_record(args)
    with args.output.open("x", encoding="utf-8") as destination:
        destination.write(json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
