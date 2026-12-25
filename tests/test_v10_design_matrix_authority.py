"""Which v10 design matrix is authoritative — settled against the measured data (#181).

THE WORRY, and why it inverted. #181 was filed because `design_matrix_v10.csv` is byte-identical
to `design_matrix_v10_INCORRECT_LABELS_20260223_121824.csv`, while `REPRODUCIBILITY.md` names
`design_matrix_v10_CORRECTED.csv` as Figure 3's input — and four scripts, including
`build_provenance_manifest.py`, read the unsuffixed file. That looked like four consumers reading
a file the project had archived as wrong.

Checked against the round-1 plate files, which are what was actually measured:

    design_matrix_v10.csv            Methanol 69/69, Succinate 69/69 values present in plates
    design_matrix_v10_CORRECTED.csv  Methanol  0/69, Succinate  0/69

So the unsuffixed file is the one consistent with the experiment, and the four consumers are
reading the right input. `_CORRECTED.csv` corresponds to no measured data at all.

WHAT THIS DOES NOT SETTLE, and the distinction matters. Agreement between the design matrix and
the plate files is INTERNAL consistency: both could carry the same transposed labelling and still
match each other perfectly. Whether the Methanol/Succinate labels are physically right is a
separate, still-open question that only the bench can answer — *for round 1, what methanol
concentration was actually dispensed into MPOB_001?* (`repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md`
:824-840). This module deliberately proves the weaker claim, because the weaker claim is the one
the data can support.

These assertions are pinned so the relationship cannot drift silently: if `_CORRECTED.csv` ever
starts matching the plates, or the unsuffixed file stops, someone changed an input and the
"authoritative" answer changes with it.
"""

from __future__ import annotations

import glob
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
DESIGN_DIR = REPO / "data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long"
PLATE_GLOB = str(REPO / "data/experimental/plate_designs_v10_maxprooptblock_long__results/plate[123].tsv")

#: design-matrix column -> plate-file column
FACTOR_COLUMNS = {"Methanol": "Methanol_mM", "Succinate": "Succinate_mM"}


def _plates() -> pd.DataFrame:
    files = sorted(glob.glob(PLATE_GLOB))
    if len(files) != 3:
        pytest.skip("round-1 plate files absent (data/ is local-only)")
    return pd.concat([pd.read_csv(f, sep="\t") for f in files])


def _coverage(matrix_name: str) -> dict:
    path = DESIGN_DIR / matrix_name
    if not path.exists():
        pytest.skip(f"{matrix_name} absent (data/ is local-only)")
    design, plates = pd.read_csv(path), _plates()
    out = {}
    for dcol, pcol in FACTOR_COLUMNS.items():
        want = {round(v, 2) for v in design[dcol].dropna()}
        have = {round(v, 2) for v in plates[pcol].dropna()}
        out[dcol] = (len(want & have), len(want))
    return out


def test_the_unsuffixed_matrix_matches_what_was_measured():
    """Every designed level appears in the plate files — this is the authoritative input."""
    for factor, (found, total) in _coverage("design_matrix_v10.csv").items():
        assert found == total, (
            f"design_matrix_v10.csv {factor}: only {found}/{total} designed values appear in "
            "the round-1 plates. It was the file consistent with the measurements (#181); "
            "if that changed, the authoritative-input question is reopened."
        )


def test_the_corrected_matrix_matches_nothing_measured():
    """The mirror, and the reason #181's premise inverted.

    Without this the test above would pass even if BOTH files matched, which would leave the
    authority question exactly as open as it was before.
    """
    for factor, (found, total) in _coverage("design_matrix_v10_CORRECTED.csv").items():
        assert found == 0, (
            f"design_matrix_v10_CORRECTED.csv {factor}: {found}/{total} designed values now "
            "appear in the round-1 plates. It previously matched none, so something was "
            "regenerated — re-settle which v10 matrix is authoritative before relying on either."
        )


def test_the_unsuffixed_file_is_still_the_archived_incorrect_labels_bytes():
    """Records the fact that made #181 alarming, so it stays visible rather than forgotten.

    The name says INCORRECT_LABELS; the data says it is what was measured. Both are true, and
    the tension is the open Methanol/Succinate question — not a reason to switch inputs.
    """
    import hashlib

    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    plain = DESIGN_DIR / "design_matrix_v10.csv"
    archived = DESIGN_DIR / "design_matrix_v10_INCORRECT_LABELS_20260223_121824.csv"
    if not (plain.exists() and archived.exists()):
        pytest.skip("v10 design matrices absent (data/ is local-only)")
    assert sha(plain) == sha(archived), (
        "design_matrix_v10.csv is no longer byte-identical to the INCORRECT_LABELS archive — "
        "someone changed the authoritative round-1 input; #181 must be re-read."
    )
