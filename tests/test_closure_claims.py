"""Tests for the closure-count claim gate (#428).

STATUS carried "Round 1: 6 of 13 activities replayable" through the #412
reclassification that made it 4 of 14, and "Round 2: 11 of 17" through five
merges that made it 24 of 33 — no gate compared closure counts in tracked
prose against the built manifests. Closure membership derives deterministically
from the tracked builder (activities and their determinism classes are code),
so on any checkout that has built the manifests the same numbers come out —
unlike replay VERIFIED counts, which stay machine-local under the #211 dating
rule and are deliberately NOT this gate's business.
"""

from pathlib import Path

import pytest

from microgrowagents.provenance.closure_claims import (
    find_closure_claims,
    check_closure_claims,
    load_closure_counts,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = REPO_ROOT / "data" / "provenance"

_COUNTS = {"1": (4, 14), "2": (24, 33)}


@pytest.mark.parametrize(
    "text,round_id,n,m",
    [
        ("Round 1: 4 of 14 activities replayable, 4 of 4 VERIFIED.", "1", 4, 14),
        ("Round 2: 24 of 33 in the deterministic closure.", "2", 24, 33),
        ("round 1: 6 of 13 activities replayable", "1", 6, 13),
    ],
)
def test_matcher_parses_round_and_counts(text, round_id, n, m):
    claims = find_closure_claims(text)
    assert [(c.round_id, c.replayable, c.total) for c in claims] == [(round_id, n, m)]


def test_verified_counts_are_not_this_gates_business():
    """'4 of 4 VERIFIED' is machine-local replay state under the #211 dating
    rule — the closure gate must not match it."""
    assert find_closure_claims("4 of 4 VERIFIED as of 2026-08-10.") == []


def test_historical_sentence_is_excused():
    text = (
        "Round 1: 4 of 14 activities replayable. *(Corrected 2026-08-10: this "
        'previously said "Round 1: 6 of 13 activities replayable".)*'
    )
    claims = find_closure_claims(text)
    live = [c for c in claims if not c.historical]
    assert [(c.replayable, c.total) for c in live] == [(4, 14)]
    assert any(c.historical for c in claims), "the quoted old count must be found but excused"


def test_marker_at_sentence_start_excuses():
    """#430: the off-by-one in sentence-boundary arithmetic chopped the first
    character when no boundary preceded, so 'Previously ...' at position 0
    failed to excuse — fixed in the shared claim_sentence helper."""
    claims = find_closure_claims(
        "Previously the manifest said Round 1: 6 of 13 activities replayable."
    )
    assert claims and all(c.historical for c in claims)


def test_check_flags_drift_and_accepts_truth():
    ok = check_closure_claims(
        "Round 1: 4 of 14 activities replayable.", Path("f.md"), _COUNTS
    )
    assert ok == []
    bad = check_closure_claims(
        "Round 1: 6 of 13 activities replayable.", Path("f.md"), _COUNTS
    )
    assert len(bad) == 1 and "6 of 13" in bad[0] and "4 of 14" in bad[0]


def test_counts_come_from_classes_not_closure_membership(tmp_path):
    """#430 hotfix regression: on a fresh CI checkout the closure LIST is
    empty (frozen artifacts absent), and the first cut flagged true prose
    with 'computes 0 of N'. Class-based counting must be independent of it."""
    import yaml

    manifest = {
        "activities": [
            {"activity_id": "a1", "determinism": "DETERMINISTIC"},
            {"activity_id": "a2", "determinism": "SEEDED_STOCHASTIC"},
            {"activity_id": "a3", "determinism": "NONDETERMINISTIC_COMPUTATIONAL"},
        ],
        "reproducibility": {"deterministic_closure": []},  # CI shape
    }
    (tmp_path / "round1_manifest.yaml").write_text(yaml.safe_dump(manifest))
    counts = load_closure_counts(tmp_path)
    assert counts == {"1": (2, 3)}


@pytest.mark.skipif(
    not (MANIFESTS / "round1_manifest.yaml").exists(),
    reason="run `just build-provenance-manifest`",
)
def test_production_prose_matches_built_manifests():
    import sys

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_retired_phrasings

    counts = load_closure_counts(MANIFESTS)
    assert set(counts) == {"1", "2"}
    problems = []
    for doc in check_retired_phrasings.default_markdown_targets():
        if doc.exists():
            problems.extend(check_closure_claims(doc.read_text(), doc, counts))
    assert problems == [], "closure-count drift in tracked prose:\n" + "\n".join(problems)


def test_pin_coverage_loader_reports_partial_sets(tmp_path):
    """#467 DONE-WHEN 3 (scoped): the prose gate's coverage line must carry
    pin coverage, so a closure claim checked against a partial-artifact
    manifest is visibly qualified rather than silently blessed."""
    import yaml

    from microgrowagents.provenance.closure_claims import load_pin_coverage

    manifest = {
        "activities": [{"activity_id": "a", "determinism": "DETERMINISTIC"}],
        "reproducibility": {"entities_pinned": 23, "entities_pinnable": 46},
    }
    (tmp_path / "round1_manifest.yaml").write_text(yaml.safe_dump(manifest))
    cov = load_pin_coverage(tmp_path)
    assert cov == {"1": (23, 46)}
