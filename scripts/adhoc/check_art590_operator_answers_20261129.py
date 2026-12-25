#!/usr/bin/env python3
"""Check the operator's answers of 2026-11-28 about the 590 nm ART run against what we hold.

Purpose: a one-off, read-only check before the answers are recorded in
`gap:r2_art_590_run_not_held` (#1787). Written 2026-11-29.

Inputs:
  --zip        the run's archive as received on 2026-11-24 (kept outside the repository)
  --identity   the local identity record kept beside that archive (source_identity.json)
  --extracted  a folder holding the archive's text members, extracted for this check
  --tracked    provenance/art_590_prediction_errors/inputs/ (the two tracked tables)
  --zip2       optional: a later copy of the archive, for a member comparison
  --extracted2 optional: a folder holding text members of the later copy

Output: one JSON document on stdout, with archive member paths, counts and values, and no
absolute paths, user names, handles or addresses. It also prints each archive's SHA-256 and
size, which are identities this repository keeps out of tracked files (#1677). Do not
commit its output.

It needs the delivered archive, which this repository does not hold, so it cannot be run
from a clone. It runs no delivered script and loads no pickle or array file. Archive content
is read as text (CSV, JSON, Markdown, logs).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

RUN = "ART_590nm/results/dbtl3_590"
CITED = [
    "ART_590nm/scripts/run_art_590.py",
    f"{RUN}/logs/launch_20261122_225658.log",
    f"{RUN}/config_used.json",
    f"{RUN}/state.json",
    f"{RUN}/art_src_local_patch.diff",
    f"{RUN}/environment_freeze.txt",
    "ART_590nm/training/excluded_wells.csv",
    "ART_590nm/training/art_training_590.csv",
    f"{RUN}/art_output/cv_metric_AUC_590.csv",
    f"{RUN}/art_output/metric_AUC_590.csv",
    "ART_590nm/DECISION_LOG.md",
]
LINE_NAME = re.compile(r"^(?P<design>.+)-r(?P<rep>\d+)$")
STAGE = re.compile(r"^>>> \[(?P<ts>[^\]]+)\] stage_started stage=(?P<stage>\S+)")
TPOT_VERSION = re.compile(r"Version (?P<v>[0-9][0-9.]*) of tpot is outdated")


def sha256(path: Path) -> str:
    """Return the SHA-256 of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def archive(path: Path) -> dict[str, Any]:
    """Identity and member list of an archive."""
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
        members = {i.filename: {"size": i.file_size, "crc": f"{i.CRC:08x}"} for i in infos}
    return {
        "size_bytes": path.stat().st_size,
        "sha256": sha256(path),
        "entries": len(members),
        "members": members,
    }


def r2(observed: list[float], predicted: list[float]) -> float:
    """Coefficient of determination, 1 - SS_res / SS_tot."""
    mean = statistics.fmean(observed)
    ss_res = sum((o - p) ** 2 for o, p in zip(observed, predicted, strict=True))
    ss_tot = sum((o - mean) ** 2 for o in observed)
    return 1.0 - ss_res / ss_tot


def parse_array(text: str) -> list[float]:
    """Parse a numpy-printed array such as '[1.0  2.0\\n 3.0]'."""
    return [float(tok) for tok in text.strip().strip("[]").split()]


def training(path: Path) -> dict[str, Any]:
    """Line names, designs and the response of the training table, in row order."""
    with path.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    names = [row["Line Name"] for row in rows]
    observed = [float(row["AUC_590"]) for row in rows]
    factors = [c for c in rows[0] if c not in ("Line Name", "AUC_590")]
    inputs = [tuple(row[c] for c in factors) for row in rows]
    designs = []
    for name in names:
        match = LINE_NAME.match(name)
        if match is None:
            raise ValueError(f"line name without a replicate suffix: {name!r}")
        designs.append(match["design"])
    return {"names": names, "designs": designs, "observed": observed, "inputs": inputs}


def cv_table(path: Path) -> list[dict[str, Any]]:
    """Models, prediction arrays and stated metrics of ART's metrics file."""
    with path.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for row in rows:
        item: dict[str, Any] = {"name": row["Name"].strip()}
        if row.get("Predictions"):
            item["predictions"] = parse_array(row["Predictions"])
        for key in ("MAE", "MSE", "$R^2$"):
            if row.get(key) not in (None, ""):
                item[key] = float(row[key])
        out.append(item)
    return out


