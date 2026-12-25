"""The gate that catches retired phrasings coming back — and proof it can fail.

Corrections in this project kept landing in prose while the same wording survived in
generated text. One reached a Figure 8 caption and was still there after the modality
registry, the plot labels and the surrounding prose had all been corrected, because prose
gets read in review and rendered strings do not.

Two properties matter and both are tested here:

1. **Every rule fires on the wording it retired.** A registry entry that no longer matches
   its own error is decoration.
2. **It does not fire on our corrections.** Measured on the first run of the scanner, MOST
   hits were text warning readers NOT to use the phrasing. A gate that flags the warnings
   written against it is a gate someone switches off, so negation is recognised.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

from microgrowagents.analysis.retired_phrasings import (
    RETIRED,
    scan_markdown,
    scan_paths,
    scan_source,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _production_markdown_targets() -> list[Path]:
    """The markdown set `just check-phrasings` uses, imported rather than restated."""
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_retired_phrasings

    return check_retired_phrasings.default_markdown_targets()


def _scan(literal: str) -> list:
    """Scan a module whose only emitted string is `literal`."""
    return scan_source(f"CAPTION = {literal!r}\n", Path("fake.py"))


# --------------------------------------------------------------------------
# Each rule fires on the wording it exists to catch
# --------------------------------------------------------------------------

#: The actual sentences that were live in this repository and had to be corrected.
REAL_REGRESSIONS = {
    "same_wells_pairing": "Growth and Nd are from the same wells at the same timepoints, so this pairing "
    "is physical.",
    "v10_repeat": "Repeat of the v10 condition set in Biolog PM08 96-well plates, May 2026.",
    "welch_as_primary_nd": "Of the 20 conditions differing significantly from their control, 18 differ in "
    "the direction of less Nd removed.",
    "od600_for_740nm": "The growth axis is OD600 = 740 nm Biolog turbidity.",
    "doubling_time": "MPOB_058 has a doubling time of 164 h.",
    # The in-render title of the Figure 7 grid pasted into the manuscript on
    # 2026-07-23 and replaced under #595 (#684): the parent of the doubling-time error.
    "mu_max_as_growth_rate": "Pairwise response-surface grid @ 590 nm — AUC (integrated Δabs) | "
    "μmax (specific growth rate); 'Other' factors held at MPOB_008",
    "t2_as_growth_endpoint": "We report od600_t2, the final OD reached in the assay.",
    "calibration_not_performed": "Reporting uM implies a calibration that was not performed.",
    # Verbatim from outputs/round1_vs_round2/REPRODUCIBILITY_REPORT.md and README.md,
    # where it survived the correction that downgraded claim:r2_modality_drift.
    "modality_drift_attribution": "Spearman rho is approximately 0, which is measurement-modality drift, not "
    "biology drift.",
    # Live in README until #372 (L171: pellet ICP-MS offered as the measurement that
    # licenses attribution to biology; L233: 'the confirmatory subset').
    "pellet_icpms_as_discriminator": "This depletion cannot be attributed to biology without further measurement; "
    "cell-pellet ICP-MS recommended in round 3, as the ICP-MS confirmation.",
    # Verbatim from the report compare_plate_vs_protocol.py emitted until #200 —
    # including the markdown bold, which is what an earlier 'verbatim' copy dropped,
    # hiding the fact that the underscored filename could never fire on the
    # markdown path (#377).
    "protocol_as_design_reference": "- **pipetting_protocol_v10.tsv**: Use for experimental design reference",
    # The first half was live in a figure title and the reproducibility report; the
    # second half was my own OVER-correction, false because ctrl_media is replicated.
    "round2_is_a_design_repeat": "Same v10 MaxPro+OptBlock design, two executions, and no medium is replicated.",
}


@pytest.mark.parametrize("name", [p.name for p in RETIRED])
def test_every_rule_fires_on_the_wording_it_retired(name):
    """If a rule stops matching its own error it has become decoration."""
    assert name in REAL_REGRESSIONS, f"no regression sentence recorded for {name}"
    hits = _scan(REAL_REGRESSIONS[name])
    assert any(h.phrasing.name == name for h in hits), (
        f"{name} did not fire on the sentence it was written for: {REAL_REGRESSIONS[name]!r}"
    )


@pytest.mark.parametrize("name", [p.name for p in RETIRED])
def test_every_rule_explains_itself(name):
    """A bare 'do not say this' invites rewording around the check instead of fixing it."""
    p = next(x for x in RETIRED if x.name == name)
    assert len(p.why) > 60, f"{name}: why= is too thin to act on"
    assert p.instead.strip(), f"{name}: no replacement offered"


# --------------------------------------------------------------------------
# It does not fire on our own corrections
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "correction",
    [
        "od600_t2 must never be described as a final OD, a maximum, or a growth endpoint.",
        "NOT a repeat of the v10 design; no condition matches round 1 on any factor.",
        "`doubling_740` was ln(2)/mu_max, which is not a doubling time in hours.",
        "mu_max is not a specific growth rate: it is the maximum absolute slope in OD/h.",
        "CORRECTED 2026-07-29: the docstring read 'mu_max: maximum specific growth rate (h⁻¹)'.",
        "CORRECTED 2026-07-31: this read 'of the 20 conditions differing significantly'.",
        "Round-1 OD600 is a 600 nm read; round 2 uses 740 nm. They are not the same quantity.",
    ],
)
def test_does_not_fire_on_our_own_corrections(correction):
    assert _scan(correction) == [], f"flagged a correction as an error: {correction!r}"


def test_docstrings_and_comments_are_not_scanned():
    """The record of WHY a phrasing was retired must survive the gate that enforces it."""
    src = (
        '"""This module used to say: repeat of the v10 condition set."""\n'
        "# also here: growth and Nd are from the same wells, so this pairing is physical\n"
        "X = 1\n"
    )
    assert scan_source(src, Path("fake.py")) == []


# --------------------------------------------------------------------------
# The repository is currently clean, and the scanner is wired up
# --------------------------------------------------------------------------


def test_repository_has_no_retired_phrasing_in_generated_text():
    roots = [REPO_ROOT / "scripts", REPO_ROOT / "src"]
    files = [f for r in roots for f in r.rglob("*.py")]
    hits = scan_paths(files)
    assert not hits, "retired phrasings present:\n" + "\n".join(h.render() for h in hits)


def test_the_scanner_skips_its_own_definition_sites():
    """Otherwise the registry reports itself and the output trains you to skim it."""
    hits = scan_paths([REPO_ROOT / "src/microgrowagents/analysis/retired_phrasings.py"])
    assert hits == []


# --------------------------------------------------------------------------
# Multi-line captions — the blind spot the unit tests above did NOT cover
# --------------------------------------------------------------------------


def test_fires_when_the_phrase_straddles_a_newline():
    """The exact shape of the defect this gate exists for.

    Every sentence in REAL_REGRESSIONS is single-line, and on those the scanner passed
    while still MISSING the real Figure 8 caption — because captions are built from
    adjacent literals with embedded newlines and `.` does not cross `\\n` without DOTALL.
    Found by reintroducing the caption end-to-end, not by the unit tests, which is the
    argument for doing that at least once per gate.
    """
    caption = (
        "Growth and Nd are from the same wells at the same timepoints, so this\n"
        "pairing is physical. Membership frequency is endpoint-dependent."
    )
    hits = _scan(caption)
    assert any(h.phrasing.name == "same_wells_pairing" for h in hits), (
        "a phrase split across a newline was not detected"
    )


def test_multi_line_negation_is_still_recognised_as_a_correction():
    caption = (
        "od600_t2 must never be described as a final OD, a maximum,\n"
        "or a growth endpoint — it is an early-exponential read."
    )
    assert _scan(caption) == []


# --------------------------------------------------------------------------
# Markdown — where two of the four class-sweep findings actually lived
# --------------------------------------------------------------------------


def _md(text: str) -> list:
    return scan_markdown(text, Path("fake.md"))


def test_markdown_scanning_catches_the_status_regression():
    """STATUS.md called round 2 a "v10 repeat" — in the file CLAUDE.md says to read first."""
    assert any(
        h.phrasing.name == "v10_repeat"
        for h in _md("| 2 | May 2026 | v10 repeat, 4 x 96-well Biolog PM08 |")
    )


#: #1216: the round-2 summary in README.md, and the gitignored data/experimental/README.md
#: (which this gate cannot reach), described round 2 as a repeat "with minor recipe
#: adjustments". Neither sentence matched v10_repeat, which required "repeat of THE v10"
#: and knew nothing of "round 1". Round 2 ran a different matrix: methanol bound 500 mM,
#: not round 1's 150 mM. The first two are verbatim; the third is the bare variant.
STALE_ROUND2_REPEAT_DESCRIPTIONS = (
    "Repeat of v10 with minor recipe adjustments. Switched growth modality to\n"
    "Biolog PM08 (740 nm + 590 nm biomass OD in parallel).",
    "Repeat of round 1 with minor recipe adjustments. Both directories are curated\n"
    "single-folder handoff packages.",
    "Round 2 was a repeat with minor adjustments to the recipe.",
)


@pytest.mark.parametrize("sentence", STALE_ROUND2_REPEAT_DESCRIPTIONS)
def test_v10_repeat_fires_on_the_minor_recipe_adjustments_description(sentence):
    """Both scan paths: the README wording is markdown, but a caption could carry it."""
    assert any(h.phrasing.name == "v10_repeat" for h in _md(sentence)), sentence
    assert any(h.phrasing.name == "v10_repeat" for h in _scan(sentence)), sentence


@pytest.mark.parametrize(
    "sentence",
    [
        "DBTL2 ran design v9 — not a repeat of v10",
        "Round 2 is not a repeat of round 1 with minor recipe adjustments.",
        "The round-2 recipe is not a repeat: methanol reaches 500 mM.",
    ],
)
def test_v10_repeat_extension_leaves_corrections_alone(sentence):
    assert _md(sentence) == [], sentence
    assert _scan(sentence) == [], sentence


def _rule_hits(rule: str, sentence: str) -> list:
    """Hits of one rule on both scan paths."""
    return [h for h in _md(sentence) + _scan(sentence) if h.phrasing.name == rule]


#: #1245: unrelated uses of "repeat" that the #1216 extension flagged. "repeated" had no
#: word boundary, "minor adjustments" did not need the recipe, the round-1 form had no
#: design context, and "repeat of v10" matched inside "v100".
UNRELATED_REPEATS = (
    "The t2 reading was repeated on all plates with minor adjustments to the gain.",
    "We repeated the calibration with minor adjustments to the standard series.",
    "Plate 3 is a technical repeat of round 1 plate 2.",
    "Round 2 plate 3 is a technical repeat of round 1 plate 2.",
    "We repeat the measurement with minor adjustments to the gain.",
    "Repeat of v100 run.",
)


@pytest.mark.parametrize("sentence", UNRELATED_REPEATS)
def test_v10_repeat_ignores_unrelated_repeats(sentence):
    assert _rule_hits("v10_repeat", sentence) == [], sentence


@pytest.mark.parametrize(
    "sentence",
    [
        "Round 2 is a repeat of round 1.",
        "Round two was a repeat of round one at a higher methanol bound.",
        "A repeat of round 1 with the same conditions.",
    ],
)
def test_v10_repeat_still_fires_on_round_2_called_a_repeat_of_round_1(sentence):
    """The #1245 narrowing keeps the design claim: a round-2 subject or design context."""
    assert len(_rule_hits("v10_repeat", sentence)) == 2, sentence


