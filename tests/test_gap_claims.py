"""Tests for the gap-claim gate (#391).

CLAUDE.md and the contribution map carried "One BLOCKING gap is open" for six
weeks after the gap closed, and STATUS carried "Five MAJOR gaps stay open"
against a store holding twelve — narrative claims about the gap store drifted
because nothing compared them to `provenance/gaps/`. This gate makes the
comparison mechanical: any "<N> <SEVERITY> gap(s) <open-ish verb>" claim in
tracked prose must match the store's OPEN count for that severity, unless the
paragraph marks it as historical (CORRECTED / previously / struck).
"""

from pathlib import Path

import pytest

from microgrowagents.provenance.gap_claims import (
    find_gap_claims,
    load_gap_store,
    load_open_gap_counts,
    check_gap_claims,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------
# Matcher
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,severity,count",
    [
        ("No BLOCKING gaps remain", "BLOCKING", 0),
        ("no BLOCKING provenance gap is open", "BLOCKING", 0),
        ("Zero MINOR gaps are open", "MINOR", 0),
        ("One BLOCKING gap is open", "BLOCKING", 1),
        ("Five MAJOR gaps stay open", "MAJOR", 5),
        ("Twelve MAJOR gaps stay open", "MAJOR", 12),
        ("3 MINOR gaps remain", "MINOR", 3),
    ],
)
def test_matcher_parses_count_and_severity(text, severity, count):
    claims = find_gap_claims(text)
    assert [(c.severity, c.count) for c in claims] == [(severity, count)]


def test_matcher_survives_markdown_emphasis():
    """CLAUDE.md writes '**No BLOCKING gap is open**' — emphasis must not
    defeat the match (the same flattening lesson as the phrasings gate)."""
    claims = find_gap_claims("- **No BLOCKING\n  gap is open** (as of 2026-07-25).")
    assert [(c.severity, c.count) for c in claims] == [("BLOCKING", 0)]


def test_matcher_ignores_claims_without_an_openness_verb():
    assert find_gap_claims("Two MAJOR gaps were resolved by recovery") == []
    assert find_gap_claims("the 15 CLOSED MAJOR gap records") == []


def test_historical_markers_excuse_a_claim():
    """Correction notes must be able to QUOTE the old wording — the same rule
    the retired-phrasings gate applies."""
    excused = (
        'CORRECTED 2026-08-07 (#391). This line previously said "One BLOCKING '
        'gap is open: the ART round-3 bundle is external/unpinned".'
    )
    claims = find_gap_claims(excused)
    assert claims, "the claim itself should still be FOUND"
    assert all(c.historical for c in claims), "and marked historical"


def test_marker_at_sentence_start_excuses():
    """#430: same off-by-one as the closure gate — a paragraph-initial
    'Previously' lost its first character to the boundary arithmetic and
    failed to excuse. Shared claim_sentence helper fixes both."""
    claims = find_gap_claims(
        "Previously this said one BLOCKING gap is open in the store."
    )
    assert claims and all(c.historical for c in claims)


def test_strikethrough_is_historical():
    claims = find_gap_claims("~~Only one BLOCKING gap is open~~ (struck 2026-08-07)")
    assert claims and all(c.historical for c in claims)


def test_excusal_is_sentence_scoped_not_paragraph_scoped():
    """#411/H1: paragraph scope excused the very STATUS bullet the gate was
    built for — a live claim followed by '(Corrected …)' in the same paragraph
    came back historical, leaving ZERO live total-claims checked repo-wide.
    The live sentence must stay checked; only the correction sentence is
    excused."""
    text = (
        "Twelve MAJOR gaps stay open, chiefly the replay one. *(Corrected "
        '2026-08-08: this said "Five MAJOR gaps" against a store holding '
        "twelve.)*"
    )
    claims = find_gap_claims(text)
    live = [c for c in claims if not c.historical]
    assert [(c.severity, c.count) for c in live] == [("MAJOR", 12)], claims
    # And the next drift is CAUGHT, not excused:
    problems = check_gap_claims(text, Path("fake.md"), {"MAJOR": 13}, {})
    assert len(problems) == 1 and "13" in problems[0]


