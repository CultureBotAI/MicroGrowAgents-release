"""Phrasings this project has retired, and a scanner that catches them coming back.

Every entry here was a claim we made, found to be wrong, and corrected. The corrections
kept landing in prose while the same wording survived in **generated** text — report
builders and figure captions — because prose gets read in review and rendered strings do
not. One of these reached a Figure 8 caption and was still there after the registry, the
plot labels and the surrounding prose had all been fixed.

WHY THIS SCANS STRING LITERALS, NOT LINES. A grep cannot tell a retired phrase being USED
from one being QUOTED as history, and this repository quotes its own retired phrasings on
purpose — that is how the record works. So the scanner parses Python and looks only at
string constants, which are the things that get emitted, and skips comments and docstrings
entirely. A comment explaining why a phrase was retired is exactly what we want to keep.

Each entry still carries an ``allow_if``: a string that, appearing in the same literal,
marks it as a deliberate quotation of the old wording rather than an assertion of it.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path


#: (a) explicit history markers — the literal is quoting the old wording.
#: "Corrected" (title case) added with #416/L3: house style writes
#: "*(Corrected 2026-08-03: …)*", which under proximity scoping no longer
#: rides on a distant lowercase marker.
_HISTORY_MARKERS: tuple[str, ...] = (
    "CORRECTED", "corrected", "Corrected",
    "SUPERSEDED", "superseded", "RETRACTED", "retracted",
    # "Previously" (title case) added with #686/F8, the #416/L3 argument again: a
    # sentence-initial "Previously labelled '…', which was false" carried its own
    # quotation construct yet was excused only by an unrelated "was wrong" 243
    # characters away.
    "previously", "Previously", "used to", "until 20", "was wrong", "no longer", "NARROWED",
    # CONTESTED marks a claim the project has explicitly stopped standing behind, which
    # is the same category as WITHDRAWN: naming the old wording in order to disown it.
    "CONTESTED", "contested",
    "WITHDRAWN", "withdrawn", "first draft", "earlier version", "AS RAISED",
    "AS ORIGINALLY", "SEE CORRECTION",
)

#: (b) NEGATIONS. Measured on the first run of this scanner: most hits were our own
#: corrections telling a reader NOT to use the phrasing. A gate that flags the
#: warnings written against it is a gate that gets switched off, so a literal which
#: negates the phrase counts as a use of the correction, not of the error.
#: A negation-form RULE — one whose alternatives ARE negated phrases — must
#: exclude these from its allow_if or it structurally cannot fire (#416/M3).
_NEGATION_MARKERS: tuple[str, ...] = (
    "must not", "must never", "never be", "not a repeat", "NOT a repeat", "is not a",
    "is not the", "are not", "cannot be described", "not a doubling", "rather than a",
    "which is not", "it is not", "do not describe", "never write", "not a growth",
    "NOT a design repeat", "instead of",
)

#: (c) markers that only occur in prose. Measured by running the scanner over the
#: markdown: five hits across every document, all legitimate, and these are what
#: they were marked with.
_PROSE_MARKERS: tuple[str, ...] = (
    "WRONG", "Until now", "until now", "This section", "SEE CORRECTION ABOVE",
    "read \"", "reported \"",
)

#: The allow_if for negation-form rules (#416/M3): history and prose markers
#: only. With the full default, modality_drift_attribution's 'not a failure
#: of …' alternative always carried 'is not a' inside its own window and the
#: rule could never fire. Blanket span-exclusion was tried first and
#: over-fired — legitimate corrections of OTHER rules put the negation inside
#: the match via bounded tails — so the exclusion is per-rule, the
#: #416-recorded alternative design.
_NEGATION_FORM_ALLOW_IF: tuple[str, ...] = _HISTORY_MARKERS + _PROSE_MARKERS


@dataclass(frozen=True)
class RetiredPhrasing:
    """One wording we no longer stand behind."""

    name: str
    #: Matched case-insensitively against string literals.
    pattern: str
    #: Why it was retired — printed on a hit, because a bare "don't say this" invites
    #: someone to reword around the check rather than fix the claim.
    why: str
    #: What to say instead.
    instead: str
    #: Literals containing any of these are quotations of the old wording, not uses of it.
    #: Negation-form rules pass _NEGATION_FORM_ALLOW_IF instead (#416/M3).
    allow_if: tuple[str, ...] = field(
        default=_HISTORY_MARKERS + _NEGATION_MARKERS + _PROSE_MARKERS
    )


#: The registry. Add an entry whenever a claim is corrected — that is the moment the old
#: wording starts leaking into places nobody is looking.
RETIRED: tuple[RetiredPhrasing, ...] = (
    RetiredPhrasing(
        name="same_wells_pairing",
        # Tail bounded to [^.]{0,80} (#416/M1): the greedy `.*` fused a
        # marker-adjacent quotation with a reassertion up to the paragraph's
        # end into ONE match that rode the quote's proximity excusal — in
        # either order. The bound still matches the REAL_REGRESSIONS sentence
        # and the multi-line Figure-8 caption (review-validated), and distant
        # reassertions become separate matches that fire.
        pattern=r"same wells?\s*(,|\s)+(at the )?same timepoints?[^.]{0,80}(physical|pairing)"
                r"|read on the same wells"
                r"|pairing is physical",
        why=(
            "The round-2 600 nm and 660 nm reads are DIFFERENT SAMPLE PREPARATIONS of one "
            "culture (Q2d: the 660 nm read follows sample processing and dye addition, the "
            "600 nm read does not). For round 1, whether the two measurements came off the "
            "same physical wells is not recorded at all — gap:r1_growth_nd_pairing_unknown."
        ),
        instead=(
            "same source culture, same timepoint, split into two preparations; for round 1, "
            "'the same OD vector is retained in both records; physical pairing is not "
            "documented'"
        ),
    ),
    RetiredPhrasing(
        name="v10_repeat",
        # "rerun of the v10" added 2026-08-08: PR #400's plan record evaded the
        # original patterns with exactly that wording (#401).
        # #1216: README.md's round-2 summary read "Repeat of v10 with minor recipe
        # adjustments" and the gitignored data/experimental/README.md "Repeat of round 1
        # with minor recipe adjustments"; both evaded the required "the". The tail before
        # "minor ... adjustments" is bounded (#416/M1). "Repeat the v10 condition set"
        # (no "of") is still uncaught: the round-2 builder carries it in a record whose
        # change would move a test-pinned manifest digest, so it waits with the
        # post-submission re-pointing (docs/DESIGN_LINEAGE_ERRATA.md).
        # #1245 narrowed the extension, which also fired on "repeated ... with minor
        # adjustments to the gain", on "a technical repeat of round 1 plate 2" and on
        # "v100": word boundaries throughout, the recipe is required, and the round-1
        # form needs a round-2 subject or a design noun, but never a plate or a well.
        pattern=r"\brepeat of (the )?v10\b|\bv10 repeat\b|\bv10 \(repeat\)"
                r"|\bre-?run of (the )?v10\b"
                r"|\bround[- ]?(2|two)\b[^.]{0,60}\brepeat of (the )?round[- ]?(1|one)\b"
                r"(?![- ]?(plate|well|read|reading|sample|timepoint)s?\b)"
                r"|\brepeat of (the )?round[- ]?(1|one)\b"
                r"(?![- ]?(plate|well|read|reading|sample|timepoint)s?\b)"
                r"[^.]{0,40}\b(recipe|design|matrix|condition|medium|media|formulation)s?\b"
                r"|\brepeat\b[^.]{0,40}\bminor (recipe adjustments?|adjustments? to the recipe)\b",
        why=(
            "Round 2 re-used the v10 CONDITION IDS with different factor levels. Over the "
            "69 shared ids not one of the six factors matches round 1, and round-2 methanol "
            "reaches 499.94 mM against round-1's 149.28 mM."
        ),
        instead="v10 condition IDs with different factor levels (not a design repeat)",
    ),
    RetiredPhrasing(
        name="welch_as_primary_nd",
        pattern=r"\b20 conditions differing|18 of 20 significant|of the 20 conditions",
        why=(
            "20 significant / 18 wrong-way / 2 better is the WELCH sensitivity result "
            "(3-6 residual df), which ND_WITHIN_PLATE_REPORT_t2.md retains only 'to expose "
            "its instability'. The primary plate-local model (219 df) gives 0 beating "
            "control and 47 significantly worse."
        ),
        instead="the primary plate-local result: 0 beating control, 47 significantly worse",
    ),
    RetiredPhrasing(
        name="od600_for_740nm",
        # Fires when the two are EQUATED, not when they are contrasted. "round-1 OD600 at
        # 600 nm vs round-2 740 nm" is the distinction we want people making.
        pattern=r"OD600\s*(=|is|means|,)?\s*(the\s+)?740\s*nm"
                r"|740\s*nm\s+OD600"
                r"|OD600\s*\(\s*740",
        why=(
            "OD600 was a placeholder standing for four physical quantities. A 740 nm Biolog "
            "turbidity is not OD600; the wavelength lives in "
            "schema/measurement_modalities.yaml with an evidence class."
        ),
        instead="Abs740, or resolve the modality and use describe_wavelength()",
    ),
    RetiredPhrasing(
        name="doubling_time",
        pattern=r"doubling time of \d|doubling time \(h\)|doubling time in hours"
                r"|doubling time was \d|reports? (the )?doubling time",
        why=(
            "Under the Zwietering parameterisation mu_max is a maximum SLOPE in OD/h, so "
            "ln(2)/mu_max is hours-per-OD, not hours. Our median was 164 h/OD against the "
            "collaborator's 4.19 h — a ~39x discrepancy that came from the units, not biology."
        ),
        instead="max_slope (OD/h), or inverse_max_slope_h_per_OD if the reciprocal is wanted",
    ),
    RetiredPhrasing(
        name="mu_max_as_growth_rate",
        # Anchored on the mu_max token (or an h⁻¹-style unit attached to it) on
        # purpose: gRodon2 and FBA genuinely predict a maximal SPECIFIC growth
        # rate in 1/h, and "maximal growth rate" standing alone is theirs to use.
        # The token excludes the COLLABORATOR's columns mu_max_740_* / mu_max_590_*
        # (negative lookahead, brace-tolerant for `mu_max_{740,590}`): those really
        # are a specific rate in 1/h — see the
        # errata in hash_input_data.py — so describing them correctly must stay
        # legal. `[ _-]?` between mu and max because scan_markdown strips
        # underscores with the emphasis characters (#377). Tails are `[^.]`, NOT
        # `[^.\n]`: scan_source runs DOTALL precisely because captions and titles
        # wrap with embedded newlines (#686/F2). Bounded per #416/M1.
        # A correction that quotes BOTH this rule's wording and doubling_time's
        # needs a marker beside each quote: markers bind to the nearest match
        # (#416/L2), so one marker excuses one of the two (tested).
        #
        # #688 broadened the UNIT forms below. Mathtext ($\mu_{max}$, h$^{-1}$)
        # is how a matplotlib title or axis label spells this, which is exactly
        # where the #595 defect lived and where no gate could see it; "hourly"
        # is the word form of per-hour; and the separation window between the
        # token and its unit went 30 -> 45 characters, because
        # "mu_max (fitted over the run, h^-1)" exceeded 30 and slipped through.
        # Broadening a detector only ever catches MORE, so unlike the
        # marker-sharing half of #688 it carries no over-excusal risk. Measured
        # exposure at the time: zero files in src/ or scripts/.
        pattern=r"(?:\\?mu|μ|µ)[ _-]?\{?max\}?(?![ _-]?\{?(?:740|590))[^.]{0,60}"
                r"(?:specific|maximum|maximal|max) growth[- ]rate"
                r"|(?:specific|maximum|maximal|max) growth[- ]rate[^.]{0,60}"
                r"(?:mu|μ|µ)[ _-]?max(?![ _-]?\{?(?:740|590))"
                r"|(?:mu|μ|µ)[ _-]?max(?![ _-]?\{?(?:740|590))[^.]{0,30}"
                r"\b(?:is|as) (?:the |a )?growth[- ]rate"
                r"|(?:\\?mu|μ|µ)[ _-]?\{?max\}?(?![ _-]?\{?(?:740|590))\s*\$?\s*[(\[][^)\]]{0,45}?"
                r"(?:(?:h|hr|hour)\s*\$?\s*(?:⁻¹|-1|−1|\^-?1|\^\{-?1\}|\$\^\{-?1\}\$)"
                r"|1\s*/\s*h\b|/h\b|per h(?:our)?\b|hourly\b)"
                r"|(?:\\?mu|μ|µ)[ _-]?\{?max\}?(?![ _-]?\{?(?:740|590))[^.]{0,45}\b(?:in|units? of) "
                r"(?:(?:h|hr|hour)\s*\$?\s*(?:⁻¹|-1|−1|\^-?1|\^\{-?1\}|\$\^\{-?1\}\$)"
                r"|1\s*/\s*h\b|per h(?:our)?\b|hourly\b)",
        why=(
            "Under the Zwietering parameterisation used by fit_kinetic_curves.py, mu_max "
            "is the maximum ABSOLUTE SLOPE of the fitted curve, in OD/h. A specific growth "
            "rate is that slope divided by the biomass at which it was measured, in 1/h. "
            "Nothing this repository fits is one; the collaborator's mu_max_*_per_h "
            "columns ARE (log-linear regression on ln(delta abs), per the delivered "
            "48-well README), which is why our median 0.0042 sits ~40x below their 0.1665 "
            "for the same wells. The doubling_time rule catches the derived error; this "
            "catches the parent. The pasted Figure 7 render that #595 replaced carried "
            "'μmax (specific growth rate)' in its title, and no gate could see it."
        ),
        instead=(
            "fitted maximum slope (OD h⁻¹), or max_slope; if the collaborator's rate is "
            "meant, name its column (mu_max_740_mean_per_h); if a specific rate is "
            "derived here, say from which slope and which biomass"
        ),
        allow_if=_HISTORY_MARKERS + _NEGATION_MARKERS + _PROSE_MARKERS
        + ("collaborator", "gRodon"),
    ),
    RetiredPhrasing(
        name="t2_as_growth_endpoint",
        # Requires the phrase to be attached to OUR endpoint. "endpoint OD" describing a
        # round-1 modality change is a legitimate use of ordinary words.
        pattern=r"(od600_t2|OD600 at t2|t2 read|6 h read)[^.]{0,120}"
                r"(final OD|maximum OD|growth endpoint|endpoint OD)"
                r"|(final OD|maximum OD|growth endpoint)[^.]{0,120}(od600_t2|OD600 at t2)",
        why=(
            "od600_t2 is the PRIMARY endpoint for confirmatory claims because t1's arsenazo "
            "calibration is recorded as unequilibrated and biased, making t2 the earliest "
            "timepoint whose absolute values are defensible. (Corrected 2026-08-04, #177: "
            "this said 'the only timepoint with a paired abiotic control' — t1 and t2 both "
            "have one, so pairing cannot single out t2.) It is not a growth endpoint: median "
            "condition peaks at 31 h and has completed ~25% of its growth by 6 h, and 69 of "
            "70 are still rising at t3."
        ),
        instead="early-exponential read at 6 h, naming the elapsed time",
    ),
    RetiredPhrasing(
        name="calibration_not_performed",
        pattern=r"calibration that was not performed|was not calibrated",
        why=(
            "The evidence cannot distinguish a single global affine calibration from an "
            "arbitrary rescaling. 'Not performed' asserts more than we can show."
        ),
        instead="calibration status unverified; the record is absent",
    ),
    RetiredPhrasing(
        name="modality_drift_attribution",
        pattern=r"modality drift,? not biology drift"
                r"|not a failure of biological reproducibilit"
                r"|attributable to (this|the) (change|modality)"
                r"|reflects (a change in )?measurement.modality"
                r"|recorded as\s+modality drift",
        why=(
            "Attributing the near-zero cross-round rank correlation to the measurement "
            "modality asserts more than the data can carry: round 2 also changed the "
            "MEDIA, with no designed condition matching its same-ID round-1 counterpart "
            "on even one of six factors (across IDs, four share all five non-methanol "
            "levels with a round-1 condition; #1216). The comparison is confounded at the design "
            "level, so neither "
            "modality nor biology can be isolated. claim:r2_modality_drift is CONTESTED. "
            "This rule exists because the correction reached the claim and the modality "
            "registry while SIX other live copies kept asserting it — a generator, its "
            "output, README, STATUS, the campaign index and the provenance narrative."
        ),
        instead=(
            "state that the comparison is confounded at the design level and cite "
            "claim:r2_modality_drift; ctrl_media is the one identically-replicated "
            "condition and the only cross-round comparison these data support"
        ),
        # Negation-form rule (#416/M3): its 'not a failure of …' alternative
        # overlaps 'is not a', so with the default markers it could never fire.
        allow_if=_NEGATION_FORM_ALLOW_IF,
    ),
    RetiredPhrasing(
        name="pellet_icpms_as_discriminator",
        pattern=r"cell-pellet ICP-MS (is )?(recommended|confirmat\w+|validat\w+|confirms?\b)"
                r"|ICP-MS (would settle|settles\b|confirmation\b)"
                r"|ICP-MS[^.\n]{0,80}confirmatory subset"
                r"|only assay that settles",
        why=(
            "An UNFRACTIONATED cell-pellet ICP-MS does not discriminate biology from "
            "precipitation: pellet Nd is cell-ASSOCIATED (surface-bound and co-settled "
            "precipitate included), not necessarily taken up. Per the #292 glossary "
            "(docs/INSTRUMENT_ASSAY_MAP.md, Terminology), only a paired FRACTIONATED "
            "mass balance - input, supernatant, washed pellet, vessel/precipitate - "
            "attributes the loss. #299 corrected three scripts and one README line, "
            "then the #368 review found two MORE README survivors by eye (#372); this "
            "rule makes the class mechanical. Frozen round-3 outputs still carry the "
            "strongest instances and take dated correction notes instead (#373)."
        ),
        instead=(
            "name the assay 'paired fractionated ICP-MS mass balance' or say the "
            "pellet subset licenses attribution only via that mass balance, and "
            "cross-reference docs/INSTRUMENT_ASSAY_MAP.md Terminology"
        ),
    ),
    RetiredPhrasing(
        name="protocol_as_design_reference",
        # `_?` between the tokens: scan_markdown strips emphasis INCLUDING
        # underscores before matching, flattening pipetting_protocol_v10.tsv to
        # pipettingprotocolv10.tsv — with a literal underscore this alternative
        # could never fire on the markdown path, and the REAL pre-fix report line
        # scanned clean there (#377, demonstrated).
        pattern=r"pipetting_?protocol[^\n]{0,60}design reference"
                r"|[Tt]reat them as separate data sources"
                r"|may represent a different experiment",
        why=(
            "gap:r1_factor_identity_unresolved is CLOSED the other way round: the PLATE "
            "files are authoritative, and pipetting_protocol_v10.tsv is a generated "
            "suggestion that never reached the bench, with Methanol and Succinate "
            "TRANSPOSED — measured, not asserted: protocol Succinate_mM equals plate "
            "Methanol_mM 70/70, while protocol Methanol_mM matches 0/70. Recommending "
            "the protocol as a design reference, or framing the two files as co-equal "
            "'separate data sources', sends a reader to the wrong factor levels. This is "
            "the retracted-conclusion-live-in-code class (#200): the resolution reached "
            "the data README but not the report generator that speaks about it."
        ),
        instead=(
            "the plate files are authoritative for round-1 factor levels; name the "
            "protocol as transposed and superseded, and cite README_FACTOR_IDENTITY.md "
            "beside the plate files rather than restating the conclusion"
        ),
    ),
    RetiredPhrasing(
        name="round2_is_a_design_repeat",
        # #1244: README's campaign summary ("Two rounds of DBTL executed on the v10 ...
        # design") and STATUS's quick summary ("rounds 1 and 2 of the v10 ... design
        # executed") made the same claim and matched nothing. Both forms are anchored on
        # "design", so "both rounds ran the v10 condition IDs" stays legal.
        pattern=r"[Ss]ame v10 (MaxPro\+OptBlock )?design"
                r"|\b(two|both) rounds\b[^.]{0,40}\b(executed|ran|run) (on )?the v10 "
                r"(MaxPro\+OptBlock )?design\b"
                r"|\brounds (1|one) and (2|two) of the v10 (MaxPro\+OptBlock )?design\b"
                r"|no medium is replicated"
                r"|nothing being reproduced",
        why=(
            "Two opposite errors, retired together because a correction bounced between "
            "them. Round 2 is NOT a repeat of the v10 design - it reuses the Condition_IDs "
            "at different factor levels. But the over-correction 'no medium is replicated' "
            "is also false: ctrl_media appears in both rounds at an identical six-factor "
            "recipe (25 / 50 / 0.001 / 15 / 125 / 0.001)."
        ),
        instead=(
            "same Condition_IDs, different factor levels; no DESIGNED condition is "
            "replicated, though ctrl_media is"
        ),
    ),
)


@dataclass(frozen=True)
class Hit:
    path: Path
    line: int
    phrasing: RetiredPhrasing
    literal: str

    def render(self) -> str:
        excerpt = " ".join(self.literal.split())[:150]
        return (
            f"{self.path}:{self.line}  [{self.phrasing.name}]\n"
            f"    emitted : {excerpt}\n"
            f"    why     : {self.phrasing.why}\n"
            f"    instead : {self.phrasing.instead}"
        )


def _literals(source: str) -> list[tuple[int, str]]:
    """Every string constant in a module, EXCLUDING docstrings.

    Docstrings explain; they are not emitted. Including them would flag the very comments
    that record why a phrasing was retired.
    """
    tree = ast.parse(source)
    docstrings: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", None)
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                if isinstance(body[0].value.value, str):
                    docstrings.add(id(body[0].value))
    return [
        (node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


#: How far (characters) an allow_if marker may sit from a match and still excuse
#: it. Quotation constructs put the marker and the quote together — 'previously
#: said "<phrase>"', '<phrase>" (CORRECTED …)'. 600 was measured, not guessed:
#: the longest legitimate correction block in the repo (mc_pareto_round2.py's
#: WORDING CORRECTED literal) puts 514 characters between marker and quote; the
#: three other >600 cases surfaced by the first proximity sweep were prose that
#: leaned on OTHER rows'/paragraphs' markers and were reworded to carry their
#: own (#376) — which is the fix working, not a nuisance.
_EXCUSAL_WINDOW = 600


def _excused(text: str, start: int, end: int, markers: tuple[str, ...],
             other_spans: tuple[tuple[int, int], ...] = ()) -> bool:
    """A marker excuses a match only within ``_EXCUSAL_WINDOW`` chars of it.

    #376: allow_if was evaluated against the WHOLE literal/paragraph, so one
    history marker anywhere excused every rule everywhere in it — PR #366's
    corrected bullet contained 'superseded', which made the very string that PR
    existed to fix permanently invisible to the gate, and the #410 gap-claim
    gate shipped the same hazard and had it realized on day one (#411/H1).
    Proximity here is the same repair that sentence-scoping was for the #410
    gap-claim gate.

    Negation-form RULES drop the class-(b) negation markers from their own
    allow_if (#416/M3): a rule whose alternatives ARE negated phrases —
    modality_drift_attribution's 'not a failure of biological reproducibilit'
    — carried 'is not a' inside every match, so a class-(b) marker always sat
    in its own window and the rule structurally could not fire. Blanket
    span-exclusion was tried first and over-fired: legitimate corrections of
    OTHER rules put the negation inside the match via bounded tails. Per-rule
    marker selection is the #416-recorded alternative, and it is exactly the
    L2 mechanism (markers bound to the rule) applied to the one rule class
    where the binding is decidable.

    Markers BIND to their nearest match (#416/L2): a marker quoting rule A
    used to excuse a nearby match of rule B — whole-window amnesty was
    rule-blind. Each marker occurrence now excuses only matches no OTHER
    rule's match sits strictly nearer to (ties lenient: a marker equidistant
    to two rules' quotes excuses both, the multi-quote-correction shape).
    Impact was measured before adoption: exactly one production literal
    leaned on another rule's marker and was reworded to carry its own — the
    #376 precedent ("the fix working, not a nuisance").

    Keep pattern tails bounded (#416/M1: same_wells_pairing's was, after the
    #415 review demonstrated both attack orders with an unbounded tail).
    """
    ctx_lo = max(0, start - _EXCUSAL_WINDOW)
    ctx = text[ctx_lo:end + _EXCUSAL_WINDOW]
    for marker in markers:
        pos = ctx.find(marker)
        while pos != -1:
            m_start, m_end = ctx_lo + pos, ctx_lo + pos + len(marker)
            d_this = _span_distance(m_start, m_end, start, end)
            if not any(
                _span_distance(m_start, m_end, o_start, o_end) < d_this
                for o_start, o_end in other_spans
            ):
                return True
            pos = ctx.find(marker, pos + 1)
    return False


def _span_distance(a_start: int, a_end: int, b_start: int, b_end: int) -> int:
    """Character gap between two spans; 0 when they touch or overlap."""
    if a_end <= b_start:
        return b_start - a_end
    if b_end <= a_start:
        return a_start - b_end
    return 0


def _match_spans(text: str, flags: int) -> list[tuple[int, int, str]]:
    """Every rule's match spans in ``text`` — the binding candidates."""
    spans: list[tuple[int, int, str]] = []
    for phrasing in RETIRED:
        for m in re.finditer(phrasing.pattern, text, flags):
            spans.append((m.start(), m.end(), phrasing.name))
    return spans


def scan_source(source: str, path: Path) -> list[Hit]:
    """Find retired phrasings in the string literals of one Python module."""
    hits: list[Hit] = []
    for lineno, literal in _literals(source):
        spans = _match_spans(literal, re.IGNORECASE | re.DOTALL)
        for phrasing in RETIRED:
            others = tuple((s, e) for s, e, n in spans if n != phrasing.name)
            # DOTALL because captions are built from adjacent literals with embedded
            # newlines, so a phrase routinely straddles a line break. Without it the
            # scanner missed the exact Figure 8 caption it was written to catch — found by
            # reintroducing that caption end-to-end rather than by trusting the unit tests,
            # which had all used single-line sentences.
            for m in re.finditer(phrasing.pattern, literal, re.IGNORECASE | re.DOTALL):
                if _excused(literal, m.start(), m.end(), phrasing.allow_if, others):
                    continue  # a deliberate quotation of the old wording
                hits.append(Hit(path, lineno, phrasing, literal))
                break  # one hit per literal per rule is enough to fail
    return hits



#: Markdown emphasis, stripped before matching. Without this, "is *not* a repeat" fails the
#: negation check that "is not a repeat" passes — the gate would fire on emphasis alone.
_EMPHASIS = re.compile(r"[*_`~]+")


def _markdown_blocks(text: str) -> Iterator[tuple[int, str]]:
    """Yield paragraphs and list items with their original starting line."""
    start = 0
    line_no = 1
    # Preserve wrapped sentences, but never associate separate list items' tokens
    # or let a correction in one item excuse an assertion in another (#820).
    for boundary in re.finditer(r"\n\s*\n|\n(?=[ \t]*(?:[-*+]|\d+[.)])[ \t]+)", text):
        yield line_no, text[start:boundary.start()]
        line_no += text[start:boundary.end()].count("\n")
        start = boundary.end()
    yield line_no, text[start:]


def scan_markdown(text: str, path: Path) -> list[Hit]:
    """Scan paragraphs and list items, retaining wrapped sentences.

    Markdown wraps sentences across lines, so a retired phrase and the negation that makes
    it legitimate routinely sit on different lines. Blank lines and new list items delimit
    independent claims; continuation lines within each block stay together.
    """
    hits: list[Hit] = []
    for line_no, para in _markdown_blocks(text):
        flat = _EMPHASIS.sub("", " ".join(para.split()))
        spans = _match_spans(flat, re.IGNORECASE | re.DOTALL)
        for phrasing in RETIRED:
            others = tuple((s, e) for s, e, n in spans if n != phrasing.name)
            for m in re.finditer(phrasing.pattern, flat, re.IGNORECASE | re.DOTALL):
                if _excused(flat, m.start(), m.end(), phrasing.allow_if, others):
                    continue
                hits.append(Hit(path, line_no, phrasing, flat))
                break  # one hit per block per rule is enough to fail
    return hits

#: Files that DEFINE the retired phrasings. They necessarily contain every pattern as a
#: string literal, so scanning them reports the registry to itself — noise that would train
#: a reader to skim the output.
SELF_REFERENTIAL = ("retired_phrasings.py", "check_retired_phrasings.py",
                    "test_retired_phrasings.py")


def scan_paths(paths: list[Path]) -> list[Hit]:
    """Scan Python files, skipping any that will not parse rather than failing the run."""
    hits: list[Hit] = []
    for path in sorted(paths):
        if path.name in SELF_REFERENTIAL:
            continue
        try:
            hits.extend(scan_source(path.read_text(), path))
        except SyntaxError:
            continue
    return hits