#: #1244: the README's campaign summary and STATUS's quick summary said both rounds
#: executed the v10 design, which none of the rules caught. Round 2 executed the
#: 2026-01-29 matrix. The first two are verbatim; the third is the bare variant.
BOTH_ROUNDS_ON_THE_V10_DESIGN = (
    "Two rounds of DBTL executed on the v10 MaxPro+OptBlock design (69 designed\n"
    "conditions + `ctrl_media` baseline, 4 replicates) for *M. extorquens* AM1",
    "rounds 1 and 2 of the v10 MaxPro+OptBlock design executed; round 3 (v16)\nplanned.",
    "Both rounds ran the v10 design.",
)


@pytest.mark.parametrize("sentence", BOTH_ROUNDS_ON_THE_V10_DESIGN)
def test_design_repeat_rule_fires_on_both_rounds_executing_the_v10_design(sentence):
    assert len(_rule_hits("round2_is_a_design_repeat", sentence)) == 2, sentence


@pytest.mark.parametrize(
    "sentence",
    [
        "Two rounds of DBTL executed under the v10 condition IDs; round 1 executed the v10 "
        "design.",
        "Both rounds share the v10 design's condition IDs.",
        "Both rounds ran the v10 condition IDs at different factor levels.",
        "Rounds 1 and 2 of the v10 condition-ID series were analysed separately.",
    ],
)
def test_design_repeat_rule_leaves_accurate_lineage_alone(sentence):
    assert _rule_hits("round2_is_a_design_repeat", sentence) == [], sentence


