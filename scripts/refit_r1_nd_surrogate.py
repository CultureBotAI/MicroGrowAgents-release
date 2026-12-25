#!/usr/bin/env python3
"""Refit the round-1 Nd surrogate under kernels that cannot memorise, beside the frozen one (#770).

The round-1 arsenazo (Nd) optimisation run (``act:r1_nd_optimization``) fitted an isotropic
RBF GP with length-scale bounds (1e-2, 1e2), ``alpha=1e-6`` and no noise term to
``max_Nd_uM_absolute`` over the six designed factors. On that response the length scale
runs to the bottom of its bounds and the GP memorises every design point -- R2(train) 1.0,
constant prediction between points -- so the Sobol decomposition over the box sees a
constant surrogate and returns exact zeros. The #176 guard refuses to write such a table,
and #762/#769 recorded that the frozen table cannot be regenerated clean under the
producer's configuration. That is a fact about the kernel, not about the factors.

This script fits three surrogates side by side on the same scaled inputs and response and
reports, for each, what the producer never measured:

* ``producer``      -- the producer's exact kernel (the reference; expected to collapse)
* ``noise_floor``   -- isotropic RBF with a length-scale floor of 0.1 (scaled units) plus a
                       WhiteKernel noise term, so interpolation is penalised
* ``noise_floor_ard`` -- the same with one length scale per factor (ARD)

For each: the fitted kernel, R2 on the training points, **leave-one-condition-out R2**
(the number that says whether the surrogate predicts anything), the prediction spread at
the design points versus over 2,000 random points in the box (a memorising surrogate is
flat between points), and seeded Sobol S1/ST from SALib with the #176 degeneracy check
applied as a *report* rather than a refusal (``degenerate`` column), so a collapsed arm
is visible beside a working one instead of stopping the run.

It never touches the frozen directory: outputs go to ``--output-dir`` (default
``outputs/round1_nd_surrogate_refit/``). Whether any arm is worth registering as a new
activity beside ``act:r1_nd_optimization`` is the decision #770 asks for; the numbers
here are what the decision rests on.

Usage::

    uv run python scripts/refit_r1_nd_surrogate.py
    uv run python scripts/refit_r1_nd_surrogate.py --response Nd_uM_t3_absolute_mean
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from SALib.analyze import sobol as sobol_analyze
from SALib.sample import sobol as sobol_sample
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, ConstantKernel, WhiteKernel
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
from microgrowagents.analysis.figure_commands import assert_sensitivity_is_not_degenerate  # noqa: E402

ASEZURAN_DIR = REPO_ROOT / "outputs" / "plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute"
DEFAULT_STATS = ASEZURAN_DIR / "v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "outputs" / "round1_nd_surrogate_refit"
FACTORS = ("Total_Phosphate_mM_first", "(NH4)2SO4_mM_first", "CoCl2_first", "Succinate_mM_first", "Methanol_mM_first", "PQQ_first")
DEFAULT_RESPONSE = "max_Nd_uM_absolute"  # what the frozen run used (#643 corrected the column, #762 refused the regen)
SEED = 42  # the producer's random_state and SOBOL_SEED
N_BOX = 2000
N_SOBOL = 4096


@dataclass
class Arm:
    arm: str
    kernel_spec: str
    fitted_kernel: str
    r2_train: float
    r2_loo: float
    pred_sd_design: float
    pred_sd_box: float
    response_sd: float
    n: int
    degenerate: bool
    #: The surrogate barely moves across the box (spread < 1% of the response's): its
    #: Sobol indices decompose numerical noise and must not be read as sensitivity.
    flat_surrogate: bool
    sobol_st_sum: float


def kernels() -> dict[str, Any]:
    c = ConstantKernel(1.0, (1e-3, 1e3))
    return {
        "producer": c * RBF(length_scale=1.0, length_scale_bounds=(1e-2, 1e2)),
        "noise_floor": c * RBF(length_scale=1.0, length_scale_bounds=(1e-1, 1e2)) + WhiteKernel(1e-2, (1e-5, 1e1)),
        "noise_floor_ard": c * RBF(length_scale=np.ones(len(FACTORS)), length_scale_bounds=(1e-1, 1e2)) + WhiteKernel(1e-2, (1e-5, 1e1)),
    }


def fit(kernel: Any, x: np.ndarray, y: np.ndarray, restarts: int) -> GaussianProcessRegressor:
    gp = GaussianProcessRegressor(kernel=kernel, n_restarts_optimizer=restarts, alpha=1e-6, normalize_y=True, random_state=SEED)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        gp.fit(x, y)
    return gp


def r2(y: np.ndarray, pred: np.ndarray) -> float:
    ss = float(np.sum((y - y.mean()) ** 2))
    return 1.0 - float(np.sum((y - pred) ** 2)) / ss if ss > 0 else float("nan")


def loo_predictions(kernel: Any, x: np.ndarray, y: np.ndarray, restarts: int) -> np.ndarray:
    pred = np.empty(len(y))
    for k in range(len(y)):
        keep = np.arange(len(y)) != k
        pred[k] = fit(kernel, x[keep], y[keep], restarts).predict(x[k : k + 1])[0]
    return pred


def sobol_table(gp: GaussianProcessRegressor, scaler: StandardScaler, bounds: list[tuple[float, float]]) -> pd.DataFrame:
    problem = {"num_vars": len(FACTORS), "names": list(FACTORS), "bounds": bounds}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pv = sobol_sample.sample(problem, N_SOBOL, calc_second_order=False, seed=SEED)
        yy = gp.predict(scaler.transform(pv))
        # SALib 1.5.2's seed= does not reach its bootstrap, so the global RNG has to be
        # seeded -- but it is restored afterwards, so importing this function cannot
        # silently reseed a caller's RNG (#805).
        state = np.random.get_state()
        try:
            np.random.seed(SEED)
            si = sobol_analyze.analyze(problem, yy, calc_second_order=False, seed=SEED)
        finally:
            np.random.set_state(state)
    return pd.DataFrame({"ingredient": list(FACTORS), "S1": si["S1"], "ST": si["ST"]})


def run(stats: Path, response: str, output_dir: Path, restarts: int, loo_restarts: int | None = None) -> pd.DataFrame:
    """``loo_restarts`` defaults to ``restarts`` so the folds score the same estimator as
    the reported fit (#803); both counts go to RUN_METADATA.json."""
    loo_restarts = restarts if loo_restarts is None else loo_restarts
    df = pd.read_csv(stats, sep="\t")
    missing = [c for c in (*FACTORS, response) if c not in df.columns]
    if missing:
        raise SystemExit(f"{stats.name} lacks column(s) {missing}")
    df = df.dropna(subset=[response])
    x = df[list(FACTORS)].to_numpy(dtype=float)
    y = df[response].to_numpy(dtype=float)
    scaler = StandardScaler().fit(x)
    xs = scaler.transform(x)
    bounds = [(float(x[:, i].min()), float(x[:, i].max())) for i in range(len(FACTORS))]
    rng = np.random.default_rng(SEED)
    box = np.column_stack([rng.uniform(lo, hi, N_BOX) for lo, hi in bounds])
    output_dir.mkdir(parents=True, exist_ok=True)
    rows: list[Arm] = []
    for name, kernel in kernels().items():
        gp = fit(kernel, xs, y, restarts)
        pred_design = gp.predict(xs)
        pred_box = gp.predict(scaler.transform(box))
        loo = loo_predictions(kernel, xs, y, loo_restarts)
        sob = sobol_table(gp, scaler, bounds)
        try:
            assert_sensitivity_is_not_degenerate(sob.assign(measurement=response))
            degenerate = False
        except Exception:  # noqa: BLE001 -- the guard's refusal IS the reported outcome here
            degenerate = True
        sob.to_csv(output_dir / f"sobol_{name}.csv", index=False)
        rows.append(
            Arm(
                arm=name, kernel_spec=str(kernel), fitted_kernel=str(gp.kernel_),
                r2_train=r2(y, pred_design), r2_loo=r2(y, loo),
                pred_sd_design=float(np.std(pred_design)), pred_sd_box=float(np.std(pred_box)),
                response_sd=float(np.std(y)), n=len(y), degenerate=degenerate,
                flat_surrogate=bool(np.std(pred_box) < 0.01 * np.std(y)), sobol_st_sum=float(np.sum(sob["ST"])),
            )
        )
        print(
            f"{name:16s} R2_train={rows[-1].r2_train:.3f} R2_loo={rows[-1].r2_loo:+.3f} "
            f"sd(design)={rows[-1].pred_sd_design:.3f} sd(box)={rows[-1].pred_sd_box:.3g} "
            f"degenerate={degenerate} flat={rows[-1].flat_surrogate} ST_sum={rows[-1].sobol_st_sum:.3f}  kernel={gp.kernel_}"
        )
    table = pd.DataFrame([asdict(r) for r in rows])
    table.to_csv(output_dir / "surrogate_comparison.csv", index=False, float_format="%.10g")
    (output_dir / "RUN_METADATA.json").write_text(json.dumps({
        "stats": str(stats.relative_to(REPO_ROOT)) if stats.is_relative_to(REPO_ROOT) else str(stats),
        "response": response, "factors": list(FACTORS), "n": int(len(y)), "seed": SEED,
        "n_box": N_BOX, "n_sobol": N_SOBOL, "restarts": restarts, "loo_restarts": loo_restarts, "issue": "#770",
    }, indent=2) + "\n")
    return table


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stats", type=Path, default=DEFAULT_STATS)
    ap.add_argument("--response", default=DEFAULT_RESPONSE)
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    ap.add_argument("--restarts", type=int, default=10, help="optimizer restarts for the reported fit")
    ap.add_argument("--loo-restarts", type=int, default=None, help="restarts per leave-one-out fold (default: same as --restarts, #803)")
    args = ap.parse_args(argv)
    if not args.stats.exists():
        print(f"missing input: {args.stats}", file=sys.stderr)
        return 2
    if args.output_dir.resolve() == ASEZURAN_DIR.resolve() or ASEZURAN_DIR.resolve() in args.output_dir.resolve().parents:
        print(f"refusing to write inside the frozen directory {ASEZURAN_DIR}", file=sys.stderr)
        return 2
    run(args.stats, args.response, args.output_dir, args.restarts, args.loo_restarts)
    print(f"wrote {args.output_dir}/surrogate_comparison.csv, sobol_<arm>.csv, RUN_METADATA.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
