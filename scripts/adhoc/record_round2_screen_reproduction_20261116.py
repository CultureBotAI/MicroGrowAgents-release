#!/usr/bin/env python3
"""Compare the ported Round-2 screen outputs with the originals and write the record.

Purpose: release work package 4. ``scripts/figures/round2_screen_own_plate_590.py`` is a
port of the generator that first made the table and chart behind main-text Figure 6. This
script compares a fresh run of the port with the original outputs, byte for byte, and
writes ``provenance/reproduction/round2_screen_own_plate_590_2026-11-16.json``. Where the
tables differ it records the maximum absolute difference per numeric column instead.

Inputs: ``--run-dir`` (a fresh output directory of the port, with ``summary.json``),
``--original-dir`` (the original outputs) and ``--original-generator`` (the original
script; hashed only). Output: the record JSON, written only to an absent path.
All inputs are read only.

Serves: release work package 4. Date: 2026-11-16.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
from typing import Any

import pandas as pd

GENERATOR = "scripts/figures/round2_screen_own_plate_590.py"
TABLE = "round2_own_plate_contrasts_590.tsv"
PORT_FIGURE = "figure_round2_screen.png"
ORIGINAL_FIGURE = "figure_round2_screen_no_reference.png"
PACKAGES = ("numpy", "pandas", "scipy", "matplotlib", "pillow", "openpyxl")


def sha256_file(path: Path) -> str:
    """Return the SHA-256 of a file's bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _arial_sha256() -> str:
    """SHA-256 of the font file matplotlib resolves for Arial (no path is recorded)."""
    from matplotlib import font_manager

    return sha256_file(Path(font_manager.findfont("Arial", fallback_to_default=False)))


def compare_tables(port: Path, original: Path) -> dict[str, Any]:
    """Byte comparison first; numeric maximum absolute differences if the bytes differ."""
    if port.read_bytes() == original.read_bytes():
        return {"byte_identical": True, "max_abs_diff": None}
    a = pd.read_csv(port, sep="\t").set_index("Condition_ID")
    b = pd.read_csv(original, sep="\t").set_index("Condition_ID")
    if set(a.index) != set(b.index) or list(a.columns) != list(b.columns):
        raise SystemExit("tables differ in rows or columns; no numeric comparison is possible")
    b = b.loc[a.index]
    return {
        "byte_identical": False,
        "max_abs_diff": {c: float((a[c] - b[c]).abs().max()) for c in a.columns},
    }


def build_record(run_dir: Path, original_dir: Path, original_generator: Path, repository: Path) -> dict[str, Any]:
    """Assemble the reproduction record from the two output directories."""
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    generator_sha256 = sha256_file(repository / GENERATOR)
    if summary.get("generator_sha256") != generator_sha256:
        raise SystemExit("the run was not written by the current generator; rerun it before recording")
    table = compare_tables(run_dir / TABLE, original_dir / TABLE)
    port_png, original_png = run_dir / PORT_FIGURE, original_dir / ORIGINAL_FIGURE
    return {
        "schema_version": 1,
        "record_date": "2026-11-16",
        "display_item": "main-text Figure 6, as numbered on 2026-11-16",
        "generator": {"path": GENERATOR, "sha256": generator_sha256, "wrote_the_recorded_run": True},
        "original_generator": {
            "location": "external manuscript repository, scripts/adhoc/build_round2_screen_figure_20261111.py",
            "sha256": sha256_file(original_generator),
            "port_scope": (
                "Arithmetic, table writer and chart drawing are unchanged. Left out: the cross-check "
                "against a slide table, the checks against values stated elsewhere, and the chart "
                "variant with a reference line taken from a separate experiment."
            ),
        },
        "method": {
            "wells": (
                "the 292 wells assigned to ctrl_media or a designed medium; the 48 Nd_ calibration "
                "wells of the 340 assigned wells are not used"
            ),
            "per_well": "trapezoidal 590 nm AUC above the well's first read, 144 reads, 0 to 47.67 h",
            "time_base": "recorded read timestamps, not a nominal 20-minute grid",
            "per_medium": (
                "two-sided Welch test of the medium's four wells against the four ctrl_media wells on "
                "the same plate, with the 95% Welch interval of the difference"
            ),
            "multiplicity": "Holm correction across 69 tests",
            "percentages": "difference and interval divided by the same plate's control mean",
        },
        "inputs": {
            "directory": "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/",
            "sha256": summary["inputs_sha256"],
        },
        "outputs": {
            TABLE: {
                "sha256": sha256_file(run_dir / TABLE),
                "size_bytes": (run_dir / TABLE).stat().st_size,
                "original_sha256": sha256_file(original_dir / TABLE),
                **table,
            },
            PORT_FIGURE: {
                "sha256": sha256_file(port_png),
                "size_bytes": port_png.stat().st_size,
                "original_name": ORIGINAL_FIGURE,
                "original_sha256": sha256_file(original_png),
                "byte_identical": port_png.read_bytes() == original_png.read_bytes(),
                "note": "PNG bytes depend on matplotlib, Pillow and the installed Arial font.",
            },
            PORT_FIGURE.replace(".png", ".pdf"): {
                "original_name": ORIGINAL_FIGURE.replace(".png", ".pdf"),
                "byte_identical": (run_dir / PORT_FIGURE.replace(".png", ".pdf")).read_bytes()
                == (original_dir / ORIGINAL_FIGURE.replace(".png", ".pdf")).read_bytes(),
                "note": "A PDF embeds its creation time, so its bytes differ between runs.",
            },
        },
        "counts": summary["counts"],
        "environment": {
            "python": platform.python_version(),
            "platform": f"{platform.system()} {platform.machine()}",
            **{name: importlib.metadata.version(name) for name in PACKAGES},
            "arial_font_sha256": _arial_sha256(),
        },
        "portability": (
            "Byte identity was shown in this environment only. Another platform or library build "
            "can change a last digit of the table, and the font and encoder change the PNG."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Write the record to an absent output path."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--original-dir", type=Path, required=True)
    parser.add_argument("--original-generator", type=Path, required=True)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    record = build_record(args.run_dir, args.original_dir, args.original_generator, args.repository)
    with args.output.open("x", encoding="utf-8") as destination:
        destination.write(json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