def test_markdown_emphasis_does_not_defeat_a_negation():
    """ "is *not* a repeat" must read as a correction, not as an assertion.

    Without normalising markdown emphasis the negation check sees "is *not* a" and fails to
    match "is not a", so the gate would fire on the sentence that fixes the error.
    """
    assert _md("Round 2 is *not* a repeat of the v10 design: no factor matches.") == []


def test_markdown_is_scanned_paragraph_wise_not_line_wise():
    """A phrase and the negation that legitimises it routinely sit on different lines."""
    wrapped = (
        "Round 2 is not a repeat of the v10 design, because over the 69 shared\n"
        "Condition_IDs not one of the six factors matches round 1.\n"
    )
    assert _md(wrapped) == []


@pytest.mark.parametrize("marker", ["-", "*", "+", "1.", "1)", "  -"])
@pytest.mark.parametrize("reverse", [False, True])
def test_markdown_does_not_associate_tokens_across_list_items(marker, reverse):
    """Descriptions of distinct columns must not combine into a false match."""
    items = [
        f"{marker} `mu_max_740_mean_per_h`: specific growth rate",
        f"{marker} `mu_max`: maximum slope in OD/h",
    ]
    if reverse:
        items.reverse()
    assert _md("\n".join(items)) == []


def test_markdown_list_item_keeps_wrapped_phrases_and_exact_line_numbers():
    text = "Columns:\n\n\n- `mu_max`: maximum\n  specific growth rate\n"
    hits = _md(text)
    assert [(hit.phrasing.name, hit.line) for hit in hits] == [
        ("mu_max_as_growth_rate", 4),
    ]


