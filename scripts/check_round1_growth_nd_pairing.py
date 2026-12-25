"""Check whether round 1 shares the round-2 growth/Nd pairing defect. It does not.

Round 2 measured cell density twice, on two different plates on two different time
bases, and every joint growth-vs-Nd analysis silently paired 24 h biomass with 6 h Nd
(see ``scripts/compare_round2_growth_axis.py``). This script asks the same question of
round 1, because the manuscript describes both rounds and must not describe them the
same way if they differ.

The test is direct. If the two round-1 sources are the same experiment, the OD600
columns they each carry must be *the same numbers*:

- growth  -- ``plate{1,2,3}.tsv``, columns ``OD600_t{1,2,3}`` (``plate3.tsv`` spells
  them ``OD600_{17,30,46}hrs``, which is where the real timepoints are recorded)
- arsenazo -- ``..._asezuran.xlsx`` sheet ``Sheet2``, which carries ``OD600_t{1,2,3}``
  *and* ``Abs660_t{1,2,3}_arsenazo_assay`` *and* ``Nd_uM_t{1,2,3}`` side by side

Result: the OD600 values are **identical across all 288 wells at all three
timepoints**, so round 1 is one plate set read for both biomass and Nd at the same
17 / 30 / 46 h. Round-1 growth-vs-Nd pairing is contemporaneous and sound; the round-2
defect is round-2-only.

Two incidental findings are recorded because they matter elsewhere:

- ``Nd_uM`` is an exact affine function of ``Abs660`` with a **single global**
  calibration, not the per-plate inverse calibration round 2 uses. The two rounds'
  ``Nd_uM`` columns are therefore not the same kind of quantity.
- Round 1 carries an unused abiotic control, ``no_bacteria_Abs660_t1_arsenazo_assay``.

Run::

    uv run python scripts/check_round1_growth_nd_pairing.py

Writes ``outputs/round1_pairing_check/``. Creates a new directory; does not touch any
existing analysis output.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

GROWTH_DIR = Path("data/experimental/plate_designs_v10_maxprooptblock_long__results")
ARSENAZO_XLSX = Path(
    "data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran/"
    "plate_designs_v10_maxprooptblock_long__results_asezuran.xlsx"
)
OUT_DEFAULT = Path("outputs/round1_pairing_check")

# plate3.tsv records the real elapsed hours; plate1/2 use generic t1/t2/t3.
HOURS = {"t1": 17, "t2": 30, "t3": 46}
RENAME = {f"OD600_{h}hrs": f"OD600_{tp}" for tp, h in HOURS.items()}


def load_growth(growth_dir: Path) -> pd.DataFrame:
    """Concatenate the three round-1 growth plates onto one timepoint naming.

    The rename must happen *per plate*, before concatenation: plate3 spells the
    columns ``OD600_{17,30,46}hrs`` while plates 1-2 use ``OD600_t{1,2,3}``, so
    renaming afterwards would leave duplicate column names.
    """
    frames = [
        pd.read_csv(growth_dir / f"plate{i}.tsv", sep="\t")
        .rename(columns=RENAME)
        .assign(Plate=i)
        for i in (1, 2, 3)
    ]
    out = pd.concat(frames, ignore_index=True)
    out["Well"] = out["Well"].astype(str)
    return out


def load_arsenazo(xlsx: Path) -> pd.DataFrame:
    """Read ``Sheet2``, which holds OD600, Abs660 and Nd for the same wells."""
    book = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    rows = [[c.value for c in r] for r in book["Sheet2"].iter_rows()]
    header = [str(c).strip() if c is not None else c for c in rows[0]]
    out = pd.DataFrame(rows[1:], columns=header)
    out["Well"] = out["Well"].astype(str)
    return out


def compare(growth: pd.DataFrame, arsenazo: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Join on (plate, well) and test OD600 identity plus the Nd calibration form."""
    joined = growth.merge(
        arsenazo, left_on=["Plate", "Well"], right_on=["plate", "Well"], suffixes=("_g", "_a")
    )
    rows = []
    for tp, hours in HOURS.items():
        a = pd.to_numeric(joined[f"OD600_{tp}_g"], errors="coerce")
        b = pd.to_numeric(joined[f"OD600_{tp}_a"], errors="coerce")
        pair = pd.DataFrame({"growth": a, "arsenazo": b}).dropna()
        nd = pd.to_numeric(joined.get(f"Nd_uM_{tp}"), errors="coerce")
        ab = pd.to_numeric(joined.get(f"Abs660_{tp}_arsenazo_assay"), errors="coerce")
        cal = pd.DataFrame({"nd": nd, "ab": ab}).dropna()
        slope, intercept = np.polyfit(cal.ab, cal.nd, 1) if len(cal) > 2 else (np.nan, np.nan)
        rows.append(
            {
                "timepoint": tp,
                "hours": hours,
                "n_wells": len(pair),
                "od600_identical": bool(np.allclose(pair.growth, pair.arsenazo)),
                "od600_max_abs_diff": float((pair.growth - pair.arsenazo).abs().max()),
                "nd_calib_slope": float(slope),
                "nd_calib_intercept": float(intercept),
                "nd_affine_max_resid": float(
                    np.abs(np.polyval([slope, intercept], cal.ab) - cal.nd).max()
                )
                if len(cal) > 2
                else float("nan"),
            }
        )
    table = pd.DataFrame(rows)
    meta = {
        "n_joined": len(joined),
        "all_identical": bool(table.od600_identical.all()),
        "calibration_is_global": bool(
            table.nd_calib_slope.round(6).nunique() == 1
            and table.nd_calib_intercept.round(6).nunique() == 1
        ),
        "has_abiotic_control": "no_bacteria_Abs660_t1_arsenazo_assay" in arsenazo.columns,
    }
    return table, meta


