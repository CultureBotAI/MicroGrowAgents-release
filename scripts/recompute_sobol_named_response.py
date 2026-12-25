#!/usr/bin/env python3
"""Recompute Sobol indices against an EXPLICITLY NAMED response (#535-era follow-up).

WHY. The reported Sobol tables were fit to a response nobody chose. The producer,
`generate_optimization_report.py`, falls back to `max_{measurement}_{mode}` when no bare
measurement column exists, caches the fitted GP, and reloads it on later runs without
recording or re-checking the response column. So the published indices rank factor
influence on a MAXIMUM ACROSS TIMEPOINTS -- round 2 the mean of each replicate's maximum
over 3.00/24.00/47.67 h, round 1 the maximum of condition means over 17/30/46 h -- and the
two rounds do not even form that maximum the same way.

That was recovered, not guessed: a fitted scikit-learn GP retains its normalised training
response, so ``y = gp.y_train_ * gp._y_train_std + gp._y_train_mean`` reconstructs what the
model actually saw. It matches `max_Abs740_absolute` at exactly zero difference and no
fixed-timepoint column at all.

WHAT THIS DOES DIFFERENTLY, and each point is a defect in the original:

  * the response column is a REQUIRED argument -- there is no fallback;
  * the Sobol sampler is SEEDED, so the result is reproducible (the producer's is not,
    which is why the published values cannot be reproduced to the last decimal);
  * every determinant is written beside the numbers: response column, wavelength and its
    evidence class, elapsed time, input file SHA256, seed, sample count, library versions;
  * no GP is cached or reloaded -- it is fit fresh from the named column.

SAFETY. This NEVER writes into an existing analysis directory. The published CSVs and GP
pickles are pinned in docs/pinned_figures_baseline.json and frozen in the round-1 manifest,
and `just verify-frozen-baseline` guards them. Output goes to a new directory, and the
script refuses to start if that directory already contains results unless --force is given.
Run `just verify-frozen-baseline` afterwards; it should still report 0 drifted.

Usage:
    uv run python scripts/recompute_sobol_named_response.py \
        --stats <replicate_statistics.tsv> --response max_Abs740_absolute \
        --wavelength 740 --evidence RECORDED_BY_INSTRUMENT \
        --elapsed "maximum across 3.00/24.00/47.67 h" \
        --out-dir outputs/sobol_named_response/r2_max740
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, ConstantKernel
from sklearn.preprocessing import StandardScaler

REPO = Path(__file__).resolve().parents[1]

#: The six designed factors, by PREFIX. The suffix is not stable across tables -- round 2
#: writes `CoCl2_first` and `PQQ_first` while the others carry `_mM_first` -- so hardcoding
#: full names silently drops factors. Resolved against the actual columns instead, and the
#: resolver fails loudly rather than proceeding with five of six.
FACTOR_PREFIXES = ["Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ"]


def resolve_factors(columns: list[str]) -> list[str]:
    """Map each factor prefix to exactly one column, preferring the `_first` per-condition value."""
    resolved = []
    for pref in FACTOR_PREFIXES:
        hits = [c for c in columns if c.startswith(pref) and c.endswith("_first")]
        if not hits:
            raise SystemExit(f"No `_first` column for factor {pref!r}. Columns seen: {columns[:15]}")
        if len(hits) > 1:
            raise SystemExit(f"Ambiguous columns for {pref!r}: {hits}")
        resolved.append(hits[0])
    return resolved


def _pkg_version(name: str) -> str:
    """SALib exposes no __version__; importlib.metadata is the portable route."""
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:
        return "unknown"


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stats", required=True, type=Path)
    ap.add_argument("--response", required=True, help="Response COLUMN. No fallback, by design.")
    ap.add_argument("--wavelength", required=True, help="nm")
    ap.add_argument("--evidence", required=True,
                    choices=["RECORDED_BY_INSTRUMENT", "ATTESTED_BY_PARTICIPANT", "INFERRED_NOT_OBSERVED"])
    ap.add_argument("--elapsed", required=True, help="Elapsed time, in hours, as it should be REPORTED.")
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--n-samples", type=int, default=1024)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    try:
        from SALib.analyze import sobol as sobol_analyze
        from SALib.sample import sobol as sobol_sample
    except ImportError:
        sys.exit("SALib not available — install it or run inside the project environment.")

    out = args.out_dir if args.out_dir.is_absolute() else REPO / args.out_dir
    if out.exists() and any(out.glob("*.csv")) and not args.force:
        sys.exit(f"{out} already holds results — refusing to clobber. Use --force if that is intended.")

    stats_path = args.stats if args.stats.is_absolute() else REPO / args.stats
    # Refuse to write anywhere near the inputs: the published artifacts are pinned and frozen.
    if out.resolve() == stats_path.parent.resolve() or stats_path.parent.resolve() in out.resolve().parents:
        sys.exit("Refusing to write into the source analysis directory — it is pinned and frozen.")

    df = pd.read_csv(stats_path, sep="\t")
    if args.response not in df.columns:
        sys.exit(f"Response column {args.response!r} not in {stats_path.name}. "
                 f"Candidates: {[c for c in df.columns if 'max_' in c or 'mean' in c][:12]}")
    FACTORS = resolve_factors(list(df.columns))
    print(f"  factors  : {', '.join(FACTORS)}")

    sub = df[FACTORS + [args.response]].dropna()
    X, y = sub[FACTORS].to_numpy(float), sub[args.response].to_numpy(float)
    print(f"  response : {args.response}  (n={len(y)}, range {y.min():.4f}–{y.max():.4f})")

    scaler = StandardScaler().fit(X)
    # GP CONFIGURATION MATCHES THE PRODUCER EXACTLY (generate_optimization_report.py:221-226):
    # isotropic RBF, alpha=1e-6, no noise kernel, 10 restarts, normalize_y. This matters more
    # than it looks -- the first cut of this script used an ARD kernel plus a WhiteKernel and
    # returned Phosphate ST 0.893 against the published 0.653. That gap was the MODEL, not the
    # response, and had it gone unnoticed the recomputed indices would have been presented as a
    # response change when most of the movement was a kernel change. random_state is added (the
    # producer has none) so the restarts are reproducible; that is a strict improvement.
    kernel = ConstantKernel(1.0, (1e-3, 1e3)) * RBF(length_scale=1.0, length_scale_bounds=(1e-2, 1e2))
    gp = GaussianProcessRegressor(kernel=kernel, n_restarts_optimizer=10, alpha=1e-6,
                                  normalize_y=True, random_state=args.seed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        gp.fit(scaler.transform(X), y)
    print(f"  GP fitted: R^2(train) = {gp.score(scaler.transform(X), y):.4f}")

    problem = {"num_vars": len(FACTORS), "names": FACTORS,
               "bounds": [[float(X[:, i].min()), float(X[:, i].max())] for i in range(X.shape[1])]}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        # SEEDED — the published run was not, which is why it cannot be reproduced exactly.
        param_values = sobol_sample.sample(problem, args.n_samples, calc_second_order=False, seed=args.seed)
        Y = gp.predict(scaler.transform(param_values))
        # #754: `seed=` reaches the index computation but NOT the bootstrap that produces
        # S1_conf/ST_conf -- SALib 1.5.2's analyze() draws those resamples from the global
        # numpy RNG, so two seeded calls in one process return different confidence
        # columns (measured: ST equal, ST_conf not). Seeding the global RNG here pins them
        # going forward. The recorded canary's conf values were one unseeded draw and are
        # not reproducible; the indices themselves reproduce to the digit.
        np.random.seed(args.seed)
        Si = sobol_analyze.analyze(problem, Y, calc_second_order=False, seed=args.seed)

    out.mkdir(parents=True, exist_ok=True)
    res = pd.DataFrame({
        "response_column": args.response,
        "wavelength_nm": args.wavelength,
        "wavelength_evidence": args.evidence,
        "elapsed_time": args.elapsed,
        "ingredient": FACTORS,
        "S1": Si["S1"], "S1_conf": Si["S1_conf"],
        "ST": Si["ST"], "ST_conf": Si["ST_conf"],
    }).sort_values("ST", ascending=False)
    res.to_csv(out / "sensitivity_sobol_named_response.csv", index=False)
    # The indices alone, without the bootstrap confidence columns: this is the artifact a
    # replay compares (#754). The full table above keeps the CIs for readers; they are not
    # what the claim rests on and were never reproducible across processes.
    res[["ingredient", "S1", "ST"]].to_csv(out / "sobol_indices.csv", index=False)

    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "response_column": args.response,
        "wavelength_nm": args.wavelength,
        "wavelength_evidence": args.evidence,
        "elapsed_time_as_reported": args.elapsed,
        "input_file": (str(stats_path.relative_to(REPO)) if REPO in stats_path.resolve().parents
                       else str(stats_path)),  # inputs may be assembled outside the repo
        "input_sha256": _sha256(stats_path),
        "n_conditions": int(len(y)),
        "seed": args.seed,
        "n_samples": args.n_samples,
        "calc_second_order": False,
        "gp_train_r2": float(gp.score(scaler.transform(X), y)),
        "versions": {"python": platform.python_version(),
                     "numpy": np.__version__, "pandas": pd.__version__,
                     "sklearn": __import__("sklearn").__version__,
                     "salib": _pkg_version("SALib")},
        "note": ("Recomputed against an explicitly named response. The PUBLISHED indices were fit "
                 "to a max-across-timepoints fallback that no one selected; they are retained, "
                 "pinned and frozen, and are NOT modified by this script."),
    }
    (out / "RUN_METADATA.json").write_text(json.dumps(meta, indent=2))

    print(f"\n  {'factor':28s} {'ST':>8s} {'S1':>8s}")
    for _, r in res.iterrows():
        print(f"  {r.ingredient:28s} {r.ST:8.3f} {r.S1:8.3f}")
    print(f"\n  -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
