#!/usr/bin/env python3
"""Run the pre-specified, post hoc exploratory knowledge-layer attribution (WP8: A1, A2, A4).

Plan of record: provenance/exploratory/knowledge_layer_attribution_v1.yaml, with its recipe
record and Round-0 statements file. Every number this writes is POST HOC and EXPLORATORY.

- A1: within-screen Shapley and one-at-a-time attribution of the six Round-2 factors between
  MP-like and MP_plus levels, for the primary response (E1, 590 nm AUC above own first read)
  and three named sensitivity responses, under M3 (MQ and M1 sensitivity) and a GP surrogate.
- A2: importance of each factor set's ingredients on existing records only; ingredients the
  screen never varied are "not assessed".
- A4: labels for the Round-0 statements under the plan's rules.

It refuses to run if the plan, its companion files or any input differs from what the plan
records, if the tracked tree has uncommitted changes, or if --output-dir exists. Inputs are
read from --data-root (the checkout holding the gitignored data/, outputs/ and tmp/) and are
never modified. A0 is a records-only table and is not computed here.

AM10 (#2280): start points recorded in the amendments file (the MP point as the operator
described it) are run beside the registered point and written to separate ``*_AM10`` files. The
registered files are written exactly as before.

Serves: WP8, owner decision D5 of 2026-11-19. Date: 2026-11-19.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from microgrowagents.analysis import exploratory_anova as ea
from microgrowagents.analysis import knowledge_layer_attribution as kla

REPO = Path(__file__).resolve().parents[1]
PLAN = "provenance/exploratory/knowledge_layer_attribution_v1.yaml"
#: The commit that pushed the plan before any result (AM4: tracked inputs must match it).
PLAN_COMMIT = "892c80d325dda2aa88661628af4ee205cea045c9"
AMENDMENTS = "provenance/exploratory/knowledge_layer_attribution_v1_amendments.yaml"
ADDED_STATEMENTS = "provenance/exploratory/knowledge_layer_attribution_v1_added_statements.yaml"
#: Wavelength of each response, for the 48-well ratio label (AM5).
WAVELENGTH = {"E1": "590 nm", "max_Abs740_absolute": "740 nm", "AUC_740_mean": "740 nm",
              "max_OD600_absolute": "600 nm"}
#: AM3: post hoc reclassification reported beside the registered label.
POST_HOC_RECLASSIFIED = {"P2": "NOT TESTABLE (AM3, post hoc: essentiality at PQQ = 0 untested; same claim as P3)",
                         "P3": "NOT TESTABLE (AM3, post hoc: essentiality at PQQ = 0 untested; same claim as P2)"}
FACTORS = ea.FACTORS
#: Column prefixes of the condition-level tables, per factor.
PREFIX = {"Phosphate": "Total_Phosphate", "NH4": "(NH4)2SO4", "Co": "CoCl2",
          "Succinate": "Succinate", "Methanol": "Methanol", "PQQ": "PQQ"}
#: Reference-file factor names.
REF_NAME = {"Phosphate": "Total_Phosphate", "NH4": "(NH4)2SO4", "Co": "CoCl2",
            "Succinate": "Succinate", "Methanol": "Methanol", "PQQ": "PQQ"}
SOBOL_ROW = {"Phosphate": "Phosphate", "NH4": "(NH₄)₂SO₄", "Co": "CoCl₂",
             "Succinate": "Succinate", "Methanol": "Methanol", "PQQ": "PQQ"}
SOBOL_COLUMNS = ("740 peak", "740 AUC", "600 peak", "600 AUC", "Round 1")
SOBOL_USED = ("740 peak", "740 AUC", "600 peak", "Round 1")   # 600 AUC is degenerate (section 5)
MODELS = ("M3", "MQ", "M1")
#: The two decompositions of every start point: at the design minimum of succinate and PQQ, and
#: at their zero level (a labelled extrapolation).
VARIANTS = ("primary", "zero_level_extrapolation")
#: Start points of the registered plan; an amendment may not reuse their names.
REGISTERED_POINTS = ("mp_plus", "mp_primary", "mp_zero_sensitivity")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True).stdout


def changed_tracked_inputs(commit: str, paths: list[str]) -> list[str]:
    """Tracked inputs whose working-tree content differs from ``commit`` (AM4)."""
    try:
        return git("diff", "--name-only", commit, "--", *paths).split()
    except subprocess.CalledProcessError as error:   # #1708: no history, e.g. a clean tree
        raise SystemExit(f"cannot compare tracked inputs with the plan commit {commit[:8]}: the run needs "
                         f"the repository history that holds it (a full clone of the analysis repository, "
                         f"not the public clean tree or a shallow clone). git: {error.stderr.strip()}") from error


def preflight(data_root: Path, output_dir: Path) -> dict[str, Any]:
    if output_dir.exists():
        raise SystemExit(f"refusing to write into an existing directory: {output_dir}")
    if git("status", "--porcelain", "--untracked-files=no").strip():
        raise SystemExit("refusing to run with uncommitted changes to tracked files")
    plan = yaml.safe_load((REPO / PLAN).read_text(encoding="utf-8"))
    tracked = [PLAN, plan["inputs"]["recipes"], plan["inputs"]["round0_statements"],
               plan["inputs"]["sobol_reference"], plan["inputs"]["response_surface_reference"],
               plan["inputs"]["sobol_named_response_table"]]
    for companion in tracked + [AMENDMENTS, ADDED_STATEMENTS]:
        if git("ls-files", companion).strip() != companion:
            raise SystemExit(f"{companion} is not committed")
    changed = changed_tracked_inputs(PLAN_COMMIT, tracked)
    if changed:   # AM4
        raise SystemExit(f"tracked inputs differ from the plan commit {PLAN_COMMIT[:8]}: {changed}")
    hashes = {}
    for key, entry in plan["inputs"].items():
        if isinstance(entry, dict) and "sha256" in entry:
            got = sha256(data_root / entry["path"])
            if got != entry["sha256"]:
                raise SystemExit(f"{key}: {entry['path']} differs from the plan ({got})")
            hashes[key] = got
    for ref_key in ("sobol_reference", "response_surface_reference", "sobol_named_response_table"):
        hashes[ref_key] = sha256(REPO / plan["inputs"][ref_key])
    for companion in ("recipes", "round0_statements"):
        hashes[companion] = sha256(REPO / plan["inputs"][companion])
    hashes["amendments"] = sha256(REPO / AMENDMENTS)
    hashes["added_statements"] = sha256(REPO / ADDED_STATEMENTS)
    hashes["plan"] = sha256(REPO / PLAN)
    return {"plan": plan, "hashes": hashes}


# --- data -----------------------------------------------------------------------------------


def e1_cells(data_root: Path, plan: dict[str, Any]) -> pd.DataFrame:
    wells = pd.read_csv(data_root / plan["inputs"]["r2_per_well_590"]["path"], sep="\t")
    cond = pd.read_csv(data_root / plan["inputs"]["r2_condition_table"]["path"])
    return ea.build_cells(ea.wells_round2(wells, cond, "AUC_above_baseline"))


def condition_rows(path: Path, response: str) -> pd.DataFrame:
    """Condition-level table as cells: one row per condition, plate 1, control flagged."""
    t = pd.read_csv(path, sep="\t")
    out = pd.DataFrame({"condition": t.Condition_ID.astype(str), "plate": 1})
    out["is_control"] = out.condition == ea.CONTROL
    for f, prefix in PREFIX.items():
        cols = [c for c in t.columns if c.startswith(prefix)]
        if len(cols) != 1:
            raise SystemExit(f"{path.name}: expected one column for {f}, found {cols}")
        out[f] = t[cols[0]].astype(float)
    out["y"] = t[response].astype(float)
    if out[list(FACTORS) + ["y"]].isna().any().any() or len(out) != 70 or out.is_control.sum() != 1:
        raise SystemExit(f"{path.name}: expected 70 complete rows with one ctrl_media")
    return out


def check_design_minima(cells: pd.DataFrame, plan: dict[str, Any],
                         amended: dict[str, dict[str, Any]] | None = None) -> dict[str, float]:
    """Design minima of the 69 designed rows; refuses a primary point that does not sit on them."""
    designed = cells[~cells.is_control]
    mins = {f: float(designed[f].min()) for f in FACTORS}
    primaries = {"plan's mp_primary": plan["A1"]["points"]["mp_primary"]}
    primaries.update({f"{entry['amendment']}'s {name}": entry["points"]["primary"]
                      for name, entry in (amended or {}).items()})
    for label, point in primaries.items():
        for f in ("Succinate", "PQQ"):
            if not abs(mins[f] - point[f]) <= 1e-9:   # written so that NaN fails it (#2284)
                raise SystemExit(f"{label}: design minimum for {f} ({point[f]}) differs from the table ({mins[f]})")
    return mins


def amended_start_points(amendments: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Start points an amendment records under ``start_points`` (AM10, #2280).

    Each has a ``basis`` and one six-factor point per variant. The zero-level point must equal
    the primary point with succinate and PQQ at 0, as the registered pair does.
    """
    found: dict[str, dict[str, Any]] = {}
    for amendment in amendments.get("amendments", []):
        recorded = amendment.get("start_points")
        if recorded is None:
            continue
        amendment_id = amendment.get("id")
        if not isinstance(amendment_id, str) or not isinstance(recorded, dict):
            raise SystemExit(f"amendment {amendment_id!r}: start_points must be a mapping under an amendment with an id")
        for name, entry in recorded.items():
            where = f"{amendment_id} start point {name}"
            if not isinstance(name, str) or not isinstance(entry, dict):
                raise SystemExit(f"{where}: a start point is a named mapping")
            if name in REGISTERED_POINTS or name in found:
                raise SystemExit(f"{where}: the name is a registered point's or is used twice")
            if not isinstance(entry.get("basis"), str) or not entry["basis"].strip():
                raise SystemExit(f"{where}: no basis is recorded")
            points: dict[str, dict[str, float]] = {}
            for variant in VARIANTS:
                if variant not in entry:
                    raise SystemExit(f"{where}: no {variant} point")
                if not isinstance(entry[variant], dict):
                    raise SystemExit(f"{where}, {variant}: the point is not a mapping of factor to level")
                missing = [f for f in FACTORS if f not in entry[variant]]
                extra = [f for f in entry[variant] if f not in FACTORS]
                if missing or extra:
                    raise SystemExit(f"{where}, {variant}: missing factors {missing}, unknown factors {extra}")
                untyped = [f for f in FACTORS   # #2285: YAML true/yes would read as 1.0; a string is no level
                           if isinstance(entry[variant][f], bool) or not isinstance(entry[variant][f], (int, float))]
                if untyped:
                    raise SystemExit(f"{where}, {variant}: the levels of {untyped} are not numbers")
                points[variant] = {f: float(entry[variant][f]) for f in FACTORS}
                bad = [f for f in FACTORS if not (np.isfinite(points[variant][f]) and points[variant][f] >= 0)]
                if bad:   # #2284: NaN, infinity or a negative concentration
                    raise SystemExit(f"{where}, {variant}: the levels of {bad} are not finite, non-negative numbers")
            primary, zero = points["primary"], points["zero_level_extrapolation"]
            if zero["Succinate"] != 0.0 or zero["PQQ"] != 0.0:
                raise SystemExit(f"{where}: the zero-level point must have Succinate and PQQ at zero")
            moved = [f for f in FACTORS if f not in ("Succinate", "PQQ") and zero[f] != primary[f]]
            if moved:
                raise SystemExit(f"{where}: the zero-level point differs from the primary point in {moved}")
            found[name] = {"amendment": amendment_id, "basis": " ".join(entry["basis"].split()),
                           "points": points}
    return found


