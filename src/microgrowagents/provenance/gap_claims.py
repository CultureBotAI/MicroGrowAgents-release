"""Verify narrative claims about the gap store against the store itself (#391).

WHY. "One BLOCKING gap is open: the ART round-3 bundle is external/unpinned"
stood in CLAUDE.md and docs/MANUSCRIPT_CONTRIBUTION_MAP.md for six weeks after
`gap:r2_art_artifacts_external` closed at MINOR — including in the "honest
limits" list the manuscript copies from. STATUS.md's sibling bullet said "Five
MAJOR gaps stay open" against a store holding twelve. The gap store
(`provenance/gaps/*.yaml`) is tracked and parseable, so a count-or-state claim
about it in tracked prose is mechanically checkable — this module is that
check, run from `scripts/check_retired_phrasings.py` over the same markdown
set (one entry point, one CI step, the pinned-figures precedent).

WHAT COUNTS AS A CLAIM. "<count> <SEVERITY> gap(s)" followed within the same
sentence by an openness verb (open / remain / stay open). Counts may be digits
or the number words prose actually uses, including "no"/"zero". Emphasis
characters are flattened before matching (the same lesson as the phrasings
gate: `**No BLOCKING gap**` must not evade on markup).

HISTORICAL QUOTES ARE EXCUSED, the same way the phrasings gate excuses
corrections: a claim whose SENTENCE carries a correction marker (CORRECTED,
previously, pre-correction, superseded) or which sits inside `~~strikethrough~~`
is reported as historical and not checked against the live store — a correction
note must be able to quote the wrong wording it retires. Sentence scope, not
paragraph: paragraph scope excused the very STATUS bullet this gate was built
for the moment its dated correction was appended (#411/H1).

SUBSET CLAIMS. "Two MAJOR provenance gaps (gap:x, gap:y) stay open until …" is
a claim about THOSE gaps, not the store total (the Zenodo doc's DOI sentence is
this shape, and it was this gate's first false positive). A claim whose sentence
names `gap:` ids is verified as a subset: each named gap must exist, be OPEN,
and carry the claimed severity, and the count must equal the number of named
ids. A subset claim that names nothing cannot be told apart from a total claim,
so prose making one must name its gaps — which is better prose anyway.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

GAPS_DIR = "provenance/gaps"

_NUMBER_WORDS = {
    "no": 0, "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    # Words through twenty, not twelve: the store held exactly 12 MAJOR when the
    # first cut stopped there, so the very next increment written in house style
    # ("Thirteen MAJOR gaps…") would have evaded (#411/M2).
}

#: <count> [filler] <SEVERITY> [provenance] gap(s) ... <openness verb>.
#:
#: Case: SEVERITY is uppercase-only ON PURPOSE — prose that shouts
#: BLOCKING/MAJOR/MINOR is making a store claim; "a minor gap in the argument"
#: is not. Count words and verbs are case-insensitive via scoped (?i:); the
#: first cut compiled the whole pattern IGNORECASE, silently deleting this
#: guard (#411/M3).
#:
#: The filler between count and severity is a WHITELIST, not (?:\s+\w+){0,2}:
#: the open filler let the engine steal a digit from earlier context — "Round 1
#: has no BLOCKING gaps" captured count=1 from "Round 1" and flagged a true
#: sentence (#411/M1). With a whitelist the engine falls through to the real
#: count word.
#:
#: The tail stops at ';' as well as sentence ends, and there is deliberately NO
#: bare "open" verb alternative: both were how "Two MAJOR gaps were closed; the
#: store is open for edits" parsed as a live claim (#411/M4).
#:
#: KNOWN LIMITATIONS (documented, accepted — #411/L1, L2): a '.' inside the
#: tail (e.g. "(see §3.6)") hides a claim, and table cells have no sentence
#: boundaries, so gap: ids from sibling cells leak into a subset claim — the
#: leak direction is conservative (a visible flag, not a silent pass).
_CLAIM_RE = re.compile(
    r"\b(?P<count>\d+|(?i:" + "|".join(_NUMBER_WORDS) + r"))\b"
    r"(?:\s+(?i:open|further|more|additional|new))?\s+"
    r"(?P<severity>BLOCKING|MAJOR|MINOR)\s+"
    r"(?i:provenance\s+)?(?i:gaps?)\b"
    r"(?P<tail>[^.?!;]{0,80}?)"
    r"(?P<verb>(?i:\bremains?\b|\bstays?\s+open\b|\b(?:is|are)\s+open\b))",
)

_HISTORICAL_RE = re.compile(
    r"CORRECTED|previously|pre-correction|superseded|used to (?:say|read)",
    re.IGNORECASE,
)


_GAP_ID_RE = re.compile(r"gap:[a-z0-9_]+")


@dataclass
class GapClaim:
    """One narrative claim about open-gap counts."""

    severity: str
    count: int
    text: str
    historical: bool
    named_gaps: tuple[str, ...] = ()


def claim_sentence(flat: str, start: int, end: int) -> str:
    """The sentence containing [start, end) of a flattened paragraph.

    Shared by the gap-claim and closure-claim gates (#430/F5 — copies of this
    machinery diverge on contact). The boundary arithmetic guards the
    off-by-one #430 debugging exposed: with NO preceding sentence boundary,
    ``rfind``'s -1 used to beat the -2 sentinel and chop the sentence's first
    character — so a marker at position 0 ("Previously …") failed to excuse.
    """
    starts = [flat.rfind(x, 0, start) for x in (". ", "! ", "? ")]
    best = max(starts)
    sent_start = best + 2 if best >= 0 else 0
    sent_end_match = re.search(r"[.!?](?:\s|$)", flat[end:])
    sent_end = end + (sent_end_match.end() if sent_end_match else len(flat) - end)
    return flat[sent_start:sent_end]


def _flatten(text: str) -> str:
    """Drop emphasis characters so markup cannot defeat a match. Underscores
    are KEPT: gap ids contain them, and stripping them mangled
    ``gap:r2_embedding…`` into an unmatchable name on the first real scan."""
    return re.sub(r"[*`]", "", text)


def find_gap_claims(text: str) -> list[GapClaim]:
    """Find gap-count claims, marking historical (quoted/corrected) ones.

    The claim's SENTENCE is the excusal scope, not its paragraph. The first
    cut used the paragraph, and the very STATUS bullet the gate was built for
    — live claims followed by "(Corrected 2026-08-08: …)" in the same
    paragraph — came back fully excused, leaving ZERO live total-claims
    checked repo-wide (#411/H1, the #376 allow_if hazard transplanted).
    Sentence scope lets a correction quote the wording it retires while the
    corrected live sentence beside it stays checked. Strikethrough is
    positional as before. ``gap:`` ids in the claim's sentence make it a
    subset claim about exactly those gaps.
    """
    claims: list[GapClaim] = []
    for paragraph in re.split(r"\n\s*\n", text):
        flat = _flatten(paragraph).replace("\n", " ")
        for m in _CLAIM_RE.finditer(flat):
            raw_count = m.group("count").lower()
            count = _NUMBER_WORDS.get(raw_count)
            if count is None:
                count = int(raw_count)
            sentence = claim_sentence(flat, m.start(), m.end())
            named = tuple(dict.fromkeys(_GAP_ID_RE.findall(sentence)))
            claims.append(
                GapClaim(
                    severity=m.group("severity").upper(),
                    count=count,
                    text=m.group(0).strip(),
                    historical=bool(_HISTORICAL_RE.search(sentence))
                    or _struck(flat, m.start()),
                    named_gaps=named,
                )
            )
    return claims


def _struck(flat: str, pos: int) -> bool:
    """Inside ``~~...~~``? An odd number of ``~~`` openers before the match."""
    return flat.count("~~", 0, pos) % 2 == 1


#: A STATUS assertion about a NAMED gap: `gap:x is CLOSED`, `gap:x remains open`,
#: `gap:x stays open`, and the reversed `CLOSED ... gap:x` that table cells use.
#:
#: WHY A WINDOW AND NOT A SENTENCE. The count gate's own documented limitation
#: L2 is that table cells have no sentence boundaries, so ids from sibling cells
#: leak into a claim's scope. For counts that leak is conservative (a visible
#: flag). For STATUS it would be the opposite: one cell saying "CLOSED" would
#: silently pair with a neighbouring cell's still-open id and report a
#: contradiction that the prose never made. So this matches a status word within
#: a bounded window of the id it describes, in either order, rather than
#: anywhere in the sentence.
#: KNOWN LIMITATIONS, measured against tracked prose rather than guessed at
#: (the count gate documents its L1/L2 the same way):
#:
#:  * Case is deliberately mixed. Bare OPEN/CLOSED/RESOLVED match uppercase
#:    ONLY -- prose that shouts a store status is making a store claim, the
#:    same convention as the count gate's SEVERITY. The verb forms match
#:    lowercase. So "gap:x is Closed" in title case is missed.
#:  * "has been closed" / "has been resolved" are not matched.
#:
#: NEITHER occurs in tracked prose today: every live status claim uses
#: "is CLOSED" or "is now CLOSED", both of which hit. They are recorded as
#: theoretical rather than closed by widening the pattern, because widening
#: buys nothing today and costs false-positive surface -- and a false positive
#: here trains people to route around the gate, which is worse than a gap.
#: Re-measure before assuming that still holds.
_STATUS_WORDS = r"(?:OPEN|CLOSED|RESOLVED|remains?\s+open|stays?\s+open|is\s+closed|was\s+closed)"
_STATUS_AFTER_RE = re.compile(
    r"(?P<gid>gap:[a-z0-9_]+)"
    r"(?P<gap_text>[^.?!;]{0,40}?)"
    r"\b(?P<status>" + _STATUS_WORDS + r")\b",
)
_STATUS_BEFORE_RE = re.compile(
    r"\b(?P<status>" + _STATUS_WORDS + r")\b"
    r"(?P<gap_text>[^.?!;]{0,40}?)"
    r"(?P<gid>gap:[a-z0-9_]+)",
)

#: Words that mean "part of this gap", which is the shape #535 was filed for.
#: "gap:x's DISCLOSURE HALF is CLOSED" is not a claim that gap:x is closed, and
#: flagging it would push prose toward saying less than it knows.
_PARTIAL_RE = re.compile(
    r"\b(?:half|part|portion|component|arm|side)\b", re.IGNORECASE
)


@dataclass
class GapStatusClaim:
    """One narrative claim that a NAMED gap holds a particular status."""

    gap_id: str
    claimed: str
    text: str
    historical: bool


def _normalise_status(raw: str) -> str:
    low = raw.lower()
    if "open" in low:
        return "OPEN"
    return "CLOSED"


#: The status gate's excusal vocabulary is WIDER than the count gate's, and
#: deliberately not shared. This project retires a status claim with WITHDRAWN
#: and OVERCLAIM as often as with CORRECTED — the od600 placeholder note is
#: exactly that shape — and the status gate's first run flagged it. Widening the
#: SHARED _HISTORICAL_RE would newly excuse live COUNT claims too, which is the
#: over-excusal direction #411/H1 was filed for, so the wider list stays local.
_STATUS_HISTORICAL_RE = re.compile(
    r"CORRECTED|previously|pre-correction|superseded|used to (?:say|read)"
    r"|withdrawn|overclaim|no longer|retracted",
    re.IGNORECASE,
)


def find_gap_status_claims(text: str) -> list[GapStatusClaim]:
    """Find `gap:<id>` + status assertions, marking historical ones.

    Excusal follows the count gate exactly: a sentence carrying a correction
    marker, or a match inside strikethrough, is historical and unchecked — a
    correction note must be able to quote the status it retires.

    Claims qualified as being about a PART of a gap are skipped. That is the
    case #535 arose from: B0 was the DISCLOSURE HALF of a gap whose sensitivity
    half stayed open, so "the disclosure half is closed" and "status: OPEN" are
    both true at once.
    """
    claims: list[GapStatusClaim] = []
    for paragraph in re.split(r"\n\s*\n", text):
        flat = _flatten(paragraph).replace("\n", " ")
        for pattern in (_STATUS_AFTER_RE, _STATUS_BEFORE_RE):
            for m in pattern.finditer(flat):
                if _PARTIAL_RE.search(m.group("gap_text")):
                    continue
                sentence = claim_sentence(flat, m.start(), m.end())
                if _PARTIAL_RE.search(sentence):
                    continue
                claims.append(
                    GapStatusClaim(
                        gap_id=m.group("gid"),
                        claimed=_normalise_status(m.group("status")),
                        text=m.group(0).strip(),
                        historical=bool(_STATUS_HISTORICAL_RE.search(sentence))
                        or _struck(flat, m.start()),
                    )
                )
    return claims


def check_gap_status_claims(
    text: str,
    path: Path,
    store: dict[str, tuple[str, str]],
) -> list[str]:
    """Return one problem per live status claim that contradicts the store."""
    problems = []
    seen: set[tuple[str, str, str]] = set()
    for claim in find_gap_status_claims(text):
        if claim.historical:
            continue
        key = (str(path), claim.gap_id, claim.claimed)
        if key in seen:
            continue
        seen.add(key)
        status, _sev = store.get(claim.gap_id, ("MISSING", "?"))
        if status == "MISSING":
            problems.append(
                f"{path}: \u201c{claim.text}\u201d names {claim.gap_id}, which is not in "
                f"{GAPS_DIR}/"
            )
        elif status != claim.claimed:
            problems.append(
                f"{path}: \u201c{claim.text}\u201d says {claim.gap_id} is {claim.claimed}, "
                f"but {GAPS_DIR}/ records it {status} \u2014 update the prose, scope the "
                f"sentence to the part of the gap it means (half/part/arm), or mark it "
                f"historical (CORRECTED/previously/~~)"
            )
    return problems


def load_gap_store(repo_root: Path) -> dict[str, tuple[str, str]]:
    """gap_id -> (status, severity), straight from the tracked store.

    Raises with the offending FILENAME on a missing or duplicate gap_id
    (#411/L3): the builder's own loader guards duplicates, but that only runs
    on manifest builds — this gate runs in CI on every push.
    """
    store: dict[str, tuple[str, str]] = {}
    for path in sorted((repo_root / GAPS_DIR).glob("*.yaml")):
        record = yaml.safe_load(path.read_text())
        gap_id = record.get("gap_id")
        if not gap_id:
            raise ValueError(f"{path}: gap record has no gap_id")
        if gap_id in store:
            raise ValueError(f"{path}: duplicate gap_id {gap_id}")
        store[gap_id] = (record.get("status", "?"), record.get("severity", "?"))
    return store


def load_open_gap_counts(repo_root: Path) -> dict[str, int]:
    """OPEN-gap counts by severity, straight from the tracked store."""
    counts: dict[str, int] = {}
    for _, (status, sev) in load_gap_store(repo_root).items():
        if status == "OPEN":
            counts[sev] = counts.get(sev, 0) + 1
    return counts


def check_gap_claims(
    text: str,
    path: Path,
    counts: dict[str, int],
    store: dict[str, tuple[str, str]],
) -> list[str]:
    """Return one problem string per live claim that contradicts the store."""
    problems = []
    for claim in find_gap_claims(text):
        if claim.historical:
            continue
        if claim.named_gaps:
            if len(claim.named_gaps) != claim.count:
                problems.append(
                    f"{path}: claims {claim.count} open {claim.severity} gap(s) "
                    f"but names {len(claim.named_gaps)} ({', '.join(claim.named_gaps)})"
                )
                continue
            for gid in claim.named_gaps:
                status, sev = store.get(gid, ("MISSING", "?"))
                if status != "OPEN" or sev != claim.severity:
                    problems.append(
                        f"{path}: “{claim.text}” names {gid}, which is "
                        f"{status}/{sev} in {GAPS_DIR}/, not OPEN/{claim.severity}"
                    )
            continue
        actual = counts.get(claim.severity, 0)
        if claim.count != actual:
            problems.append(
                f"{path}: claims {claim.count} open {claim.severity} gap(s) "
                f"(“{claim.text}”) but {GAPS_DIR}/ holds {actual} — update the "
                f"prose, name the specific gaps if this is a subset claim, or "
                f"mark the sentence as historical (CORRECTED/previously/~~)"
            )
    return problems
