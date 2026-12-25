"""Det-MD records the round-2 design table it describes, not a round-1 file (#1216).

`find_round2_design_table()` fills only `design_table_meta` in RESULTS.json; no metric,
factor selection or figure reads it. It named `design_matrix_v10_CORRECTED.csv`, the
ROUND-1 matrix with Methanol and Succinate swapped, which matches no measured data in
either round (tests/test_v10_design_matrix_authority.py). Round 2 executed the
2026-01-29 matrix (methanol bound 500 mM); its executed per-condition factor levels are in
the pinned condition table, ent:r2_condition_rollup.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ablation"))

import det_md_baseline as dmb  # noqa: E402

ROUND2_CONDITION_TABLE = Path(
    "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/"
    "condition_design_outputs_merged.csv"
)
COLUMN_SWAPPED_ROUND1_MATRIX = Path(
    "data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long/"
    "design_matrix_v10_CORRECTED.csv"
)


def _touch(root: Path, relative: Path) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("condition,Methanol\n", encoding="utf-8")
    return path


def test_round2_design_table_is_the_executed_condition_table(tmp_path, monkeypatch):
    table = _touch(tmp_path, ROUND2_CONDITION_TABLE)
    _touch(tmp_path, COLUMN_SWAPPED_ROUND1_MATRIX)
    monkeypatch.setattr(dmb, "REPO_ROOT", tmp_path)
    assert dmb.find_round2_design_table() == table


def test_round2_design_table_never_falls_back_to_a_round1_file(tmp_path, monkeypatch):
    """Absent the round-2 table, the metadata says so rather than naming another file."""
    _touch(tmp_path, COLUMN_SWAPPED_ROUND1_MATRIX)
    monkeypatch.setattr(dmb, "REPO_ROOT", tmp_path)
    assert dmb.find_round2_design_table() is None