def test_markdown_list_item_keeps_its_wrapped_negation():
    assert _md("- `mu_max` is not a\n  specific growth rate") == []


def test_markdown_correction_in_another_list_item_does_not_excuse_a_claim():
    text = "- CORRECTED: the previous column label\n- `mu_max`: specific growth rate"
    hits = _md(text)
    assert [(hit.phrasing.name, hit.line) for hit in hits] == [
        ("mu_max_as_growth_rate", 2),
    ]


def test_the_projects_own_documents_are_clean():
    """Scan what production scans, NOT a list restated here.

    This test used to name its five documents directly. When STATUS.md moved out of docs/
    on 2026-07-31 it dropped out of the production default set and this test kept passing,
    because it reached the file by its own path. Deriving the targets means a document that
    falls out of the gate takes its coverage here with it, visibly.
    """
    docs = _production_markdown_targets()
    hits = [h for d in docs if d.exists() for h in scan_markdown(d.read_text(), d)]
    assert not hits, "retired phrasings in prose:\n" + "\n".join(h.render() for h in hits)


def test_marker_far_from_the_match_does_not_excuse_it():
    """#376: allow_if was evaluated against the WHOLE literal, so one history
    marker anywhere excused every rule everywhere in it — PR #366's corrected
    bullet contained 'superseded', making the very string it existed to fix
    permanently invisible. A marker must excuse only matches NEAR it."""
    far = (
        "This paragraph superseded an earlier plan. "
        + "Padding sentence about unrelated matters. " * 20
        + "Growth and Nd are from the same wells at the same timepoints, so "
        "this pairing is physical."
    )
    hits = scan_markdown(far, Path("fake.md"))
    assert hits, "a marker hundreds of characters away must not excuse the regression"


def test_marker_near_the_match_still_excuses_it():
    near = (
        'CORRECTED 2026-07-27: this previously said "Growth and Nd are from the '
        'same wells at the same timepoints, so this pairing is physical" — it is '
        "not; the sets are sibling cultures."
    )
    assert scan_markdown(near, Path("fake.md")) == []


def test_mixed_paragraph_excuses_only_the_quoted_match():
    """One paragraph, two matches of the same rule: the quoted one near its
    marker is excused, the bare reassertion far from any marker fires.

    Uses a BOUNDED pattern (v10_repeat) on purpose: rules with greedy `.*`
    tails (same_wells_pairing) fuse two distant occurrences into one match
    whose start sits near the marker — a known residual of proximity scoping,
    noted at _excused."""
    text = (
        'CORRECTED: STATUS previously said "repeat of the v10 design". '
        + "Unrelated filler prose to put distance between the two. " * 20
        + "Round 2 executed a repeat of the v10 design at a higher dose."
    )
    hits = scan_markdown(text, Path("fake.md"))
    assert len(hits) == 1, hits


def test_far_marker_does_not_excuse_in_python_literals_either():
    """#416/L1: scan_source got the identical proximity change but only the
    markdown path was tested — the two are separate loops sharing _excused."""
    source = (
        'X = ("This block superseded an earlier plan. "\n'
        '     "' + "Padding sentence about unrelated matters. " * 20 + '"\n'
        '     "Growth and Nd are from the same wells at the same timepoints, '
        'so this pairing is physical.")\n'
    )
    from microgrowagents.analysis.retired_phrasings import scan_source

    assert scan_source(source, Path("fake.py")), (
        "a far marker in a Python literal must not excuse the regression"
    )


