"""Record reported results that had no tracked source: the 48-well growth run and four sets of counts.

Purpose: give each number a tracked record that names its source, and say which sources a release
         reader can get. The 48-well record also says whether single high reads change a
         conclusion drawn from the growth area (AUC).
Inputs:  --data-root, a checkout that holds the campaign data, the frozen database and the
         design archive (all gitignored). Read only.
Outputs: provenance/reproduction/round2_48well_growth_2026-12-03.json
         provenance/reproduction/reported_counts_2026-12-03.json
Serves:  the release records. Date: 2026-12-03.
Usage:   uv run --extra analysis python scripts/adhoc/record_reported_results_20261203.py --data-root DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tarfile
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / folder) for folder in (".", "scripts", "scripts/ablation", "scripts/benchmark")]

import analyze_growth_auc_primary as growth  # noqa: E402

RECORDS = REPO / "provenance/reproduction"
GROWTH_INPUT = "data/experimental/round2_validation/48well/omics_growth_long.csv"
DATABASE = "data/processed/microgrow.duckdb"
ARCHIVE = "MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz"
ND_INPUT = ("data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/"
            "master_wide_with_nd_predictions.csv")
PREDICTIONS = "provenance/prediction_error_supplement/inputs/benchmark_predictions_590.tsv"
COUNT_SOURCES = (DATABASE, ARCHIVE, ND_INPUT)
GENERATOR = "scripts/adhoc/record_reported_results_20261203.py"
#: provenance/sensitivity/round2_shared_control_auc_od_h.png
FIGURE_SHA256 = "dcfe884cd260b2f5e97f9ac1d3c4f0d06a956b3e95ac93bcbadde30ea870c4fc"

METRICS = {
    "auc_above_first": "primary: trapezoidal area of blank-corrected OD600 above the well's first reading, OD*h",
    "auc_blank_corrected": "trapezoidal area of blank-corrected OD600, first reading kept, OD*h",
    "peak_robust": "highest five-read running median of blank-corrected OD600",
}
OD = "OD600_blank_subtracted"
#: A read this far above the mean of its two neighbours counts as a single-read rise.
RISE = 0.1


def sha256(path: Path) -> str:
    """SHA-256 of a file, read in pieces because the database is several GB."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while piece := handle.read(1 << 20):
            digest.update(piece)
    return digest.hexdigest()


def rounded(value: float) -> float:
    """Eight significant digits: enough to recompute the percentages, and stable across library builds."""
    return float(f"{value:.8g}")


def family(wells: pd.DataFrame, metric: str) -> dict[str, Any]:
    """Each condition's mean and SD, and the six Welch contrasts with Holm-adjusted p values."""
    groups = wells.groupby("condition")[metric]
    contrasts = growth.validation_contrasts(wells, metric)
    return {
        "conditions": {
            str(name): {"n": len(values), "mean": rounded(values.mean()), "sd": rounded(values.std(ddof=1))}
            for name, values in groups
        },
        "contrasts": [
            {"condition": row["condition"], "reference": row["reference"],
             **{key: rounded(row[key]) for key in ("percent_change", "p", "p_holm")}}
            for row in contrasts.to_dict("records")
        ],
    }


def rises(long: pd.DataFrame) -> pd.DataFrame:
    """Interior reads more than RISE above the mean of the same well's neighbouring reads."""
    ordered = long.sort_values(["well", "time_h"])
    reads = ordered.groupby("well")[OD]
    neighbours = (reads.shift(1) + reads.shift(-1)) / 2
    found = ordered.assign(neighbour_mean=neighbours)
    return found[found[OD] - found.neighbour_mean > RISE]


def spike_variant(long: pd.DataFrame, chosen: pd.DataFrame, name: str) -> dict[str, Any]:
    """The primary family again, with the chosen reads replaced by their neighbours' mean."""
    changed = long.copy()
    changed.loc[chosen.index, OD] = chosen.neighbour_mean
    return {
        "name": name,
        "replaced_reads": [
            {"condition": row.condition, "well": row.well, "time_h": rounded(row.time_h),
             "od": rounded(getattr(row, OD)), "neighbour_mean": rounded(row.neighbour_mean)}
            for row in chosen.itertuples()
        ],
        **family(growth.validation_metrics(changed), "auc_above_first"),
    }


def significant(wells: pd.DataFrame, metric: str) -> int:
    """How many of the six comparisons have a Holm-adjusted p below 0.05."""
    return int((growth.validation_contrasts(wells, metric)["p_holm"] < 0.05).sum())


