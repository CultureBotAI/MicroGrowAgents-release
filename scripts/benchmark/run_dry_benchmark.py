#!/usr/bin/env python3
"""Dry retrospective benchmark for MicroGrowAgents (no new wet-lab).

Answers the hostile-reviewer "no benchmark" attack by comparing how well
simpler baselines predict the Round-2 integrated-biomass outcome from the six
designed media factors, on HELD-OUT conditions.

Design rationale (honest):
  - We do NOT do a cross-round (R1->R2) benchmark: Round-1 used single-channel
    OD600 at 600 nm and Round-2 used Biolog turbidity, a measurement-modality
    switch that drives the ~zero cross-round rank correlation (Spearman rho
    -0.109). Predicting R2 AUC from R1 would conflate model error with
    instrument incompatibility. We therefore benchmark WITHIN Round-2 using
    leave-one-condition-out cross-validation (LOOCV): each condition is held out,
    the model is trained on the other 69, and we measure how well it predicts
    the held-out condition.
  - Baselines: naive (predict training mean), RandomForest, GradientBoosting,
    GaussianProcess. We also read a metric table of the project's ART run when one
    exists for the target channel, and print its first rows into the report. By
    default that is `metric_<channel>.csv`, ART's training-fit table; ART's
    cross-validated table is `cv_metric_<channel>.csv`. No figure of this benchmark
    is computed from it (#1812). We also attempt a
    mechanistic FBA baseline on the real cobrapy genome-scale model.
  - Metrics: R2, MAE, Spearman rank correlation (does the model order conditions
    correctly?), and Precision@5 (of the model's top-5 predicted conditions, how
    many are in the true top-5 by measured AUC — i.e. winner recovery).

Target channel (#717)
---------------------
Round 2 was read at 590 nm and 740 nm; the project reports 590 nm as its
primary growth channel. `--target` selects the column (default AUC_590_mean).
The archived 740 nm run the manifest registered in 2026-08 lives in
outputs/table_s2_benchmark/ and is never the default output directory.

Naive baseline (#717)
---------------------
The original script filled the naive row with the mean of ALL conditions,
including the held-out one, which forces R2 to exactly 0 by construction. The
default is now the fold-wise training mean (`--naive fold`), which is the
actual held-out floor and comes out slightly negative: for n conditions,
R2 = 1 - (n/(n-1))^2, i.e. -0.029 at n = 70. `--naive global` reproduces the
archived leaky row and exists only to replay that record.

Outputs (under --output-dir): benchmark_results.{tsv,md} and RUN_METADATA.json,
which names the target channel, the naive mode and the library versions.
"""

import argparse
import csv
import json
import warnings
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, ConstantKernel, WhiteKernel
from sklearn.model_selection import LeaveOneOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

# VENDORED INTO MicroGrowAgents 2026-08-04 (#180) from
# repo-research-writer/manuscript/MicroGrowAgents_v8/benchmark/run_dry_benchmark.py, which
# hardcoded an absolute path to one laptop and so could not be replayed anywhere else
# (the manuscript/ directory is gitignored there, so the script was committed in NO
# repository at all). Resolving from __file__ makes it runnable from any checkout.
# #717: the manuscript-side copy later moved to AUC_590 while this one stayed at AUC_740;
# the target is now a CLI parameter so one script serves both channels.
REPO = Path(__file__).resolve().parents[2]
MERGED = REPO / "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv"
ART_CV_DIR = REPO / "outputs/round3_recommendations/art_dbtl3/results/dbtl3"
FBA_MODEL = REPO / "data/processed/models/consensus/SAMN02604258_AM1_consensus.xml"
DEFAULT_OUT = REPO / "outputs/table_s2_benchmark_590"

FACTORS = ["Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ"]
TARGETS = ("AUC_590_mean", "AUC_740_mean")


def load(merged: Path, target: str):
    with open(merged, newline="") as fh:
        rows = list(csv.DictReader(fh))
    rows = [r for r in rows if r.get(target) not in (None, "", "NA")]
    X = np.array([[float(r[f]) for f in FACTORS] for r in rows])
    y = np.array([float(r[target]) for r in rows])
    names = [r["condition"] for r in rows]
    return X, y, names