def ensemble(models: list[dict[str, Any]]) -> dict[str, Any]:
    """The ensemble row of a metrics file."""
    found = [m for m in models if "ensemble" in m["name"].lower()]
    if len(found) != 1:
        raise ValueError(f"expected one ensemble row, found {[m['name'] for m in found]}")
    return found[0]


def table_checks(tracked: Path) -> dict[str, Any]:
    """Designs, wells, one prediction per design, and three R² values."""
    train = training(tracked / "art_training_590.csv")
    models = cv_table(tracked / "art_cv_590.csv")
    ens = ensemble(models)
    pred = ens["predictions"]
    observed = train["observed"]
    designs = train["designs"]
    if len(pred) != len(observed):
        raise ValueError("prediction array and training table differ in length")

    by_design: dict[str, list[int]] = defaultdict(list)
    for index, design in enumerate(designs):
        by_design[design].append(index)
    replicate_counts: dict[int, int] = defaultdict(int)
    for rows in by_design.values():
        replicate_counts[len(rows)] += 1
    shared = sum(1 for rows in by_design.values() if len({round(pred[i], 9) for i in rows}) == 1)
    same_inputs = sum(
        1 for rows in by_design.values() if len({train["inputs"][i] for i in rows}) == 1
    )
    largest = max(by_design, key=lambda d: len(by_design[d]))

    design_obs = [statistics.fmean(observed[i] for i in rows) for rows in by_design.values()]
    design_pred = [pred[rows[0]] for rows in by_design.values()]

    loo = []
    for rows in by_design.values():
        for i in rows:
            others = [observed[j] for j in rows if j != i]
            loo.append((observed[i], statistics.fmean(others)))
    loo_r2 = r2([o for o, _ in loo], [p for _, p in loo])

    stated_vs_recomputed = {}
    for model in models:
        if "predictions" in model and "$R^2$" in model:
            stated_vs_recomputed[model["name"]] = abs(
                model["$R^2$"] - r2(observed, model["predictions"])
            )
    return {
        "wells": len(observed),
        "designs": len(by_design),
        "replicates_per_design": dict(sorted(replicate_counts.items())),
        "design_with_most_replicates": {"name": largest, "wells": len(by_design[largest])},
        "designs_whose_replicates_share_one_prediction": shared,
        "designs_whose_replicates_share_identical_inputs": same_inputs,
        "models_with_prediction_arrays": sum(1 for m in models if "predictions" in m),
        "ensemble_row": ens["name"],
        "ensemble_r2_stated": ens.get("$R^2$"),
        "ensemble_r2_per_well_recomputed": r2(observed, pred),
        "ensemble_r2_on_design_means": r2(design_obs, design_pred),
        "leave_one_replicate_out_ceiling_r2": loo_r2,
        "max_abs_stated_minus_recomputed_r2_over_models": max(stated_vs_recomputed.values()),
        "fold_membership_columns_in_tracked_tables": fold_columns(tracked),
    }


FOLD_WORDS = ("fold", "partition", "split", "group", "cv_index")


def fold_columns(tracked: Path) -> list[str]:
    """Columns of the two tracked tables whose names suggest a partition assignment."""
    found = []
    for name in ("art_training_590.csv", "art_cv_590.csv"):
        with (tracked / name).open(newline="") as fh:
            header = next(csv.reader(fh))
        found += [f"{name}:{c}" for c in header if any(w in c.lower() for w in FOLD_WORDS)]
    return found


def log_counts(log: Path) -> dict[str, Any]:
    """Counts of model-building messages per stage of the run's log."""
    text = log.read_text(encoding="utf-8", errors="replace")
    segments: dict[str, list[str]] = defaultdict(list)
    stage = "before_first_stage"
    order = [stage]
    for line in text.splitlines():
        match = STAGE.match(line)
        if match:
            stage = match["stage"]
            order.append(stage)
        segments[stage].append(line)
    markers = {
        "best_pipeline": "Best pipeline",
        "building_tpot_models": "Building TPOT models",
        "fitting_l0_models": "Fitting L0 models",
        "done_fitting_l0_models": "Done fitting L0 models",
        "building_ensemble_model": "Building ensemble model",
        "done_building_ensemble_model": "Done building ensemble model",
        "sampling_chains": "Sampling ",
        "cross_validating_models": "Cross-validating models",
    }
    counts: dict[str, dict[str, Any]] = {}
    for name in order:
        joined = "\n".join(segments[name])
        stage_counts: dict[str, Any] = {k: joined.count(v) for k, v in markers.items()}
        stage_counts["sampling_lines"] = sorted(
            {m.group(0) for m in re.finditer(r"Sampling \d+ chains", joined)}
        )
        counts[name] = stage_counts
    versions = sorted({m["v"] for m in TPOT_VERSION.finditer(text)})
    env = re.search(r"environment python=(\S+) numpy=(\S+) pandas=(\S+)", text)
    return {
        "stages_in_order": order,
        "counts": counts,
        "tpot_version_in_warnings": versions,
        "environment_line": (
            {"python": env[1], "numpy": env[2], "pandas": env[3]} if env else None
        ),
    }


