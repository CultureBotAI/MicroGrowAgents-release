"""Refuse to republish over a collaborator's unharvested answers.

The failure this guards against is concrete and has happened: on 2026-08-03 the operator
typed answers inline in the bench Google Doc, we republished the body over them (which
`publish_gdoc` does with a body-wide delete), and one answer — C5 — had not been
transcribed into `docs/EXPERIMENTALIST_QS_RESOLVED.md`. It survived only because a stray
snapshot happened to be on one laptop. The primary record lives in gitignored snapshots
plus mutable Drive history, so a republish is destructive and irreversible for anything
not already harvested.

`publish_gdoc` already refuses on unresolved COMMENTS. This adds the missing half: the
BODY. A live-body line is left alone only if it is OUR content — it matches the body we are
about to publish, our last-published body, or our question wording
(`docs/Qs_FOR_EXPERIMENTALISTS.md`). Everything else is the collaborator's, and must be
accounted for: a long line is verified against the transcribed answers
(`docs/EXPERIMENTALIST_QS_RESOLVED.md`); a SHORT line — a bare "yes", which is exactly what
C5 was — cannot be content-verified, so it is SURFACED for confirmation rather than skipped.
Anything surfaced is text we are about to destroy and cannot show we recorded.

KNOWN LIMITS (see also `docs/BENCH_CORRESPONDENCE_RECOVERY.md`): matching is line-based, so
an answer typed onto the SAME line as its question is masked by the question text — the
collaborator here answers on separate lines; and the last-published baseline is local-only,
so a fresh checkout over-flags (safe) rather than under-flags. `unreconciled_lines` is a
pure function over strings, testable without the network. NOTE ON SCOPE: this repository is
a software system; the correspondence itself is research data and is NOT stored here — it
lives in the project's Google Drive. This module stores no answers.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
# OUR content: the question wording we authored. A live line matching this is ours, not a
# collaborator's answer, so it never needs harvesting.
OWN_DOCS = (REPO_ROOT / "docs" / "Qs_FOR_EXPERIMENTALISTS.md",)
# Where a harvested answer is transcribed. A collaborator line matching this is recorded.
HARVEST_DOCS = (REPO_ROOT / "docs" / "EXPERIMENTALIST_QS_RESOLVED.md",)
# Our own last-published body per doc. Local-only (outputs/ is gitignored) — it records
# what WE authored, so our own template prose is not mistaken for an un-harvested answer.
# Absent on a fresh machine, in which case the gate simply over-flags (safe: over-caution).
BACKUP_DIR = REPO_ROOT / "outputs" / "gdoc_backups"


def last_published_path(document_id: str) -> Path:
    """Local file holding the body we last published for this doc."""
    return BACKUP_DIR / f"LAST_PUBLISHED_{document_id[:12]}.txt"


# A collaborator line at least this long (normalised chars) is CONTENT-VERIFIED against the
# harvest docs via a token-window match: a transcription reflows/drops filler, so requiring
# the whole line verbatim is too strict. A SHORTER collaborator line (e.g. a bare "yes" —
# the actual C5 answer) cannot be content-verified reliably, so it is SURFACED rather than
# skipped: the whole point is that a short un-harvested answer must not pass silently.
MIN_LEN = 25

# Window length for the content-verify match against the harvest docs.
WINDOW = 6


def _normalise(text: str) -> str:
    """Lowercase, drop list/quote markers and punctuation, collapse whitespace.

    >>> _normalise('  - "3 draws of 150 uL each"! ')
    '3 draws of 150 ul each'
    """
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)  # punctuation (incl. µ, quotes, dashes) -> space
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _blob(text: str) -> str:
    """A single normalised haystack for substring tests."""
    return _normalise(text)


def unreconciled_lines(live_body: str, own_refs: list[str], harvest_refs: list[str]) -> list[str]:
    """Live-body lines that are collaborator content we cannot show was harvested.

    A line is left alone if it is OUR content — a token-window from it (or the whole line,
    if short) matches any `own_refs` (our question wording / the body we are keeping). Every
    other line is collaborator content and must be accounted for: if it is at least MIN_LEN
    and a window matches `harvest_refs` it is verified-harvested; otherwise it is returned —
    including SHORT lines such as a bare "yes", which cannot be content-verified and so must
    be surfaced, not skipped. Returns original (un-normalised) lines, in order, deduped.

    >>> own = ['A2c which timepoints for the round-3 arsenazo reads?']
    >>> harvested = ['A2c answered: 3, 6, 9 hours would be fine for round 3 arsenazo.']
    >>> unreconciled_lines('A2c?\\n3,6,9 hours would be fine for round 3 arsenazo', own, harvested)
    []
    >>> unreconciled_lines('A2c?\\nthe cobalt stock was actually mislabelled', own, harvested)
    ['the cobalt stock was actually mislabelled']
    >>> unreconciled_lines('C5 same plate and wells?\\nyes', ['C5 same plate and wells?'], [])
    ['yes']
    >>> unreconciled_lines('yes', ['we already recorded yes here'], [])
    []
    """
    own = [_blob(t) for t in own_refs]
    harvest = [_blob(t) for t in harvest_refs]
    missing: list[str] = []
    seen: set[str] = set()
    for raw in live_body.splitlines():
        norm = _normalise(raw)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        if _has_matching_window(norm, own):
            continue  # our own content
        if len(norm) >= MIN_LEN and _has_matching_window(norm, harvest):
            continue  # collaborator content we can verify was transcribed
        missing.append(raw.strip())
    return missing


def _has_matching_window(norm_line: str, haystacks: list[str]) -> bool:
    """True if some run of WINDOW consecutive tokens of norm_line is in any haystack.

    Shorter lines (fewer than WINDOW tokens) are matched whole.
    """
    tokens = norm_line.split()
    if len(tokens) <= WINDOW:
        windows = [" ".join(tokens)]
    else:
        windows = [" ".join(tokens[i : i + WINDOW]) for i in range(len(tokens) - WINDOW + 1)]
    return any(w in hay for w in windows for hay in haystacks)


def _read(paths: tuple[Path, ...]) -> list[str]:
    return [p.read_text(encoding="utf-8") for p in paths if p.exists()]


def check_body(live_body: str, *own_extra: str) -> list[str]:
    """Reconcile a live body. `own_extra` are our own texts (new body, last-published body).

    Our content = own_extra + OWN_DOCS (question wording); harvest = HARVEST_DOCS (the
    transcribed answers). Missing files are skipped rather than fatal, so the check degrades
    to 'compare against whatever is present' on a fresh checkout instead of failing closed.
    """
    own = list(own_extra) + _read(OWN_DOCS)
    return unreconciled_lines(live_body, own, _read(HARVEST_DOCS))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("document_id", help="Google Doc id whose LIVE body to reconcile")
    ap.add_argument(
        "--new-body",
        type=Path,
        help="File with the body about to be published (content being kept counts as reconciled)",
    )
    ap.add_argument("--credentials", type=Path, default=None)
    args = ap.parse_args()

    # Imported here so the pure core has no google dependency for tests.
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    from snapshot_gdoc import DEFAULT_SA, SCOPES, body_text

    creds_path = args.credentials or DEFAULT_SA
    creds = service_account.Credentials.from_service_account_file(str(creds_path), scopes=SCOPES)
    doc = (
        build("docs", "v1", credentials=creds)
        .documents()
        .get(documentId=args.document_id)
        .execute()
    )
    live = body_text(doc)
    new_body = args.new_body.read_text(encoding="utf-8") if args.new_body else ""
    lp = last_published_path(args.document_id)
    prior = lp.read_text(encoding="utf-8") if lp.exists() else ""

    missing = check_body(live, new_body, prior)
    if not missing:
        print("  reconciled: every substantive live-body line is recorded in the tracked docs.")
        return 0
    docnames = ", ".join(p.name for p in (*OWN_DOCS, *HARVEST_DOCS))
    print(
        f"UNRECONCILED: {len(missing)} collaborator line(s) are our-own-content in neither "
        f"the new body nor {docnames}, and (if long enough) are transcribed nowhere.\n"
        "  Publishing would DESTROY them. Harvest each into "
        "docs/EXPERIMENTALIST_QS_RESOLVED.md first (short lines like 'yes' are surfaced "
        "because they cannot be auto-verified):",
        file=sys.stderr,
    )
    for line in missing[:20]:
        print(f"    · {line[:110]}", file=sys.stderr)
    return 7


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
