#!/usr/bin/env python3
"""Check the 590 nm ART run's decision record and run files against what this repository holds.

Purpose: on 2026-11-30 the person who ran ART's 590 nm run sent its decision record and
    released four of the run's files (#1787). They are tracked under provenance/art_590_run/.
    This read-only check reads the figures and settings the decision record states, and
    compares them with the tracked tables, the run's configuration and state record, and,
    given the Round-2 raw reads, with the per-well AUC_590 of each plate. Its result is
    summarized in gap:r2_art_590_run_not_held; tests/test_operator_terms_1787.py runs the
    checks that need only tracked files.
Inputs:
    --folder      provenance/art_590_run/ (the decision record and the four run files);
    --tables      provenance/art_590_prediction_errors/inputs/ (the tracked training table);
    --data-root   optional: a checkout whose data/ holds the Round-2 raw reads and well
                  assignment. Only with it are the excluded wells and the per-plate control
                  means recalculated from the raw reads; that step needs the analysis extra
                  (uv run --extra analysis python ...).
Output: JSON on stdout: each check with what the record states, what was found and whether
    it holds; the plate offsets; and the statements this repository cannot check. Exit 1 if
    a check fails or the record no longer states a figure the check reads.
Serves: #1787, #1849 (gap:r2_art_590_run_not_held). Date: 2026-11-30.

It runs no delivered script and loads no model file.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
CONTROL = "ctrl_media"
EXCLUDED = "MPOB_001"
LOW_PLATE = "SN1_3c"
PLATES = {1: "SN1_1c", 2: "SN1_2c", 3: "SN1_3c", 4: "SN1_4c"}
PATTERNS = {
    "wells_designs": r"(\d+) wells from (\d+) designs",
    "control_wells": r"`ctrl_media`, which has (\d+) wells",
    "far_wells": r"includes (\d+) wells whose AUC is more than (\d+) % from their design's median",
    "excluded_cv": r"replicate coefficient of variation is (\d+) %",
    "control_means": r"mean AUC (\d+\.\d+) vs (\d+\.\d+) to (\d+\.\d+)",
    "run_window": r"The run went from (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) to (\d{2}:\d{2}) UTC",
    "models": r"\| Level-0 models \| (\d+) scikit-learn \+ (\d+) TPOT",
    "partitions": r"\| Cross-validation \| (\d+) partitions",
    "seed": r"\| Random seed \| (\d+) \|",
    "cores": r"\| Cores / parallel-tempering chains \| (\d+)",
    "niter": r"\| Search depth \| ([\d,]+) iterations",
    "batches": r"(\d+) exploitation \(alpha ([\d.]+)\) \+ (\d+) exploration \(alpha ([\d.]+)\)",
    "distance": r"\| Minimum distance between designs \| ([\d.]+) requested",
}


def stated(record_text: str) -> dict[str, tuple[str, ...]]:
    """The figures and settings the decision record states, read from its text.

    Line breaks inside its paragraphs are folded to single spaces before matching.
    """
    text = " ".join(record_text.split())
    found = {}
    for name, pattern in PATTERNS.items():
        match = re.search(pattern, text)
        if match is None:
            raise SystemExit(f"the decision record no longer states {name!r}")
        found[name] = match.groups()
    return found


def design(line_name: str) -> str:
    """The design of a line name `<design>-r<k>`."""
    return line_name.rsplit("-r", 1)[0]


def check(name: str, stated_value: Any, found: Any, holds: bool) -> dict[str, Any]:
    """One comparison of a stated value with what was found."""
    return {"check": name, "stated": stated_value, "found": found, "holds": bool(holds)}


def training_checks(table: Path, said: dict[str, tuple[str, ...]]) -> list[dict[str, Any]]:
    """Counts the decision record states about the training table."""
    with table.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    by_design: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        by_design[design(row["Line Name"])].append(float(row["AUC_590"]))
    wells, designs = (int(v) for v in said["wells_designs"])
    count, percent = (int(v) for v in said["far_wells"])
    far = sum(
        1
        for values in by_design.values()
        for value in values
        if abs(value - statistics.median(values)) / statistics.median(values) > percent / 100
    )
    controls = int(said["control_wells"][0])
    return [
        check("training rows", wells, len(rows), len(rows) == wells),
        check("designs", designs, len(by_design), len(by_design) == designs),
        check(
            "control wells", controls, len(by_design[CONTROL]), len(by_design[CONTROL]) == controls
        ),
        check(
            "excluded design absent from training",
            True,
            EXCLUDED not in by_design,
            EXCLUDED not in by_design,
        ),
        check(
            f"kept wells more than {percent} % from their design's median", count, far, far == count
        ),
    ]


def excluded_checks(path: Path, said: dict[str, tuple[str, ...]]) -> list[dict[str, Any]]:
    """The excluded wells and their replicate coefficient of variation."""
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    values = [float(row["AUC_590"]) for row in rows]
    cv = round(100 * statistics.stdev(values) / statistics.mean(values), 1)
    designs = {design(row["Line Name"]) for row in rows}
    stated_cv = int(said["excluded_cv"][0])
    return [
        check("excluded wells", 4, len(rows), len(rows) == 4),
        check(
            "excluded wells are all of one design",
            [EXCLUDED],
            sorted(designs),
            designs == {EXCLUDED},
        ),
        check(
            "replicate CV of the excluded design, percent (sample SD)",
            stated_cv,
            cv,
            round(cv) == stated_cv,
        ),
    ]


def run_file_checks(
    folder: Path, table: Path, said: dict[str, tuple[str, ...]]
) -> list[dict[str, Any]]:
    """The run's configuration and state record against the decision record and the training table."""
    config = json.loads((folder / "config_used.json").read_text())
    state = json.loads((folder / "state.json").read_text())
    fingerprint = state["fingerprint"]
    config_hash = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    table_hash = hashlib.sha256(table.read_bytes()).hexdigest()
    model = config["model"]
    batches = {batch["tag"]: batch for batch in config["recommend"]["batches"]}
    in_config = {
        "num_sklearn_models": model["num_sklearn_models"],
        "num_tpot_models": model["num_tpot_models"],
        "cross_val_partitions": model["cross_val_partitions"],
        "seed": model["seed"],
        "max_mcmc_cores": model["max_mcmc_cores"],
        "niter": config["recommend"]["niter"],
        "batches": {
            tag: [b["n"], b["alpha"], b["rel_rec_distance"]] for tag, b in sorted(batches.items())
        },
    }
    n_a, alpha_a, n_b, alpha_b = said["batches"]
    distance = float(said["distance"][0])
    in_record = {
        "num_sklearn_models": int(said["models"][0]),
        "num_tpot_models": int(said["models"][1]),
        "cross_val_partitions": int(said["partitions"][0]),
        "seed": int(said["seed"][0]),
        "max_mcmc_cores": int(said["cores"][0]),
        "niter": int(said["niter"][0].replace(",", "")),
        "batches": {
            "exploitation": [int(n_a), float(alpha_a), distance],
            "exploration": [int(n_b), float(alpha_b), distance],
        },
    }
    day, start_time, end_time = said["run_window"]
    start = state["stages"]["cv"]["started"]
    end = state["completed"]
    return [
        check(
            "configuration fingerprint in the state record (hash of the canonical JSON)",
            fingerprint["config_sha256"][:16],
            config_hash[:16],
            config_hash == fingerprint["config_sha256"],
        ),
        check(
            "training-table hash in the state record equals the tracked table",
            fingerprint["training_sha256"][:16],
            table_hash[:16],
            table_hash == fingerprint["training_sha256"],
        ),
        check(
            "settings in the decision record's table equal the configuration",
            in_record,
            in_config,
            in_record == in_config,
        ),
        check(
            "run window, UTC",
            f"{day} {start_time} to {end_time}",
            f"{start} to {end}",
            start.startswith(f"{day}T{start_time}") and end.startswith(f"{day}T{end_time}"),
        ),
        check(
            "every stage done, one attempt",
            True,
            state["complete"] and state["attempts"] == 1,
            state["complete"] and state["attempts"] == 1,
        ),
        check(
            "ART commit",
            "ac26b2a",
            fingerprint["art_commit"][:7],
            fingerprint["art_commit"].startswith("ac26b2a"),
        ),
        check(
            "the local ART patch is not in the folder",
            True,
            not list(folder.glob("*.diff")),
            not list(folder.glob("*.diff")),
        ),
    ]


