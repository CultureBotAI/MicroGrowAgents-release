#!/usr/bin/env python3
"""Run the pre-specified exploratory ANOVA of ingredient effects on growth (post hoc).

Plan of record: provenance/exploratory/anova_factor_decomposition_v1.yaml (prose companion
docs/EXPLORATORY_ANOVA_PLAN.md). Amendments decided before any real response was fitted,
if any, live in provenance/exploratory/anova_factor_decomposition_v1_amendments.yaml.

Stages, in order:
  stage-a    design-only checks; no response enters any model
  canary     the stage-B path end to end on the real round-2 design, synthetic response
  stage-b    one endpoint (E1, E2 or E4) on its real response
  summarize  supplementary BH across endpoints and the run index
  review     post hoc robustness supplements asked for by the independent review; they
             qualify the pre-specified results and never feed a label or trigger

Every stage refuses to run unless the plan (and any amendments) match their pinned sha256,
the git tree is clean and every input matches the sha256 the plan records. Each stage
writes a new directory and never overwrites one. Inputs are read from --data-root (the
checkout that holds the gitignored data/ and outputs/ trees) and are never modified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from microgrowagents.analysis import exploratory_anova as ea

REPO = Path(__file__).resolve().parents[1]
AMENDMENTS_RELPATH = "provenance/exploratory/anova_factor_decomposition_v1_amendments.yaml"
#: Pinned once the amendments file exists; None means the plan's own settings apply.
AMENDMENTS_SHA256: str | None = "b2bb7a0e7cedeae168f2f6e1b4172d08cbbaaae0d4bc29eeea3624ac253c0b4e"
DEFAULT_OUT = REPO / "outputs" / "exploratory" / "anova_factor_decomposition_20261007"
ENDPOINT_INPUTS = {
    "E1": ("r2_per_well_590", "r2_condition_table", "r2_arsenazo_wide"),
    "E2": ("r1_plate1", "r1_plate2", "r1_plate3", "r1_per_well_reference"),
    "E4": ("r2_arsenazo_wide", "r2_condition_table"),
}
#: Planted surface for the canary (z-scale coefficients on the real round-2 design).
CANARY_COEF = {
    "lin:Phosphate": 0.4,
    "lin:Methanol": -0.3,
    "sq:Methanol": -0.25,
    "int:Phosphate:NH4": 0.35,
}
R1_RECOMPUTED = ("sparse_auc_observed_17_46", "sparse_auc_above_17h", "OD600_t3")
PACKAGES = ("numpy", "scipy", "pandas", "statsmodels", "matplotlib", "pyyaml")
TSV_FLOAT_FORMAT = "%.17g"


# --- provenance gates -----------------------------------------------------------------------


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_plan(repo: Path = REPO) -> dict[str, Any]:
    """The plan, refused unless its bytes match the pinned sha256."""
    path = repo / ea.PLAN_RELPATH
    got = sha256(path)
    if got != ea.PLAN_SHA256:
        raise SystemExit(f"Refusing to run: plan sha256 {got} != pinned {ea.PLAN_SHA256}")
    plan: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return plan


def load_amendments(
    repo: Path = REPO, pinned: str | None = AMENDMENTS_SHA256
) -> dict[str, Any] | None:
    """Pre-stage-B amendments, refused unless they match their pinned sha256."""
    path = repo / AMENDMENTS_RELPATH
    if pinned is None:
        if path.exists():
            raise SystemExit("Refusing to run: an amendments file exists but none is pinned")
        return None
    if not path.exists():
        raise SystemExit(f"Refusing to run: pinned amendments missing at {AMENDMENTS_RELPATH}")
    got = sha256(path)
    if got != pinned:
        raise SystemExit(f"Refusing to run: amendments sha256 {got} != pinned {pinned}")
    amendments: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return amendments


def named_pairs(amendments: dict[str, Any] | None, round_label: str) -> list[str]:
    """Pairs the plan names for the extrapolation qualifier (recorded in the amendments)."""
    return list((amendments or {}).get("extrapolation_named", {}).get(round_label, []))


def analysis_settings(amendments: dict[str, Any] | None) -> dict[str, str]:
    """Settings the decision rules read: the plan's, or the amended ones."""
    settings = {"boot_scheme": "raw", "trigger_se": "HC3"}
    if amendments:
        for key, value in amendments.get("settings", {}).items():
            if key not in settings:
                raise SystemExit(f"Refusing to run: unknown amended setting {key!r}")
            settings[key] = str(value)
    return settings


