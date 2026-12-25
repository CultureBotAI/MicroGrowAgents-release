"""The named-response Sobol harness must reproduce the published table (#544).

The published Sobol indices were fit to a max-across-timepoints fallback that
nobody chose (`generate_optimization_report.py` falls back to
`max_{measurement}_{mode}` and caches the GP without recording the response).
This harness makes the response an explicit, required argument and holds the GP
config identical to the producer, so a recompute reports the RESPONSE choice,
not a model or sampler difference. The canary that guarantees that is: run it
against the published response and it reproduces the published table within the
±0.012 residue of the producer's unseeded sampler, with identical rank order.

The inputs are local-only (analysis outputs under gitignored `outputs/`), so this
skips on a fresh checkout rather than failing.
"""

from __future__ import annotations

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
HARNESS = REPO / "scripts" / "recompute_sobol_named_response.py"
R2_STATS = (
    REPO
    / "outputs/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis_absolute"
    / "v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv"
)

#: The published round-2 Sobol total-order indices (ST), from the frozen
#: `sensitivity_sobol_absolute.csv`. The harness must land within ±0.012 of these.
PUBLISHED_ST = {
    "Total_Phosphate_mM_first": 0.653,
    "(NH4)2SO4_mM_first": 0.258,
    "Succinate_mM_first": 0.203,
    "Methanol_mM_first": 0.155,
    "CoCl2_first": 0.103,
    "PQQ_first": 0.060,
}
TOL = 0.012

_NEEDS_INPUT = pytest.mark.skipif(
    not R2_STATS.exists(),
    reason="round-2 replicate statistics are local-only (gitignored outputs/); "
    "run the analysis pipeline first",
)


def test_harness_requires_an_explicit_response_column():
    """No fallback, by design — the whole point of #544."""
    r = subprocess.run(
        [sys.executable, str(HARNESS), "--stats", str(R2_STATS)],
        capture_output=True, text=True,
    )
    assert r.returncode != 0
    assert "--response" in (r.stderr + r.stdout)


@_NEEDS_INPUT
def test_canary_reproduces_the_published_table_within_tolerance():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "canary"
        r = subprocess.run(
            [
                sys.executable, str(HARNESS),
                "--stats", str(R2_STATS),
                "--response", "max_Abs740_absolute",
                "--wavelength", "740",
                "--evidence", "RECORDED_BY_INSTRUMENT",
                "--elapsed", "max over 3.00/24.00/47.67 h",
                "--out-dir", str(out),
                "--seed", "0", "--n-samples", "1024",
            ],
            capture_output=True, text=True, timeout=600,
        )
        assert r.returncode == 0, r.stderr
        csvs = list(out.glob("*.csv"))
        assert csvs, "harness wrote no CSV"
        with open(csvs[0], newline="") as handle:
            rows = list(csv.DictReader(handle))
        hdr = rows[0].keys()
        st_col = next(c for c in hdr if c.strip().upper() == "ST")
        name_col = next(c for c in hdr if c.lower() in ("ingredient", "factor", "parameter", "name"))
        got = {row[name_col]: float(row[st_col]) for row in rows}

        for name, pub in PUBLISHED_ST.items():
            assert name in got, f"missing factor {name}"
            assert abs(got[name] - pub) <= TOL, (
                f"{name}: recompute {got[name]:.4f} vs published {pub:.4f} "
                f"(Δ {abs(got[name]-pub):.4f} > {TOL})"
            )
        # rank order must be identical
        recompute_rank = [k for k, _ in sorted(
            ((k, got[k]) for k in PUBLISHED_ST), key=lambda kv: -kv[1])]
        published_rank = [k for k, _ in sorted(PUBLISHED_ST.items(), key=lambda kv: -kv[1])]
        assert recompute_rank == published_rank, (
            f"rank changed: {recompute_rank} vs {published_rank}"
        )