def test_bounded_tail_defeats_the_fused_match_ride_in_both_orders():
    """#416/M1: the greedy tail fused a marker-adjacent quote with a distant
    reassertion into one match riding the excusal — in EITHER order. The
    bounded tail makes the reassertion a separate, firing match."""
    filler = "Unrelated filler prose to put distance between the two. " * 20
    quote_first = (
        'CORRECTED: the caption previously said "Growth and Nd are from the '
        'same wells at the same timepoints, so this pairing is physical". '
        + filler
        + "Growth and Nd are from the same wells at the same timepoints, so "
        "this pairing is physical."
    )
    assert scan_markdown(quote_first, Path("fake.md")), "quote-first order rides"
    reassertion_first = (
        "Growth and Nd are from the same wells at the same timepoints, so "
        "this pairing is physical. "
        + filler
        + 'CORRECTED: the caption previously said "Growth and Nd are from the '
        'same wells at the same timepoints, so this pairing is physical".'
    )
    assert scan_markdown(reassertion_first, Path("fake.md")), (
        "reassertion-first order rides via the match END in the window"
    )


def test_local_narrative_reports_are_scanned_when_present():
    """Hand-authored reports under gitignored outputs/ carry manuscript-facing claims.

    #388: PRECIPITATION_RISK_REPORT.md is hand-authored narrative (its generator's #307
    note disclaims producing it) and held retired pellet-ICP-MS phrasings that no gate
    could see — it is untracked, so neither the markdown roots nor a PR diff covered it.
    The gate must NAME such reports and scan them whenever the local build has them, the
    same existence-guarded way the figure check already reached METRIC_SENSITIVITY_REPORT.

    On a machine without the local reports (CI), only the constant-membership assertions
    bite — the reports' CLEANLINESS is enforced solely where the files exist, via
    test_the_projects_own_documents_are_clean deriving from the same production set.
    That asymmetry is inherent to the local-only outputs/ policy, not an oversight.
    """
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_retired_phrasings

    reports = check_retired_phrasings.LOCAL_NARRATIVE_REPORTS
    assert "outputs/round2_precipitation_risk/PRECIPITATION_RISK_REPORT.md" in reports
    assert "outputs/round2_metric_sensitivity/METRIC_SENSITIVITY_REPORT.md" in reports
    # #687: hand-authored 2026-05-19 and cited by provenance/builder/round2.py as an
    # entity, so the manuscript's provenance points at a file nothing scanned.
    assert "outputs/round2_recommendations/v16_revised_recommendation.md" in reports
    for rel in reports:
        assert rel.startswith("outputs/"), (
            f"{rel}: LOCAL_NARRATIVE_REPORTS is for gitignored outputs/ narratives only — "
            "tracked prose belongs in MARKDOWN_ROOTS/MARKDOWN_FILES"
        )

    scanned = {p.relative_to(REPO_ROOT).as_posix() for p in _production_markdown_targets()}
    missing = [rel for rel in reports if (REPO_ROOT / rel).exists() and rel not in scanned]
    assert not missing, (
        f"present local narrative reports the phrasings gate does not scan: {missing}"
    )


def test_protocol_rule_fires_on_the_verbatim_markdown_line():
    """#377: scan_markdown strips underscores with the emphasis characters, so the
    rule must match the FLATTENED filename too — the real pre-fix report line,
    bold and underscored, previously scanned clean on the markdown path."""
    line = "- **pipetting_protocol_v10.tsv**: Use for experimental design reference\n"
    hits = scan_markdown(line, Path("fake.md"))
    assert any(h.phrasing.name == "protocol_as_design_reference" for h in hits), hits


@pytest.mark.parametrize(
    "sentence",
    [
        # gRodon2 and FBA predict a genuine specific rate; the rule is anchored on mu_max
        # so these stay legal (#684).
        "gRodon2 predicts the maximal growth rate (1/h) from codon usage bias.",
        "max_growth_rate: Maximum growth rate (1/h) from the FBA optimum.",
        # The corrected wording itself.
        "lower triangle: fitted maximum slope (OD h⁻¹), mean over fit_quality_ok wells",
    ],
)
def test_mu_max_rule_leaves_genuine_specific_rates_alone(sentence):
    assert not any(h.phrasing.name == "mu_max_as_growth_rate" for h in _scan(sentence)), sentence


@pytest.mark.parametrize(
    "wording",
    [
        "mu_max: maximum specific growth rate (h⁻¹) of the Gompertz fit",
        "the fitted μ_max (h⁻¹) ranks MPOB_058 first",
        "reported as mu_max in 1/h",
        "the maximum specific growth rate, mu_max, was highest for MPOB_008",
        # #686/F2: a matplotlib title wraps with an embedded newline; scan_source is
        # DOTALL for exactly this, so the rule's tails must not exclude newlines.
        "Pairwise grid @ 590 nm\nμmax\n(specific growth rate)",
        # #686/F4-F5: unit and wording variants.
        "mu_max (h⁻¹, fitted) per condition",
        "mu_max (1/h; Gompertz)",
        "μmax (1 h⁻¹)",
        "mu_max (h^{-1})",
        "mu max (hr-1)",
        "mu_max is the growth rate of the culture",
        "mu_max (specific growth-rate)",
    ],
)
def test_mu_max_rule_fires_on_each_form(wording):
    assert any(h.phrasing.name == "mu_max_as_growth_rate" for h in _scan(wording)), wording