# --- A1 -------------------------------------------------------------------------------------


def a1_linear(fam: ea.ModelFamily, y: np.ndarray, model: str, start: dict[str, float],
              end: dict[str, float], *, B: int, seed: int) -> dict[str, Any]:
    pts = kla.subset_points(start, end, FACTORS)
    rows = kla.design_rows(fam, model, pts)
    fit, betas = kla.bootstrap_betas(fam, model, y, B=B, seed=seed)
    _, betas_hc2 = kla.bootstrap_betas(fam, model, y, B=B, seed=seed, scheme="hc2")
    v = rows @ fit.beta
    out = _decompose(v, rows @ betas.T, rows)
    hc2 = _decompose(v, rows @ betas_hc2.T, rows)   # AM1, reported beside the registered raw scheme
    out["total_ci_hc2"] = hc2["total_ci"]
    for row, other in zip(out["factors"], hc2["factors"]):
        for name in ("shapley", "oat_from_mp", "oat_from_mp_plus"):
            row[f"{name}_low_hc2"], row[f"{name}_high_hc2"] = other[f"{name}_low"], other[f"{name}_high"]
    return out


def _decompose(v: np.ndarray, vb: np.ndarray, rows: np.ndarray | None = None) -> dict[str, Any]:
    n = len(FACTORS)
    phi, phib = kla.shapley_values(v, n), kla.shapley_values(vb, n)
    s, e = kla.one_at_a_time(v, n)
    sb, eb = kla.one_at_a_time(vb, n)
    out: dict[str, Any] = {"f_start": float(v[0]), "f_end": float(v[-1]), "total": float(v[-1] - v[0])}
    lo, hi = kla.percentile_interval(vb[-1] - vb[0])
    out["total_ci"] = [float(lo), float(hi)]
    out["f_start_ci"] = [float(x) for x in kla.percentile_interval(vb[0])]
    table = []
    for j, f in enumerate(FACTORS):
        row = {"factor": f}
        for name, est, draws in (("shapley", phi, phib), ("oat_from_mp", s, sb), ("oat_from_mp_plus", e, eb)):
            lo_, hi_ = kla.percentile_interval(draws[j])
            row.update({name: float(est[j]), f"{name}_low": float(lo_), f"{name}_high": float(hi_)})
        table.append(row)
    out["factors"] = table
    return out


