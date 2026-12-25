#!/usr/bin/env python3
"""Record the Round-2 screen chart redrawn with rank 1 as the highest medium.

Purpose: the review of 2026-12-04 asked that the chart behind main-text Figure 6 rank the
         media from the highest change (1) to the lowest (69). Only the chart's drawing order,
         key position and control label moved; the table, its order and its bytes did not.
         This writes a new record beside the one of 2026-11-16, which stays as it is.
Inputs:  --run-dir, a fresh output directory of scripts/figures/round2_screen_own_plate_590.py
         (with summary.json), and the record of 2026-11-16 (read only).
Outputs: --output, the new record JSON, written only to an absent path. It refuses unless the
         run's inputs, counts and table bytes equal those the 2026-11-16 record holds.
Serves:  review item for Figure 6 of 2026-12-04 (this branch's PR). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "scripts" / "adhoc")]

import record_round2_screen_reproduction_20261116 as earlier  # noqa: E402

PREVIOUS = "provenance/reproduction/round2_screen_own_plate_590_2026-11-16.json"
PDF = earlier.PORT_FIGURE.replace(".png", ".pdf")


def build_record(run_dir: Path, repository: Path) -> dict[str, Any]:
    """The 2026-12-04 record, refused unless the run matches the 2026-11-16 record but for the chart."""
    previous_path = repository / PREVIOUS
    previous = json.loads(previous_path.read_text(encoding="utf-8"))
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    generator_sha256 = earlier.sha256_file(repository / earlier.GENERATOR)
    if summary.get("generator_sha256") != generator_sha256:
        raise SystemExit("the run was not written by the current generator; rerun it before recording")
    table_sha256 = earlier.sha256_file(run_dir / earlier.TABLE)
    for what, now, then in (
        ("inputs", summary["inputs_sha256"], previous["inputs"]["sha256"]),
        ("counts", summary["counts"], previous["counts"]),
        ("table", table_sha256, previous["outputs"][earlier.TABLE]["sha256"]),
    ):
        if now != then:
            raise SystemExit(f"the run's {what} differ from the 2026-11-16 record; this record covers a chart change only")
    png = run_dir / earlier.PORT_FIGURE
    return {
        "schema_version": 1,
        "record_date": "2026-12-04",
        "display_item": "main-text Figure 6, as numbered on 2026-12-04",
        "supersedes": {
            "path": PREVIOUS,
            "sha256": earlier.sha256_file(previous_path),
            "what_changed": (
                "The chart ranks the media from the highest change (1) to the lowest (69); it ranked them "
                "from the lowest before. Its key moved to the upper right and the control label to the left, "
                "and the axis label says 1 = highest. The table, its order and its bytes are unchanged."
            ),
        },
        "generator": {"path": earlier.GENERATOR, "sha256": generator_sha256, "wrote_the_recorded_run": True},
        "method": {**previous["method"], "chart_order": "rank 1 = the largest percent change; the table stays in ascending order"},
        "inputs": previous["inputs"],
        "outputs": {
            earlier.TABLE: {
                "sha256": table_sha256,
                "size_bytes": (run_dir / earlier.TABLE).stat().st_size,
                "byte_identical_to_previous_record": True,
            },
            earlier.PORT_FIGURE: {
                "sha256": earlier.sha256_file(png),
                "size_bytes": png.stat().st_size,
                "previous_sha256": previous["outputs"][earlier.PORT_FIGURE]["sha256"],
                "note": "PNG bytes depend on matplotlib, Pillow and the installed Arial font.",
            },
            PDF: {"note": "A PDF embeds its creation time, so its bytes differ between runs; not hashed."},
        },
        "counts": summary["counts"],
        "environment": {
            "python": platform.python_version(),
            "platform": f"{platform.system()} {platform.machine()}",
            **{name: importlib.metadata.version(name) for name in earlier.PACKAGES},
            "arial_font_sha256": earlier._arial_sha256(),
        },
        "portability": previous["portability"],
    }


def main(argv: list[str] | None = None) -> int:
    """Write the record to an absent output path."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--repository", type=Path, default=REPO)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    record = build_record(args.run_dir, args.repository)
    with args.output.open("x", encoding="utf-8") as destination:
        destination.write(json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
