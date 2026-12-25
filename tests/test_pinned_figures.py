"""Headline figures must match the artifact they are drawn from.

Three consecutive open-ended document audits found the same shape of defect: a number is
recomputed, the nearest document is updated, and the other copies are not. The phrasing gate
cannot see it — the words are fine and only the number is wrong.

Each test below uses a sentence that was ACTUALLY LIVE and wrong at some point today, not a
synthetic one, because a gate is only worth having if it catches the thing that happened.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

import pytest

from microgrowagents.analysis.pinned_figures import PINNED, check_document

REPO_ROOT = Path(__file__).resolve().parents[1]


def _check(text: str):
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
        fh.write(text)
        tmp = Path(fh.name)
    try:
        return check_document(tmp, REPO_ROOT)
    finally:
        tmp.unlink()


def _artifacts_present() -> bool:
    try:
        for f in PINNED:
            f.source(REPO_ROOT)
        return True
    except Exception:
        return False


needs_outputs = pytest.mark.skipif(
    not _artifacts_present(), reason="analysis outputs are local-only"
)


@needs_outputs
@pytest.mark.parametrize("label,text,figure", [
    ("manifest kept the pooled Dunnett count after the plate-local fix",
     "On the primary growth endpoint only 2 of 69 conditions are significantly ABOVE the "
     "control, 35 worse.", "dunnett_upward"),
    ("report headline before the plate-local correction",
     "Result at FWER alpha = 0.05: 37 of 69 conditions differ from the shared control.",
     "dunnett_significant"),
    ("Nd primary count quoted as the Welch sensitivity one",
     "Primary (plate-local + BH): 0 beating control, 20 significantly worse",
     "nd_primary_worse"),
])
def test_catches_a_figure_that_actually_went_stale(label, text, figure):
    hits = _check(text)
    assert any(h.figure.name == figure for h in hits), f"missed: {label}"


@needs_outputs
def test_catches_the_sobol_value_that_matched_no_artifact():
    """#501: docs quoted PQQ ST=0.249 for four months; the round-1 CSV says 0.244.
    The sentence below is the one that was actually live in AGENTS_SKILLS_TOOLS.md."""
    hits = _check("# - PQQ: ST=0.249 (LOW IMPACT)")
    assert any(h.figure.name == "sobol_pqq_st_round1" for h in hits)


@needs_outputs
def test_sobol_round_pins_do_not_cross_match():
    """The two rounds differ 4x (0.244 vs 0.060); each pin's patterns are anchored
    to its own round's phrasing, so correct prose for one round must not trip the
    other round's pin — a cross-match would flag every correct quote as stale."""
    r2_prose = "(round-2 differs in kind: Phosphate ST=0.653, PQQ ST=0.060)"
    r1_prose = "# - PQQ: ST=0.244 (LOW IMPACT)"
    assert _check(r2_prose) == []
    assert _check(r1_prose) == []


@needs_outputs
def test_does_not_fire_on_a_labelled_historical_quotation():
    """These documents narrate their own corrections; that is the record working."""
    assert _check(
        'CORRECTED 2026-07-31. This read "37 of 69 conditions differ from the shared '
        'control, and only 2 of them upward".'
    ) == []


@needs_outputs
def test_marker_far_away_in_the_same_paragraph_does_not_excuse_a_stale_number():
    """#416/M2: excusal was per PARAGRAPH — one 'previously' anywhere in a
    10k-char table-row paragraph amnestied every pinned number in it, the same
    whole-scope design #376 retired from the phrasing gate. Per-match
    proximity now: a stale number far from any marker fires even when the
    paragraph opens with a correction."""
    text = (
        "CORRECTED 2026-07-31: an earlier version of this row was wrong. "
        + "Unrelated filler prose to put distance between the two. " * 20
        + "Result at FWER alpha = 0.05: 37 of 69 conditions differ from the "
        "shared control."
    )
    hits = _check(text)
    assert any(h.figure.name == "dunnett_significant" for h in hits), (
        "a marker hundreds of characters away must not excuse a stale number"
    )


@needs_outputs
def test_the_projects_documents_agree_with_their_sources():
    """Derived from the production set, for the reason given in test_retired_phrasings.

    The report under outputs/ is appended because it is local-only and so is not part of the
    tracked default set, but it quotes the same figures.
    """
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_retired_phrasings

    docs = check_retired_phrasings.default_markdown_targets() + [
        REPO_ROOT / "outputs/round2_metric_sensitivity/METRIC_SENSITIVITY_REPORT.md"]
    hits = [h for d in docs if d.exists() for h in check_document(d, REPO_ROOT)]
    assert not hits, "figures disagree with their sources:\n" + "\n".join(
        h.render() for h in hits)