def a1_gp(cells: pd.DataFrame, start: dict[str, float], end: dict[str, float], plan: dict[str, Any]) -> dict[str, Any]:
    designed = cells[~cells.is_control]
    ctrl = cells[cells.is_control]
    X = np.vstack([designed[list(FACTORS)].to_numpy(float), ctrl[list(FACTORS)].to_numpy(float)[:1]])
    y = np.concatenate([designed.y.to_numpy(float), [float(ctrl.y.mean())]])
    gp, scaler = kla.fit_gp(X, y, seed=plan["seeds"]["gp_fit"])
    pts = kla.subset_points(start, end, FACTORS).to_numpy(float)
    mean, draws = kla.gp_subset_draws(gp, scaler, pts, 4000, plan["seeds"]["gp_posterior"])
    out = _decompose(mean, draws)
    out["kernel"] = str(gp.kernel_)
    return out


def directional_prior_factors(statements: list[dict[str, Any]]) -> list[str]:
    """Factors named by a directional statement that is scored as a prior, in factor order."""
    named = {s.get("factor") for s in statements
             if s.get("rule") == "directional" and s.get("date_gate") == "prior"}
    return [f for f in FACTORS if f in named]


def check_start_points_move(amended: dict[str, dict[str, Any]], mp_plus: dict[str, float],
                            factors: list[str]) -> None:
    """Refuse a start point that leaves one of ``factors`` at its MP_plus level (#2282, #2283).

    The directional rule takes its expected sign from the direction of a factor's move, so a
    scored directional statement about a factor that does not move has none. Any other factor
    may stay at its MP_plus level: A1 is defined there and its Shapley value is 0. Checked
    before any fit.
    """
    for name, entry in amended.items():
        still = [f for f in factors if entry["points"]["primary"][f] == float(mp_plus[f])]
        if still:
            raise SystemExit(f"{entry['amendment']} start point {name}: {still} do not move between the start "
                             f"point and mp_plus, and a scored directional statement needs their direction")


