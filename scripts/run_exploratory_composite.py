#!/usr/bin/env python3
"""Run the pre-specified composite-variable follow-up to the exploratory ANOVA (post hoc).

Plan of record: provenance/exploratory/anova_composite_followup_v1.yaml (issue #1227; prose
companion docs/EXPLORATORY_ANOVA_COMPOSITE_PLAN.md). The parent analysis, its plan, its
amendments, inputs and loaders are reused from scripts/run_exploratory_anova.py.

Stages, in order:
  stage-a    design-only checks for both rounds; no response enters any model
  canary     every endpoint path (E1, E2, E4) on its real design with a planted composite
  stage-b    one endpoint (E1, E2 or E4) on its real response
  summarize  the labels side by side and their agreement across endpoints
  review     post hoc (after unblinding): the captured share of random composite sets of the
             same form, as a baseline; it never changes a label
  specificity  post hoc (after unblinding, issue #1241): where each composite's gain lies
             relative to the interaction span, the operating characteristics of the decision
             rule on the real E1 design, the design-only share inside the interaction columns
             and the random baseline restricted to the four constraint factors; it never
             changes a label
  specificity-2  post hoc (after unblinding, issues #1248-#1250): the operating
             characteristics at two noise calibrations with an added Co x PQQ truth, the
             noise-free shares behind them, the 60 osmolarity-shaped forms, the restricted
             baseline without copies of C123, and an elemental C:N union row; it never
             changes a label

Every stage refuses to run unless this plan, the parent plan and its amendments match their
pinned sha256, the git tree is clean and every input matches the parent plan's sha256. Each
stage writes a new directory and never overwrites one.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_exploratory_anova as parent  # noqa: E402

from microgrowagents.analysis import exploratory_composite as ec  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO / "outputs" / "exploratory" / "anova_composite_followup_20261007"
ENDPOINTS = ("E1", "E2", "E4")
#: Endpoints where the plan runs the MPOB_009 exclusion (round 2); round 1 reuses the ID.
OUTLIER_ENDPOINTS = ("E1", "E4")
#: Simulations per known truth in the specificity stage (stated in the report).
SPECIFICITY_SIMS = 100
#: The plan's bootstrap draws and CV repeats, used unchanged by the specificity simulations.
SPECIFICITY_B = parent.ea.N_BOOT
SPECIFICITY_CV_REPEATS = parent.ea.CV_REPEATS
#: Random sets per endpoint in the second specificity stage's baselines (as in the first).
SPECIFICITY_2_BASELINE_SETS = 2000
#: Noise calibrations of the second specificity stage: name and the condition left out.
CALIBRATIONS: tuple[tuple[str, str | None], ...] = (
    ("as_recorded", None), ("mpob009_excluded", ec.OUTLIER),
)
#: Truth names the first specificity stage recorded differently ("null" is a pandas NA token).
RENAMED_TRUTHS = {"null": "zero_surface"}
#: Settings that must match the first stage's for its runs to be reproducible row for row.
REPRODUCTION_SETTINGS = ("sims_per_truth", "simulation_seed", "bootstrap_draws", "cv_repeats",
                         "outlier", "additive_log_coef", "product_coef")


def load_composite_plan(repo: Path = REPO) -> dict[str, Any]:
    """This follow-up's plan, refused unless its bytes match the pinned sha256."""
    path = repo / ec.PLAN_RELPATH
    got = parent.sha256(path)
    if got != ec.PLAN_SHA256:
        raise SystemExit(f"Refusing to run: plan sha256 {got} != pinned {ec.PLAN_SHA256}")
    import yaml

    plan: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    pinned = plan["parent_plan"]
    if pinned["sha256"] != parent.ea.PLAN_SHA256 or pinned["amendments_sha256"] != parent.AMENDMENTS_SHA256:
        raise SystemExit("Refusing to run: the follow-up names a different parent plan or amendments")
    return plan


def _gate(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, Any], str, list[dict[str, Any]]]:
    plan = load_composite_plan()
    parent_plan = parent.load_plan()
    parent.load_amendments()
    head = parent.clean_tree()
    inputs = parent.verify_inputs(args.data_root, parent_plan)
    return plan, parent_plan, head, inputs


