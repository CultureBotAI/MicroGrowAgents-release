"""Verify closure-count claims in tracked prose against the built manifests (#428).

WHY. STATUS carried "Round 1: 6 of 13 activities replayable" straight through
the #412 reclassification that made it 4 of 14, and "Round 2: 11 of 17"
through five merges that made it 24 of 33 — the drift class the PR #427
review named after fixing both by hand.

WHAT IS COMPARED — replayable-CLASS counts, not the closure list (#430
hotfix). The first cut compared against ``reproducibility.deterministic_closure``,
whose membership depends on frozen artifacts being PRESENT — on a fresh CI
checkout (local-only data absent) the closure is EMPTY, and the gate flagged
TRUE prose with "computes 0 of N", turning main red on the first nightly-path
run. The determinism CLASS of each activity IS tracked code, identical on
every checkout, and equals the closure on a full checkout (the builder prints
"100% of replayable" for both rounds), so it is the checkout-independent
quantity the prose is actually claiming.

WHAT COUNTS AS A CLAIM. "Round <N>: <n> of <m> activities replayable" or
"Round <N>: <n> of <m> in the deterministic closure" — the shapes the prose
actually uses. Replay VERIFIED counts are deliberately NOT matched: replay
state is machine-local and governed by the #211 dating rule, a different gate.

HISTORICAL QUOTES are excused sentence-scoped, exactly like the #391 gap-claim
gate (whose paragraph-scoped first cut excused its own flagship target,
#411/H1): a correction may quote the retired count while the live sentence
beside it stays checked.

Runs from ``scripts/check_retired_phrasings.py`` when the manifests exist
(they are local-only; CI builds them before the gates, so the check runs
there too). When they are absent the CLI says so instead of silently
skipping.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

# The excusal pieces are IMPORTED from the #391 gate, not copied (#430/F1):
# the first cut re-declared them, immediately diverging on case sensitivity
# and strikethrough — proof that copies of this machinery drift on contact.
from microgrowagents.provenance.gap_claims import (
    _HISTORICAL_RE,
    _struck,
    claim_sentence,
)
from microgrowagents.provenance.manifest import REPLAYABLE_DETERMINISM_CLASSES

#: KNOWN LIMITATIONS (#430/F6, stated like gap_claims' own): the shapes below
#: are the two tracked prose actually uses (verified by full-prose grep at
#: review time). Not matched, by scope: "6 of 13 replayable" without
#: "activities"; "the round-1 closure is 4 of 14"; "Rounds 1 and 2: ...";
#: rounds beyond 2 are hardcoded here AND in load_closure_counts — extend both
#: together when round 3 exists.
_CLAIM_RE = re.compile(
    r"[Rr]ound\s*(?P<round>[12])\s*:\s*(?P<n>\d+)\s+of\s+(?P<m>\d+)\s+"
    r"(?:activities\s+replayable|in\s+the\s+deterministic\s+closure)"
)


@dataclass
class ClosureClaim:
    """One prose claim about a round's deterministic closure."""

    round_id: str
    replayable: int
    total: int
    text: str
    historical: bool


def _flatten(text: str) -> str:
    return re.sub(r"[*`]", "", text)


def find_closure_claims(text: str) -> list[ClosureClaim]:
    """Find closure-count claims; historical ones (sentence-scoped) marked."""
    claims: list[ClosureClaim] = []
    for paragraph in re.split(r"\n\s*\n", text):
        flat = _flatten(paragraph).replace("\n", " ")
        for m in _CLAIM_RE.finditer(flat):
            sentence = claim_sentence(flat, m.start(), m.end())
            claims.append(
                ClosureClaim(
                    round_id=m.group("round"),
                    replayable=int(m.group("n")),
                    total=int(m.group("m")),
                    text=m.group(0),
                    historical=bool(_HISTORICAL_RE.search(sentence))
                    or _struck(flat, m.start()),
                )
            )
    return claims


def load_pin_coverage(manifest_dir: Path) -> dict[str, tuple[int, int]]:
    """Per-round (entities_pinned, entities_pinnable) from the built manifests.

    #467: closure figures are computed from which local artifacts carried
    checksums at build time, so a claim checked against a partial artifact
    set must be VISIBLY qualified — the gate's coverage line prints this.
    Manifests built before the fields existed report (0, 0), which reads as
    unknown rather than complete.
    """
    import yaml

    coverage: dict[str, tuple[int, int]] = {}
    for n in ("1", "2"):
        path = manifest_dir / f"round{n}_manifest.yaml"
        if not path.exists():
            continue
        summary = (yaml.safe_load(path.read_text()) or {}).get("reproducibility") or {}
        coverage[n] = (
            int(summary.get("entities_pinned") or 0),
            int(summary.get("entities_pinnable") or 0),
        )
    return coverage


def load_closure_counts(manifest_dir: Path) -> dict[str, tuple[int, int]]:
    """round id -> (replayable-class activity count, total activities), from
    the built manifests. Empty dict if they have not been built.

    Counts by determinism CLASS, not closure membership (#430 hotfix): the
    closure list shrinks to empty on checkouts without the local-only
    artifacts, and the first cut flagged true prose with "computes 0 of N" in
    CI. Classes are tracked code — identical everywhere the builder runs.
    """
    counts: dict[str, tuple[int, int]] = {}
    for round_id in ("1", "2"):
        path = manifest_dir / f"round{round_id}_manifest.yaml"
        if not path.exists():
            continue
        manifest = yaml.safe_load(path.read_text())
        activities = manifest.get("activities")
        if not activities:
            # Loud, not fabricated (#430/F4): an activity-less manifest is
            # builder breakage; synthesizing (0, 0) would blame correct prose.
            raise ValueError(
                f"{path}: manifest has no activities — rebuild with "
                "`just build-provenance-manifest`"
            )
        replayable = sum(
            1 for a in activities
            if a.get("determinism") in REPLAYABLE_DETERMINISM_CLASSES
        )
        counts[round_id] = (replayable, len(activities))
    return counts


def check_closure_claims(
    text: str, path: Path, counts: dict[str, tuple[int, int]]
) -> list[str]:
    """One problem string per live claim contradicting the built manifests."""
    problems = []
    for claim in find_closure_claims(text):
        if claim.historical or claim.round_id not in counts:
            continue
        actual_n, actual_m = counts[claim.round_id]
        if (claim.replayable, claim.total) != (actual_n, actual_m):
            problems.append(
                f"{path}: claims round {claim.round_id} closure is "
                f"{claim.replayable} of {claim.total} (“{claim.text}”) but the "
                f"built manifest computes {actual_n} of {actual_m} — update the "
                f"prose or mark the sentence as historical"
            )
    return problems