def growth_record(data_root: Path) -> dict[str, Any]:
    """Means, SDs and contrasts of the 48-well run, and the check on single high reads."""
    long = pd.read_csv(data_root / GROWTH_INPUT)
    wells = growth.validation_metrics(long)
    found = rises(long)
    smoothed = long.copy()
    smoothed.loc[found.index, OD] = found.neighbour_mean
    return {
        "schema_version": 1,
        "record_date": "2026-12-03",
        "generator": GENERATOR,
        "input": {"path": GROWTH_INPUT, "sha256": sha256(data_root / GROWTH_INPUT),
                  "availability": "in the data deposit"},
        "metrics_and_tests_from": "scripts/analyze_growth_auc_primary.py",
        "method": {
            "wells": "21 wells, 7 media, 3 wells each, 145 reads per well; no well or read left out",
            "tests": "two-sided Welch tests: five designed media against ctrl_media (MP_plus), and ctrl_media against MP",
            "multiplicity": "Holm correction across the six tests, separately for each metric",
            "choice_of_primary_metric": "made after the results were known; see docs/GROWTH_AUC_ANALYSIS.md",
            "replication": "three wells a medium on one plate: no evidence of reproducibility between plates",
        },
        "metrics": {metric: {"definition": text, **family(wells, metric)} for metric, text in METRICS.items()},
        "single_read_rises": {
            "definition": f"a read more than {RISE} OD above the mean of the same well's two neighbouring reads",
            "treatment": "the read is replaced by that mean; each variant below uses auc_above_first only",
            "outcome": "every auc_above_first comparison stays below Holm p = 0.05 in all three variants",
            "raw_peak": {
                "note": "the highest single read, a secondary metric, does depend on these reads",
                "comparisons_below_holm_0.05": {
                    "as_measured": significant(wells, "peak_raw"),
                    "every_such_read_replaced": significant(growth.validation_metrics(smoothed), "peak_raw"),
                },
            },
            "variants": [
                spike_variant(long, found[found.condition == "ctrl_media"], "the ctrl_media read"),
                spike_variant(long, found[found.condition == "MPOB_068"], "the MPOB_068 read"),
                spike_variant(long, found, "every such read on the plate"),
            ],
        },
    }


def entry_kinds(selected: set[str]) -> dict[str, int]:
    """Split selected entries by ID prefix: the database keeps stock solutions beside media."""
    kinds = [entry.split(":")[0] for entry in selected]
    return {"total": len(kinds), "media": kinds.count("mediadive.medium"),
            "solutions": kinds.count("mediadive.solution"), "templates": kinds.count("mp_medium_template")}


def det_md_counts(data_root: Path) -> dict[str, Any]:
    """How many organisms and recipe entries each arm of the deterministic baseline starts from."""
    import det_md_baseline as det_md
    import duckdb

    genera, carbon = "|".join(det_md.METHYLOTROPH_GENERA), "|".join(det_md.C1_PATTERNS)
    with duckdb.connect(str(data_root / DATABASE), read_only=True) as connection:
        def count(query: str) -> int:
            row = connection.execute(query).fetchone()
            assert row is not None
            return int(row[0])
        organisms = count(f"SELECT count(*) FROM organisms WHERE regexp_matches(name, '^({genera}) ')")
        linked = count("SELECT count(DISTINCT o.id) FROM organism_media om JOIN organisms o ON o.id = om.organism_id "
                       f"WHERE regexp_matches(o.name, '^({genera}) ')")
        tris = count("SELECT count(*) FROM (SELECT mi.media_id FROM media_ingredients mi "
                     "JOIN ingredients i ON i.id = mi.ingredient_id "
                     f"WHERE regexp_matches(lower(i.name), '({carbon})') GROUP BY mi.media_id "
                     "HAVING bool_and(lower(i.name) LIKE 'trishydroxymethyl%'))")
        arms = {"Det-MD-A": entry_kinds(det_md.fetch_methylotroph_media(connection)),
                "Det-MD-B": entry_kinds(det_md.fetch_c1_media(connection))}
    return {
        "source": {"path": DATABASE, "sha256": sha256(data_root / DATABASE),
                   "availability": "not distributed; see docs/DATABASE_SNAPSHOT.md"},
        "selection_rules_from": "scripts/ablation/det_md_baseline.py",
        "organisms_in_the_15_genera": organisms,
        "of_these_linked_to_any_medium": linked,
        "selected_entries": arms,
        "det_md_b_entries_matching_only_tris_buffer_names": tris,
        "note": "Det-MD-A selects through organisms. Det-MD-B uses no organisms: it selects every entry with an "
                f"ingredient whose name contains one of {', '.join(det_md.C1_PATTERNS)}.",
    }