def plate_checks(
    data_root: Path, excluded_path: Path, said: dict[str, tuple[str, ...]]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """From the raw reads: the excluded wells both ways, and the control means of each plate."""
    sys.path.insert(0, str(REPO))
    from scripts.figures import round2_screen_own_plate_590 as screen  # lazy: pandas, the raw reads

    wells, _ = screen.well_aucs(data_root)
    by_well = {(PLATES[int(r.Plate)], r.Well): r for r in wells.itertuples()}
    with excluded_path.open(newline="") as handle:
        excluded = list(csv.DictReader(handle))
    listed = {(row["plate"], row["well"]) for row in excluded}
    assigned = {
        (PLATES[int(r.Plate)], r.Well) for r in wells.itertuples() if r.Condition_ID == EXCLUDED
    }
    raw = [by_well[(row["plate"], row["well"])] for row in excluded]
    largest = max(
        abs(r.AUC_590 - float(row["AUC_590"])) for r, row in zip(raw, excluded, strict=True)
    )
    raw_cv = round(
        100
        * statistics.stdev([r.AUC_590 for r in raw])
        / statistics.mean([r.AUC_590 for r in raw]),
        1,
    )
    controls = wells[wells["Condition_ID"] == CONTROL]
    exact = {
        PLATES[int(p)]: float(v) for p, v in controls.groupby("Plate")["AUC_590"].mean().items()
    }
    means = {k: round(v, 2) for k, v in exact.items()}
    others = [v for k, v in means.items() if k != LOW_PLATE]
    low, lo, hi = (float(v) for v in said["control_means"])
    below = {
        k: round(100 * (1 - exact[LOW_PLATE] / v), 1) for k, v in exact.items() if k != LOW_PLATE
    }
    checks = [
        check(
            "excluded wells are exactly the design's wells in the well assignment",
            sorted(listed),
            sorted(assigned),
            listed == assigned,
        ),
        check(
            "excluded wells' AUC_590 equals a recalculation from the raw reads (largest difference)",
            "< 1e-9",
            largest,
            largest < 1e-9,
        ),
        check(
            "replicate CV of the excluded design from the raw reads, percent",
            int(said["excluded_cv"][0]),
            raw_cv,
            round(raw_cv) == int(said["excluded_cv"][0]),
        ),
        check(
            f"control mean on {LOW_PLATE}",
            low,
            means[LOW_PLATE],
            abs(means[LOW_PLATE] - low) < 0.005,
        ),
        check(
            "control means on the other plates, range",
            [lo, hi],
            [min(others), max(others)],
            abs(min(others) - lo) < 0.005 and abs(max(others) - hi) < 0.005,
        ),
    ]
    return checks, {"control_mean_on_SN1_3c_below_each_other_plate_percent": below}


NOT_CHECKABLE = [
    "that the decisions were made on 2026-11-22, before the run started",
    "that the excluded design's growth curves split after about 12 h, two growing and two declining",
    "that ART relaxed the minimum distance between designs to 0.8 in both batches",
    "the search bounds (input/bounds.csv is not held here)",
    "that the run used the settings of its configuration: the configuration and the state "
    "record are the run's own files",
    "that designs on plate SN1_3c may be about 10 % low",
]


def main() -> int:
    """Run the checks and print the result."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--tables", type=Path, required=True)
    parser.add_argument("--data-root", type=Path)
    args = parser.parse_args()
    said = stated((args.folder / "DECISION_RECORD.md").read_text(encoding="utf-8"))
    table = args.tables / "art_training_590.csv"
    checks = [
        *training_checks(table, said),
        *excluded_checks(args.folder / "excluded_wells.csv", said),
        *run_file_checks(args.folder, table, said),
    ]
    offsets: dict[str, Any] = {}
    if args.data_root:
        more, offsets = plate_checks(args.data_root, args.folder / "excluded_wells.csv", said)
        checks += more
    result = {
        "checks": checks,
        "plate_means_checked": bool(args.data_root),
        "offsets": offsets,
        "not_checkable_here": NOT_CHECKABLE,
        "all_hold": all(c["holds"] for c in checks),
    }
    print(json.dumps(result, indent=2))
    return 0 if result["all_hold"] else 1


if __name__ == "__main__":
    sys.exit(main())
