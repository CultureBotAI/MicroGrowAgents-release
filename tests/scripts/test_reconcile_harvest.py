"""Tests for the bench-answer reconciliation gate (scripts/gdoc/reconcile_harvest.py).

The gate exists to stop `publish_gdoc` from overwriting a collaborator's inline answer
before it has been transcribed — the C5 near-miss of 2026-08-03. These tests pin the
behaviour that matters: a harvested answer passes, an un-harvested one is caught.
"""

import importlib.util
from pathlib import Path

_MODULE = Path(__file__).resolve().parents[2] / "scripts" / "gdoc" / "reconcile_harvest.py"
_spec = importlib.util.spec_from_file_location("reconcile_harvest", _MODULE)
assert _spec is not None and _spec.loader is not None  # for mypy; a real path always resolves
reconcile_harvest = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reconcile_harvest)
unreconciled_lines = reconcile_harvest.unreconciled_lines


# The published question, as WE wrote it.
OUR_QUESTION = "A2c — which timepoints in the 9-20 h window for the round-3 arsenazo reads?"


def test_harvested_long_answer_passes():
    """A transcribed answer (reflowed, filler dropped) is verified against the harvest doc."""
    live = (
        f"{OUR_QUESTION}\nthe earlier time points, 3,6,9 hours would be fine for round 3 arsenazo"
    )
    resolved = "A2c ANSWERED: 3,6,9 hours would be fine for round 3 arsenazo; 20 h too late."
    assert unreconciled_lines(live, [OUR_QUESTION], [resolved]) == []


def test_unharvested_long_answer_is_caught():
    """A long inline answer recorded nowhere is returned."""
    live = f"{OUR_QUESTION}\nactually the cobalt stock we used was mislabelled, it was 90 uM"
    resolved = "A2c ANSWERED: 3,6,9 hours would be fine for round 3 arsenazo."
    assert unreconciled_lines(live, [OUR_QUESTION], [resolved]) == [
        "actually the cobalt stock we used was mislabelled, it was 90 uM"
    ]


def test_bare_yes_is_caught():
    """THE C5 CASE: a bare short answer not in our content must be surfaced, not skipped."""
    live = "C5 — same plate and same wells as the growth read?\nyes"
    own = ["C5 — same plate and same wells as the growth read?"]
    assert unreconciled_lines(live, own, []) == ["yes"]


def test_our_own_short_line_passes():
    """A short line that is our OWN content (already recorded) is not flagged."""
    assert unreconciled_lines("yes", ["we already recorded his yes here"], []) == []


def test_matching_ignores_punctuation_case_and_whitespace():
    """A transcription that reflows/repunctuates the answer still counts as reconciled."""
    live = "close to 90% precipitation in abiotic conditions"
    resolved = (
        "C8: we see CLOSE TO 90 PERCENT ... 'close to 90% precipitation in abiotic conditions'."
    )
    assert unreconciled_lines(live, [], [resolved]) == []


def test_empty_and_separator_lines_skipped():
    """Blank lines and pure-punctuation separators normalise away and never flag."""
    assert unreconciled_lines("====\n----\n    \n", [], []) == []


def test_content_kept_in_new_body_is_reconciled():
    """Text we are deliberately carrying into the new body is our content."""
    live = "One item still open: A3 instrument details for the key resources table"
    new_body = "ONE ITEM STILL OPEN\nA3 instrument details for the Key Resources Table ..."
    assert unreconciled_lines(live, [new_body], []) == []


def test_check_body_uses_own_and_harvest_docs(tmp_path, monkeypatch):
    """check_body folds in OWN_DOCS and HARVEST_DOCS; a line only in harvest reconciles."""
    harvest = tmp_path / "EXPERIMENTALIST_QS_RESOLVED.md"
    harvest.write_text("B3c: keep Nd constant, cobalt may vary in round 3.", encoding="utf-8")
    monkeypatch.setattr(reconcile_harvest, "OWN_DOCS", ())
    monkeypatch.setattr(reconcile_harvest, "HARVEST_DOCS", (harvest,))
    assert reconcile_harvest.check_body("keep Nd constant, cobalt may vary in round 3") == []
    assert reconcile_harvest.check_body("an entirely new unrecorded sentence here") == [
        "an entirely new unrecorded sentence here"
    ]