def _metadata(stage: str, args: argparse.Namespace, head: str, inputs: list[dict[str, Any]],
              started: str, **extra: Any) -> dict[str, Any]:
    lock = REPO / "uv.lock"
    return dict(
        stage=stage, endpoint=getattr(args, "endpoint", None), command=[sys.executable, *sys.argv],
        started_utc=started, finished_utc=parent.now(), code_revision=head,
        table_float_format=parent.TSV_FLOAT_FORMAT,
        plan=dict(path=ec.PLAN_RELPATH, sha256=ec.PLAN_SHA256),
        parent_plan=dict(path=parent.ea.PLAN_RELPATH, sha256=parent.ea.PLAN_SHA256,
                         amendments_sha256=parent.AMENDMENTS_SHA256),
        seeds=dict(bootstrap=parent.ea.SEED, cv_base=parent.ea.SEED), bootstrap_draws=parent.ea.N_BOOT,
        data_root=str(args.data_root), inputs=inputs,
        uv_lock_sha256=parent.sha256(lock) if lock.exists() else None,
        environment=parent.versions(), tree_clean=_tree_clean(), **extra,
    )


def _tree_clean() -> bool:
    """Whether the working tree is clean now (the gate refuses to start otherwise)."""
    try:
        parent.clean_tree()
    except SystemExit:
        return False
    return True


def load_endpoint(endpoint: str, data_root: Path, parent_plan: dict[str, Any],
                  *, blind: bool) -> tuple[pd.DataFrame, np.ndarray | None]:
    """An endpoint's wells (``blind`` loads no response where the loader allows it)."""
    spec = parent_plan["endpoints"][endpoint]
    if endpoint == "E1":
        return parent.load_e1(data_root, parent_plan, None if blind else spec["response"])
    if endpoint == "E4":
        return parent.load_e4(data_root, parent_plan, None if blind else spec["response"]), None
    # The round-1 loader recomputes its response to check it against the adopted table;
    # in a blind stage the response is replaced before any model sees it.
    return parent.load_e2(data_root, parent_plan, spec["response"]), None


def write_result(result: ec.CompositeResult, out: Path) -> list[str]:
    tables = {
        "cells_with_composites.tsv": result.cells, "composite_tests.tsv": result.tests,
        "robust_wald_hc2.tsv": result.robust, "composite_coefficients.tsv": result.coefficients,
        "information_criteria.tsv": result.information, "cv_summary.tsv": result.cv,
        "cv_paired.tsv": result.paired, "labels.tsv": result.labels,
    }
    if len(result.sensitivity):
        tables["sensitivity_tests.tsv"] = result.sensitivity
    for name, frame in tables.items():
        parent.write_tsv(frame, out / name)
    parent.write_json(out / "residual_beyond_c1.json", result.residual_c1)
    parent.write_json(out / "decision.json", dict(
        labels=result.labels.set_index("model").label.to_dict(), notes=result.notes))
    plot_result(result, out / "plots")
    return sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())


def plot_result(result: ec.CompositeResult, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)
    tests = result.tests.set_index("model")
    labels = result.labels.set_index("model").label
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    x = np.arange(len(tests))
    ax[0].bar(x, tests.captured_share, color="#9ecae1")
    ax[0].axhline(ec.CAPTURED_SHARE_RULE, color="red", ls="--", lw=0.8, label="decision threshold")
    ax[0].set_xticks(x)
    ax[0].set_xticklabels([f"{m}\n[{labels[m]}]" for m in tests.index], fontsize=7)
    ax[0].set(ylabel="share of the 15-df interaction SS", title="Interaction SS reproduced")
    ax[0].legend(fontsize=8)
    cv = result.cv
    ax[1].errorbar(range(len(cv)), cv.rmse_mean,
                   yerr=[cv.rmse_mean - cv.rmse_min, cv.rmse_max - cv.rmse_mean], fmt="o")
    ax[1].set_xticks(range(len(cv)))
    ax[1].set_xticklabels(cv.model, fontsize=8, rotation=30)
    ax[1].set(ylabel="out-of-fold RMSE", title="Grouped cross-validation (range over repeats)")
    fig.tight_layout()
    fig.savefig(out / "composites.png", dpi=130)
    plt.close(fig)