def test_each_source_is_read_once_per_document_not_once_per_paragraph(tmp_path, monkeypatch):
    """The scan is a snapshot, so a source is worth reading once.

    `check_document` used to call `figure.source(repo)` inside the paragraph loop. Across
    the 82 scanned documents that was 7,925 paragraphs x 4 figures = up to 31,700 read_csv
    calls, and it cost 23.2s of a 25s gate for no added coverage (issue #113).
    """
    from microgrowagents.analysis import pinned_figures as pf

    calls: list[str] = []

    def counted(name):
        def source(_repo):
            calls.append(name)
            return 7
        return source

    pinned = tuple(
        pf.PinnedFigure(name=f.name, source=counted(f.name), source_path=f.source_path,
                        source_note=f.source_note, patterns=f.patterns)
        for f in pf.PINNED)
    monkeypatch.setattr(pf, "PINNED", pinned)

    doc = tmp_path / "d.md"
    doc.write_text("\n\n".join(f"paragraph number {i} with no claims in it" for i in range(50)))
    pf.check_document(doc, tmp_path)

    assert len(calls) == len(pinned), (
        f"expected one read per figure ({len(pinned)}), got {len(calls)} across 50 paragraphs")


def test_a_source_that_is_absent_is_still_skipped_not_fatal(tmp_path, monkeypatch):
    """Caching must not turn a missing local-only artifact into an exception."""
    from microgrowagents.analysis import pinned_figures as pf

    def missing(_repo):
        raise FileNotFoundError("outputs/ is local-only")

    monkeypatch.setattr(pf, "PINNED", (
        pf.PinnedFigure(name="x", source=missing, source_path="outputs/x.tsv",
                        source_note="n",
                        patterns=(r"(\d+) of 69 are significantly WORSE",)),))
    doc = tmp_path / "d.md"
    doc.write_text("999 of 69 are significantly WORSE than the control\n")
    assert pf.check_document(doc, tmp_path) == []


def test_every_pinned_figure_names_where_its_truth_lives():
    for f in PINNED:
        assert f.source_note.strip(), f"{f.name}: no source note"
        assert f.patterns, f"{f.name}: no patterns, so it can never fire"


@needs_outputs
def test_a_pinned_figure_reads_its_value_from_the_artifact_not_a_constant():
    """If the source ever returns a literal, the gate agrees with itself forever."""
    import inspect
    for f in PINNED:
        src = inspect.getsource(f.source)
        readers = ("read_csv", "_dunnett", "_nd_primary", "_sobol_pqq_st_milli")
        assert any(r in src for r in readers), (
            f"{f.name}: source does not appear to read an artifact"
        )


# --------------------------------------------------------------------------
# #109: the gate must have evidence where it runs, or say loudly that it has none
# --------------------------------------------------------------------------


def _fig(name="fig_a", source=None, source_path="outputs/x.tsv", patterns=(r"(\d+) of 69",)):
    from microgrowagents.analysis import pinned_figures as pf

    def absent(_repo):
        raise FileNotFoundError("outputs/ is local-only")

    return pf.PinnedFigure(name=name, source=source or absent,
                           source_path=source_path, source_note="x", patterns=patterns)


def _baseline(tmp_path, value=33, sha="0" * 64, name="fig_a"):
    (tmp_path / "docs").mkdir(exist_ok=True)
    (tmp_path / "docs/pinned_figures_baseline.json").write_text(json.dumps(
        {"figures": {name: {"value": value, "source": "outputs/x.tsv",
                            "source_sha256": sha, "recorded_at": "2026-08-07"}}}
    ))


def test_committed_baseline_exists_and_covers_every_pinned_figure():
    """The derived-facts file is what gives CI real coverage (#109 option 2)."""
    from microgrowagents.analysis import pinned_figures as pf

    data = json.loads((REPO_ROOT / "docs/pinned_figures_baseline.json").read_text())
    figures = data["figures"]
    assert set(figures) == {f.name for f in pf.PINNED}, (
        "the baseline must cover exactly the pinned set — regenerate with `just pin-figures`"
    )
    for name, rec in figures.items():
        assert isinstance(rec["value"], int), name
        assert re.fullmatch(r"[0-9a-f]{64}", rec["source_sha256"]), name
        assert rec["source"].startswith("outputs/"), name
        fig = next(f for f in pf.PINNED if f.name == name)
        assert rec["source"] == fig.source_path, (
            f"{name}: recorded source must equal the figure's own source_path (#384)"
        )