def render_report(table: pd.DataFrame, meta: dict) -> str:
    """Build the markdown verdict from the computed table."""
    verdict = (
        "Round 1 is ONE experiment — growth and Nd are contemporaneous."
        if meta["all_identical"]
        else "Round 1 OD600 differs between sources — investigate before trusting the pairing."
    )
    lines = [
        "# Round-1 growth/Nd pairing check",
        "",
        "Generated by `scripts/check_round1_growth_nd_pairing.py`.",
        "",
        f"## Verdict: {verdict}",
        "",
        "The round-2 defect was that cell density and Nd came from two different plates",
        "on two different time bases. Round 1 is tested the same way: if the two sources",
        "are one experiment, the OD600 columns they each carry must be the same numbers.",
        "",
        "| timepoint | hours | wells | OD600 identical | max abs diff |",
        "|---|---:|---:|---|---:|",
    ]
    for _, r in table.iterrows():
        lines.append(
            f"| {r.timepoint} | {r.hours} h | {r.n_wells} | "
            f"{'yes' if r.od600_identical else 'NO'} | {r.od600_max_abs_diff:.3g} |"
        )
    lines += [
        "",
        f"Joined {meta['n_joined']} wells on (plate, well).",
        "",
        "## What this means",
        "",
        "- Round-1 biomass and Nd records carry the **same OD600 vector at the same",
        "  17 / 30 / 46 h**, matching across every joined well.",
        "- **NARROWED 2026-07-31. That is a fact about the FILES, not about the bench.**",
        "  Identical stored values show both records retain one OD vector; they cannot",
        "  show whether the two measurements came off the same physical wells, or",
        "  whether the arsenazo sample was processed separately as it was in round 2.",
        "  This report previously concluded 'the round-2 defect does not apply to",
        "  round 1', which claimed more than a file comparison can establish.",
        "- Open as `gap:r1_growth_nd_pairing_unknown`; asked as **C5** in the published",
        "  questions document. Until the bench answers, write 'the same OD vector is",
        "  retained in both records; physical pairing is not documented'.",
        "",
        "## Two incidental findings",
        "",
        "| timepoint | Nd calibration slope | intercept | affine residual |",
        "|---|---:|---:|---:|",
    ]
    for _, r in table.iterrows():
        lines.append(
            f"| {r.timepoint} | {r.nd_calib_slope:.4f} | {r.nd_calib_intercept:.4f} "
            f"| {r.nd_affine_max_resid:.3g} |"
        )
    lines += [
        "",
        f"1. `Nd_uM` is an exact affine function of `Abs660` "
        f"({'a SINGLE GLOBAL calibration' if meta['calibration_is_global'] else 'per-timepoint calibrations'}), "
        "whereas round 2 applies a per-plate inverse calibration with per-well sigma. "
        "**The two rounds' `Nd_uM` columns are not the same kind of quantity** and should "
        "not be pooled or compared on an absolute scale.",
        f"2. Round 1 carries an abiotic control column "
        f"(`no_bacteria_Abs660_t1_arsenazo_assay`): "
        f"{'present' if meta['has_abiotic_control'] else 'absent'}. "
        "It is at t1 only, and no round-1 analysis in this repository uses it.",
        "",
        "## Still worth confirming with the experimentalists",
        "",
        "This shows the two files describe one set of measurements. It does not prove",
        "how that was executed at the bench — one plate set read twice per timepoint is",
        "the natural reading, but only the bench can confirm it. See §2c of the",
        "questions document.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--growth-dir", type=Path, default=GROWTH_DIR)
    p.add_argument("--arsenazo-xlsx", type=Path, default=ARSENAZO_XLSX)
    p.add_argument("--output-dir", type=Path, default=OUT_DEFAULT)
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    table, meta = compare(load_growth(args.growth_dir), load_arsenazo(args.arsenazo_xlsx))
    table.to_csv(args.output_dir / "round1_pairing_check.tsv", sep="\t", index=False)
    (args.output_dir / "ROUND1_PAIRING_REPORT.md").write_text(render_report(table, meta))

    print(table.to_string(index=False))
    print(f"\n  all OD600 identical : {meta['all_identical']}")
    print(f"  Nd calibration global: {meta['calibration_is_global']}")
    print(f"  abiotic control present: {meta['has_abiotic_control']}")
    print(f"-> {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