def stage_a(args: argparse.Namespace) -> None:
    started = parent.now()
    _, parent_plan, head, inputs = _gate(args)
    out = parent.new_directory(args.out / "design_only")
    plan_dir = args.out / "plan"
    if not plan_dir.exists():
        plan_dir.mkdir(parents=True)
        (plan_dir / Path(ec.PLAN_RELPATH).name).write_bytes((REPO / ec.PLAN_RELPATH).read_bytes())
    parent.write_json(args.out / "inputs_manifest.json", inputs)
    for label, endpoint in (("round2", "E1"), ("round1", "E2")):
        wells, _ = load_endpoint(endpoint, args.data_root, parent_plan, blind=True)
        cells = parent.ea.build_cells(wells.assign(y=0.0))
        sub = parent.new_directory(out / label)
        for name, frame in ec.design_only(cells).items():
            parent.write_tsv(frame, sub / f"{name}.tsv")
    parent.write_json(out / "run_metadata.json", _metadata("stage-a", args, head, inputs, started))


def canary(args: argparse.Namespace) -> None:
    started = parent.now()
    _, parent_plan, head, inputs = _gate(args)
    checks = {}
    for endpoint in ENDPOINTS:
        out = parent.new_directory(args.out / "canary" / endpoint)
        wells, failed = load_endpoint(endpoint, args.data_root, parent_plan, blind=True)
        wells = ec.synthetic_wells(wells, seed=parent.ea.SEED)
        result = ec.analyse(wells, exclude_wells=failed,
                            outlier=ec.OUTLIER if endpoint in OUTLIER_ENDPOINTS else None)
        files = write_result(result, out)
        planted = result.labels.set_index("model").label.loc["MQ_C2"]
        empty = [f for f in files if (out / f).stat().st_size == 0]
        checks[endpoint] = dict(planted_label=str(planted), files=len(files), empty=empty,
                                passed=bool(planted == "accounts_for_non_additivity_exploratory"
                                            and not empty))
        parent.write_json(out / "run_metadata.json", _metadata("canary", args, head, inputs, started))
    summary = dict(checks=checks, passed=all(c["passed"] for c in checks.values()))
    parent.write_json(args.out / "canary" / "canary_check.json", summary)
    print(json.dumps(summary, indent=2))
    if not summary["passed"]:
        raise SystemExit("Canary failed")


def stage_b(args: argparse.Namespace) -> None:
    started = parent.now()
    _, parent_plan, head, inputs = _gate(args)
    check = args.out / "canary" / "canary_check.json"
    if not check.exists() or not json.loads(check.read_text())["passed"]:
        raise SystemExit("Refusing to run stage B before a passing canary on every endpoint path")
    out = parent.new_directory(args.out / "results" / args.endpoint)
    wells, failed = load_endpoint(args.endpoint, args.data_root, parent_plan, blind=False)
    result = ec.analyse(wells, exclude_wells=failed,
                        outlier=ec.OUTLIER if args.endpoint in OUTLIER_ENDPOINTS else None)
    files = write_result(result, out)
    parent.write_json(out / "run_metadata.json",
                      _metadata("stage-b", args, head, inputs, started, files=files,
                                response=parent_plan["endpoints"][args.endpoint]["response"]))
    print(json.dumps(json.loads((out / "decision.json").read_text()), indent=2))


def summarize(args: argparse.Namespace) -> None:
    started = parent.now()
    _, _, head, inputs = _gate(args)
    for endpoint in ENDPOINTS:
        if not (args.out / "results" / endpoint / "run_metadata.json").exists():
            raise SystemExit(f"Missing results for {endpoint}")
    out = parent.new_directory(args.out / "summary")
    read: dict[str, str] = {}
    rows = []
    for endpoint in ENDPOINTS:
        res = args.out / "results" / endpoint
        labels = pd.read_csv(_hashed(args.out, res / "labels.tsv", read), sep="\t")
        coef = pd.read_csv(_hashed(args.out, res / "composite_coefficients.tsv", read), sep="\t")
        for row in labels.itertuples():
            terms = coef[coef.model == row.model]
            key = "comp:S2" if row.model == "MQ_C1" else None
            if row.model in ("MQ_C2", "MQ_C3"):
                key = "comp:logCN" if row.model == "MQ_C2" else "comp:logNP"
            sign = float(np.sign(terms.set_index("term").estimate.get(key, np.nan))) if key else np.nan
            rows.append(dict(endpoint=endpoint, model=row.model, label=row.label, sign=sign,
                             p_holm=row.p_holm, captured_share=row.captured_share))
    table = ec.agreement_with_e1(pd.DataFrame(rows))
    parent.write_tsv(table, out / "labels_by_endpoint.tsv")
    parent.write_json(out / "run_metadata.json", _metadata("summarize", args, head, inputs, started,
                                                           stage_b_tables_sha256=read))
    print(table.to_string(index=False))