def a1_results(cells: dict[str, pd.DataFrame], starts: dict[str, dict[str, float]], end: dict[str, float],
               plan: dict[str, Any], *, B: int, seed: int) -> dict[str, Any]:
    """A1 for every response, model and variant, from the given start points to ``end``."""
    a1: dict[str, Any] = {}
    for name, c in cells.items():
        fam = ea.ModelFamily(c, plate=(name == "E1"))
        y = c.y.to_numpy(float)
        a1[name] = {}
        for model in MODELS:
            a1[name][model] = {variant: a1_linear(fam, y, model, starts[variant], end, B=B, seed=seed)
                               for variant in VARIANTS}
        a1[name]["GP"] = {variant: a1_gp(c, starts[variant], end, plan) for variant in VARIANTS}
    return a1


def distances(e1: pd.DataFrame, points: dict[str, dict[str, float]]) -> dict[str, Any]:
    """Mahalanobis distance from the designs and E1 leverage (M1, M3) of each named point."""
    fam_e1 = ea.ModelFamily(e1)
    out: dict[str, Any] = {}
    for label, point in points.items():
        d = kla.mahalanobis_from_design(fam_e1, point)
        for model in ("M1", "M3"):
            fit = fam_e1.fit(model, e1.y.to_numpy(float))
            row = kla.design_rows(fam_e1, model, pd.DataFrame([point]))[0]
            d[f"leverage_{model}"] = kla.leverage_of(fit, row)
            d[f"design_max_leverage_{model}"] = float(fit.leverage[~fam_e1.cells.is_control.to_numpy(bool)].max())
        out[label] = d
    return out