def test_count_is_not_stolen_from_earlier_context():
    """#411/M1: 'Round 1 has no BLOCKING gaps open' captured count=1 from
    'Round 1' with the open filler, flagging a true sentence."""
    claims = find_gap_claims("Round 1 has no BLOCKING gaps that remain.")
    assert [(c.severity, c.count) for c in claims] == [("BLOCKING", 0)]
    claims = find_gap_claims("Table 2 shows five MAJOR gaps remain")
    assert [(c.severity, c.count) for c in claims] == [("MAJOR", 5)]


def test_number_words_reach_beyond_twelve():
    """#411/M2: the store held exactly 12 MAJOR when the words stopped at
    twelve — the very next increment in house style would have evaded."""
    claims = find_gap_claims("Thirteen MAJOR gaps stay open.")
    assert [(c.severity, c.count) for c in claims] == [("MAJOR", 13)]


def test_lowercase_severity_is_not_a_store_claim():
    """#411/M3: IGNORECASE silently deleted the documented guard."""
    assert find_gap_claims("closing one major gap remains a priority") == []
    assert find_gap_claims("one minor gap remains in the argument") == []


def test_verb_from_another_clause_is_not_attached():
    """#411/M4: 'Two MAJOR gaps were closed; the store is open for edits'
    parsed as a live claim of 2 open."""
    assert find_gap_claims(
        "Two MAJOR gaps were closed; the store is open for edits."
    ) == []
    assert find_gap_claims(
        "This release resolved five MAJOR gaps, leaving the register open."
    ) == []


# --------------------------------------------------------------------------
# Store + checking
# --------------------------------------------------------------------------


def test_store_counts_load():
    counts = load_open_gap_counts(REPO_ROOT)
    assert set(counts) <= {"BLOCKING", "MAJOR", "MINOR"}
    assert counts.get("BLOCKING", 0) == 0, (
        "if a BLOCKING gap has opened, STATUS/CLAUDE.md claims need review "
        "before this expectation moves"
    )
    assert counts.get("MAJOR", 0) > 0


_STORE = {
    "gap:a": ("OPEN", "MAJOR"),
    "gap:b": ("OPEN", "MAJOR"),
    "gap:c": ("CLOSED", "MAJOR"),
    "gap:d": ("OPEN", "MINOR"),
}
_COUNTS = {"BLOCKING": 0, "MAJOR": 2, "MINOR": 1}


def test_check_flags_a_drifted_total_claim():
    problems = check_gap_claims(
        "Five MAJOR gaps stay open, chiefly the replay one.",
        Path("fake.md"),
        _COUNTS,
        _STORE,
    )
    assert len(problems) == 1
    assert "5" in problems[0] and "2" in problems[0]


def test_check_accepts_a_matching_claim_and_historical_quotes():
    text = (
        "No BLOCKING gaps remain (as of 2026-07-25). Two MAJOR gaps stay open.\n\n"
        'CORRECTED: this previously said "One BLOCKING gap is open".'
    )
    assert check_gap_claims(text, Path("fake.md"), _COUNTS, _STORE) == []


def test_subset_claim_with_named_open_gaps_passes():
    """'Two MAJOR gaps (gap:a, gap:b) stay open' is a claim about THOSE gaps,
    not the store total — true iff each named gap is OPEN at that severity and
    the count matches the ids. The Zenodo doc's DOI-gap sentence is this shape."""
    text = "Two MAJOR provenance gaps (gap:a, gap:b) stay open until a DOI exists."
    assert check_gap_claims(text, Path("fake.md"), _COUNTS, _STORE) == []


def test_subset_claim_naming_a_closed_gap_is_flagged():
    text = "Two MAJOR provenance gaps (gap:a, gap:c) stay open until a DOI exists."
    problems = check_gap_claims(text, Path("fake.md"), _COUNTS, _STORE)
    assert len(problems) == 1 and "gap:c" in problems[0]


def test_subset_claim_with_wrong_count_is_flagged():
    text = "Three MAJOR provenance gaps (gap:a, gap:b) stay open."
    problems = check_gap_claims(text, Path("fake.md"), _COUNTS, _STORE)
    assert len(problems) == 1


def test_subset_claim_with_wrong_severity_is_flagged():
    text = "One MAJOR gap (gap:d) is open."
    problems = check_gap_claims(text, Path("fake.md"), _COUNTS, _STORE)
    assert len(problems) == 1 and "MINOR" in problems[0]