def review(args: argparse.Namespace) -> None:
    started = parent.now()
    _, _, head, inputs = _gate(args)
    for endpoint in ENDPOINTS:
        if not (args.out / "results" / endpoint / "run_metadata.json").exists():
            raise SystemExit(f"Refusing to run the review before stage B finished for {endpoint}")
    out = parent.new_directory(args.out / "review" / "post_hoc_supplements")
    summary: dict[str, Any] = {
        "status": "post hoc, computed after unblinding; a baseline that qualifies the "
                  "pre-specified labels and never changes one",
    }
    read: dict[str, str] = {}
    for endpoint in ENDPOINTS:
        res = args.out / "results" / endpoint
        cells = _stage_b_cells(args.out, res, read)
        baseline = ec.random_composite_baseline(cells, cells.y.to_numpy(float))
        parent.write_tsv(baseline, out / f"{endpoint}_random_composite_baseline.tsv")
        tests = pd.read_csv(_hashed(args.out, res / "composite_tests.tsv", read),
                            sep="\t").set_index("model")
        summary[endpoint] = _baseline_summary(baseline.captured_share.to_numpy(float),
                                              float(tests.loc["MQ_C123", "captured_share"]))
    parent.write_json(out / "summary.json", summary)
    parent.write_json(out / "run_metadata.json", _metadata("review", args, head, inputs, started,
                                                           stage_b_tables_sha256=read))
    print(json.dumps(summary, indent=2))


def _hashed(root: Path, path: Path, read: dict[str, str]) -> Path:
    """Record a stage-B table's sha256 (keyed by its path under ``root``) before reading it."""
    read[str(path.relative_to(root))] = parent.sha256(path)
    return path


def _stage_b_cells(root: Path, res: Path, read: dict[str, str]) -> pd.DataFrame:
    """A stage-B cell table without its composite columns (they are rebuilt where needed)."""
    cells = pd.read_csv(_hashed(root, res / "cells_with_composites.tsv", read), sep="\t")
    return cells[[c for c in cells.columns if not c.startswith("comp:")]]


def _baseline_summary(shares: np.ndarray, real: float) -> dict[str, Any]:
    return dict(
        sets=int(len(shares)), real_C123_share=real,
        share_of_random_sets_at_or_above_real=float((shares >= real).mean()),
        share_of_random_sets_at_or_above_rule=float((shares >= ec.CAPTURED_SHARE_RULE).mean()),
        random_quantiles={str(q): float(np.quantile(shares, q)) for q in (0.05, 0.5, 0.95)},
    )


