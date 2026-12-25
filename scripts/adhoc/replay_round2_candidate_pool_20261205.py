#!/usr/bin/env python3
"""Replay Round 2's candidate pool from its seed and compare it with the archived pool, row by row.

Purpose: Figure 3's black areas are to be drawn from the design rules, on the grounds that the
         candidate pool is a scrambled Sobol sample, uniform within the declared bounds and
         filtered by the two rules of create_mp_medium_filter(). The manuscript session
         compared a replay with the archived pool by count and by projected hulls only. This
         replays the pool with MGA's own generator and filter and compares every row and value.
Inputs:  --archive, MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz (untracked;
         refused unless its SHA-256 is ARCHIVE_SHA256). It holds the declared bounds
         (factors_v10.json) and the pool (candidate_points_v10.csv). The tracked generator
         script now declares another methanol bound (docs/DESIGN_LINEAGE_ERRATA.md), so the
         bounds are read from the archive.
Outputs: one JSON object on stdout, and in --output when given (outside the checkout): the
         counts, whether the pools are equal bit for bit, the differences by column, and how
         many replayed points each rule removes. Exit status 1 when the pools differ.
         The archived pool is read with pandas' round-trip number parser. The default parser
         is off by a unit in the last place for about a tenth of the mM values and by up to
         9e-13, relatively, for CoCl2 and PQQ; that difference is reported as well.
Serves:  the Figure 3 rule-areas request of 2026-12-05 (#1951). Date: 2026-12-05.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import tarfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy

from microgrowagents.utils.design_constraints import create_mp_medium_filter
from microgrowagents.utils.maxpro_optblock import CandidateSetGenerator

ARCHIVE_SHA256 = "d7e681d372f6cd96b4b88a13b160160a32faa496c97f5bf3c8907fded0f12d8e"
FOLDER = "plate_designs_v10_maxprooptblock_long"
#: As scripts/generate_v10_maxpro_design_long.py sets them: 69 conditions, 20 candidates each, seed 42.
N_CONDITIONS, CANDIDATES_PER_CONDITION, SEED = 69, 20, 42
FACTORS = ("Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ")
POOL_COLUMNS = ("Total_Phosphate_mM", "(NH4)2SO4_mM", "CoCl2", "Succinate_mM", "Methanol_mM", "PQQ")


def sha256(path: Path) -> str:
    """SHA-256 of a file's bytes, read in pieces."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while piece := handle.read(1 << 20):
            digest.update(piece)
    return digest.hexdigest()


def read_archive(archive: Path, float_precision: str | None = "round_trip") -> tuple[list[dict[str, Any]], pd.DataFrame]:
    """The declared factors and the archived pool, its numbers parsed exactly unless float_precision says otherwise."""
    with tarfile.open(archive, "r:gz") as tar:
        members = {}
        for name in ("factors_v10.json", "candidate_points_v10.csv"):
            handle = tar.extractfile(f"{FOLDER}/{name}")
            if handle is None:
                raise SystemExit(f"{name} is not a file in the archive")
            members[name] = handle.read()
    factors = json.loads(members["factors_v10.json"])
    pool = pd.read_csv(io.BytesIO(members["candidate_points_v10.csv"]), float_precision=float_precision)
    return factors, pool


def replay_pool(bounds: list[tuple[float, float]]) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    """The Sobol points, the points both rules keep, and each rule's own mask over the Sobol points."""
    points = CandidateSetGenerator().generate_sobol(
        n_candidates=N_CONDITIONS * CANDIDATES_PER_CONDITION, n_dimensions=len(bounds), bounds=bounds, seed=SEED)
    kept, _ = create_mp_medium_filter().filter_candidates(points)
    osmolarity = 3 * points[:, 0] + 3 * points[:, 1] + 3 * points[:, 3] + points[:, 4]
    ratio = (points[:, 3] + points[:, 4]) / (points[:, 1] + 1e-10)  # as CNRatioConstraint.evaluate computes it
    masks = {"osmolarity_over_800": osmolarity > 800, "ratio_at_or_under_2": ratio <= 2, "ratio_at_or_over_100": ratio >= 100}
    return points, np.asarray(kept), masks


