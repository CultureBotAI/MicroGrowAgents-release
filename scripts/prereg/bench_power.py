"""Prepare #730 precision scenarios and unbound complete-block well slots.

This does not select recipes, freeze an experiment, or claim that a plate ran.
The historical default is 48-well OD600 robust peak; applying its residual SD
to a prospective 590 nm assay is an explicit sensitivity assumption.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import random
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Repeatability:
    """Pooled within-condition variation without between-condition mean shifts."""

    pooled_sd: float
    residual_df: int
    condition_count: int
    well_count: int
    control_mean: float


def _number(value: object, name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(str(value))
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return result


def _integer(value: int, name: str, minimum: int = 1) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def estimate_repeatability(rows: Sequence[Mapping[str, object]], metric: str) -> Repeatability:
    """Pool residual sums of squares within each plate/condition cell.

    Inputs without a plate column represent one plate. Every condition needs at
    least two replicates; missing measurements are errors, not silent exclusions.
    """
    groups: dict[tuple[str, str], list[float]] = defaultdict(list)
    wells: set[tuple[str, str]] = set()
    replicates: set[tuple[str, str, str]] = set()
    for row in rows:
        for column in ("condition", "replicate", "well", metric):
            if column not in row or row[column] is None or str(row[column]).strip() == "":
                raise ValueError(f"missing required value: {column}")
        plate = str(row.get("plate", "single_plate")).strip()
        if not plate or row.get("plate", "single_plate") is None:
            raise ValueError("missing plate identity")
        condition, well = str(row["condition"]), str(row["well"])
        replicate_key = (plate, condition, str(row["replicate"]))
        if (plate, well) in wells or replicate_key in replicates:
            raise ValueError("duplicate well or condition/replicate identity")
        wells.add((plate, well))
        replicates.add(replicate_key)
        groups[plate, condition].append(_number(row[metric], metric))
    if not groups or any(len(values) < 2 for values in groups.values()):
        raise ValueError("each plate/condition requires at least two measured replicates")
    controls = [
        value
        for (_, condition), values in groups.items()
        if condition == "ctrl_media"
        for value in values
    ]
    if not controls or statistics.mean(controls) <= 0:
        raise ValueError("a positive ctrl_media mean is required")
    residual_df = sum(len(values) - 1 for values in groups.values())
    sse = math.fsum((len(values) - 1) * statistics.variance(values) for values in groups.values())
    sd = math.sqrt(sse / residual_df)
    if sd <= 0:
        raise ValueError("positive measured residual variation is required")
    conditions = {condition for _, condition in groups}
    return Repeatability(sd, residual_df, len(conditions), len(rows), statistics.mean(controls))


def minimum_detectable_difference(
    sd: float,
    *,
    k: int,
    replicates: int = 4,
    plates: int = 1,
    alpha: float = 0.05,
    target_power: float = 0.8,
) -> float:
    """Two-sided MDE for the mean contrast of two fixed sets of k recipes.

    All recipes occur on every plate. Residual variance is estimated within
    plate/recipe, so df = 2*k*plates*(replicates-1). The contrast's variance is
    2*sd²/(k*plates*replicates). A shared own-plate control subtraction cancels
    in L3-minus-D1. These assumptions do not support generalization to unseen
    recipes, future model runs, or a different cultivation format.
    """
    from scipy.optimize import brentq
    from scipy.stats import nct, t

    sd = _number(sd, "sd")
    alpha, target_power = _number(alpha, "alpha"), _number(target_power, "target_power")
    for value, name, minimum in ((k, "k", 1), (replicates, "replicates", 2), (plates, "plates", 1)):
        _integer(value, name, minimum)
    if sd <= 0 or not 0 < alpha < target_power < 1:
        raise ValueError("require sd > 0 and 0 < alpha < target_power < 1")
    df = 2 * k * plates * (replicates - 1)
    critical = float(t.ppf(1 - alpha / 2, df))

    def residual(noncentrality: float) -> float:
        value = float(
            nct.sf(critical, df, noncentrality)
            + nct.cdf(-critical, df, noncentrality)
            - target_power
        )
        if not math.isfinite(value):
            raise ValueError("noncentral-t power evaluation is not finite")
        return value

    # Keep the solve near its root; very large noncentrality can make the
    # installed SciPy tail routine return NaN even for ordinary finite df.
    upper = 1.0
    while residual(upper) < 0:
        upper *= 2
        if upper > 100:
            raise ValueError("could not bracket the requested power")
    nc = float(brentq(residual, 0.0, upper))
    return nc * sd * math.sqrt(2 / (k * plates * replicates))


def make_slot_layout(
    *,
    k: int,
    plates: int = 1,
    replicates: int = 4,
    rows: int = 8,
    columns: int = 12,
    blanks: int = 8,
    include_l1: bool = False,
    seed: int = 730,
) -> list[dict[str, Any]]:
    """Randomize identical complete blocks; slots have no assigned recipes yet."""
    for value, name, minimum in (
        (k, "k", 1),
        (plates, "plates", 1),
        (replicates, "replicates", 2),
        (rows, "rows", 1),
        (columns, "columns", 1),
        (blanks, "blanks", 1),
        (seed, "seed", 0),
    ):
        _integer(value, name, minimum)
    if rows > 26:
        raise ValueError("row labels support at most 26 rows")
    arms = ["D1", "L3"] + (["L1"] if include_l1 else [])
    needed = (len(arms) * k + 2) * replicates + blanks
    if needed > rows * columns:
        raise ValueError(f"complete block needs {needed} wells; plate capacity is {rows * columns}")
    slots = [
        (arm, f"{arm}_{rank:02d}", replicate)
        for arm in arms
        for rank in range(1, k + 1)
        for replicate in range(1, replicates + 1)
    ]
    slots += [
        (arm, arm, replicate)
        for arm in ("ctrl_media", "published_MP")
        for replicate in range(1, replicates + 1)
    ]
    slots += [("blank", "blank", replicate) for replicate in range(1, blanks + 1)]
    rng = random.Random(seed)
    output = []
    for plate in range(1, plates + 1):
        positions = [
            f"{chr(65 + row)}{column}" for row in range(rows) for column in range(1, columns + 1)
        ]
        rng.shuffle(positions)
        for (arm, condition, replicate), well in zip(slots, positions):
            output.append(
                {
                    "plate": plate,
                    "well": well,
                    "arm": arm,
                    "condition_slot": condition,
                    "replicate": replicate,
                    "status": "UNBOUND_SLOT",
                }
            )
    return output


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    """Write a new, checksum-recorded preparation directory without overwriting."""
    from scipy.stats import chi2

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--metrics",
        type=Path,
        default=ROOT / "outputs/round2_48well_validation/per_well_metrics.csv",
    )
    parser.add_argument("--metric", default="od_peak_robust")
    parser.add_argument("--source-wavelength-nm", type=int, default=600)
    parser.add_argument("--source-plate-format", type=int, default=48)
    parser.add_argument("--prospective-wavelength-nm", type=int, default=590)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-k", type=int, default=10)
    parser.add_argument("--layout-k", type=int, default=4)
    parser.add_argument("--plates", type=int, default=1)
    parser.add_argument("--replicates", type=int, default=4)
    parser.add_argument("--rows", type=int, default=8)
    parser.add_argument("--columns", type=int, default=12)
    parser.add_argument("--blanks", type=int, default=8)
    parser.add_argument("--seed", type=int, default=730)
    parser.add_argument("--include-l1", action="store_true")
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--power", type=float, default=0.8)
    args = parser.parse_args(argv)
    _integer(args.max_k, "max_k")
    for name in ("source_wavelength_nm", "source_plate_format", "prospective_wavelength_nm"):
        _integer(getattr(args, name), name)
    source_bytes = args.metrics.read_bytes()
    stream = io.StringIO(source_bytes.decode("utf-8-sig"), newline="")
    estimates = estimate_repeatability(list(csv.DictReader(stream)), args.metric)
    layout_options: dict[str, Any] = dict(
        plates=args.plates,
        replicates=args.replicates,
        rows=args.rows,
        columns=args.columns,
        blanks=args.blanks,
        seed=args.seed,
        include_l1=args.include_l1,
    )
    slots = make_slot_layout(k=args.layout_k, **layout_options)
    # Every reported k must also fit a complete block on each proposed plate.
    make_slot_layout(k=args.max_k, **layout_options)
    power_rows = []
    for k in range(1, args.max_k + 1):
        for multiplier in (1.0, 1.5, 2.0):
            mde = minimum_detectable_difference(
                estimates.pooled_sd * multiplier,
                k=k,
                replicates=args.replicates,
                plates=args.plates,
                alpha=args.alpha,
                target_power=args.power,
            )
            power_rows.append(
                {
                    "k_per_arm": k,
                    "plates": args.plates,
                    "replicates_per_condition_per_plate": args.replicates,
                    "sd_multiplier": multiplier,
                    "assumed_sd": estimates.pooled_sd * multiplier,
                    "mde": mde,
                    "mde_percent_of_historical_control": 100 * mde / estimates.control_mean,
                    "alpha": args.alpha,
                    "target_power": args.power,
                    "residual_df": 2 * k * args.plates * (args.replicates - 1),
                }
            )
    report = {
        "status": "PREPARATION_ONLY",
        "dispensing_ready": False,
        "selected_k": None,
        "layout_preview_k": args.layout_k,
        "layout_options": layout_options,
        "source": str(args.metrics.resolve()),
        "source_metric": args.metric,
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_wavelength_nm": args.source_wavelength_nm,
        "source_plate_format": args.source_plate_format,
        "prospective_wavelength_nm": args.prospective_wavelength_nm,
        "source_metadata_basis": "operator-declared; not inferred from metric names",
        "repeatability": asdict(estimates),
        "source_sd_interval_95": [
            estimates.pooled_sd
            * math.sqrt(estimates.residual_df / float(chi2.ppf(q, estimates.residual_df)))
            for q in (0.975, 0.025)
        ],
        "assumptions": [
            "Fixed, equally weighted recipe sets; independent normal well errors with common residual variance.",
            "Each plate contains every recipe; residual variance is estimated within plate/recipe.",
            "Shared own-plate control subtraction cancels in L3-minus-D1.",
            "Historical source variability does not establish prospective assay precision, even at the same wavelength.",
            "No assertion of biological independence between wells sharing a preparation or inoculum.",
            "No inference to unseen recipes, future model runs or cultivation formats.",
        ],
        "remaining": [
            "Complete #728 and freeze a common recipe-construction/ranking rule.",
            "Bind full recipes and both control formulations to the slots with provenance.",
            "Confirm primary growth estimator, practical effect target and variance assumptions; choose k.",
            "Finalize raw-export adapter and within-plate contrast analysis before dispensing.",
            "Tag the complete protocol; obtain condition sign-off and record the delivered plate.",
            "Schedule and perform cultivation; ingest measurements and register the outcome.",
        ],
    }
    args.output.mkdir(parents=True, exist_ok=False)
    _write_csv(args.output / "power_sensitivity.csv", power_rows)
    _write_csv(args.output / "layout_slots.csv", slots)
    report["artifacts"] = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(args.output.iterdir())
    }
    (args.output / "planning.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "status": report["status"],
                "output": str(args.output),
                "power_scenarios": len(power_rows),
                "unbound_slots": len(slots),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