def _write_valid_stats(path: Path) -> None:
    """A minimal but VALID replicate-statistics TSV: one `_first` column per factor
    prefix plus a response column, with enough varied rows for the GP + Sobol to run."""
    import numpy as np

    rng = np.random.RandomState(0)
    n = 24
    cols = {
        "Total_Phosphate_mM_first": rng.uniform(5, 50, n),
        "(NH4)2SO4_mM_first": rng.uniform(2, 50, n),
        "CoCl2_first": rng.uniform(0, 2, n),
        "Succinate_mM_first": rng.uniform(0, 30, n),
        "Methanol_mM_first": rng.uniform(50, 200, n),
        "PQQ_first": rng.uniform(0, 5, n),
    }
    # A response that actually depends on the factors, so the GP is not degenerate.
    stacked = np.vstack(list(cols.values())).T
    response = stacked @ rng.uniform(0.1, 1.0, stacked.shape[1]) + rng.normal(0, 0.01, n)
    header = list(cols) + ["max_Abs740_absolute"]
    lines = ["\t".join(header)]
    for i in range(n):
        row = [f"{cols[c][i]:.6f}" for c in cols] + [f"{response[i]:.6f}"]
        lines.append("\t".join(row))
    path.write_text("\n".join(lines) + "\n")


def test_input_file_outside_the_repo_does_not_crash_metadata(tmp_path: Path):
    """RUN_METADATA.json records `input_file` via Path.relative_to(REPO), which RAISES
    for a stats path outside the repo tree (e.g. an input assembled in a temp dir). The
    harness must fall back to the absolute path and still finish, not blow up at the end
    after doing all the Sobol work."""
    import json

    # Copy the unchanged standalone script into a minimal checkout layout (#1050).
    # Its input is a sibling of that checkout even when TMPDIR is inside this worktree.
    checkout = (tmp_path / "checkout").resolve()
    isolated_harness = checkout / "scripts" / HARNESS.name
    isolated_harness.parent.mkdir(parents=True)
    isolated_harness.write_bytes(HARNESS.read_bytes())
    stats_dir = tmp_path / "inputs"
    out_dir = tmp_path / "results"
    stats_dir.mkdir()
    out_dir.mkdir()
    stats = stats_dir / "outside_stats.tsv"
    _write_valid_stats(stats)
    assert checkout not in stats.resolve().parents, "stats must be OUTSIDE the repo for this test"
    out = out_dir / "cell"
    r = subprocess.run(
        [
            sys.executable, str(isolated_harness),
            "--stats", str(stats),
            "--response", "max_Abs740_absolute",
            "--wavelength", "740", "--evidence", "RECORDED_BY_INSTRUMENT",
            "--elapsed", "synthetic", "--out-dir", str(out),
            "--seed", "0", "--n-samples", "32",
        ],
        capture_output=True, text=True, timeout=600,
    )
    assert r.returncode == 0, f"harness crashed on an out-of-repo input:\n{r.stderr}"
    meta = json.loads((out / "RUN_METADATA.json").read_text())
    # Falls back to the absolute path rather than raising ValueError.
    assert Path(meta["input_file"]).is_absolute()
    assert Path(meta["input_file"]).name == "outside_stats.tsv"


@_NEEDS_INPUT
def test_writes_run_metadata_naming_the_response():
    """Every number must carry its response, wavelength, elapsed time and input hash."""
    import json

    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "meta"
        subprocess.run(
            [
                sys.executable, str(HARNESS),
                "--stats", str(R2_STATS),
                "--response", "max_Abs740_absolute",
                "--wavelength", "740", "--evidence", "RECORDED_BY_INSTRUMENT",
                "--elapsed", "max over 3.00/24.00/47.67 h",
                "--out-dir", str(out), "--seed", "0", "--n-samples", "256",
            ],
            capture_output=True, text=True, timeout=600, check=True,
        )
        meta = json.loads((out / "RUN_METADATA.json").read_text())
        assert meta["response_column"] == "max_Abs740_absolute"
        assert str(meta["wavelength_nm"]) == "740"
        assert meta["input_sha256"] and meta["elapsed_time_as_reported"]