def clean_tree(repo: Path = REPO) -> str:
    """HEAD of a clean working tree; refuses when anything tracked or untracked differs."""
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True, check=True
    ).stdout
    if status.strip():
        raise SystemExit(f"Refusing to run: the working tree is not clean:\n{status}")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()


def verify_inputs(data_root: Path, plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Every plan input must exist under data_root with the recorded sha256."""
    rows, bad = [], []
    for key, spec in plan["inputs"].items():
        path = data_root / spec["path"]
        got = sha256(path) if path.exists() else None
        rows.append(
            dict(key=key, path=spec["path"], entity=spec.get("entity"), expected=spec["sha256"],
                 observed=got, bytes=path.stat().st_size if path.exists() else None)
        )
        if got != spec["sha256"]:
            bad.append(f"{key}: {spec['path']} ({got or 'missing'})")
    if bad:
        raise SystemExit("Refusing to run: inputs do not match the plan:\n" + "\n".join(bad))
    return rows


def new_directory(path: Path) -> Path:
    if path.exists() and any(path.iterdir()):
        raise SystemExit(f"Refusing to overwrite the non-empty directory {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def versions() -> dict[str, str]:
    out = {"python": sys.version.split()[0], "platform": platform.platform()}
    for name in PACKAGES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = "absent"
    return out


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, default=_jsonable) + "\n")


def _jsonable(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer, np.floating, np.bool_)):
        return value.item()
    raise TypeError(f"Not JSON serializable: {type(value)!r}")


def append_deviation(out: Path, entry: dict[str, Any]) -> None:
    """Append to the run's deviation log unless an identical entry is already there."""
    path = out / "deviations.jsonl"
    line = json.dumps(entry, sort_keys=True)
    existing = path.read_text().splitlines() if path.exists() else []
    if line not in existing:
        with path.open("a") as handle:
            handle.write(line + "\n")


# --- loaders ----------------------------------------------------------------------------


def _path(data_root: Path, plan: dict[str, Any], key: str) -> Path:
    return data_root / plan["inputs"][key]["path"]


def load_e1(data_root: Path, plan: dict[str, Any], response: str | None) -> tuple[pd.DataFrame, np.ndarray]:
    """Odin wells, checked against the pinned layout; second value marks fit-gate failures.

    The 590 nm table carries no factor levels. The separate arsenazo table supplies only
    a layout cross-check here, never a response: its rounded levels must agree with the
    rollup and its physical well/plate/condition assignments must match the Odin table.
    """
    per_well = pd.read_csv(_path(data_root, plan, "r2_per_well_590"), sep="\t")
    conditions = pd.read_csv(_path(data_root, plan, "r2_condition_table"))
    wells = ea.wells_round2(per_well, conditions, response)
    layout = pd.read_csv(_path(data_root, plan, "r2_arsenazo_wide"))
    if not set(ea.R2_COLUMNS.values()) <= set(layout.columns):
        raise ValueError("The round-2 layout must carry all six factor columns")
    layout_wells = ea.wells_round2(layout, conditions, None)
    if _layout_key(wells) != _layout_key(layout_wells):
        raise ValueError("The 590 nm well/plate/condition assignments disagree with the pinned layout")
    gate = per_well.assign(
        plate=per_well.Plate.astype(int), well=per_well.Well.astype(str),
        failed=~per_well.fit_quality_ok.astype(bool),
    )[["plate", "well", "failed"]]
    failed = wells[["plate", "well"]].merge(gate, on=["plate", "well"], how="left").failed
    if failed.isna().any():
        raise SystemExit("Some round-2 wells have no fit-gate record")
    return wells, failed.to_numpy(bool)


def _layout_key(wells: pd.DataFrame) -> set[tuple[str, int, tuple[int, int]]]:
    """Normalized assignments, refusing duplicate physical wells in either input."""
    keys = {(str(c), int(p), ea.parse_well(w)) for c, p, w in zip(wells.condition, wells.plate, wells.well)}
    locations = {(p, w) for _, p, w in keys}
    if len(locations) != len(wells):
        raise ValueError("Duplicate physical well assignments in the round-2 layout")
    return keys


def load_e4(data_root: Path, plan: dict[str, Any], response: str | None) -> pd.DataFrame:
    wide = pd.read_csv(_path(data_root, plan, "r2_arsenazo_wide"))
    conditions = pd.read_csv(_path(data_root, plan, "r2_condition_table"))
    return ea.wells_round2(wide, conditions, response)


def load_r1_table(data_root: Path) -> pd.DataFrame:
    """The three executed round-1 plate tables through the repository's own loader."""
    sys.path.insert(0, str(REPO / "scripts"))
    from check_round1_growth_nd_pairing import load_growth

    from analyze_growth_auc_primary import ROUND1

    table: pd.DataFrame = load_growth(data_root / ROUND1)
    return table


def load_e2(data_root: Path, plan: dict[str, Any], response: str) -> pd.DataFrame:
    """Round-1 wells, recomputed and required to equal the adopted per-well table."""
    sys.path.insert(0, str(REPO / "scripts"))
    from analyze_growth_auc_primary import round1_metrics

    wells, _ = round1_metrics(data_root)
    reference = pd.read_csv(_path(data_root, plan, "r1_per_well_reference"))
    joined = wells.merge(reference, on=["Plate", "Well"], suffixes=("", "_ref"), validate="1:1")
    if len(joined) != 288:
        raise SystemExit("Round-1 recomputation does not cover the 288 adopted wells")
    worst = max(
        float(np.abs(joined[c].to_numpy(float) - joined[f"{c}_ref"].to_numpy(float)).max())
        for c in R1_RECOMPUTED
    )
    if worst > 1e-12:
        raise SystemExit(f"Round-1 recomputation differs from the adopted table by {worst:g}")
    return ea.wells_round1(wells, response)


# --- writers --------------------------------------------------------------------------------


def write_tsv(frame: pd.DataFrame, path: Path) -> None:
    """Serialize future tables with enough precision to round-trip binary64 values."""
    frame.to_csv(path, sep="\t", index=False, float_format=TSV_FLOAT_FORMAT)


def write_result(result: ea.EndpointResult, out: Path, *, positions: bool) -> list[str]:
    """Write every table and plot of one endpoint; returns the files written."""
    tables = {
        "cells.tsv": result.cells,
        "coefficients_M3_plate.tsv": result.coefficients,
        "tests.tsv": result.tests,
        "global_tests.tsv": result.global_tests,
        "fractions.tsv": result.fractions,
        "cv_summary.tsv": result.cv_summary,
        "cv_ridge_lambda.tsv": pd.DataFrame(result.cv_lambdas).rename_axis("repeat").reset_index(),
        "sensitivity_coefficients.tsv": result.sensitivity,
        "sensitivity_tests.tsv": result.sensitivity_tests,
        "loco.tsv": result.loco,
        "loco_summary.tsv": result.loco_summary,
        "influence.tsv": result.influence,
        "diagnostic_flags.tsv": result.flags,
        "classification_interactions.tsv": result.pairs,
        "classification_curvature.tsv": result.curvature,
        "corners.tsv": result.corners,
    }
    tables.update({f"{k}.tsv": v for k, v in result.fallback_tables.items()})
    for name, frame in tables.items():
        write_tsv(frame, out / name)
    reml = {k: v for k, v in result.reml.items() if k not in {"beta", "se", "p"}}
    write_json(out / "reml_check.json", reml)
    write_json(out / "lack_of_fit.json", result.lack_of_fit)
    write_json(out / "well_context.json", result.well_context)
    write_json(out / "cv_paired.json", result.cv_paired)
    write_json(out / "decision.json", dict(
        global_non_additivity=result.global_label,
        fallback=result.fallback,
        triggers=result.triggers,
        settings=result.settings,
        notes=result.notes,
        interaction_labels=result.pairs.label.value_counts().to_dict(),
        curvature_labels=result.curvature.label.value_counts().to_dict(),
    ))
    plot_result(result, out / "plots", positions=positions)
    return sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())