def loocv(model_fn, X, y):
    """Leave-one-condition-out predictions."""
    loo = LeaveOneOut()
    pred = np.zeros_like(y)
    # The module-level filter does not survive pytest's warnings-as-errors; the GP
    # kernel routinely hits its length-scale bound on small folds and that is not
    # an error here.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for tr, te in loo.split(X):
            m = model_fn()
            m.fit(X[tr], y[tr])
            pred[te] = m.predict(X[te])
    return pred


def metrics(y, pred, k=5):
    ss_res = np.sum((y - pred) ** 2)
    ss_tot = np.sum((y - y.mean()) ** 2)
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    mae = np.mean(np.abs(y - pred))
    # Spearman is undefined when predictions are (near-)constant — report NaN
    # rather than the degenerate value scipy returns.
    rho = float("nan") if np.std(pred) < 1e-9 else spearmanr(y, pred).correlation
    true_topk = set(np.argsort(y)[-k:])
    pred_topk = set(np.argsort(pred)[-k:])
    p_at_k = len(true_topk & pred_topk) / k
    return r2, mae, rho, p_at_k


def models():
    def gp():
        # Standardize features first — the six factors span ~0.001 (PQQ) to ~150
        # (Methanol), which makes a shared-scale RBF underfit badly without scaling.
        kern = ConstantKernel(1.0) * RBF(length_scale=np.ones(len(FACTORS))) + WhiteKernel(1e-2)
        return make_pipeline(
            StandardScaler(),
            # random_state=0 (#743): n_restarts_optimizer draws its restart points from
            # the GLOBAL numpy RNG when random_state is None, so this row was reseeded
            # from OS entropy on every process. It usually reached the same optimum --
            # which is why "consecutive runs are byte-identical" held and the manifest
            # said SEEDED_STOCHASTIC -- but not always: over 12 draws at 740 nm, R2
            # ranged 0.4989-0.5616 and Precision@5 fell from 1.00 to 0.80 once. Seeding
            # pins the modal optimum, which is the one the archived table recorded.
            GaussianProcessRegressor(kernel=kern, normalize_y=True, alpha=1e-6,
                                     n_restarts_optimizer=5, random_state=0))
    return {
        "RandomForest": lambda: RandomForestRegressor(n_estimators=300, random_state=0),
        "GradientBoosting": lambda: GradientBoostingRegressor(n_estimators=300, random_state=0),
        "GaussianProcess": gp,
    }


class _Mean:
    def fit(self, X, y):
        self.m = y.mean()
        return self

    def predict(self, X):
        return np.full(len(X), self.m)


def naive_predictions(X, y, mode: str):
    """The floor every learned model must beat.

    'fold': each held-out condition is predicted by the mean of the OTHER
    conditions -- the only version that is actually held out.
    'global': the mean of all conditions including the held-out one; R2 is 0
    by construction. Kept solely to replay the archived table (#717)."""
    if mode == "fold":
        return loocv(_Mean, X, y)
    if mode == "global":
        return np.full_like(y, y.mean())
    raise ValueError(f"unknown naive mode {mode!r}")


def naive_label(mode: str) -> str:
    return {"fold": "Naive (fold mean)", "global": "Naive (global mean)"}[mode]


def art_leaderboard(art_cv: Path | None):
    if art_cv is None or not art_cv.exists():
        return None
    with open(art_cv, newline="") as fh:
        rows = list(csv.DictReader(fh))
    # columns vary; find model + R2/score columns heuristically
    out = []
    for r in rows:
        d = {k.strip(): v for k, v in r.items()}
        out.append(d)
    return out