def test_production_documents_are_clean():
    """The real point: every tracked narrative's gap claims match the store.

    Scans the same markdown set as `just check-phrasings` (imported, not
    restated — the STATUS.md-fell-out-of-the-list lesson).
    """
    import sys

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_retired_phrasings

    counts = load_open_gap_counts(REPO_ROOT)
    store = load_gap_store(REPO_ROOT)
    problems = []
    for doc in check_retired_phrasings.default_markdown_targets():
        if doc.exists():
            problems.extend(check_gap_claims(doc.read_text(), doc, counts, store))
    assert problems == [], "gap-claim drift in tracked prose:\n" + "\n".join(problems)


# --- gap STATUS claims (#535) -------------------------------------------------
# B0's status was asserted in four places -- the store and three passages of one
# document -- and a PR updating one would have shipped the other three
# contradicting it. The count gate above does not see "gap:x is CLOSED".

from microgrowagents.provenance.gap_claims import (  # noqa: E402
    check_gap_status_claims,
)

#: Named apart from the count gate's _STORE above: a module-level rebind would
#: silently hand THIS fixture to the earlier tests, which is what the first cut
#: of these tests did -- three passed-for-months subset tests started failing.
_STATUS_STORE = {"gap:alpha": ("OPEN", "MAJOR"), "gap:beta": ("CLOSED", "MINOR")}


def test_status_claim_matching_the_store_is_silent():
    assert check_gap_status_claims("`gap:beta` is CLOSED.", Path("d.md"), _STATUS_STORE) == []
    assert check_gap_status_claims("`gap:alpha` stays open.", Path("d.md"), _STATUS_STORE) == []


def test_stale_closed_claim_is_flagged():
    """The dangerous direction: retiring work that was never done."""
    out = check_gap_status_claims("`gap:alpha` is CLOSED.", Path("d.md"), _STATUS_STORE)
    assert len(out) == 1 and "records it OPEN" in out[0]


def test_stale_open_claim_is_flagged():
    out = check_gap_status_claims("`gap:beta` remains open.", Path("d.md"), _STATUS_STORE)
    assert len(out) == 1 and "records it CLOSED" in out[0]


def test_reversed_order_matches():
    """Table cells put the status first: 'CLOSED | gap:x'."""
    out = check_gap_status_claims("CLOSED - see gap:alpha", Path("d.md"), _STATUS_STORE)
    assert len(out) == 1


def test_unknown_gap_id_is_reported():
    out = check_gap_status_claims("gap:ghost is CLOSED.", Path("d.md"), _STATUS_STORE)
    assert len(out) == 1 and "not in" in out[0]


def test_partial_claims_are_not_status_claims():
    """A gap can have one half closed while the record stays OPEN -- which is
    exactly the B0 case #535 arose from. Flagging it would push prose toward
    saying less than it knows."""
    for text in (
        "`gap:alpha`'s disclosure half is CLOSED.",
        "The disclosure half of `gap:alpha` is CLOSED.",
        "Part of gap:alpha is CLOSED.",
    ):
        assert check_gap_status_claims(text, Path("d.md"), _STATUS_STORE) == [], text


def test_historical_markers_excuse_a_status_claim():
    """Including WITHDRAWN/overclaim, which the COUNT gate does not know -- the
    status gate's first live run flagged the od600 note for exactly that."""
    for marker in ("CORRECTED 2026-01-01:", "previously", "WITHDRAWN as an overclaim,"):
        text = f"{marker} `gap:alpha` was recorded CLOSED."
        assert check_gap_status_claims(text, Path("d.md"), _STATUS_STORE) == [], marker


def test_strikethrough_excuses_a_status_claim():
    assert check_gap_status_claims("~~`gap:alpha` is CLOSED.~~", Path("d.md"), _STATUS_STORE) == []


def test_widened_markers_did_not_leak_into_the_count_gate():
    """#411/H1 is the over-excusal hazard: the wider status vocabulary must stay
    local, or live COUNT claims start passing."""
    claims = find_gap_claims("WITHDRAWN: two MAJOR gaps remain open.")
    assert claims and not claims[0].historical


def test_duplicate_claims_report_once():
    text = "`gap:alpha` is CLOSED. And again, gap:alpha is CLOSED."
    assert len(check_gap_status_claims(text, Path("d.md"), _STATUS_STORE)) == 1