def below_table_minimum(cells: dict[str, pd.DataFrame], point: dict[str, float], key: str) -> dict[str, Any]:
    """AM5: per response, the factors whose level at ``point`` lies below that table's design minimum."""
    out = {}
    for name, c in cells.items():
        designed = c[~c.is_control]
        out[name] = {f: {key: point[f], "table_min": float(designed[f].min())}
                     for f in FACTORS if point[f] < float(designed[f].min()) - 1e-12}
    return out


def flat_rows(a1: dict[str, Any], **first: Any) -> list[dict[str, Any]]:
    """One row per response, model, variant and factor of an A1 result."""
    rows = []
    for name, res in a1.items():
        for model, variants in res.items():
            for variant, r in variants.items():
                for row in r["factors"]:
                    rows.append({**first, "response": name, "model": model, "variant": variant, **row,
                                 "total": r["total"], "f_mp": r["f_start"], "f_mp_plus": r["f_end"]})
    return rows


def ratio_to_48well(res: dict[str, Any], observed_pct: float, wavelength: str) -> dict[str, Any]:
    f_mp = res["f_start"]
    if f_mp <= 0:
        return {"predicted_pct": None, "ratio": None, "note": "undefined: predicted response at MP <= 0"}
    pct = 100 * res["total"] / f_mp
    return {"predicted_pct": pct, "observed_pct": observed_pct, "ratio": pct / observed_pct,
            "label": f"qualitative (format differs: static 96-well {wavelength} vs shaken 48-well 600 nm)"}


# --- A2 -------------------------------------------------------------------------------------


def sobol_table() -> dict[str, dict[str, float]]:
    text = (REPO / "docs/SOBOL_NAMED_RESPONSE.md").read_text(encoding="utf-8")
    section = text.split("## 3.", 1)[1].split("## 4.", 1)[0]
    found: dict[str, dict[str, float]] = {c: {} for c in SOBOL_COLUMNS}
    for f, label in SOBOL_ROW.items():
        line = next(ln for ln in section.splitlines() if ln.startswith(f"| **{label}**"))
        cells = [c.strip() for c in line.strip("|").split("|")[1:]]
        for col, cell in zip(SOBOL_COLUMNS, cells):
            found[col][f] = float(re.search(r"(\d+\.\d+)", cell).group(1))  # type: ignore[union-attr]
    return found


def a2_measures(data_root: Path, plan: dict[str, Any]) -> dict[str, dict[str, float]]:
    fr = pd.read_csv(data_root / plan["inputs"]["anova_e1_fractions"]["path"], sep="\t").set_index("quantity")["value"]
    m: dict[str, dict[str, float]] = {
        "E1_unique_fraction": {f: float(fr[f"unique:factor:{f}"]) for f in FACTORS},
        "E1_partial_eta2": {f: float(fr[f"peta2:unique:factor:{f}"]) for f in FACTORS},
    }
    for col, vals in sobol_table().items():
        if col in SOBOL_USED:
            m[f"Sobol_ST_{col.replace(' ', '_')}"] = vals
    ref = json.loads((REPO / plan["inputs"]["sobol_reference"]).read_text(encoding="utf-8"))
    for k in ("primary", "secondary"):
        m[f"L0L3_ref_sobol_{k}"] = {f: float(ref["indices"][k][REF_NAME[f]]) for f in FACTORS}
    rs = json.loads((REPO / plan["inputs"]["response_surface_reference"]).read_text(encoding="utf-8"))
    for k in ("quadratic_absolute740", "quadratic_delta590"):
        m[f"L0L3_ref_{k}"] = {f: float(rs["endpoints"][k]["normalized_contributions"][REF_NAME[f]]) for f in FACTORS}
    return m


