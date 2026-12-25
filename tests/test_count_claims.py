"""Unit tests for the shared replay-count dating rule (#331).

One primitive, two gates: scripts/audit_closed_gaps.py (CLOSED gap records) and
check_narrative_doc in scripts/verify_provenance_manifest.py (hand-maintained
narrative documents) must apply the SAME theory of what a replay-count claim in
prose must satisfy — dated or quoted, never bare — because holding two theories
is how the gates diverged in the first place (#331). These tests pin the
primitive itself; the gate-level behavior is pinned in test_provenance_gates.py.
"""

from __future__ import annotations

import pytest

from microgrowagents.provenance.count_claims import (
    undated_replay_counts,
    undated_replay_denials,
)


@pytest.mark.parametrize("text", [
    "The replay was re-run (24 of 24 VERIFIED).",
    "25/25 VERIFIED.",                                  # slash idiom (#328)
    "a record in which 18 of 19 replay steps execute",  # noun form, the 2026-07-29 doc bug
    "**24 of 24** replay outcomes carry a hash",        # markdown emphasis (the 07-29 lesson)
    "the replay now stands at 25 of 25 VERIFIED across both rounds",  # #330's word order
    "(18/19 verified)",                                 # lowercase + parenthesis
    "Fixed; 25 of 25 replays VERIFIED.",                # noun+verdict, undated (#343)
    "21 of 24 outcomes are code-bound",                 # binding-state idiom (#344)
])
def test_bare_counts_are_flagged(text):
    assert undated_replay_counts(text), text


@pytest.mark.parametrize("text", [
    "24 of 24 VERIFIED as of 2026-07-28.",
    "As of 2026-07-28, 24 of 24 VERIFIED.",             # date-prefix (#329)
    "24 of 24 VERIFIED (as of 2026-07-28).",            # parenthesized suffix (#329)
    "24 of 24 VERIFIED (2026-07-28).",                  # bare bracketed date (#348)
    "stood at **25 of 25 VERIFIED as of 2026-07-29** across both rounds",
    "as of 2026-07-27, 24 of 24 replay outcomes carry a code_sha256",
    "Fixed; 25 of 25 replays VERIFIED as of 2026-07-29.",  # match must span the verdict (#342)
    "sat CLOSED asserting '24 of 24 VERIFIED' for a day",   # quotation
    "once asserted ‘15 of 15 VERIFIED’, since withdrawn",  # curly quotes (#329)
    "the output line `24 of 24 VERIFIED` is a literal",     # backtick quoting (#348)
])
def test_dated_or_quoted_counts_pass(text):
    assert undated_replay_counts(text) == [], text


# --------------------------------------------------------------------------
# Denials: a denial is a count claim with N=0, and follows the SAME rule (#341)
# --------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "No replay has been executed and compared.",
    "Replay has not been attempted for round 2.",
])
def test_bare_denials_are_flagged(text):
    assert undated_replay_denials(text), text


@pytest.mark.parametrize("text", [
    "As of 2026-07-24, no replay has been executed.",       # date-prefix
    "No replay has been executed as of 2026-07-24.",        # date-suffix
    "the doc asserted 'No replay has been executed' back then",  # quotation
])
def test_dated_or_quoted_denials_pass(text):
    assert undated_replay_denials(text) == [], text


@pytest.mark.parametrize("text", [
    "24 of 24 VERIFIED as of 2026-99-99.",   # calendar-invalid (#332)
    "the 15/15 claim was unsupported",        # no replay/VERIFIED/outcome token adjacent
])
def test_rule_boundaries(text):
    flagged = undated_replay_counts(text)
    if "2026-99-99" in text:
        assert flagged, "a shape that is not a real date must not count as dating"
    else:
        assert flagged == [], "counts without a replay-state token are out of scope"


def test_dated_outcome_counts_pass():
    """#344 widened the rule to the 'N of M outcomes' binding idiom; dating escapes it."""
    assert undated_replay_counts(
        "as of 2026-07-27, 22 of 24 outcomes were bound"
    ) == []


def test_returns_the_offending_claim_text():
    """Callers put the match in their message; it must be the human-readable claim."""
    (claim,) = undated_replay_counts("we assert 24 of 24 VERIFIED here")
    assert "24 of 24" in claim


@pytest.mark.parametrize("text", [
    "24 of 24 VERIFIED as    of 2026-07-29.",   # blanked strikethrough gap (#346)
    "As   of 2026-07-28, 24 of 24 VERIFIED.",
])
def test_dating_tolerates_stretched_whitespace(text):
    """#346: struck spans blank to SPACES, so 'as ~~of OLD~~ of NEW' yields
    'as    of NEW' — the dating tokens must match across any whitespace run."""
    assert undated_replay_counts(text) == [], text


def test_dating_does_not_reach_across_a_paragraph_break():
    """#365: \\s+ matched \\n\\n, so an as/of pair SPANNING PARAGRAPHS "dated" a
    count — reachable via the audit gate, whose YAML fields carry real newlines.
    Same-line whitespace is all the #346 blanking ever produces, so the tokens
    match [ \\t]+ only."""
    text = "the replay was 24 of 24 VERIFIED as\n\nof 2026-07-28 we changed the plan."
    assert undated_replay_counts(text), text