@pytest.mark.parametrize(
    "sentence",
    [
        # #686/F6: the COLLABORATOR's columns are a genuine specific rate (sliding
        # log-linear regression on ln Δabs, per the delivered 48-well README), so a
        # correct description of them must stay legal.
        "mu_max_740_mean_per_h: the collaborator's maximum specific growth rate (h⁻¹)",
        "`mu_max_{740,590}_mean_per_h` — maximum specific growth rate",
        "the collaborator's mu_max is a specific growth rate in 1/h",
    ],
)
def test_mu_max_rule_leaves_the_collaborators_rate_alone(sentence):
    assert not any(h.phrasing.name == "mu_max_as_growth_rate" for h in _scan(sentence)), sentence


def test_two_quote_correction_needs_a_marker_beside_each_quote():
    """#686/F3: markers bind to the nearest match (#416/L2), so a correction that
    quotes both the mu_max wording and the doubling-time wording is excused only
    when each quote carries its own marker. One marker leaves the farther quote
    firing — deliberately, the multi-quote-correction shape #416 chose."""
    one_marker = (
        "CORRECTED 2026-07-29: this read 'mu_max: maximum specific growth rate (h⁻¹)'. "
        "It also reports the doubling time as ln(2)/mu_max."
    )
    assert {h.phrasing.name for h in _scan(one_marker)} == {"doubling_time"}
    # The second marker must sit BESIDE the doubling quote: placed between the two
    # quotes it binds to whichever is nearer, which here is the mu_max quote again.
    two_markers = (
        "CORRECTED 2026-07-29: this read 'mu_max: maximum specific growth rate (h⁻¹)'. "
        "It also reports the doubling time as ln(2)/mu_max — CORRECTED the same day."
    )
    assert _scan(two_markers) == []


def test_title_case_previously_is_a_history_marker():
    """#686/F8: 'Previously labelled …, which was false' is a quotation construct
    and must excuse on its own, not via an unrelated marker further away."""
    assert _scan("Previously labelled 'mu_max: maximum specific growth rate (h⁻¹)'.") == []


def test_mu_max_rule_fires_on_the_markdown_path_without_underscores():
    """scan_markdown flattens `mu_max` to `mumax` (#377); the rule must survive that."""
    line = "The lower triangle shows **mu_max** (specific growth rate) at 590 nm.\n"
    hits = scan_markdown(line, Path("fake.md"))
    assert any(h.phrasing.name == "mu_max_as_growth_rate" for h in hits), hits


def test_production_default_set_covers_the_gap_store():
    """Gap prose moved out of the builder's literals into provenance/ (#219).

    Inside the builder it was covered by the ``scripts/`` literal scan; as YAML
    it is covered by nothing unless the gate names it, which is exactly how
    STATUS.md once dropped out. Asserts against what production scans AND that
    the store's prose is clean under those rules (#316).
    """
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_retired_phrasings

    scanned = set(check_retired_phrasings.default_gap_store_targets())
    store = set((REPO_ROOT / "provenance").rglob("*.yaml"))
    assert store, "provenance gap store is missing — did #219's layout move?"
    assert store <= scanned, (
        f"gap-store files the phrasings gate does not scan: {sorted(store - scanned)}"
    )

    hits = [h for doc in sorted(scanned) for h in scan_markdown(doc.read_text(), doc)]
    assert not hits, "retired phrasings in gap prose:\n" + "\n".join(h.render() for h in hits)


def test_production_default_set_covers_every_hand_maintained_document():
    """The skill's ownership table is the inventory; the gate must cover all of it.

    Catches the specific regression above at its source: a document moves, one list is
    updated and the other is not. The table in SKILL.md is the single place that says which
    documents exist, so it is the thing to check the gate against.
    """
    table = (REPO_ROOT / ".claude/skills/sync-project-docs/SKILL.md").read_text()
    named = set(re.findall(r"^\| `([^`]+\.md)`", table, re.MULTILINE))
    assert named, "ownership table not found — did SKILL.md's table format change?"

    scanned = {p.relative_to(REPO_ROOT).as_posix() for p in _production_markdown_targets()}
    missing = sorted(named - scanned)
    assert not missing, (
        "documents in the sync-project-docs ownership table that `just check-phrasings` "
        f"does not scan: {missing}\nAdd them to MARKDOWN_ROOTS/MARKDOWN_FILES in "
        "scripts/check_retired_phrasings.py."
    )