def a2_check_sets(data_root: Path, plan: dict[str, Any]) -> None:
    metrics = json.loads((data_root / plan["inputs"]["det_md_chemical_identity"]["path"]).read_text(encoding="utf-8"))
    sets = plan["A2"]["factor_sets"]
    for name, key in (("Det-MD-A", "Det-MD-A"), ("Det-MD-B_chemical_identity", "Det-MD-B")):
        record = set(metrics[key]["shared_factors"]) | set(metrics[key]["det_only_factors"])
        if {s.lower() for s in record} != {s.lower() for s in sets[name]}:
            raise SystemExit(f"{name}: plan factors {sorted(sets[name])} differ from the record {sorted(record)}")


# AM8 (#1706): a share of the six-factor total is reported only for a measure whose six values
# sum to 1. Sobol total-effect indices, the E1 unique fraction and partial eta squared do not.
PARTITION_TOLERANCE = 1e-9


def a2_tables(measures: dict[str, dict[str, float]], plan: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, captured = [], []
    for name, mapping in plan["A2"]["factor_sets"].items():
        if name == "source":
            continue
        scores = kla.score_factor_set(name, list(mapping), mapping, measures)
        rows += [s.__dict__ for s in scores]
        for measure in measures:
            c = kla.captured_importance(scores, measure)
            total = float(sum(measures[measure].values()))
            partitions = abs(total - 1.0) <= PARTITION_TOLERANCE   # AM8
            captured.append({"factor_set": name, **c, "share_of_six": c["captured"] / total,
                             "measure_partitions_AM8": partitions,
                             "share_of_six_AM8": c["captured"] / total if partitions else float("nan"),
                             "assessed_factors": ",".join(c["assessed_factors"]),
                             "not_assessed": ",".join(c["not_assessed"])})
    return pd.DataFrame(rows), pd.DataFrame(captured)


# --- A4 -------------------------------------------------------------------------------------


def a4_labels(statements: list[dict[str, Any]], a1: dict[str, Any], tests: pd.DataFrame,
              plan: dict[str, Any], *, mp: dict[str, float] | None = None) -> pd.DataFrame:
    """Labels under the plan's rules. ``mp`` is the start point of ``a1`` (default: the registered
    ``mp_primary``); it sets the direction of each factor's move and so the expected sign."""
    p_holm = tests[tests.family == "H_tot"].set_index("term")["p_holm"].astype(float)
    mpp = plan["A1"]["points"]["mp_plus"]
    mp = plan["A1"]["points"]["mp_primary"] if mp is None else mp
    rows = []
    for s in statements:
        row = {k: s.get(k) for k in ("id", "rule", "factor", "raise_sign", "date_gate", "source")}
        scored = s.get("date_gate") == "prior" and s["rule"] in ("directional", "importance")
        if s["rule"] == "directional" and scored:
            sign = kla.expected_sign(int(s["raise_sign"]), mp[s["factor"]], mpp[s["factor"]])
            row["expected_sign"] = sign
            prim = next(r for r in a1["E1"]["M3"]["primary"]["factors"] if r["factor"] == s["factor"])
            row["shapley"], row["low"], row["high"] = prim["shapley"], prim["shapley_low"], prim["shapley_high"]
            row["label"] = kla.label_directional(prim["shapley_low"], prim["shapley_high"], sign)
            if "shapley_low_hc2" in prim:   # AM1
                row["low_hc2"], row["high_hc2"] = prim["shapley_low_hc2"], prim["shapley_high_hc2"]
                row["label_hc2_AM1"] = kla.label_directional(prim["shapley_low_hc2"], prim["shapley_high_hc2"], sign)
            groups = {"M3": [a1[r]["M3"]["primary"] for r in a1 if r != "E1"],
                      "GP": [a1[r]["GP"]["primary"] for r in a1]}
            parts = []
            for name, results in groups.items():   # AM5: reported as M3 a/3 and GP b/4
                agree = 0
                for res in results:
                    o = next(r for r in res["factors"] if r["factor"] == s["factor"])
                    agree += kla.label_directional(o["shapley_low"], o["shapley_high"], sign) == row["label"]
                parts.append(f"{name} {agree}/{len(results)}")
            row["sensitivity_agreement"] = ", ".join(parts)
            row["qualifier"] = "extrapolation_limited" if s["factor"] in ("Succinate", "PQQ") else ""
        elif s["rule"] == "importance" and scored:
            row["p_holm"] = float(p_holm[s["factor"]])
            row["label"] = kla.label_importance(row["p_holm"])
            row["sensitivity_agreement"] = "not available"
        elif s["rule"] == "out_of_scope_nd":
            row["label"] = "out of scope (Nd depletion); not scored"
        elif s["rule"] in ("directional", "importance"):
            row["label"] = "not scored as a prior (" + str(s.get("date_gate")) + ")"
        else:
            row["label"] = kla.NOT_TESTABLE
        if s.get("id") in POST_HOC_RECLASSIFIED:
            row["post_hoc_reclassification_AM3"] = POST_HOC_RECLASSIFIED[s["id"]]
        rows.append(row)
    return pd.DataFrame(rows)


def a4_directional_at(start_point: str, mp: dict[str, float], statements: list[dict[str, Any]],
                      a1: dict[str, Any], tests: pd.DataFrame, plan: dict[str, Any],
                      registered: pd.DataFrame) -> pd.DataFrame:
    """AM10: the directional statements scored as priors, labelled at another start point.

    Only the directional rule reads the start point. Each row carries the registered expected
    sign and label beside the ones at ``start_point``; the registered scorecard is not changed.
    """
    at = a4_labels(statements, a1, tests, plan, mp=mp)
    for column in ("id", "rule", "factor", "expected_sign"):   # absent when nothing is scored, or no statement
        if column not in at:
            at[column] = pd.Series(dtype=float if column == "expected_sign" else object)
    keep = at[(at.rule == "directional") & at.expected_sign.notna()].copy()
    reg = registered.set_index("id") if "id" in registered else registered   # no columns: no statement
    keep.insert(0, "start_point", start_point)
    keep["start_level"] = [float(mp[f]) for f in keep.factor]
    keep["mp_plus_level"] = [float(plan["A1"]["points"]["mp_plus"][f]) for f in keep.factor]
    keep["registered_expected_sign"] = [reg.loc[i, "expected_sign"] for i in keep.id]
    keep["registered_label"] = [reg.loc[i, "label"] for i in keep.id]
    return keep.reset_index(drop=True)


# --- main -----------------------------------------------------------------------------------


def run(data_root: Path, output_dir: Path, *, B: int = 9999) -> dict[str, Any]:
    started = datetime.now(timezone.utc).isoformat()
    pre = preflight(data_root, output_dir)
    plan = pre["plan"]
    points = plan["A1"]["points"]
    cells = {"E1": e1_cells(data_root, plan)}
    for key in ("r2_peak_740", "r2_auc_740", "r2_peak_600"):
        entry = plan["inputs"][key]
        cells[entry["response"]] = condition_rows(data_root / entry["path"], entry["response"])
    amended = amended_start_points(yaml.safe_load((REPO / AMENDMENTS).read_text(encoding="utf-8")))
    minima = check_design_minima(cells["E1"], plan, amended)
    record = yaml.safe_load((REPO / plan["inputs"]["round0_statements"]).read_text(encoding="utf-8"))
    statements = record["statements"] + record["recorded_later"] + [
        {**s, "rule": "out_of_scope_nd", "date_gate": "prior"} for s in record["out_of_scope_nd"]]
    added = yaml.safe_load((REPO / ADDED_STATEMENTS).read_text(encoding="utf-8"))
    check_start_points_move(amended, points["mp_plus"],
                            directional_prior_factors(statements + added["statements"]))
    below_min = below_table_minimum(cells, points["mp_primary"], "mp_primary")   # AM5
    seed = plan["seeds"]["bootstrap"]
    fits_started = datetime.now(timezone.utc).isoformat()
    registered_starts = {"primary": points["mp_primary"], "zero_level_extrapolation": points["mp_zero_sensitivity"]}
    a1 = a1_results(cells, registered_starts, points["mp_plus"], plan, B=B, seed=seed)
    distance = distances(cells["E1"], {"mp_primary": points["mp_primary"],
                                       "mp_zero_sensitivity": points["mp_zero_sensitivity"]})
    observed = 161.16468781914105
    ratios = {name: ratio_to_48well(a1[name]["M3"]["primary"], observed, WAVELENGTH[name]) for name in a1}
    a2_check_sets(data_root, plan)
    measures = a2_measures(data_root, plan)
    a2_rows, a2_captured = a2_tables(measures, plan)
    tests = pd.read_csv(data_root / plan["inputs"]["anova_e1_tests"]["path"], sep="\t")
    a4 = a4_labels(statements, a1, tests, plan)
    a4_added = a4_labels(added["statements"], a1, tests, plan)   # AM2: separate, "added after results"
    a4_added.insert(0, "status", "ADDED AFTER RESULTS (AM2); not a blind score")
    # AM10 (#2280): the same computation from each start point the amendments file records.
    am10: dict[str, Any] = {}
    am10_flat: list[dict[str, Any]] = []
    am10_a4: list[pd.DataFrame] = []
    for name, entry in amended.items():
        res = a1_results(cells, entry["points"], points["mp_plus"], plan, B=B, seed=seed)
        am10[name] = {
            "amendment": entry["amendment"], "basis": entry["basis"], "points": entry["points"], "a1": res,
            "distance": distances(cells["E1"], entry["points"]),
            "ratio_to_48well": {r: ratio_to_48well(res[r]["M3"]["primary"], observed, WAVELENGTH[r]) for r in res},
            "primary_below_table_minimum": below_table_minimum(cells, entry["points"]["primary"], "primary"),
        }
        am10_flat += flat_rows(res, start_point=name)
        scored = a4_directional_at(name, entry["points"]["primary"], statements, res, tests, plan, a4)
        scored.insert(1, "statement_table", "registered scorecard")
        added_at = a4_directional_at(name, entry["points"]["primary"], added["statements"], res, tests, plan, a4_added)
        added_at.insert(1, "statement_table", "added after results (AM2); not a blind score")
        am10_a4 += [scored, added_at]
    results_complete = datetime.now(timezone.utc).isoformat()

    output_dir.mkdir(parents=True)
    (output_dir / "A1.json").write_text(json.dumps({"label": "POST HOC, EXPLORATORY; within-screen; "
        "not a decomposition of the 48-well difference", "a1": a1, "distance": distance,
        "ratio_to_48well": ratios, "design_minima": minima,
        "mp_primary_below_table_minimum_AM5": below_min}, indent=2) + "\n", encoding="utf-8")
    pd.DataFrame(flat_rows(a1)).to_csv(output_dir / "A1_decomposition.tsv", sep="\t", index=False)
    pd.DataFrame(measures).T.to_csv(output_dir / "A2_measures.tsv", sep="\t")
    a2_rows.to_csv(output_dir / "A2_factor_scores.tsv", sep="\t", index=False)
    a2_captured.to_csv(output_dir / "A2_captured.tsv", sep="\t", index=False)
    a4.to_csv(output_dir / "A4_scorecard.tsv", sep="\t", index=False)
    a4_added.to_csv(output_dir / "A4_added_after_results.tsv", sep="\t", index=False)
    if am10:
        (output_dir / "A1_AM10.json").write_text(json.dumps({
            "label": "POST HOC, EXPLORATORY; AM10 (#2280): A1 from start points recorded after the registered "
                     "results; within-screen; not a decomposition of the 48-well difference",
            "mp_plus": points["mp_plus"], "start_points": am10}, indent=2) + "\n", encoding="utf-8")
        pd.DataFrame(am10_flat).to_csv(output_dir / "A1_decomposition_AM10.tsv", sep="\t", index=False)
        pd.concat(am10_a4, ignore_index=True).to_csv(output_dir / "A4_directional_AM10.tsv", sep="\t", index=False)
    meta = {
        "plan": PLAN, "plan_commit": PLAN_COMMIT, "amendments": AMENDMENTS,
        "git_commit": git("rev-parse", "HEAD").strip(), "started_utc": started,
        "fits_started_utc": fits_started, "results_complete_utc": results_complete,
        "inputs_sha256": pre["hashes"], "bootstrap_B": B, "bootstrap_schemes": ["raw (registered)", "hc2 (AM1)"],
        "seeds": plan["seeds"], "python": platform.python_version(),
        "packages": {p: importlib.metadata.version(p) for p in ("numpy", "pandas", "scipy", "scikit-learn")},
        "label": "POST HOC, EXPLORATORY",
        "amended_start_points": {name: entry["amendment"] for name, entry in amended.items()},
    }
    (output_dir / "run_metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--data-root", type=Path, required=True,
                        help="checkout holding the plan's gitignored inputs under data/, outputs/ and tmp/")
    parser.add_argument("--output-dir", type=Path, required=True, help="new directory; refused if it exists")
    args = parser.parse_args(argv)
    print(json.dumps(run(args.data_root, args.output_dir), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