def specificity(args: argparse.Namespace) -> None:
    """Post hoc (#1241): does the label tell shared composites from factor-specific
    interactions on this design? It qualifies, and never changes, a pre-specified label."""
    started = parent.now()
    _, parent_plan, head, inputs = _gate(args)
    for endpoint in ENDPOINTS:
        if not (args.out / "results" / endpoint / "run_metadata.json").exists():
            raise SystemExit(f"Refusing to run the specificity review before stage B finished for {endpoint}")
    out = parent.new_directory(args.out / "review" / "post_hoc_specificity")
    read: dict[str, str] = {}
    settings = dict(sims_per_truth=SPECIFICITY_SIMS, simulation_seed=parent.ea.SEED,
                    bootstrap_draws=SPECIFICITY_B, cv_repeats=SPECIFICITY_CV_REPEATS,
                    outlier=ec.OUTLIER, truths=list(ec.SHARED_STREAM_TRUTHS),
                    additive_log_coef=ec.ADDITIVE_LOG_COEF, product_coef=ec.PRODUCT_COEF,
                    baseline_sets=2000, baseline_seed=parent.ea.SEED,
                    baseline_factors=list(ec.CONSTRAINT_FACTORS))
    summary: dict[str, Any] = {
        "status": "post hoc, computed after unblinding; qualifies the pre-specified labels "
                  "and never changes one",
        "settings": settings,
    }
    cells_by_endpoint = {}
    for endpoint in ENDPOINTS:
        res = args.out / "results" / endpoint
        cells = _stage_b_cells(args.out, res, read)
        cells_by_endpoint[endpoint] = cells
        y = cells.y.to_numpy(float)
        union = ec.union_diagnostic(ec.designs(cells), y)
        parent.write_tsv(union, out / f"{endpoint}_union_diagnostic.tsv")
        baseline = ec.random_composite_baseline(cells, y, factors=ec.CONSTRAINT_FACTORS)
        parent.write_tsv(baseline, out / f"{endpoint}_random_baseline_constraint_factors.tsv")
        tests = pd.read_csv(_hashed(args.out, res / "composite_tests.tsv", read),
                            sep="\t").set_index("model")
        c123 = union.set_index("model").loc["MQ_C123"]
        summary[endpoint] = dict(
            C123_union=dict(F=float(c123.union_F), df_num=int(c123.union_df_num),
                            df_den=int(c123.union_df_den), p=float(c123.union_p)),
            C123_gain_share_inside_span=float(c123.gain_share_inside_span),
            constraint_factor_baseline=_baseline_summary(
                baseline.captured_share.to_numpy(float),
                float(tests.loc["MQ_C123", "captured_share"])),
        )
    for label, endpoint in (("round2", "E1"), ("round1", "E2")):
        parent.write_tsv(ec.span_inside_interactions(cells_by_endpoint[endpoint]),
                         out / f"span_inside_interactions_{label}.tsv")
    wells, failed = load_endpoint("E1", args.data_root, parent_plan, blind=True)
    if failed is not None:
        by_condition = wells[failed].groupby("condition").size()
        summary["E1"]["fit_gate_failed_wells_by_condition"] = {
            str(k): int(v) for k, v in by_condition.items()}
        n_outlier = int((wells.condition == ec.OUTLIER).sum())
        summary["E1"]["all_outlier_wells_fail_fit_gate"] = bool(
            n_outlier > 0 and by_condition.get(ec.OUTLIER, 0) == n_outlier)
    runs = ec.operating_characteristics(
        wells, cells_by_endpoint["E1"], n_sims=SPECIFICITY_SIMS, seed=parent.ea.SEED,
        B=SPECIFICITY_B, cv_repeats=SPECIFICITY_CV_REPEATS, outlier=ec.OUTLIER, own_stream=False)
    parent.write_tsv(runs, out / "E1_operating_characteristics_runs.tsv")
    rates = ec.label_rates(runs)
    parent.write_tsv(rates, out / "E1_operating_characteristics_label_rates.tsv")
    cell_sd, well_sd = ec.noise_scale(cells_by_endpoint["E1"])
    summary["E1"]["noise"] = dict(cell_sd=cell_sd, well_sd=well_sd)
    summary["E1"]["accounts_rate"] = {
        truth: g.set_index("model").rate_accounts_for_non_additivity_exploratory.to_dict()
        for truth, g in rates.groupby("truth", sort=False)}
    parent.write_json(out / "summary.json", summary)
    parent.write_json(out / "run_metadata.json",
                      _metadata("specificity", args, head, inputs, started, settings=settings,
                                stage_b_tables_sha256=read,
                                files=sorted(str(p.relative_to(out)) for p in out.rglob("*")
                                             if p.is_file())))
    print(json.dumps(summary, indent=2))


def compare_runs(
    recorded: Path, new: Path, *, recorded_format: str = "%.10g",
) -> dict[str, Any]:
    """Compare numeric measures at the recorded precision and other fields exactly.

    ``identical`` retains exact cell-text agreement after the declared truth renames;
    ``agrees_at_recorded_precision`` distinguishes numerical agreement from that claim.
    Rows of truths the recorded table does not hold are left out, as before.
    """
    _table_float_format({"table_float_format": recorded_format})
    old = pd.read_csv(recorded, sep="\t", dtype=str, keep_default_na=False)
    old["truth"] = old["truth"].replace(RENAMED_TRUTHS)
    cur = pd.read_csv(new, sep="\t", dtype=str, keep_default_na=False)
    cur = cur[cur.truth.isin(set(old.truth))].reset_index(drop=True)
    out: dict[str, Any] = dict(rows_recorded=int(len(old)), rows_compared=int(len(cur)),
                               renamed_truths=RENAMED_TRUTHS, recorded_float_format=recorded_format)
    if list(old.columns) != list(cur.columns) or len(old) != len(cur):
        return {**out, "identical": False, "agrees_at_recorded_precision": False,
                "rows_differing": int(max(len(old), len(cur))),
                "rows_text_differing": int(max(len(old), len(cur))),
                "reason": "different columns or number of rows"}
    differs = old != cur
    text_differs = differs.any(axis=1)
    for column in ("p_holm", "captured_share", "parent_interaction_p"):
        if column not in old:
            continue
        for row in np.flatnonzero(differs[column].to_numpy()):
            try:
                value = float(cur.at[row, column])
            except ValueError:
                continue  # non-numeric or unavailable values must match exactly
            if np.isfinite(value) and recorded_format % value == old.at[row, column]:
                differs.at[row, column] = False
    numeric_differs = differs.any(axis=1)
    return {**out, "identical": bool(not text_differs.any()),
            "agrees_at_recorded_precision": bool(not numeric_differs.any()),
            "rows_differing": int(numeric_differs.sum()),
            "rows_text_differing": int(text_differs.sum())}