class TestSelfExcusingNegationForms:
    """#416/M3: a negation-form pattern whose own text contains a class-(b)
    marker could never fire — the marker inside the match always sat in its
    own window. A marker occurrence must lie OUTSIDE the match span to
    excuse it; markers near the match keep working."""

    def test_negation_form_alternative_fires_standing_alone(self):
        from microgrowagents.analysis.retired_phrasings import scan_markdown

        # The recorded M3 case verbatim: the alternative contains "not a",
        # overlapping the class-(b) marker "not a failure" — pre-fix this
        # match was structurally invisible.
        text = "The delta is not a failure of biological reproducibility."
        hits = scan_markdown(text, Path("doc.md"))
        assert any(h.phrasing.name == "modality_drift_attribution" for h in hits), (
            "self-overlapping marker excused the rule's own match"
        )

    def test_marker_outside_the_match_still_excuses(self):
        from microgrowagents.analysis.retired_phrasings import scan_markdown

        text = (
            'CORRECTED 2026-08-10: this previously read "the delta is '
            'not a failure of biological reproducibility", which the '
            "confounded design cannot support."
        )
        assert scan_markdown(text, Path("doc.md")) == []

    def test_source_literal_same_semantics(self):
        from microgrowagents.analysis.retired_phrasings import scan_source

        src = 's = "The delta is not a failure of biological reproducibility."\n'
        hits = scan_source(src, Path("m.py"))
        assert any(h.phrasing.name == "modality_drift_attribution" for h in hits)


class TestCrossRuleMarkerBinding:
    """#416/L2: a marker quoting rule A used to excuse a nearby match of rule
    B — the whole-window amnesty was rule-blind. A marker occurrence now binds
    to its nearest match (ties lenient); a match is excused only by markers
    bound to it."""

    def test_rule_b_cannot_ride_rule_a_marker(self):
        from microgrowagents.analysis.retired_phrasings import scan_markdown

        # Marker + rule-A quote (v10_repeat), then ~200 chars of filler, then
        # a bare rule-B reassertion (pairing is physical) with no marker of
        # its own. Pre-L2 the single 'previously' excused both.
        text = (
            'The plan previously said "repeat of the v10 design", which was '
            "corrected. "
            + ("Filler sentence about media preparation. " * 5)
            + "For the wells the pairing is physical."
        )
        hits = scan_markdown(text, Path("doc.md"))
        names = {h.phrasing.name for h in hits}
        assert "same_wells_pairing" in names, "rule B rode rule A's marker"
        assert "v10_repeat" not in names, "the marker-adjacent quote must stay excused"

    def test_multi_rule_correction_with_own_markers_stays_clean(self):
        from microgrowagents.analysis.retired_phrasings import scan_markdown

        text = (
            'CORRECTED: this previously said "repeat of the v10 design" and '
            'also previously claimed the "pairing is physical"; both retired.'
        )
        assert scan_markdown(text, Path("doc.md")) == []

    def test_single_match_keeps_current_semantics(self):
        from microgrowagents.analysis.retired_phrasings import scan_markdown

        text = 'Previously this read "repeat of the v10 design"; corrected since.'
        assert scan_markdown(text, Path("doc.md")) == []


def test_files_out_of_reach_by_design_are_recorded_and_not_scanned():
    """#687: the delivered 48-well README is unreachable ON PURPOSE.

    Its "specific growth rate" wording is the collaborator's own and is CORRECT for their
    column — a genuine 1/h rate. The file is gitignored and hash-pinned, so the mechanism
    for it is the ``errata`` field on the recovery group in round2_primary_data_manifest.json
    (#683), not this gate. Recorded so the absence reads as a decision, and asserted so
    nobody quietly adds it to the scan set and then "fixes" a delivered file.
    """
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import check_retired_phrasings

    excluded = check_retired_phrasings.OUT_OF_SCOPE_BY_DESIGN
    assert "data/experimental/round2_validation/48well/README.md" in excluded

    scanned = {p.relative_to(REPO_ROOT).as_posix() for p in _production_markdown_targets()}
    for rel in excluded:
        assert rel not in scanned, f"{rel} is out of scope by design but is being scanned"
        assert rel not in check_retired_phrasings.LOCAL_NARRATIVE_REPORTS


def test_the_errata_mechanism_actually_carries_the_mu_max_distinction():
    """The exclusion above is only defensible while the errata really records it (#687)."""
    manifest = REPO_ROOT / "round2_primary_data_manifest.json"
    if not manifest.exists():
        pytest.skip("manifest not present in this checkout")
    text = manifest.read_text(encoding="utf-8")
    assert "mu_max" in text
    assert "specific growth rate" in text
    assert "OD/h" in text or "maximum absolute slope" in text