def lines(path: Path, numbers: list[int]) -> dict[int, str]:
    """Selected lines of a text file, stripped."""
    text = path.read_text(encoding="utf-8").splitlines()
    return {n: text[n - 1].strip() for n in numbers}


def excluded(path: Path) -> dict[str, Any]:
    """The excluded wells and their replicate coefficient of variation."""
    with path.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    values = [float(r["AUC_590"]) for r in rows]
    mean = statistics.fmean(values)
    return {
        "wells": [r["Line Name"] for r in rows],
        "auc_590": [round(v, 4) for v in values],
        "cv_sample_sd_percent": round(100 * statistics.stdev(values) / mean, 1),
        "cv_population_sd_percent": round(100 * statistics.pstdev(values) / mean, 1),
    }


def token_hits(folder: Path, relpaths: list[str], needle: str, tokens: list[str]) -> dict:
    """For lines naming `needle`, which tokens appear (file and line numbers only)."""
    hits: dict[str, list[dict[str, Any]]] = {}
    for rel in relpaths:
        path = folder / rel
        if not path.exists():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if needle in line:
                found = [t for t in tokens if t.lower() in line.lower()]
                hits.setdefault(rel, []).append({"line": number, "tokens": found})
    return hits


def text_checks(folder: Path) -> dict[str, Any]:
    """Checks on the archive's text members."""
    out: dict[str, Any] = {}
    config = json.loads((folder / f"{RUN}/config_used.json").read_text(encoding="utf-8"))
    out["config_model"] = config.get("model")
    out["config_has_dates_or_mpob_reason"] = any(
        k in json.dumps(config) for k in ("2026-", "MPOB_001")
    )
    state = json.loads((folder / f"{RUN}/state.json").read_text(encoding="utf-8"))
    out["state"] = {
        "created": state.get("created"),
        "cv_started": state["stages"]["cv"]["started"],
        "cv_finished": state["stages"]["cv"]["finished"],
        "fit_finished": state["stages"]["fit"]["finished"],
        "completed": state.get("completed"),
        "art_commit": state["fingerprint"].get("art_commit"),
        "art_src_patch_sha": state["fingerprint"].get("art_src_patch_sha"),
        "training_sha256": state["fingerprint"].get("training_sha256"),
    }
    out["excluded_wells"] = excluded(folder / "ART_590nm/training/excluded_wells.csv")
    out["run_script_lines"] = lines(folder / "ART_590nm/scripts/run_art_590.py", [247, 259, 265])
    out["log"] = log_counts(folder / f"{RUN}/logs/launch_20261122_225658.log")
    texts = [
        "ART_590nm/DECISION_LOG.md",
        "ART_590nm/PARAMETERS.md",
        "ART_590nm/README.md",
        "ART_590nm/RESULTS.md",
        f"{RUN}/run_summary.md",
    ]
    out["mpob_001_reason_tokens"] = token_hits(
        folder, texts, "MPOB_001", ["12 h", "12h", "40%", "40 %", "CV", "split", "diverg", "declin"]
    )
    out["plate_correction_mentions"] = token_hits(
        folder, texts, "plate", ["correction", "no plate", "not applied", "uncorrected"]
    )
    metric = folder / f"{RUN}/art_output/metric_AUC_590.csv"
    if metric.exists():
        ens = ensemble(cv_table(metric))
        out["final_fit_ensemble_r2_stated"] = ens.get("$R^2$")
    return out