def design_archive(data_root: Path) -> dict[str, Any]:
    """What the archive of 2026-01-29 records about its own optimisation."""
    folder = "plate_designs_v10_maxprooptblock_long"
    with tarfile.open(data_root / ARCHIVE) as archive:
        def member(name: str) -> str:
            handle = archive.extractfile(f"{folder}/{name}")
            assert handle is not None
            return handle.read().decode("utf-8")
        quality = yaml.safe_load(member("design_quality_metrics_v10.yaml"))
        candidates = len(member("candidate_points_v10.csv").splitlines()) - 1
    return {
        "source": {"path": ARCHIVE, "sha256": sha256(data_root / ARCHIVE),
                   "availability": "withheld; docs/exploratory/V10_DESIGN_EVALUATION_20261009.md reproduces the criterion"},
        "maxpro_criterion": quality["maxpro_criterion"],
        "criterion_scale": "concentrations in mM; it depends on units and bounds, so it does not rank designs",
        "optimization_seconds": quality["optimization_time_seconds"],
        "optimization_iterations": quality["optimization_iterations"],
        "candidate_points": candidates,
    }


def nd_below_standard(data_root: Path) -> dict[str, Any]:
    """Round-2 sample wells reading below their own plate's lowest-signal standard."""
    table = pd.read_csv(data_root / ND_INPUT)
    standard = table.Condition_ID.astype(str).str.match(r"^Nd_[\d.]+uM$")
    counts = {}
    for time in ("t1", "t2", "t3"):
        column = f"abs660_{time}"
        lowest = table[standard].groupby(["Plate", "Nd_target_uM"])[column].median().groupby("Plate").min()
        samples = table[~standard]
        counts[time] = int((samples[column] < samples.Plate.map(lowest)).sum())
    return {
        "source": {"path": ND_INPUT, "sha256": sha256(data_root / ND_INPUT), "availability": "in the data deposit"},
        "rule": "absorbance at 660 nm below the lowest per-level median of the same plate's standards (three wells a level)",
        "sample_wells": int((~standard).sum()),
        "below": counts,
        "fuller_check": "scripts/adhoc/arsenazo_range_check_round2_1520.py",
    }


def benchmark_intervals() -> dict[str, Any]:
    """Bootstrap intervals for the held-out R2 of the three benchmark models, from tracked predictions."""
    import benchmark_uncertainty

    table = pd.read_csv(REPO / PREDICTIONS, sep="\t")
    models = {name.removeprefix("pred_"): table[name].to_numpy() for name in table if name.startswith("pred_")}
    result = benchmark_uncertainty.bootstrap_r2(table.observed.to_numpy(), models, n_boot=2000, seed=0)
    return {
        "source": {"path": PREDICTIONS, "sha256": sha256(REPO / PREDICTIONS), "availability": "in this repository"},
        "bootstrap_from": "scripts/benchmark/benchmark_uncertainty.py",
        "conditions": len(table),
        "resamples": result["n_boot"],
        "seed": result["seed"],
        "r2": {model: {"point": round(row["point"], 4), "ci95": [round(x, 4) for x in row["ci95"]]}
               for model, row in result["per_model"].items()},
        "limitation": "percentile intervals: with 70 conditions, resampled R2 is skewed and biased downward",
    }


def counts_record(data_root: Path) -> dict[str, Any]:
    """Four sets of reported numbers, each with the file it comes from."""
    return {
        "schema_version": 1,
        "record_date": "2026-12-03",
        "generator": GENERATOR,
        "det_md_baseline": det_md_counts(data_root),
        "design_archive_2026-01-29": design_archive(data_root),
        "round2_nd_below_lowest_standard": nd_below_standard(data_root),
        "held_out_benchmark_590": benchmark_intervals(),
    }


def main() -> None:
    """Write both records; refuse to replace one that exists."""
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--data-root", type=Path, default=REPO)
    data_root = ap.parse_args().data_root
    for name, record in (("round2_48well_growth_2026-12-03.json", growth_record(data_root)),
                         ("reported_counts_2026-12-03.json", counts_record(data_root))):
        with (RECORDS / name).open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(record, indent=2) + "\n")
        print(f"wrote provenance/reproduction/{name}")


if __name__ == "__main__":
    main()