class TestMuMaxUnitForms:
    """#688 part 2: unit spellings the rule used to miss.

    Mathtext is where this actually bites — a matplotlib title or axis label spells it
    ``$\\mu_{max}$ (h$^{-1}$)``, and that is precisely where the #595 defect lived, inside a
    rendered PNG no gate could read. Broadening a detector only ever catches MORE, so this
    half of #688 carries none of the over-excusal risk its marker-sharing half does.
    """

    @staticmethod
    def _rule():
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        from microgrowagents.analysis import retired_phrasings

        return next(r for r in retired_phrasings.RETIRED if r.name == "mu_max_as_growth_rate")

    def _matches(self, text: str) -> bool:
        return bool(re.search(self._rule().pattern, text, re.IGNORECASE | re.DOTALL))

    @pytest.mark.parametrize(
        "text",
        [
            r"$\mu_{max}$ (h$^{-1}$)",  # matplotlib mathtext, both halves
            r"\mu_{max} (h^{-1})",  # LaTeX without the dollars
            "mu_max (fitted over the whole run, h^-1)",  # unit past the old 30-char window
            "mu_max (hourly)",  # the word form of per-hour
            "mu_max in units of h-1",  # pre-existing form, must still catch
            "mu_max is the growth rate",  # pre-existing form, must still catch
        ],
    )
    def test_these_unit_forms_are_caught(self, text):
        assert self._matches(text), f"should be flagged: {text!r}"

    @pytest.mark.parametrize(
        "text",
        [
            "mu_max_740_mean_per_h is a specific growth rate",
            "mu_max_{740,590}_mean_per_h — maximum specific growth rate",
            "fitted maximum slope (OD h^-1)",
            "the maximum slope in OD/h",
            r"$\mu_{max,740}$ reported by the collaborator",
        ],
    )
    def test_correct_and_collaborator_phrasings_stay_legal(self, text):
        """Broadening must not make the RIGHT wording, or the collaborator's, illegal."""
        assert not self._matches(text), f"should NOT be flagged: {text!r}"


def test_marker_sharing_was_measured_and_declined():
    """#688 part 1: the issue says measure the over-excusal before adopting. Measured.

    Only ONE same-subject pair exists — doubling_time and mu_max_as_growth_rate — and their
    marker sets already overlap 48 of 50, differing only by 'collaborator' and 'gRodon'. A
    `shares_markers_with` mechanism would therefore be configuration for a single pair that
    is already nearly identical, in exchange for widening what one marker excuses. Declined;
    this test pins the measurement so the decision can be revisited if a third same-subject
    rule ever appears.
    """
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from microgrowagents.analysis import retired_phrasings

    same_subject = [
        r for r in retired_phrasings.RETIRED if "mu_max" in r.name or "doubling" in r.name
    ]
    assert len(same_subject) == 2, (
        "a third same-subject rule appeared; re-measure before deciding on "
        "shares_markers_with (#688)"
    )
    a, b = (set(r.allow_if) for r in same_subject)
    assert len(a & b) >= 45, "the two rules' marker sets diverged; re-measure (#688)"
    assert not hasattr(retired_phrasings.RETIRED[0], "shares_markers_with")


class TestTargetedRunsScanWhatTheyAreGiven:
    """#753: with explicit paths, a `.yaml` target landed in neither `md` nor `prose`,
    so every check below saw an empty document set and printed its clean message over
    nothing. Demonstrated with a planted anchor: the default run caught it, the targeted
    run on the very same file reported green.
    """

    def _run(self, *args):
        import subprocess
        import sys

        return subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "check_retired_phrasings.py"), *args],
            cwd=REPO_ROOT, capture_output=True, text=True,
        )

    def test_a_targeted_gap_yaml_is_actually_scanned(self):
        result = self._run("provenance/gaps/figure3_generated_from_wrong_design.yaml")
        assert not re.search(r"\b0 prose files", result.stdout), result.stdout  # #799: word-anchored, "160 prose files" is not zero
        assert "1 gap-store YAML" in result.stdout, result.stdout

    def test_a_target_this_gate_cannot_read_is_refused_not_passed(self):
        """A clean report over an empty set is the one result that cannot be trusted."""
        result = self._run("justfile")
        assert result.returncode == 1, result.stdout
        assert "NOTHING SCANNED" in result.stdout, result.stdout

    def test_the_default_run_still_scans_the_whole_prose_set(self):
        result = self._run()
        assert "gap-store YAML" in result.stdout
        assert not re.search(r"\b0 prose files", result.stdout)  # #799
