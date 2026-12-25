#!/usr/bin/env python3
"""Find the lowest rule pass share at a delivered Round-2 condition, panel by panel.

Purpose: Figure 3 paints a pair of concentrations black when fewer than a chosen share of the
         settings of the other factors satisfy both rules of create_mp_medium_filter(). The
         request of 2026-12-05 states the lowest share at any delivered condition (0.063, in
         Succinate / Methanol), which is why 0.05 keeps every delivered condition out of the
         black. This recomputes that share for the 69 delivered conditions in all 15 panels,
         two ways: by sampling the other factors and applying MGA's own filter, and, when
         --renderer is given, with the pinned renderer's rule_pass_share().
Inputs:  --mga-root, the checkout that holds the inputs of Figure 3, untracked and tracked
         (checked against ALL_INPUT_SHA256 of the rule-areas wrapper; the script that reads
         the delivered conditions is taken from there, as the renderer takes it); optionally
         --renderer, the manuscript session's render_figure3_rule_areas.py (read only, refused
         unless its SHA-256 is RENDERER_SHA256 of the rule-areas wrapper); --min-pass-share,
         the share the conditions are counted against (0.05, the figure's).
Outputs: one JSON object on stdout, and in --output when given (outside the checkout): per
         panel the lowest share (6 decimals) and its condition, by each method, the number of
         conditions under the pass share, the lowest of all, and the hashes, seed and versions
         the result was computed with.
Serves:  the Figure 3 rule-areas request of 2026-12-05 (#1951). Date: 2026-12-05.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tarfile
from pathlib import Path
from typing import Any

import numpy as np
import scipy
from scipy.stats import qmc

sys.path.insert(0, str(Path(__file__).resolve().parent))

from render_figure3_rule_areas_micromolar_20261205 import (  # noqa: E402
    ALL_INPUT_SHA256,
    PAIRS,
    RENDERER_SHA256,
    changed_inputs,
)
from render_figure3_square_micromolar_20261204 import sha256  # noqa: E402

from microgrowagents.utils.design_constraints import create_mp_medium_filter  # noqa: E402

FACTORS = ("Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ")
ARCHIVE = "MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz"
PRODUCER = "scripts/regenerate_v10_scatterplot_matrix.py"
#: Settings of the other factors sampled for each condition: a scrambled Sobol set of 2**14 points.
SAMPLE_LOG2, SAMPLE_SEED = 14, 20261205


def sampled_settings(lower: np.ndarray, upper: np.ndarray) -> np.ndarray:
    """Settings of all six factors, uniform within the bounds."""
    unit = qmc.Sobol(d=len(lower), scramble=True, seed=SAMPLE_SEED).random_base2(SAMPLE_LOG2)
    return np.asarray(lower + unit * (upper - lower))


def sampled_share(point: np.ndarray, i: int, j: int, settings: np.ndarray) -> float:
    """Share of the sampled settings that MGA's filter keeps once factors i and j are set to the point's values."""
    candidates = settings.copy()
    candidates[:, [i, j]] = point[[i, j]]
    kept, _ = create_mp_medium_filter().filter_candidates(candidates)
    return len(kept) / len(candidates)


def lowest(shares: np.ndarray, ids: list[str]) -> dict[str, Any]:
    """The lowest share, to 6 decimals, and the condition that has it."""
    index = int(np.argmin(shares))
    return {"lowest_share": round(float(shares[index]), 6), "condition": ids[index]}


def shares_by_panel(design: np.ndarray, ids: list[str], lower: np.ndarray, upper: np.ndarray, exact: Any = None,
                    min_pass_share: float = 0.05) -> tuple[dict[str, Any], dict[str, dict[str, float]]]:
    """Per panel, the lowest share over the delivered conditions, by sampling and (when given) by the renderer's function.

    Returns the table and, per panel and method, the lowest share before rounding.
    """
    settings = sampled_settings(lower, upper)
    panels: dict[str, Any] = {}
    unrounded: dict[str, dict[str, float]] = {}
    for i, j in PAIRS:
        key = f"pair_{i}_{j}"
        sampled = np.array([sampled_share(point, i, j, settings) for point in design])
        row: dict[str, Any] = {"panel": f"{FACTORS[i]} / {FACTORS[j]}", "sampled_with_the_mga_filter": lowest(sampled, ids)}
        unrounded[key] = {"sampled_with_the_mga_filter": float(sampled.min())}
        counted = sampled
        if exact is not None:
            values = np.broadcast_to(exact({j: design[:, j], i: design[:, i]}, lower, upper), (len(design),))
            row["renderer_function"] = lowest(values, ids)
            unrounded[key]["renderer_function"] = float(values.min())
            row["largest_difference_between_methods"] = round(float(np.abs(values - sampled).max()), 6)
            counted = values
        row["conditions_under_the_pass_share"] = int((counted < min_pass_share).sum())
        panels[key] = row
    return panels, unrounded


def load_inputs(mga_root: Path) -> tuple[np.ndarray, list[str], np.ndarray, np.ndarray]:
    """The 69 delivered conditions in mM, their identifiers, and the declared bounds, all read under mga_root."""
    if changed_inputs(mga_root):
        raise SystemExit(f"inputs are missing or differ from the pinned ones: {changed_inputs(mga_root)}; stopping")
    producer = mga_root / PRODUCER  # the file the renderer imports, pinned in ALL_INPUT_SHA256 (#1959)
    spec = importlib.util.spec_from_file_location("figure3_contour_source", producer)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot import {producer}")
    source = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = source
    spec.loader.exec_module(source)
    data = source.load_delivered(delivered_csv=mga_root / source.DEFAULT_DELIVERED_CSV,
                                 executed_csv=mga_root / source.DEFAULT_EXECUTED_CSV,
                                 archive_path=mga_root / source.DEFAULT_DELIVERED_ARCHIVE)
    if tuple(data.factor_names) != FACTORS or len(data.design) != 69:
        raise SystemExit(f"unexpected factors or conditions: {data.factor_names}, {len(data.design)}")
    with tarfile.open(mga_root / ARCHIVE, "r:gz") as tar:
        handle = tar.extractfile("plate_designs_v10_maxprooptblock_long/factors_v10.json")
        if handle is None:
            raise SystemExit("factors_v10.json is not a file in the archive")
        factors = json.loads(handle.read())
    if tuple(f["name"] for f in factors) != FACTORS:
        raise SystemExit(f"unexpected factors in the archive: {[f['name'] for f in factors]}")
    lower = np.array([float(f["min"]) for f in factors])
    upper = np.array([float(f["max"]) for f in factors])
    return data.design[list(FACTORS)].to_numpy(dtype=float), [str(c) for c in data.design["Condition_ID"]], lower, upper


def renderer_function(renderer: Path) -> Any:
    """rule_pass_share() of the pinned renderer."""
    if sha256(renderer) != RENDERER_SHA256:
        raise SystemExit(f"the renderer's SHA-256 is not {RENDERER_SHA256}; stopping")
    spec = importlib.util.spec_from_file_location("render_figure3_rule_areas", renderer)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot import {renderer}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.rule_pass_share


def main() -> int:
    """Parse the arguments, compute, and report."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--mga-root", type=Path, required=True)
    parser.add_argument("--renderer", type=Path, help="the pinned rule-areas renderer, for its exact pass share")
    parser.add_argument("--min-pass-share", type=float, default=0.05,
                        help="the pass share the figure was drawn with; conditions under it are counted")
    parser.add_argument("--output", type=Path, help="also write the result to this file, outside the checkout")
    args = parser.parse_args()
    design, ids, lower, upper = load_inputs(args.mga_root.resolve())
    exact = renderer_function(args.renderer.resolve()) if args.renderer else None
    panels, unrounded = shares_by_panel(design, ids, lower, upper, exact, args.min_pass_share)
    method = "renderer_function" if exact is not None else "sampled_with_the_mga_filter"
    key = min(panels, key=lambda k: unrounded[k][method])
    result = {
        "delivered_conditions": len(design),
        "sampled_settings_per_condition": 2 ** SAMPLE_LOG2,
        "sample_seed": SAMPLE_SEED,
        "min_pass_share": args.min_pass_share,
        "conditions_under_the_pass_share_total": sum(row["conditions_under_the_pass_share"] for row in panels.values()),
        "lowest_of_all": {"method": method, "panel": panels[key]["panel"]} | panels[key][method],
        "panels": panels,
        "script_sha256": sha256(Path(__file__)),
        "renderer_sha256": RENDERER_SHA256 if exact is not None else None,
        "inputs_sha256": ALL_INPUT_SHA256,
        "versions": {"numpy": np.__version__, "scipy": scipy.__version__},
    }
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