def plot_result(result: ea.EndpointResult, out: Path, *, positions: bool) -> None:
    """Diagnostic and summary plots (matplotlib, headless)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import stats

    out.mkdir(parents=True, exist_ok=True)
    infl = result.influence
    cells = result.cells

    fig, ax = plt.subplots(1, 3, figsize=(15, 4.5))
    ax[0].scatter(infl.fitted, infl.studentized, s=14)
    ax[0].axhline(0, color="grey", lw=0.8)
    for lim in (-ea.STUDENTIZED_FLAG, ea.STUDENTIZED_FLAG):
        ax[0].axhline(lim, color="red", lw=0.8, ls="--")
    ax[0].set(xlabel="fitted cell mean", ylabel="externally studentized residual",
              title="Residuals vs fitted (M3+plate)")
    (osm, osr), _ = stats.probplot(infl.studentized, dist="norm")
    ax[1].scatter(osm, osr, s=14)
    ax[1].plot(osm, osm, color="grey", lw=0.8)
    ax[1].set(xlabel="normal quantile", ylabel="studentized residual", title="Normal QQ")
    ax[2].scatter(infl.leverage, infl.cooks_d, s=14)
    ax[2].axhline(result.settings["cooks_flag_threshold"], color="orange", ls="--", lw=0.8)
    ax[2].axhline(ea.COOKS_TRIGGER, color="red", ls="--", lw=0.8)
    ax[2].axvline(ea.LEVERAGE_FLAG, color="red", ls=":", lw=0.8)
    for _, row in result.flags.iterrows():
        ax[2].annotate(row.condition, (row.leverage, row.cooks_d), fontsize=7)
    ax[2].set(xlabel="leverage", ylabel="Cook's distance", title="Influence")
    fig.tight_layout()
    fig.savefig(out / "residual_diagnostics.png", dpi=130)
    plt.close(fig)

    fig, ax = plt.subplots(1, 2 if positions else 1, figsize=(10 if positions else 5, 4), squeeze=False)
    for plate, g in infl.groupby("plate"):
        ax[0, 0].scatter(np.full(len(g), plate) + np.linspace(-0.15, 0.15, len(g)), g.studentized, s=12)
    ax[0, 0].set(xlabel="plate", ylabel="studentized residual", title="Residuals by plate")
    if positions:
        ax[0, 1].scatter(cells.edge_fraction, infl.studentized, s=12)
        ax[0, 1].set(xlabel="edge-well fraction of the cell", ylabel="studentized residual",
                     title="Residuals by edge fraction (descriptive)")
    fig.tight_layout()
    fig.savefig(out / "residuals_by_plate_and_position.png", dpi=130)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5, 4))
    ax.scatter(cells.y, np.sqrt(cells.within_var), s=12)
    ax.set(xlabel="cell mean", ylabel="within-cell SD (4 wells)", title="Technical noise vs level")
    fig.tight_layout()
    fig.savefig(out / "within_cell_sd_vs_mean.png", dpi=130)
    plt.close(fig)

    coef = result.coefficients.set_index("term")
    for axis_scale in ("linear", "log10"):
        fig, axes = plt.subplots(2, 3, figsize=(13, 7))
        for a, factor in zip(axes.ravel(), ea.FACTORS):
            z = ea.factor_scores(cells)[factor].to_numpy()
            component = coef.loc[f"lin:{factor}", "estimate"] * z
            component = component + coef.loc[f"sq:{factor}", "estimate"] * z * z
            a.scatter(cells[factor], component + infl.resid, s=10)
            order = np.argsort(cells[factor].to_numpy())
            a.plot(cells[factor].to_numpy()[order], component[order], color="black", lw=1)
            if axis_scale == "log10":
                a.set_xscale("log")
            a.set(xlabel=f"{factor} (mM)", ylabel="component + residual")
        fig.suptitle(f"Component-plus-residual (linear + quadratic part), {axis_scale} axis")
        fig.tight_layout()
        fig.savefig(out / f"component_plus_residual_{axis_scale}.png", dpi=130)
        plt.close(fig)

    pairs = result.pairs.set_index("term")
    rows = coef.loc[list(ea.INT)]
    scheme = result.settings["boot_scheme_for_rules"]
    fig, ax = plt.subplots(figsize=(8, 6.5))
    ypos = np.arange(len(rows))[::-1]
    # Intervals are drawn from their own ends: a percentile interval need not contain the
    # point estimate, which error-bar lengths cannot express.
    ax.hlines(ypos + 0.12, rows.ci_low, rows.ci_high, color="C0", label="t 95% CI")
    ax.plot(rows.estimate, ypos + 0.12, "o", color="C0", ms=4)
    ax.hlines(ypos - 0.12, rows[f"boot_{scheme}_low"], rows[f"boot_{scheme}_high"], color="C1",
              label=f"wild bootstrap ({scheme}) 95%")
    ax.plot(rows.estimate, ypos - 0.12, "s", color="C1", ms=3)
    ax.axvline(0, color="grey", lw=0.8)
    ax.set_yticks(ypos)
    ax.set_yticklabels([f"{t[4:]}  [{pairs.loc[t, 'label']}]" for t in rows.index], fontsize=8)
    ax.set(xlabel="coefficient (response units per SD x SD)", title="Two-factor interactions in M3+plate")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "interaction_estimates.png", dpi=130)
    plt.close(fig)

    fr = result.fractions.set_index("quantity")
    keys = ["seq:lin", "seq:curv", "seq:int", "seq:res", "seq_alt:int", "seq_alt:curv",
            "unique:lin", "unique:curv", "unique:int", "overlap"]
    low = fr.loc[keys, f"boot_{scheme}_low"]
    high = fr.loc[keys, f"boot_{scheme}_high"]
    val = fr.loc[keys, "value"]
    fig, ax = plt.subplots(figsize=(9, 4))
    x = np.arange(len(keys))
    ax.bar(x, val, color="#9ecae1", label="estimate")
    ax.vlines(x, low, high, color="black", lw=1.2, label=f"wild bootstrap ({scheme}) 95%")
    ax.legend(fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(keys, rotation=40, ha="right", fontsize=8)
    ax.axhline(0, color="grey", lw=0.8)
    ax.set(ylabel="fraction of D = RSS(plate only)",
           title="Variance fractions (not renormalized; intervals may exclude a biased estimate)")
    fig.tight_layout()
    fig.savefig(out / "variance_fractions.png", dpi=130)
    plt.close(fig)

    cv = result.cv_summary
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.errorbar(range(len(cv)), cv.rmse_mean, yerr=[cv.rmse_mean - cv.rmse_min, cv.rmse_max - cv.rmse_mean],
                fmt="o")
    ax.axhline(cv.noise_ceiling_rmse.iloc[0], color="red", ls="--", lw=0.8, label="technical-noise floor")
    ax.set_xticks(range(len(cv)))
    ax.set_xticklabels(cv.model)
    ax.set(ylabel="out-of-fold RMSE (cell means)", title="Grouped cross-validation (range over repeats)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "cross_validation.png", dpi=130)
    plt.close(fig)


# --- stages -------------------------------------------------------------------------------


def _metadata(stage: str, args: argparse.Namespace, head: str, inputs: list[dict[str, Any]],
              settings: dict[str, str], started: str) -> dict[str, Any]:
    lock = REPO / "uv.lock"
    return dict(
        stage=stage,
        endpoint=getattr(args, "endpoint", None),
        command=[sys.executable, *sys.argv],
        started_utc=started,
        finished_utc=now(),
        code_revision=head,
        plan=dict(path=ea.PLAN_RELPATH, sha256=ea.PLAN_SHA256),
        amendments=dict(path=AMENDMENTS_RELPATH, sha256=AMENDMENTS_SHA256),
        settings=settings,
        seeds=dict(bootstrap=ea.SEED, cv_base=ea.SEED, cv_inner=ea.SEED),
        bootstrap_draws=ea.N_BOOT,
        data_root=str(args.data_root),
        inputs=inputs,
        uv_lock_sha256=sha256(lock) if lock.exists() else None,
        environment=versions(),
        table_float_format=TSV_FLOAT_FORMAT,
    )


def _gate(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, Any] | None, str, list[dict[str, Any]]]:
    plan = load_plan()
    amendments = load_amendments()
    head = clean_tree()
    inputs = verify_inputs(args.data_root, plan)
    return plan, amendments, head, inputs


def stage_a(args: argparse.Namespace) -> None:
    started = now()
    plan, amendments, head, inputs = _gate(args)
    out = new_directory(args.out / "design_only")
    plan_dir = args.out / "plan"
    if not plan_dir.exists():
        plan_dir.mkdir(parents=True)
        (plan_dir / Path(ea.PLAN_RELPATH).name).write_bytes((REPO / ea.PLAN_RELPATH).read_bytes())
        write_json(plan_dir / "plan_sha256.json", {"path": ea.PLAN_RELPATH, "sha256": ea.PLAN_SHA256})
    write_json(args.out / "inputs_manifest.json", inputs)

    r2_wells, _ = load_e1(args.data_root, plan, None)
    r4_wells = load_e4(args.data_root, plan, None)

    layout: dict[str, Any] = {
        "round2_odin_vs_arsenazo_same_layout": _layout_key(r2_wells) == _layout_key(r4_wells),
    }
    r1_wells = ea.wells_round1(load_r1_table(args.data_root), None)
    units = json.loads(_path(args.data_root, plan, "r1_factor_units").read_text())
    bounds = {u["name"]: (u["min"], u["max"]) for u in units}
    r1_names = dict(zip(ea.FACTORS, ["Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ"]))
    designed1 = r1_wells[r1_wells.condition != ea.CONTROL]
    layout["round1_levels_within_declared_bounds"] = {
        f: bool(designed1[f].between(*bounds[r1_names[f]]).all()) for f in ea.FACTORS
    }
    expected_limited = {"round2": ["Succinate:Methanol"], "round1": ["NH4:Succinate", "Methanol:PQQ"]}
    summary: dict[str, Any] = {"layout_checks": layout, "extrapolation_limited": {}}
    for label, wells in (("round2", r2_wells), ("round1", r1_wells)):
        cells = ea.build_cells(wells.assign(y=0.0)).drop(columns=["y", "y_median", "within_var"])
        sub = new_directory(out / label)
        write_tsv(cells, sub / "cells_design.tsv")
        for name, frame in ea.design_summary(cells).items():
            write_tsv(frame, sub / f"{name}.tsv")
        write_tsv(ea.trigger_operating_characteristics(cells), sub / "trigger_operating_characteristics.tsv")
        computed = ea.corner_counts(cells)
        found = sorted(computed.loc[computed.limited_by_rule, "pair"])
        summary["extrapolation_limited"][label] = {
            "computed_by_rule": found,
            "named_in_plan": expected_limited[label],
            "agrees": sorted(expected_limited[label]) == found,
        }
    write_json(out / "summary.json", summary)
    write_json(out / "run_metadata.json",
               _metadata("stage-a", args, head, inputs, analysis_settings(amendments), started))
    print(json.dumps(summary, indent=2))


def _record_amendments(out: Path, amendments: dict[str, Any] | None) -> None:
    for item in (amendments or {}).get("amendments", []):
        append_deviation(out, {"kind": "pre_stage_b_amendment", **item})


def canary(args: argparse.Namespace) -> None:
    started = now()
    plan, amendments, head, inputs = _gate(args)
    settings = analysis_settings(amendments)
    out = new_directory(args.out / "canary" / "E1_design_synthetic_response")
    _record_amendments(args.out, amendments)
    wells, failed = load_e1(args.data_root, plan, None)
    wells = ea.synthetic_wells(wells, CANARY_COEF, seed=ea.SEED)
    result = ea.analyse_endpoint(wells, exclude_wells=failed, boot_scheme=settings["boot_scheme"],
                                 trigger_se=settings["trigger_se"],
                                 extrapolation_named=named_pairs(amendments, "round2"))
    files = write_result(result, out, positions=True)
    coef = result.coefficients.set_index("term")
    recovered = {
        term: dict(truth=truth, estimate=float(coef.loc[term, "estimate"]),
                   within_3_se=bool(abs(coef.loc[term, "estimate"] - truth) <= 3 * coef.loc[term, "se"]))
        for term, truth in CANARY_COEF.items()
    }
    planted = result.pairs.set_index("term").loc["int:Phosphate:NH4"]
    empty = [f for f in files if (out / f).stat().st_size == 0]
    check = dict(
        planted_terms=recovered,
        planted_interaction_label=str(planted.label),
        all_planted_within_3_se=all(v["within_3_se"] for v in recovered.values()),
        files_written=len(files),
        empty_files=empty,
        passed=bool(all(v["within_3_se"] for v in recovered.values())
                    and planted.label == "interaction_evidence_exploratory" and not empty),
    )
    write_json(out / "canary_check.json", check)
    write_json(out / "run_metadata.json", _metadata("canary", args, head, inputs, settings, started))
    print(json.dumps(check, indent=2))
    if not check["passed"]:
        raise SystemExit("Canary failed")


def stage_b(args: argparse.Namespace) -> None:
    started = now()
    plan, amendments, head, inputs = _gate(args)
    settings = analysis_settings(amendments)
    canary_check = args.out / "canary" / "E1_design_synthetic_response" / "canary_check.json"
    if not canary_check.exists() or not json.loads(canary_check.read_text())["passed"]:
        raise SystemExit("Refusing to run stage B before a passing canary")
    out = new_directory(args.out / "results" / args.endpoint)
    _record_amendments(args.out, amendments)
    endpoint = plan["endpoints"][args.endpoint]
    extra: dict[str, Any] = {}
    if args.endpoint == "E1":
        wells, failed = load_e1(args.data_root, plan, endpoint["response"])
        result = ea.analyse_endpoint(wells, exclude_wells=failed, boot_scheme=settings["boot_scheme"],
                                     trigger_se=settings["trigger_se"],
                                     extrapolation_named=named_pairs(amendments, "round2"))
        positions = True
    elif args.endpoint == "E4":
        wells = load_e4(args.data_root, plan, endpoint["response"])
        result = ea.analyse_endpoint(wells, boot_scheme=settings["boot_scheme"],
                                     trigger_se=settings["trigger_se"],
                                     extrapolation_named=named_pairs(amendments, "round2"))
        positions = True
    else:
        wells = load_e2(args.data_root, plan, endpoint["response"])
        result = ea.analyse_endpoint(wells, positions=False, boot_scheme=settings["boot_scheme"],
                                     trigger_se=settings["trigger_se"],
                                     extrapolation_named=named_pairs(amendments, "round1"))
        positions = False
        sens = new_directory(out / "sensitivity_responses")
        for response in endpoint["sensitivity_responses"]:
            light = ea.light_endpoint(load_e2(args.data_root, plan, response))
            for name, frame in light.items():
                write_tsv(frame, sens / f"{response}__{name}.tsv")
        extra["sensitivity_responses"] = endpoint["sensitivity_responses"]
    files = write_result(result, out, positions=positions)
    write_json(out / "run_metadata.json",
               {**_metadata("stage-b", args, head, inputs, settings, started),
                "response": endpoint["response"], "files": files, **extra})
    print(json.dumps(json.loads((out / "decision.json").read_text()), indent=2))


def summarize(args: argparse.Namespace) -> None:
    started = now()
    _, amendments, head, inputs = _gate(args)
    out = new_directory(args.out / "summary")
    frames = []
    for endpoint in ("E1", "E2", "E4"):
        path = args.out / "results" / endpoint / "tests.tsv"
        if not path.exists():
            raise SystemExit(f"Missing results for {endpoint}")
        frames.append(pd.read_csv(path, sep="\t").assign(endpoint=endpoint))
    tests = pd.concat(frames, ignore_index=True)
    terms = tests[tests.family.isin(["H_ab", "H_aa", "H_tot"])].copy()
    terms["q_bh_all_endpoints"] = ea.bh(terms.p)
    write_tsv(terms, out / "supplementary_bh_across_endpoints.tsv")
    index = {
        endpoint: json.loads((args.out / "results" / endpoint / "decision.json").read_text())
        for endpoint in ("E1", "E2", "E4")
    }
    write_json(out / "decisions.json", index)
    write_json(out / "run_metadata.json",
               _metadata("summarize", args, head, inputs, analysis_settings(amendments), started))
    print(json.dumps(index, indent=2))


def review(args: argparse.Namespace) -> None:
    """Post hoc supplements (after unblinding): robust Holm, trigger counterfactual, fraction
    intervals, coding-origin dependence and the fragility of the predictive comparison."""
    started = now()
    plan, amendments, head, inputs = _gate(args)
    for endpoint in ("E1", "E2", "E4"):
        if not (args.out / "results" / endpoint / "run_metadata.json").exists():
            raise SystemExit(f"Refusing to run the review before stage B finished for {endpoint}")
    out = new_directory(args.out / "review" / "post_hoc_supplements")
    settings = analysis_settings(amendments)
    summary: dict[str, Any] = {
        "status": "post hoc, computed after unblinding; qualifies the pre-specified results "
                  "and never feeds a decision rule, label or trigger",
        "boot_scheme": settings["boot_scheme"],
    }
    read: dict[str, str] = {}

    def table(path: Path) -> Path:
        read[str(path.relative_to(args.out))] = sha256(path)
        return path

    for endpoint in ("E1", "E2", "E4"):
        res = args.out / "results" / endpoint
        coef = pd.read_csv(table(res / "coefficients_M3_plate.tsv"), sep="\t")
        write_tsv(ea.robust_holm(coef), out / f"{endpoint}_interactions_holm_by_se.tsv")
        write_tsv(ea.robust_holm(coef, ea.SQ), out / f"{endpoint}_curvature_holm_by_se.tsv")
        intervals = ea.basic_intervals(pd.read_csv(table(res / "fractions.tsv"), sep="\t"),
                                       scheme=settings["boot_scheme"])
        write_tsv(intervals, out / f"{endpoint}_fraction_intervals.tsv")
        cells = pd.read_csv(table(res / "cells.tsv"), sep="\t")
        origins = ea.origin_sensitivity(cells, cells.y.to_numpy(float))
        write_tsv(origins, out / f"{endpoint}_fractions_by_origin.tsv")
        summary[endpoint] = dict(
            se_trigger=ea.trigger_counterfactual(coef),
            percentile_intervals_excluding_estimate=int(intervals.percentile_excludes_estimate.sum()),
            origin_dependent_quantities=sorted(origins.loc[origins.origin_dependent, "quantity"]),
        )
    sensitivity = pd.read_csv(table(args.out / "results" / "E1" / "sensitivity_tests.tsv"), sep="\t")
    gate = sensitivity[(sensitivity.fit == "fit_gate_excluded") & sensitivity.family.isin(["H_ab", "H_int"])]
    write_tsv(gate, out / "E1_fit_gate_excluded_tests.tsv")
    wells, _ = load_e1(args.data_root, plan, plan["endpoints"]["E1"]["response"])
    cells = ea.build_cells(wells)
    cv = ea.cross_validate(ea.ModelFamily(cells), cells.y.to_numpy(float))
    d = ea.paired_differences(cv, cells)
    write_tsv(d, out / "E1_cv_paired_differences.tsv")
    fragility = ea.paired_fragility(d)
    write_tsv(fragility, out / "E1_cv_paired_fragility.tsv")
    stage_b = json.loads(table(args.out / "results" / "E1" / "cv_paired.json").read_text())
    summary["E1"]["cv_reproduces_stage_b"] = bool(
        abs(fragility.ci_low.iloc[0] - stage_b["ci_low"]) < 1e-12
        and abs(fragility.ci_high.iloc[0] - stage_b["ci_high"]) < 1e-12
    )
    write_json(out / "summary.json", summary)
    write_json(out / "run_metadata.json",
               {**_metadata("review", args, head, inputs, settings, started),
                "stage_b_tables_sha256": read})
    print(json.dumps(summary, indent=2))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["stage-a", "canary", "stage-b", "summarize", "review"])
    parser.add_argument("--data-root", type=Path, required=True,
                        help="checkout holding the plan's inputs under data/, outputs/ and tmp/")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--endpoint", choices=sorted(ENDPOINT_INPUTS))
    args = parser.parse_args(argv)
    if args.stage == "stage-b" and not args.endpoint:
        parser.error("stage-b needs --endpoint")
    stages = {"stage-a": stage_a, "canary": canary, "stage-b": stage_b, "summarize": summarize,
              "review": review}
    stages[args.stage](args)


if __name__ == "__main__":
    main()