def changed_by_the_ratio_constant(points: np.ndarray, masks: dict[str, np.ndarray]) -> int:
    """How many points pass or fail differently under the rules as the figure's renderer writes them.

    The filter divides carbon by (NH4)2SO4 + 1e-10 and compares the ratio with 2 and 100. The renderer has no
    constant and multiplies: carbon > 2 x (NH4)2SO4 and carbon < 100 x (NH4)2SO4. This counts both differences.
    """
    carbon, nitrogen = points[:, 3] + points[:, 4], points[:, 1]
    passes_without = ((3 * points[:, 0] + 3 * nitrogen + 3 * points[:, 3] + points[:, 4] <= 800)
                      & (carbon > 2 * nitrogen) & (carbon < 100 * nitrogen))
    removed = masks["osmolarity_over_800"] | masks["ratio_at_or_under_2"] | masks["ratio_at_or_over_100"]
    return int((passes_without == removed).sum())


def removed_points(points: np.ndarray, kept: np.ndarray, masks: dict[str, np.ndarray]) -> int:
    """How many points the rule masks remove; stops unless the points they keep are the filter's rows, in order (#1953)."""
    removed = masks["osmolarity_over_800"] | masks["ratio_at_or_under_2"] | masks["ratio_at_or_over_100"]
    if not np.array_equal(points[~removed], kept):
        raise SystemExit("the rules' own masks do not keep the rows the filter keeps; stopping")
    return int(removed.sum())


def compare(archive: Path) -> dict[str, Any]:
    """Replay the pool and compare it with the archive's."""
    if sha256(archive) != ARCHIVE_SHA256:
        raise SystemExit(f"the archive's SHA-256 is not {ARCHIVE_SHA256}; stopping")
    factors, pool = read_archive(archive)
    if tuple(f["name"] for f in factors) != FACTORS or tuple(pool.columns) != POOL_COLUMNS:
        raise SystemExit(f"unexpected factors or columns: {[f['name'] for f in factors]}, {list(pool.columns)}")
    if {f["unit"] for f in factors} != {"mM"}:
        raise SystemExit("the archive's factors are not all in mM")
    bounds = [(float(f["min"]), float(f["max"])) for f in factors]
    points, kept, masks = replay_pool(bounds)
    archived = pool.to_numpy(dtype=np.float64)
    default_parse = read_archive(archive, float_precision=None)[1].to_numpy(dtype=np.float64)
    same_shape = archived.shape == kept.shape
    removed = removed_points(points, kept, masks)
    result: dict[str, Any] = {
        "archive_sha256": ARCHIVE_SHA256,
        "generator": "CandidateSetGenerator.generate_sobol (qmc.Sobol, scramble=True), then create_mp_medium_filter()",
        "seed": SEED,
        "sobol_points": int(len(points)),
        "declared_bounds_mM": {f["name"]: [float(f["min"]), float(f["max"])] for f in factors},
        "replayed_pool_rows": int(len(kept)),
        "archived_pool_rows": int(len(archived)),
        "removed_points": removed,
        "removed_by_rule": {name: int(mask.sum()) for name, mask in masks.items()},
        "removed_by_two_rules": {
            "osmolarity_and_ratio_at_or_under_2": int((masks["osmolarity_over_800"] & masks["ratio_at_or_under_2"]).sum()),
            "osmolarity_and_ratio_at_or_over_100": int((masks["osmolarity_over_800"] & masks["ratio_at_or_over_100"]).sum()),
        },
        "points_changed_by_the_ratio_constant_1e-10": changed_by_the_ratio_constant(points, masks),
        "csv_number_parser": "pandas float_precision='round_trip'",
        "same_rows_in_the_same_order": bool(same_shape and np.array_equal(archived, kept)),
        "values_differing_with_the_default_parser": int((default_parse != kept).sum()) if same_shape else None,
        "largest_relative_difference_with_the_default_parser":
            float((np.abs(default_parse - kept) / np.abs(kept)).max()) if same_shape else None,
        "largest_absolute_difference": float(np.abs(archived - kept).max()) if same_shape else None,
        "largest_relative_difference": float((np.abs(archived - kept) / np.abs(archived)).max()) if same_shape else None,
        "rows_with_any_difference": int((archived != kept).any(axis=1).sum()) if same_shape else None,
        "by_column": {
            name: {"rows_differing": int((archived[:, k] != kept[:, k]).sum()),
                   "largest_relative_difference": float((np.abs(archived[:, k] - kept[:, k]) / np.abs(archived[:, k])).max())}
            for k, name in enumerate(POOL_COLUMNS)
        } if same_shape else None,
        "versions": {"numpy": np.__version__, "scipy": scipy.__version__, "pandas": pd.__version__},
    }
    return result


def main() -> int:
    """Parse the arguments, compare, and report."""
    parser = argparse.ArgumentParser(description="Replay Round 2's candidate pool and compare it with the archived pool.")
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="also write the result to this file, outside the checkout")
    args = parser.parse_args()
    result = compare(args.archive.resolve())
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0 if result["same_rows_in_the_same_order"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