def patch_checks(folder: Path) -> dict[str, Any]:
    """The local ART patch and the freeze list in a later copy, if present."""
    out: dict[str, Any] = {}
    diff = folder / f"{RUN}/art_src_local_patch.diff"
    if diff.exists():
        data = diff.read_bytes()
        files = re.findall(r"^diff --git a/(\S+) b/", data.decode("utf-8", "replace"), re.M)
        changed = [
            ln
            for ln in data.decode("utf-8", "replace").splitlines()
            if ln[:1] in "+-" and not ln.startswith(("+++", "---"))
        ]
        out["patch"] = {
            "sha256_prefix16": hashlib.sha256(data).hexdigest()[:16],
            "files": files,
            "changed_lines": len(changed),
        }
    freeze = folder / f"{RUN}/environment_freeze.txt"
    if freeze.exists():
        wanted = ["scikit-learn", "tpot", "pymc", "pytensor", "xgboost", "numpy", "pandas"]
        seen = {}
        for line in freeze.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^\s*([A-Za-z0-9_.\-]+)\s*(?:==|\s)\s*([0-9][^\s;]*)", line)
            if m and m[1].lower() in wanted:
                seen[m[1].lower()] = m[2]
        py = re.search(
            r"[Pp]ython\s*([0-9]+\.[0-9]+\.[0-9]+)", freeze.read_text("utf-8", "replace")
        )
        out["freeze"] = {"versions": seen, "python": py[1] if py else None}
    return out


def main() -> None:
    """Run the checks and print one JSON document."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--extracted", type=Path, required=True)
    parser.add_argument("--tracked", type=Path, required=True)
    parser.add_argument("--zip2", type=Path)
    parser.add_argument("--extracted2", type=Path)
    args = parser.parse_args()

    held = archive(args.zip)
    identity = json.loads(args.identity.read_text(encoding="utf-8"))
    result: dict[str, Any] = {
        "held_archive": {
            "size_bytes": held["size_bytes"],
            "sha256": held["sha256"],
            "entries": held["entries"],
            "matches_local_identity_record": (
                held["sha256"] == identity["archive"]["sha256"]
                and held["size_bytes"] == identity["archive"]["size_bytes"]
            ),
        },
        "cited_paths_in_held_archive": {p: p in held["members"] for p in CITED},
        "text_checks": text_checks(args.extracted),
        "table_checks": table_checks(args.tracked),
    }
    tracked = {
        "art_cv_590.csv": f"{RUN}/art_output/cv_metric_AUC_590.csv",
        "art_training_590.csv": "ART_590nm/training/art_training_590.csv",
    }
    result["tracked_tables_match_held_members"] = {
        name: held["members"][member]["size"] == (args.tracked / name).stat().st_size
        for name, member in tracked.items()
    }
    if args.zip2:
        later = archive(args.zip2)
        a, b = held["members"], later["members"]
        result["later_archive"] = {
            "size_bytes": later["size_bytes"],
            "sha256": later["sha256"],
            "entries": later["entries"],
            "only_in_later": sorted(set(b) - set(a)),
            "only_in_held": sorted(set(a) - set(b)),
            "changed": sorted(k for k in set(a) & set(b) if a[k] != b[k]),
            "cited_paths_in_later_archive": {p: p in b for p in CITED},
        }
    if args.extracted2:
        result["later_archive_text"] = patch_checks(args.extracted2)
        state2 = args.extracted2 / f"{RUN}/state.json"
        if state2.exists():
            fp = json.loads(state2.read_text(encoding="utf-8"))["fingerprint"]
            result["later_archive_text"]["state_patch_sha"] = fp.get("art_src_patch_sha")
        log_a = args.extracted / "ART_590nm/DECISION_LOG.md"
        log_b = args.extracted2 / "ART_590nm/DECISION_LOG.md"
        if log_a.exists() and log_b.exists():
            a_lines = log_a.read_text(encoding="utf-8").splitlines()
            b_lines = log_b.read_text(encoding="utf-8").splitlines()
            a_set, b_set = set(a_lines), set(b_lines)
            result["later_archive_text"]["decision_log_change"] = {
                "lines_held": len(a_lines),
                "lines_later": len(b_lines),
                "lines_only_in_held": sum(1 for ln in a_lines if ln not in b_set),
                "lines_only_in_later": sum(1 for ln in b_lines if ln not in a_set),
                "mpob_001_reason_tokens_later": token_hits(
                    args.extracted2,
                    ["ART_590nm/DECISION_LOG.md"],
                    "MPOB_001",
                    ["12 h", "12h", "40%", "40 %", "CV", "split", "diverg", "declin"],
                ),
            }
    print(json.dumps(result, indent=2, sort_keys=False, default=str))


if __name__ == "__main__":
    main()