def _table_float_format(metadata: dict[str, Any]) -> str:
    """Pre-maintenance runs used 10 digits; new receipts state their writer explicitly."""
    precision = metadata.get("table_float_format", "%.10g")
    if precision not in ("%.10g", "%.17g"):
        raise ValueError(f"Unsupported recorded TSV float format: {precision!r}")
    return str(precision)


def _same_as_written(
    values: np.ndarray, recorded: pd.Series, *, recorded_format: str = "%.10g",
) -> bool:
    """Compare at the receipt's precision; never infer precision from a short cell."""
    _table_float_format({"table_float_format": recorded_format})
    return bool(len(values) == len(recorded)
                and all((recorded_format % v) == r for v, r in zip(values, recorded)))


def specificity_2(args: argparse.Namespace) -> None:
    """Post hoc (#1248-#1250): the second specificity review. It qualifies, and never
    changes, a pre-specified label; it reads earlier outputs and writes only a new directory."""
    started = parent.now()
    _, parent_plan, head, inputs = _gate(args)
    for endpoint in ENDPOINTS:
        if not (args.out / "results" / endpoint / "run_metadata.json").exists():
            raise SystemExit(f"Refusing to run the second specificity review before stage B finished for {endpoint}")
    first = args.out / "review" / "post_hoc_specificity"
    if not (first / "run_metadata.json").exists():
        raise SystemExit("Refusing to run the second specificity review before the first specificity stage")
    sims = SPECIFICITY_SIMS if getattr(args, "sims", None) is None else int(args.sims)
    boot = SPECIFICITY_B if getattr(args, "boot_draws", None) is None else int(args.boot_draws)
    repeats = (SPECIFICITY_CV_REPEATS if getattr(args, "cv_repeats", None) is None
               else int(args.cv_repeats))
    out = parent.new_directory(args.out / "review" / "post_hoc_specificity_2")
    read: dict[str, str] = {}
    earlier: dict[str, str] = {}
    recorded_metadata = json.loads(_hashed(args.out, first / "run_metadata.json", earlier).read_text())
    recorded_format = _table_float_format(recorded_metadata)
    supplements_metadata = json.loads(_hashed(
        args.out, args.out / "review" / "post_hoc_supplements" / "run_metadata.json", earlier,
    ).read_text())
    supplements_format = _table_float_format(supplements_metadata)
    deviation = dict(in_plan=False, kind="post hoc supplement computed after unblinding",
                     issues=[1248, 1249, 1250], changes_labels=False)
    settings: dict[str, Any] = dict(
        sims_per_truth=sims, simulation_seed=parent.ea.SEED, bootstrap_draws=boot,
        cv_repeats=repeats, outlier=ec.OUTLIER, truths=list(ec.TRUTHS),
        shared_stream_truths=list(ec.SHARED_STREAM_TRUTHS),
        own_stream_truths={t: [parent.ea.SEED, k] for t, k in ec.OWN_STREAM_TRUTHS.items()},
        additive_log_coef=ec.ADDITIVE_LOG_COEF, product_coef=ec.PRODUCT_COEF,
        calibrations={name: dict(excluded_condition=cond) for name, cond in CALIBRATIONS},
        baseline_sets=SPECIFICITY_2_BASELINE_SETS, baseline_seed=parent.ea.SEED,
        baseline_factors=list(ec.CONSTRAINT_FACTORS), tie_rule=ec.TIE_RULE,
        same_span_tolerance=ec.SAME_SPAN_TOLERANCE,
        elemental_carbon_weights=list(ec.ELEMENTAL_CARBON), renamed_truths=RENAMED_TRUTHS,
    )
    summary: dict[str, Any] = {
        "status": "post hoc, computed after unblinding (second specificity review); qualifies "
                  "the pre-specified labels and never changes one",
        "deviation": deviation, "settings": settings,
    }
    cells_by_endpoint = {}
    for endpoint in ENDPOINTS:
        res = args.out / "results" / endpoint
        cells = _stage_b_cells(args.out, res, read)
        pd.read_csv(_hashed(args.out, res / "composite_tests.tsv", read), sep="\t")
        cells_by_endpoint[endpoint] = cells
        y = cells.y.to_numpy(float)
        d = ec.designs(cells)
        tests = ec.composite_tests(d, y).set_index("model")       # in memory, same cells
        real = float(tests.loc["MQ_C123", "captured_share"])
        entry: dict[str, Any] = dict(real_shares_in_memory=tests.captured_share.to_dict())
        # restricted baseline without copies of C123 (m5); same draws as the first stage
        restricted = ec.random_composite_baseline(cells, y, n_sets=SPECIFICITY_2_BASELINE_SETS,
                                                  factors=ec.CONSTRAINT_FACTORS, flag_same_span=True)
        parent.write_tsv(restricted, out / f"{endpoint}_random_baseline_constraint_factors_flagged.tsv")
        dedup = ec.baseline_summary(restricted, real)
        dedup["same_span_set_ids"] = [int(k) for k in restricted.set[restricted.same_span_as_C123]]
        first_restricted = pd.read_csv(
            _hashed(args.out, first / f"{endpoint}_random_baseline_constraint_factors.tsv", earlier),
            sep="\t", dtype=str, keep_default_na=False)
        common = first_restricted[first_restricted.set.astype(int).isin(set(restricted.set))]
        mine = restricted.set_index("set").loc[common.set.astype(int), "captured_share"].to_numpy(float)
        dedup["reproduces_first_stage_draws"] = _same_as_written(
            mine, common.captured_share, recorded_format=recorded_format)
        dedup["first_stage_sets_compared"] = int(len(common))
        entry["constraint_factor_baseline_deduplicated"] = dedup
        # the all-factor default baseline stays as recorded; checked in memory only
        recorded_all = pd.read_csv(
            _hashed(args.out, args.out / "review" / "post_hoc_supplements"
                    / f"{endpoint}_random_composite_baseline.tsv", earlier),
            sep="\t", dtype=str, keep_default_na=False)
        rerun = ec.random_composite_baseline(cells, y, n_sets=SPECIFICITY_2_BASELINE_SETS,
                                             flag_same_span=True)
        all_factor = ec.baseline_summary(rerun, real)
        all_factor["reproduces_recorded"] = bool(
            rerun.set.astype(str).tolist() == recorded_all.set.tolist()
            and _same_as_written(rerun.captured_share.to_numpy(float), recorded_all.captured_share,
                                 recorded_format=supplements_format))
        all_factor["same_span_sets"] = int(rerun.same_span_as_C123.sum())
        entry["all_factor_baseline"] = all_factor
        # the 60 osmolarity-shaped forms (m4)
        forms = ec.osmolarity_forms(cells, y)
        parent.write_tsv(forms, out / f"{endpoint}_osmolarity_forms.tsv")
        osmo = ec.osmolarity_summary(forms)
        osmo["C1_matches_composite_tests"] = bool(
            np.isclose(osmo["C1_share"], float(tests.loc["MQ_C1", "captured_share"]), rtol=1e-9))
        entry["osmolarity_forms"] = osmo
        # elemental C:N for C2 (m4); the molecule ratio repeated beside it
        elemental = ec.union_diagnostic(ec.designs(cells, carbon_weights=ec.ELEMENTAL_CARBON), y)
        parent.write_tsv(elemental, out / f"{endpoint}_union_diagnostic_elemental_cn.tsv")
        for name, table in (("molecule_cn", ec.union_diagnostic(d, y)), ("elemental_cn", elemental)):
            rows = table.set_index("model")
            entry[f"union_{name}"] = {
                m: dict(F=float(rows.loc[m, "union_F"]), df_num=int(rows.loc[m, "union_df_num"]),
                        df_den=int(rows.loc[m, "union_df_den"]), p=float(rows.loc[m, "union_p"]),
                        gain_share_inside_span=float(rows.loc[m, "gain_share_inside_span"]))
                for m in ("MQ_C2", "MQ_C3", "MQ_C123")}
        summary[endpoint] = entry
    e1 = cells_by_endpoint["E1"]
    # noise-free shares behind the operating characteristics (M2, m1)
    products = ec.single_product_shares(e1)
    parent.write_tsv(products, out / "E1_noise_free_single_products.tsv")
    truths = ec.truth_decomposition(e1)
    parent.write_tsv(truths, out / "E1_noise_free_truths.tsv")
    shares = products.set_index("product").share_MQ_C123
    summary["E1"]["noise_free"] = dict(
        single_products=dict(median_C123_share=float(shares.median()),
                             at_least_half=shares[shares >= ec.CAPTURED_SHARE_RULE].round(4).to_dict(),
                             C123_share=shares.to_dict()),
        direction_averaged=ec.direction_averaged_share(e1),
        truths=truths.set_index("truth").to_dict("index"),
    )
    summary["E1"]["mpob009_in_m3"] = ec.outlier_residual(e1, ec.OUTLIER)
    # operating characteristics at both calibrations (M1, M2)
    wells, _ = load_endpoint("E1", args.data_root, parent_plan, blind=True)
    noise: dict[str, Any] = {}
    rates = []
    for name, excluded in CALIBRATIONS:
        cell_sd, well_sd = ec.noise_scale(e1, exclude=excluded)
        noise[name] = dict(excluded_condition=excluded, cell_sd=cell_sd, well_sd=well_sd)
        settings["calibrations"][name].update(cell_sd=cell_sd, well_sd=well_sd)
        runs = ec.operating_characteristics(wells, e1, n_sims=sims, seed=parent.ea.SEED, B=boot,
                                            cv_repeats=repeats, outlier=ec.OUTLIER,
                                            noise=(cell_sd, well_sd))
        parent.write_tsv(runs, out / f"E1_operating_characteristics_runs_{name}.tsv")
        rate = ec.label_rates(runs)
        rate.insert(0, "calibration", name)
        rates.append(rate)
    table = pd.concat(rates, ignore_index=True)
    parent.write_tsv(table, out / "E1_operating_characteristics_label_rates.tsv")
    summary["E1"]["noise"] = noise
    summary["E1"]["accounts_rate"] = {
        cal: {truth: g.set_index("model").rate_accounts_for_non_additivity_exploratory.to_dict()
              for truth, g in t.groupby("truth", sort=False)}
        for cal, t in table.groupby("calibration", sort=False)}
    summary["E1"]["parent_interaction_rate"] = {
        cal: t.groupby("truth", sort=False).parent_interaction_rate.first().to_dict()
        for cal, t in table.groupby("calibration", sort=False)}
    recorded_settings = recorded_metadata.get("settings", {})
    check: dict[str, Any] = dict(compared_settings=list(REPRODUCTION_SETTINGS))
    check["applicable"] = all(recorded_settings.get(k) == settings[k] for k in REPRODUCTION_SETTINGS)
    if check["applicable"]:
        check.update(compare_runs(
            _hashed(args.out, first / "E1_operating_characteristics_runs.tsv", earlier),
            out / "E1_operating_characteristics_runs_as_recorded.tsv", recorded_format=recorded_format))
    else:
        check["reason"] = "these settings differ from the recorded first stage's"
    summary["E1"]["reproduction_of_first_stage_runs"] = check
    parent.write_json(out / "summary.json", summary)
    parent.write_json(out / "run_metadata.json",
                      _metadata("specificity-2", args, head, inputs, started, settings=settings,
                                deviation=deviation, stage_b_tables_sha256=read,
                                earlier_outputs_sha256=earlier,
                                files=sorted(str(p.relative_to(out)) for p in out.rglob("*")
                                             if p.is_file())))
    print(json.dumps({k: summary["E1"][k] for k in ("accounts_rate", "reproduction_of_first_stage_runs")},
                     indent=2))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["stage-a", "canary", "stage-b", "summarize", "review",
                                          "specificity", "specificity-2"])
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--endpoint", choices=ENDPOINTS)
    parser.add_argument("--sims", type=int, default=None,
                        help=f"specificity-2 only: simulations per truth (default {SPECIFICITY_SIMS})")
    parser.add_argument("--boot-draws", type=int, default=None,
                        help=f"specificity-2 only: bootstrap draws (default {SPECIFICITY_B})")
    parser.add_argument("--cv-repeats", type=int, default=None,
                        help=f"specificity-2 only: CV repeats (default {SPECIFICITY_CV_REPEATS})")
    args = parser.parse_args(argv)
    if args.stage == "stage-b" and not args.endpoint:
        parser.error("stage-b needs --endpoint")
    stages = {"stage-a": stage_a, "canary": canary, "stage-b": stage_b, "summarize": summarize,
              "review": review, "specificity": specificity, "specificity-2": specificity_2}
    stages[args.stage](args)


if __name__ == "__main__":
    main()