def fba_baseline(X, y, names, fba_model: Path, target: str):
    """Best-effort mechanistic baseline: vary the FBA model's media exchange
    bounds in proportion to each condition's designed concentrations, solve for
    biomass, and rank-correlate predicted growth vs measured AUC. Returns
    (status, rho) — status explains any failure honestly rather than fabricating."""
    try:
        import cobra
    except Exception as e:
        return f"cobra unavailable ({e})", None
    try:
        model = cobra.io.read_sbml_model(str(fba_model))
    except Exception as e:
        return f"model load failed ({e})", None

    # Map designed factors to model exchange reaction ids (those present).
    exmap = {"Methanol": "EX_meoh_e", "Succinate": "EX_succ_e",
             "Phosphates": "EX_pi_e", "CoCl2": "EX_cobalt2_e"}
    have = {f: rid for f, rid in exmap.items() if model.reactions.has_id(rid)}
    if not have:
        return "no mappable media exchanges in model", None

    # Establish a minimal methanol medium: open core inorganic uptakes, set a
    # biomass objective if present.
    biomass = [r for r in model.reactions if "biomass" in r.id.lower()]
    if biomass:
        model.objective = biomass[0]

    # Open a baseline set of uptakes so the model is feasible, then scale the
    # mapped exchanges per condition.
    base_open = ["EX_o2_e", "EX_h2o_e", "EX_h_e", "EX_so4_e", "EX_k_e",
                 "EX_mg2_e", "EX_fe2_e", "EX_fe3_e", "EX_ca2_e", "EX_cl_e",
                 "EX_nh4_e", "EX_pi_e", "EX_cobalt2_e", "EX_zn2_e", "EX_mn2_e",
                 "EX_cu2_e", "EX_mobd_e", "EX_ni2_e"]
    for rid in base_open:
        if model.reactions.has_id(rid):
            model.reactions.get_by_id(rid).lower_bound = -10.0

    preds_list = []
    Xcols = {f: X[:, i] for i, f in enumerate(FACTORS)}
    # normalize each mapped factor to [0,1] across conditions for flux scaling
    norm = {f: (Xcols[f] - Xcols[f].min()) / (np.ptp(Xcols[f]) + 1e-9) for f in have}
    feasible = 0
    for i in range(len(y)):
        with model:
            for f, rid in have.items():
                # scale uptake bound between -1 and -20 by relative concentration
                ub = -(1.0 + 19.0 * norm[f][i])
                model.reactions.get_by_id(rid).lower_bound = ub
            try:
                val = model.slim_optimize()
            except Exception:
                val = float("nan")
            if val is not None and np.isfinite(val):
                feasible += 1
            preds_list.append(val if (val is not None and np.isfinite(val)) else np.nan)
    preds = np.array(preds_list)
    if feasible < 0.5 * len(y) or np.all(~np.isfinite(preds)):
        return (f"model infeasible for {len(y)-feasible}/{len(y)} conditions under simple "
                f"medium mapping; FBA baseline not reportable without a curated minimal-medium "
                f"definition", None)
    mask = np.isfinite(preds)
    if np.std(preds[mask]) < 1e-9:
        return (f"feasible for {feasible}/{len(y)} conditions, but biomass flux is "
                f"undifferentiated across conditions (identical optimum) — a stoichiometric "
                f"FBA with simple exchange-bound scaling does not discriminate the Round-2 "
                f"growth ranking without uptake-kinetics or curated minimal-medium constraints", None)
    rho = spearmanr(y[mask], preds[mask]).correlation
    return f"feasible {feasible}/{len(y)} conditions", rho


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", choices=TARGETS, default="AUC_590_mean",
                        help="integrated-biomass column to predict (default: the 590 nm "
                             "channel the project reports as primary)")
    parser.add_argument("--naive", choices=("fold", "global"), default="fold",
                        help="naive baseline: fold-wise training mean (held out) or the "
                             "leaky global mean (archived-table replay only)")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--merged", type=Path, default=MERGED)
    parser.add_argument("--fba-model", type=Path, default=FBA_MODEL)
    parser.add_argument("--art-cv", type=Path, default=None,
                        help="ART metric table CSV; default metric_<channel>.csv (ART's "
                             "training-fit table) beside the other ART outputs when it "
                             "exists for the target channel")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    target = args.target
    channel = target.replace("_mean", "")
    art_cv = args.art_cv if args.art_cv is not None else ART_CV_DIR / f"metric_{channel}.csv"
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)

    X, y, names = load(args.merged, target)
    print(f"Loaded {len(y)} Round-2 conditions, {len(FACTORS)} factors, target={target}, naive={args.naive}")
    results = []
    naive_pred = naive_predictions(X, y, args.naive)
    r2n, maen, _, _ = metrics(y, naive_pred)
    results.append({"model": naive_label(args.naive), "R2": r2n, "MAE": maen,
                    "Spearman_rho": float("nan"), "Precision@5": 5 / len(y)})
    print(f"  {naive_label(args.naive):22s} R2={r2n:+.3f}  MAE={maen:.3f}  rho=  n/a   P@5={5/len(y):.2f} (chance)")
    for label, fn in models().items():
        pred = loocv(fn, X, y)
        r2, mae, rho, pak = metrics(y, pred)
        results.append({"model": label, "R2": r2, "MAE": mae,
                        "Spearman_rho": rho, "Precision@5": pak})
        print(f"  {label:22s} R2={r2:+.3f}  MAE={mae:.3f}  rho={rho:+.3f}  P@5={pak:.2f}")

    fba_status, fba_rho = fba_baseline(X, y, names, args.fba_model, target)
    print(f"  FBA (mechanistic):     {fba_status}" + (f"  rho={fba_rho:+.3f}" if fba_rho is not None else ""))

    art = art_leaderboard(art_cv)

    # write TSV
    with open(out / "benchmark_results.tsv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["model", "R2", "MAE", "Spearman_rho", "Precision@5"], delimiter="\t")
        w.writeheader()
        for r in results:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})

    # write markdown
    with open(out / "benchmark_results.md", "w") as f:
        f.write(f"# Dry retrospective benchmark — Round-2 {channel} prediction (LOOCV)\n\n")
        f.write(f"Held-out leave-one-condition-out CV over {len(y)} Round-2 conditions; "
                f"predict integrated biomass ({channel}) from the six designed media factors. "
                f"Higher R2/Spearman/Precision@5 and lower MAE are better.\n\n")
        f.write("| Model | R² | MAE | Spearman ρ | Precision@5 (winner recovery) |\n")
        f.write("|---|---:|---:|---:|---:|\n")
        for r in sorted(results, key=lambda d: (-(d["R2"] if np.isfinite(d["R2"]) else -9))):
            rho_s = "n/a" if not np.isfinite(r["Spearman_rho"]) else f"{r['Spearman_rho']:+.3f}"
            f.write(f"| {r['model']} | {r['R2']:+.3f} | {r['MAE']:.3f} | {rho_s} | {r['Precision@5']:.2f} |\n")
        f.write(f"\n**Mechanistic FBA baseline:** {fba_status}")
        if fba_rho is not None:
            f.write(f" (Spearman ρ vs {channel} = {fba_rho:+.3f})")
        f.write("\n\n")
        if args.naive == "global":
            f.write("**Interpretation.** A naive mean-predictor has R²≈0 by construction; ")
        else:
            f.write("**Interpretation.** The naive fold-mean predictor is the true held-out "
                    "floor — slightly negative, 1 − (n/(n−1))², because each fold's mean is "
                    "estimated without the held-out condition; ")
        f.write("any model materially above it shows the six designed factors carry "
                "real, learnable signal about Round-2 growth, and the rank/Precision@5 "
                "columns show whether a model recovers the actual top conditions — the "
                "operational question for design.\n\n")
        if art:
            # Until 2026-11-25 this section was headed "cross-validation" whatever file was
            # read; the default file is ART's training-fit table (#1812).
            f.write("## ART metric table (project artifact)\n\n")
            f.write(f"From `{art_cv.relative_to(REPO) if art_cv.is_relative_to(REPO) else art_cv}` "
                    "(independent ART pipeline run). ART writes its training-fit metrics to "
                    "`metric_<channel>.csv` and its cross-validated metrics to "
                    "`cv_metric_<channel>.csv`; the file named here says which these are. "
                    "No figure of this benchmark is computed from it. First rows:\n\n")
            keys = list(art[0].keys())
            f.write("| " + " | ".join(keys) + " |\n")
            f.write("|" + "|".join(["---"] * len(keys)) + "|\n")
            for r in art[:8]:
                f.write("| " + " | ".join(str(r.get(k, "")) for k in keys) + " |\n")
        else:
            f.write(f"No pre-computed ART leaderboard exists for {channel} "
                    f"(looked for `{art_cv.name}`); the ART comparison row is omitted.\n")

    import sklearn
    metadata = {
        "target": target,
        "channel": channel,
        "naive_mode": args.naive,
        "n_conditions": int(len(y)),
        "factors": FACTORS,
        "merged_csv": str(args.merged.relative_to(REPO)) if args.merged.is_relative_to(REPO) else str(args.merged),
        "art_cv": (str(art_cv.relative_to(REPO)) if art_cv.is_relative_to(REPO) else str(art_cv)) if art else None,
        "sklearn": sklearn.__version__,
        "numpy": np.__version__,
    }
    with open(out / "RUN_METADATA.json", "w") as f:
        json.dump(metadata, f, indent=2)
    print(f"\nWrote {out/'benchmark_results.tsv'}, {out/'benchmark_results.md'} and RUN_METADATA.json")


if __name__ == "__main__":
    main()