def test_resolver_falls_back_to_the_baseline_when_artifacts_are_absent(tmp_path, monkeypatch):
    """A fresh clone has no outputs/ — the committed values must still gate prose,
    and the mismatch must SAY the value came from the baseline (#385)."""
    from microgrowagents.analysis import pinned_figures as pf

    monkeypatch.setattr(pf, "PINNED", (_fig(),))
    _baseline(tmp_path, value=33)
    doc = tmp_path / "doc.md"
    doc.write_text("A stale claim: 999 of 69 conditions.\n")
    mismatches = pf.check_document(doc, tmp_path)
    assert mismatches and mismatches[0].claimed == 999 and mismatches[0].actual == 33
    assert "baseline" in mismatches[0].render(), (
        "in CI the report must name the committed baseline, not a local-only file"
    )


def test_live_value_disagreeing_with_the_baseline_is_loud(tmp_path, monkeypatch):
    """Re-baselining must be a deliberate act at exactly the moment a human should look."""
    from microgrowagents.analysis import pinned_figures as pf

    monkeypatch.setattr(pf, "PINNED", (_fig(source=lambda r: 5),))
    _baseline(tmp_path, value=4)
    drift = pf.baseline_drift(tmp_path)
    assert drift and "fig_a" in drift[0] and "4" in drift[0] and "5" in drift[0], drift


def test_under_drift_prose_is_judged_against_the_baseline(tmp_path, monkeypatch):
    """#383: resolving from the (stale or moved) live artifact flagged CORRECT
    prose, and the printed instructions converged on pinning the wrong number.
    The baseline wins while drift is loud."""
    from microgrowagents.analysis import pinned_figures as pf

    monkeypatch.setattr(pf, "PINNED", (_fig(source=lambda r: 4),))
    _baseline(tmp_path, value=7)  # a teammate legitimately re-baselined to 7
    doc = tmp_path / "doc.md"
    doc.write_text("Correct prose: 7 of 69 conditions.\n")
    assert pf.check_document(doc, tmp_path) == [], (
        "prose agreeing with the committed baseline must not be flagged under drift"
    )
    assert pf.baseline_drift(tmp_path), "the drift itself must still be loud"


def test_a_lying_sha_is_caught_when_the_artifact_exists(tmp_path, monkeypatch):
    """#383: the recorded sha must be VERIFIED wherever the artifact exists —
    an unverified hash is decoration (#211), and 'checked' would overclaim."""
    from microgrowagents.analysis import pinned_figures as pf

    (tmp_path / "outputs").mkdir()
    (tmp_path / "outputs/x.tsv").write_text("data\n")
    monkeypatch.setattr(pf, "PINNED", (_fig(source=lambda r: 4),))
    _baseline(tmp_path, value=4, sha="f" * 64)  # value agrees; sha lies
    drift = pf.baseline_drift(tmp_path)
    assert drift and "sha" in drift[0].lower(), drift


def test_a_corrupt_baseline_is_a_gate_problem_not_a_traceback(tmp_path, monkeypatch):
    from microgrowagents.analysis import pinned_figures as pf

    monkeypatch.setattr(pf, "PINNED", (_fig(),))
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/pinned_figures_baseline.json").write_text("{not json")
    figures, problems = pf.load_baseline(tmp_path)
    assert figures == {} and problems and "unreadable" in problems[0], problems
    assert pf.baseline_drift(tmp_path) == problems


def test_coverage_summary_never_claims_coverage_it_does_not_have(tmp_path, monkeypatch):
    """#109 option 1: '0 of N checked' must be said out loud, not implied by silence."""
    from microgrowagents.analysis import pinned_figures as pf

    monkeypatch.setattr(pf, "PINNED", (_fig(),))
    summary = pf.figure_coverage_summary(tmp_path)  # no baseline file either
    assert "0 of 1" in summary and "unavailable" in summary, summary


def test_the_gate_exits_nonzero_on_baseline_drift(tmp_path, monkeypatch, capsys):
    """#384: the blocking WIRING, not just the function — deleting `not drift`
    from the pass condition previously left the whole suite green."""
    import sys as _sys

    _sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_retired_phrasings as crp
    from microgrowagents.analysis import pinned_figures as pf

    for d in ("scripts", "src", "docs", "provenance"):
        (tmp_path / d).mkdir()
    monkeypatch.setattr(pf, "PINNED", (_fig(source=lambda r: 5),))
    _baseline(tmp_path, value=4)
    monkeypatch.setattr(crp, "REPO", tmp_path)
    monkeypatch.setattr(_sys, "argv", ["check_retired_phrasings.py"])
    assert crp.main() == 1
    out = capsys.readouterr().out
    assert "BASELINE DRIFT" in out and out.index("BASELINE DRIFT") < len(out), out
    assert "Figure coverage" in out, "coverage must print on failing runs too (#385)"

