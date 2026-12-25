#!/usr/bin/env python3
"""Verify DBTL provenance manifests and report what is actually reproducible.

Runs three checks per manifest and exits non-zero if any fails:

1. **Integrity** — references resolve, seeds are recorded, replay specs are
   runnable, and every nondeterministic step freezes its outputs. A break that
   the manifest declares as a ``ProvenanceGap`` is reported but tolerated; an
   undeclared one fails the run.
2. **Checksums** — in-repo artifacts still hash to their recorded SHA256.
3. **Summary drift** — the stored ``reproducibility`` block still matches what
   the model computes from the activities, so a manifest cannot claim a larger
   deterministic closure than it has.

Usage::

    uv run python scripts/verify_provenance_manifest.py
    uv run python scripts/verify_provenance_manifest.py --replay-plan
    uv run python scripts/verify_provenance_manifest.py data/provenance/round2_manifest.yaml
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TypeGuard

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from microgrowagents.provenance.count_claims import (  # noqa: E402
    undated_replay_counts,
    undated_replay_denials,
)
from microgrowagents.provenance.replay_code import (  # noqa: E402
    bound_sources_sha256, key_exclusion_problems,
)
from microgrowagents.provenance.manifest import (
    classify_missing,
    canonical_manifest_sha256,  # noqa: E402
    build_replay_plan,
    load_manifest,
    regenerated_notes,
    report,
    summarize_reproducibility,
)

DEFAULT_MANIFESTS = (
    REPO_ROOT / "data" / "provenance" / "round0_manifest.yaml",
    REPO_ROOT / "data" / "provenance" / "round1_manifest.yaml",
    REPO_ROOT / "data" / "provenance" / "round2_manifest.yaml",
)

_SUMMARY_KEYS = (
    "deterministic_closure",
    "boundary_activities",
    "activity_counts_by_determinism",
    "frozen_entities",
)


def check_summary_drift(manifest: dict) -> list[str]:
    """Compare the stored reproducibility block against a fresh computation."""
    stored = manifest.get("reproducibility") or {}
    computed = summarize_reproducibility(manifest)
    problems = []
    for key in _SUMMARY_KEYS:
        if stored.get(key) != computed[key]:
            problems.append(
                f"stored {key} does not match the computed value "
                f"(stored {len(stored.get(key) or [])} entries, computed {len(computed[key])})"
            )
    problems += check_statement_consistency(stored, computed)
    return problems


def check_statement_consistency(stored: dict, computed: dict) -> list[str]:
    """Catch a reproducibility_statement that contradicts the fields beside it.

    This field was deliberately excluded from drift checking because it is prose, and
    prose has no canonical form to diff against. The cost of that exemption: both round
    statements ended up reporting verified replays in the computed block and asserting
    "No replay has yet been executed" in the paragraph immediately after, plus calling a
    CLOSED gap BLOCKING and recovered outputs absent. The contradiction sat inside the
    authoritative record, which is worse than stale narrative documentation elsewhere.

    Prose still is not diffable, so this does not try. It checks the two things the
    statement is actually prone to getting wrong — a replay count and a claim that no
    replay ran — against the numbers computed from the same manifest.
    """
    text = " ".join(str(stored.get("reproducibility_statement") or "").split())
    if not text:
        return []

    verified = computed.get("replay_verified_count", 0)
    not_attempted = computed.get("replay_not_attempted_count", 0)
    # FAILED belongs in the denominator (#414/H1): while the statement
    # generator dropped it from both counts, this check compared against the
    # same wrong arithmetic — both sides moved together, and "3 of 3 VERIFIED"
    # sat beside three FAILED stamps unchallenged.
    failed = computed.get("replay_failed_count", 0)
    total = verified + not_attempted + failed
    problems = []

    denials = ("no replay has yet been executed", "no replay has been executed",
               "no replay was ever run", "replay has not been")
    low = text.lower()
    if verified and any(d in low for d in denials):
        problems.append(
            f"reproducibility_statement says no replay has run, but {verified} replay "
            "specification(s) are VERIFIED in this same manifest"
        )

    for claimed_v, claimed_t in re.findall(r"(\d+)\s+of\s+(\d+)\s+recorded replay", text):
        if (int(claimed_v), int(claimed_t)) != (verified, total):
            problems.append(
                f"reproducibility_statement claims {claimed_v} of {claimed_t} replay "
                f"specifications verified; computed is {verified} of {total}"
            )
    if failed and "FAILED" not in text:
        problems.append(
            f"{failed} replay specification(s) are FAILED in this manifest but the "
            "reproducibility_statement does not say so"
        )
    return problems


# Lines that deliberately QUOTE a superseded claim, so a checker must not fire on them.
# This document now explains what it used to get wrong — "it used to say X", "*(Superseded
# …)*" — and a naive scan would flag that explanation as the very error it describes.
# Preserving the history is the point; making it un-checkable would be the cost of not
# handling this.
_HISTORICAL_MARKERS = (
    "superseded", "used to", "previously", "no longer", "corrected 20", "it did not",
    "that was wrong", "asserted", "at the time", "was rated", "which is why",
)

# Narrative documents that restate values the manifests compute. Each is checked against
# the union of both manifests, since these documents describe the campaign, not a round.
_NARRATIVE_DOCS = (
    REPO_ROOT / "docs" / "PROVENANCE_MANIFEST.md",
)


def _scannable_lines(text: str) -> tuple[list[tuple[str, str]], list[str]]:
    """((raw, scannable) per line, structure problems): fences and strikes blanked (#345).

    Fenced code blocks are transcripts, not claims — real verifier output pasted
    into one legitimately contains count-shaped text ("25/25 replay
    specifications verified"), and flagging it would leave no compliant way to
    quote a tool. Strikethrough is this repo's explicit superseded-text marker
    and is used across LINES as well as inline: MANUSCRIPT_REVISIONS strikes
    whole superseded paragraphs.

    Design constraints, each learned from a real failure mode:

    - Span state is computed HERE, for the whole document, independent of the
      per-line historical-marker skip in the caller. The first draft updated
      strike state inside the scan loop, after the marker skip — so a span whose
      CLOSING line contained a marker word (MANUSCRIPT_REVISIONS L514,
      "[CORRECTED 2026-07-27.]") never closed, the parity inverted, most of the
      remaining document was silently unscanned (the exact line count depends on
      that draft's state machine), and the first count after it was falsely
      flagged.
    - An UNBALANCED FENCE is a loud structure problem (#359): one stray prose
      ``` would otherwise turn the rest of the document into an unscanned
      "transcript" — the same silent-unscan class as above, reintroduced in
      the other half. Fences may be blockquoted (`> ```` — the shape
      PROVENANCE_MANIFEST.md actually uses to quote tools), backtick or tilde,
      and close per GFM (same character, at least the opener's length, no
      trailing text) — see the fence_re note below. #364's residuals (a), (b)
      and (d) are FIXED: markers indented 4+ after container markers are
      literal code and do not toggle; a fence closes at the end of its
      containing blockquote (and an EOF inside a blockquoted fence is not an
      unbalanced-fence problem); a backtick opener whose info string contains
      a backtick is a paragraph. ONE accepted limitation remains, verified
      and recorded in #364: a BALANCED pair of fence markers quoted inside a
      struck span still fences the text between (fence detection must precede
      strike pairing, so it cannot see strikes). That shape does not occur in
      the real documents today.
    - ``~~`` pairs may not cross a BLANK LINE (#361): GFM strikethrough is
      inline and cannot span paragraphs, so a marker whose partner sits beyond a
      paragraph break is literal text. Without this, one stray marker early in
      the document either swallows the paragraph after it or mis-pairs every
      later span. A final unpaired marker is literal for the same reason.
    - Struck ranges are blanked with SPACES, not deleted, so stripping cannot
      merge ADJACENT tokens across a span boundary into a match the rendered
      text never contained, nor split one the rendered text contains
      (#346/#360), and line numbering is preserved. Markers separated by a
      `|` never pair (#364c fixed): GFM parses each table cell's inline
      content independently, so blanking across a pipe manufactured a claim
      the rendered table never contains — such markers are literal now.
    - Markers inside fenced code do not participate in pairing.
    """
    raw_lines = text.splitlines()
    # GFM fence model (#359): introducers are runs of 3+ backticks OR 3+ tildes
    # (a `~~~` line is a FENCE, not one-and-a-half strikethrough markers — left
    # to `~~` pairing it corrupted span parity); a closer must use the same
    # character, be at least as long as its opener, and carry no trailing text
    # (openers may carry an info string, ```python; closers may not — which is
    # also what lets a ```` fence DOCUMENT a ``` example). The #364 GFM
    # departures — indentation, blockquote containment, backtick-in-info — are
    # fixed below; only the strike-quoted balanced pair remains accepted (see
    # the docstring).
    fence_re = re.compile(r"(`{3,}|~{3,})")

    def _strip_blockquotes(line: str) -> tuple[int, int, str]:
        """(blockquote depth, indent after containers, remaining head).

        GFM allows up to 3 leading spaces before each `>` and consumes one
        space after it; indentation is measured AFTER the container markers,
        which is what makes #364(a)'s rule work inside blockquotes too.
        """
        rest, depth = line, 0
        while True:
            stripped = rest.lstrip(" ")
            if stripped.startswith(">") and len(rest) - len(stripped) <= 3:
                depth += 1
                rest = stripped[1:]
                if rest.startswith(" "):
                    rest = rest[1:]
                continue
            break
        indent = len(rest) - len(rest.lstrip(" "))
        return depth, indent, rest.lstrip(" ")

    in_fence: str | None = None  # the opener's marker run, e.g. "```" or "~~~~"
    fence_opened_at = 0
    fence_bq_depth = 0  # blockquote depth the opener sat at (#364b)
    fenced: list[bool] = []
    for idx, line in enumerate(raw_lines, start=1):
        bq_depth, indent, head = _strip_blockquotes(line)
        m = fence_re.match(head)
        # #364(a): CommonMark treats a marker indented 4+ (after container
        # markers) as literal code, not a fence. #364(d): a BACKTICK opener
        # whose info string contains a backtick is a paragraph, not a fence
        # (tilde info strings may contain backticks).
        marker: str | None = None
        marker_end = 0
        if m is not None and indent <= 3:
            run = m.group(1)
            if not (run[0] == "`" and "`" in head[m.end():]):
                marker = run
                marker_end = m.end()
        if in_fence is not None and bq_depth < fence_bq_depth:
            # #364(b): GFM closes a fence at the end of its containing
            # blockquote. This line sits outside the opener's blockquote, so
            # the fence is already closed — process the line as normal prose
            # (it may itself open a new fence, handled below).
            in_fence = None
        if in_fence is None:
            if marker is not None:
                in_fence = marker
                fence_opened_at = idx
                fence_bq_depth = bq_depth
                fenced.append(True)  # the fence-marker line itself is not prose
            else:
                fenced.append(False)
        else:
            closes = (
                marker is not None
                and marker[0] == in_fence[0]
                and len(marker) >= len(in_fence)
                and not head[marker_end:].strip()
                # Depth EQUALITY, not >= (#422/H): a marker at DEEPER blockquote
                # depth ('> > ```' inside a '> ```' fence) is fence CONTENT in
                # GFM — accepting it as a closer re-opened on the real closer
                # and silently unscanned the tail. Shallower lines already
                # close via the depth-drop reset above.
                and bq_depth == fence_bq_depth
            )
            if closes:
                in_fence = None
            fenced.append(True)

    problems: list[str] = []
    # A fence still open at EOF inside a blockquote closes with its blockquote
    # (#364b) — only a top-level unclosed fence is a structure problem.
    if in_fence is not None and fence_bq_depth == 0:
        problems.append(
            f"unbalanced code fence opened at line {fence_opened_at}: everything after "
            "it is being treated as an unscanned transcript (#359) — close the fence, "
            f"or reword the stray {in_fence} line"
        )

    # Flanking approximation (#422/M): a marker may OPEN a span only if
    # followed by non-whitespace, and CLOSE one only if preceded by
    # non-whitespace — GFM's delimiter-run flanking, reduced to the property
    # that matters here. Without it, rejecting a candidate pair (crossed pipe,
    # blank line) advanced parity onto the rejected CLOSER-shaped marker,
    # which then "opened" a span to the NEXT opener and blanked the live text
    # between two real spans ("| ~~x | y~~ 15 of 15 live ~~struck~~ |" blanked
    # the live claim).
    positions: list[tuple[int, int, bool, bool]] = []
    for i, line in enumerate(raw_lines):
        if not fenced[i]:
            for m in re.finditer("~~", line):
                after = line[m.end():m.end() + 1]
                before = line[m.start() - 1:m.start()] if m.start() else ""
                can_open = bool(after.strip())
                can_close = bool(before.strip())
                positions.append((i, m.start(), can_open, can_close))

    pairs: list[tuple[tuple[int, int], tuple[int, int]]] = []
    i = 0
    while i + 1 < len(positions):
        li, ci, opens, _ = positions[i]
        if not opens:
            i += 1  # closer-shaped or bare marker: literal, cannot open (#422/M)
            continue
        lj, cj, _, closes_span = positions[i + 1]
        if not closes_span:
            i += 1  # its partner cannot close: this opener is literal too
            continue
        if any(not raw_lines[k].strip() for k in range(li, lj + 1)):
            i += 1  # partner sits beyond a paragraph break: this marker is literal
            continue
        # #364(c)/#346(a): GFM parses each table CELL's inline content
        # independently, so markers separated by a `|` never pair — blanking
        # across the pipe manufactured "| 24 of 24 ~~foo | bar~~ replays |"
        # into a claim the rendered table never contains. A `|` between the
        # markers (same line, or any line of a multi-line candidate span)
        # makes this marker literal. Strikes spanning table ROWS cannot exist
        # in GFM either, so the multi-line case is equally correct.
        if li == lj:
            crossed = "|" in raw_lines[li][ci + 2:cj]
        else:
            crossed = (
                "|" in raw_lines[li][ci + 2:]
                or "|" in raw_lines[lj][:cj]
                or any("|" in raw_lines[k] for k in range(li + 1, lj))
            )
        if crossed:
            i += 1
            continue
        pairs.append(((li, ci), (lj, cj)))
        i += 2

    chars = [list(line) for line in raw_lines]
    for (li, ci), (lj, cj) in pairs:
        for k in range(li, lj + 1):
            start = ci if k == li else 0
            stop = cj + 2 if k == lj else len(chars[k])
            for c in range(start, stop):
                chars[k][c] = " "

    lines = [
        (raw, "" if fenced[i] else "".join(chars[i]))
        for i, raw in enumerate(raw_lines)
    ]
    return lines, problems


def check_narrative_doc(path: Path, computed_union: dict) -> list[str]:
    """Catch a hand-maintained document restating a value the manifests compute.

    gap:provenance_doc_stale is this failure twice over: on 2026-07-28 this document
    still listed both `*_unverified_replay` gaps as open and MAJOR (CLOSED and MINOR),
    still asserted "No replay has been executed and compared" against 24 of 24 VERIFIED,
    and still described two acknowledged UNFROZEN_BOUNDARY_OUTPUT errors that no longer
    existed. Correcting those instances does not stop the next one; this does.

    Same design constraint as check_statement_consistency: prose is not diffable and this
    does not pretend otherwise. It checks the specific forms this document is prone to —
    a replay denial, an "N of M" replay count, and a gap severity asserted in a table —
    and skips any line that is explicitly narrating superseded history.

    TWO KINDS OF FACT, TWO KINDS OF CHECK (#331). Gap severities are computed
    deterministically from tracked sources (``provenance/gaps/``), so a doc may be
    checked for AGREEMENT with them — same verdict on any checkout. Replay
    verification is LOCAL MACHINE STATE, so until #331 the count check here was
    machine-dependent: a doc quoting a true count failed on any clone that had not
    run the same replays, the exact defect #211 removed from audit-closed-gaps.
    Count claims (and denials, which are count claims with N=0) now follow the same
    shared dating rule as the audit — dated or quoted, never bare — from
    ``microgrowagents.provenance.count_claims``.
    """
    if not path.exists():
        return []

    severities = computed_union["gap_severity"]
    lines, structure = _scannable_lines(path.read_text())
    problems: list[str] = [f"{path.name}: {p}" for p in structure]

    for n, (raw, scannable) in enumerate(lines, start=1):
        low = raw.lower()
        if any(m in low for m in _HISTORICAL_MARKERS):
            continue

        # A replay denial is a count claim with N=0 (it is what this document falsely
        # asserted on 2026-07-28) and follows the same rule as counts: dated or
        # quoted, never bare (#341) — never compared against the local count, which
        # would make the verdict vary by checkout.
        for phrase in undated_replay_denials(scannable):
            problems.append(
                f"{path.name}:{n} makes an undated replay denial ('{phrase}'); replay "
                "verification is machine-local state (#331) — date it ('as of "
                "YYYY-MM-DD'), quote it as history, or drop it; "
                "`just verify-provenance-replay` reports the live state"
            )

        for claim in undated_replay_counts(scannable):
            problems.append(
                f"{path.name}:{n} makes an undated replay-count claim ({claim}); "
                "replay verification is machine-local state (#211/#331) — date it "
                "('as of YYYY-MM-DD'), quote it as history, or point at "
                "`just verify-provenance-replay`"
            )

        # Table rows of the form: | `gap:some_id` | MAJOR | ... — scannable, not raw,
        # so a struck-through row is superseded for severities exactly as for counts.
        m = re.search(r"\|\s*`(gap:[a-z0-9_]+)`\s*\|\s*(BLOCKING|MAJOR|MINOR)\s*\|", scannable)
        if m:
            gid, claimed = m.group(1), m.group(2)
            actual = severities.get(gid)
            if actual and actual != claimed:
                problems.append(
                    f"{path.name}:{n} rates {gid} as {claimed}; the manifests say {actual}"
                )
    return problems


def verify(path: Path, show_plan: bool) -> bool:
    manifest = load_manifest(path)
    manifest_report = report(manifest, REPO_ROOT)

    print("=" * 78)
    print(manifest_report.render())

    drift = check_summary_drift(manifest)
    for problem in drift:
        print(f"    [ERROR] SUMMARY_DRIFT: {problem}")

    silent_errors = [i for i in manifest_report.errors if not i.acknowledged]
    acknowledged = [i for i in manifest_report.errors if i.acknowledged]
    missing = [c for c in manifest_report.checksums if c.status == "MISSING"]
    mismatched = [c for c in manifest_report.checksums if c.status == "MISMATCH"]

    if acknowledged:
        print(
            f"\n  {len(acknowledged)} integrity error(s) are acknowledged by declared gaps "
            "— tolerated, but they bound what this record can prove."
        )
    # A missing checksummed artifact used to print a WARNING and then be left OUT of the
    # pass/fail decision below, so a vanished ARCHIVAL file still produced RESULT: PASS and
    # exit 0 (#111). It now fails — but only when something was actually LOST.
    #
    # The distinction matters and is not pedantry: `outputs/` is gitignored, so a fresh
    # clone or any CI checkout is missing all 67 entities recorded under it. Failing there
    # would make the check meaningless in exactly the place it runs unattended, which is
    # how #109's figure gate became decorative. `classify_missing` separates the two by
    # asking whether SIBLINGS survived.
    verdict = classify_missing(manifest_report.checksums)
    for entry in missing:
        severity = "ERROR" if entry.entity_id in verdict.lost else "WARNING"
        print(f"    [{severity}] MISSING_FILE {entry.entity_id}: {entry.path}")
    if verdict.lost:
        print(
            f"\n  {len(verdict.lost)} checksummed artifact(s) are ABSENT while their "
            "siblings are present — that is loss, not an unbuilt workspace."
        )
    for root in verdict.unbuilt_roots:
        print(
            f"    [INFO] every checksummed entity this manifest expects under '{root}/' is "
            "absent — treating it as never built rather than lost; none of them is verified."
        )
    # A file a deposit copy marks NOT_RELEASED that the reader has regenerated (#1794): a
    # match is worth saying, a difference is a warning, and neither enters the decision.
    for note in regenerated_notes(manifest, manifest_report.checksums):
        print(f"    {note}")

    if show_plan:
        print("\n  replay plan (deterministic closure, in dependency order):")
        for index, step in enumerate(build_replay_plan(manifest), start=1):
            seeds = (
                " [seeds: " + ", ".join(f"{n}={v}" for n, v in step.random_seeds) + "]"
                if step.random_seeds
                else ""
            )
            print(f"    {index:>2}. {step.command}{seeds}")
            print(f"        ({step.determinism}, compare via {step.comparison_method})")

    ok = not (silent_errors or mismatched or drift or verdict.lost)
    print(f"\n  RESULT: {'PASS' if ok else 'FAIL'} — {path.name}")
    return ok


def check_activity_references_across(paths: list[Path]) -> bool:
    """Resolve every activity's used/generated references against ALL manifests.

    Added 2026-07-29 after this exact defect cost a replay. A newly-registered activity
    named ``ent:r2_48well_validation`` in its ``used`` list; the real id is
    ``ent:r2_48well_validation_table``. Nothing complained. The consequence was silent
    and specific: the dangling input dropped the activity out of the DETERMINISTIC
    CLOSURE, so the replay harness never ran it, and the manifest reported "18 in
    deterministic closure (95% of replayable)" — a true statement that looked like a
    rounding artifact rather than a broken reference.

    That is worse than a loud failure. Gap references have been checked since
    2026-07-28 for the same reason, but activity lineage was not, even though it is the
    lineage the replay plan is computed from.
    """
    print("\nActivity lineage references (resolved across all manifests)")
    entities: set[str] = set()
    activities: set[str] = set()
    # Each record keeps its own manifest's entity paths: the replay runner resolves an
    # exclusion's output in the activity's own manifest, so the verifier does too (#2223).
    records: list[tuple[str, str, dict, dict[str, object]]] = []
    for path in paths:
        doc = load_manifest(path)
        entities |= {e["entity_id"] for e in doc.get("entities", [])}
        own_paths = {e["entity_id"]: e.get("path") for e in doc.get("entities", [])}
        activities |= {a["activity_id"] for a in doc.get("activities", [])}
        for act in doc.get("activities", []):
            records.append((path.name, act.get("activity_id", "<unnamed>"), act, own_paths))

    problems: list[str] = []
    checked = 0
    for name, aid, act, own_paths in records:
        for slot in ("used", "generated"):
            for ref in act.get(slot) or []:
                checked += 1
                pool = entities if ref.startswith("ent:") else activities
                if ref not in pool:
                    problems.append(f"{name}: {aid}.{slot} -> {ref} resolves to nothing")
        spec = act.get("replay") or {}
        for ref in spec.get("expected_outputs") or []:
            checked += 1
            if ref not in entities:
                problems.append(
                    f"{name}: {aid}.replay.expected_outputs -> {ref} resolves to nothing"
                )
        # #2198: an exclusion loosens one output's comparison. The runner refuses a
        # malformed one before its command runs; the same validator rejects it here
        # (#2223). A bound source file must resolve here exactly as the digest resolves
        # it (#2211), or its digest cannot be recomputed and every receipt that binds it
        # would read as unverifiable rather than as a broken declaration.
        checked += len(spec.get("key_exclusions") or [])
        for problem in key_exclusion_problems(spec, own_paths):
            problems.append(f"{name}: {aid}.replay.key_exclusions -> {problem}")
        for source in spec.get("bound_source_files") or []:
            checked += 1
            if bound_sources_sha256([source], REPO_ROOT) is None:
                problems.append(
                    f"{name}: {aid}.replay.bound_source_files -> {source} is not a file in this checkout"
                )
    for p in problems:
        print(f"  DANGLING  {p}")
    if problems:
        return False
    if not checked:
        print("  NOTHING CHECKED — no activity declares lineage. That is not a pass.")
        return False
    print(f"  OK — all {checked} lineage references across {len(records)} activities resolve.")
    return True


def check_gap_references_across(paths: list[Path]) -> bool:
    """Resolve every gap's affected_* references against ALL manifests at once.

    Gaps are shared across round manifests, so a round-2 gap may legitimately name a
    round-1 entity. From inside a single manifest that is indistinguishable from a
    typo, which is why the per-manifest check only warns. Here we have every id, so an
    unresolved reference IS an error.

    This exists because nothing validated gap references at all until 2026-07-28. Two
    OPEN gaps had been citing ``ent:r2_nd_within_plate`` and ``act:r2_three_way_pareto``
    — neither of which has ever existed — and passed every gate the project had. A gap
    pointing at nothing still reads as precise, which is the failure worth catching.
    """
    import yaml

    # Auto-include sibling round manifests (#86): this check is documented as
    # runnable on a single manifest, but a lone round-2 call used to report
    # every legitimate cross-round reference as a ghost — the sibling holding
    # the referenced ids sat unread in the same directory. Expanding to the
    # siblings makes the single-manifest invocation resolve exactly what the
    # full invocation resolves; a genuinely dangling ref still fails.
    expanded: list[Path] = list(paths)
    for path in paths:
        if path.exists():
            for sibling in sorted(path.parent.glob("round*_manifest.yaml")):
                if sibling not in expanded:
                    expanded.append(sibling)

    docs = {}
    for path in expanded:
        if path.exists():
            docs[path] = yaml.safe_load(path.read_text())
    if not docs:
        return True

    known: set[str] = set()
    for doc in docs.values():
        known |= {e["entity_id"] for e in doc.get("entities") or []}
        known |= {a["activity_id"] for a in doc.get("activities") or []}

    bad: list[str] = []
    seen: set[tuple[str, str]] = set()
    for doc in docs.values():
        for gap in doc.get("gaps") or []:
            gid = gap["gap_id"]
            for slot in ("affected_entities", "affected_activities"):
                for ref in gap.get(slot) or []:
                    if ref in known or (gid, ref) in seen:
                        continue
                    seen.add((gid, ref))
                    bad.append(f"  {gid}: {slot} -> {ref!r} exists in NO manifest")

    print("\nGap references (resolved across all manifests)")
    if bad:
        print("\n".join(bad))
        print(f"  {len(bad)} unresolved. A gap that cites a nonexistent id still reads")
        print("  as precise — that is why this check exists.")
        return False
    total = sum(len(d.get("gaps") or []) for d in docs.values())
    print(f"  OK — every affected_* reference across {total} gap records resolves.")
    return True


def check_wavelength_evidence_across(paths: list[Path]) -> bool:
    """Every declared wavelength must say how it is known.

    A bare `wavelength_nm: 600.0` reads as an observation. For several of this project's
    wavelengths it is not one — round 1's workbook is a hand-assembled Excel file with
    no instrument metadata in any XML part. It gives both wavelengths only as column
    labels and records no instrument setting for either, so each rests on an inference
    or on a participant's statement, as its evidence class in the registry says (#2167,
    #2184). Leaving them indistinguishable from the Biolog's
    instrument-written 740 nm is the defect gap:od600_is_a_placeholder_name records.

    LinkML cannot express "required only when wavelength_nm is present", so the
    conditional is enforced here. The converse is checked too: an evidence class on a
    modality that claims NO wavelength would imply we know the readout was optical and
    merely lost the number, which is a different and equally false statement.
    """
    print("\nWavelength attribution (evidence class per declared wavelength)")
    problems: list[str] = []
    checked = 0
    for path in paths:
        doc = load_manifest(path)
        for mod in doc.get("measurement_modalities", []):
            mid = mod.get("modality_id", "<unnamed>")
            wl = mod.get("wavelength_nm")
            ev = mod.get("wavelength_evidence")
            if wl is not None:
                checked += 1
                if not ev:
                    problems.append(
                        f"{mid} declares {wl} nm with no wavelength_evidence — it will "
                        f"read as an instrument record"
                    )
                elif not ev.get("evidence_class"):
                    problems.append(f"{mid} has wavelength_evidence with no evidence_class")
                elif not (ev.get("basis") or "").strip():
                    problems.append(
                        f"{mid} declares {ev['evidence_class']} with no basis — an "
                        f"unargued claim about how we know something"
                    )
                elif (
                    ev["evidence_class"] == "ATTESTED_BY_PARTICIPANT"
                    and not ev.get("attributed_by")
                ):
                    problems.append(
                        f"{mid} is ATTESTED_BY_PARTICIPANT with no attributed_by — an "
                        f"anonymous attestation is not evidence of anything"
                    )
            elif ev:
                problems.append(
                    f"{mid} carries wavelength_evidence but declares no wavelength"
                )
    # Report problems BEFORE the vacuity check. A modality carrying evidence for a
    # wavelength it does not declare contributes nothing to `checked`, so an early
    # "NOTHING CHECKED" return would swallow the very finding this gate exists for.
    for p in problems:
        print(f"  PROBLEM  {p}")
    if problems:
        return False
    if not checked:
        print("  NOTHING CHECKED — no modality declares a wavelength. That is not a pass.")
        return False
    print(f"  OK — all {checked} declared wavelengths carry an evidence class and a basis.")
    return True


def check_predecessor_pins_across(paths: list[Path]) -> bool:
    """Every predecessor hash must RESOLVE to the manifest it names.

    A pin is a claim: "round 2 descends from exactly this round-1 manifest". Until
    2026-07-31 the builder recorded it while assembling round 2, and then mutated round 1
    in a later assembly step (the since-retired shared-gap reconciliation), so the pin
    described an intermediate state that was never written to disk. Recomputing round 1's
    canonical hash from the file did not reproduce the recorded value.

    Nothing caught it because the checks around it confirmed the FIELD was present and
    well-formed. A hash nobody recomputes is decoration — it looks like cryptographic
    provenance and carries none.
    """
    print("\nPredecessor pins (each recorded hash recomputed from the manifest it names)")
    by_id: dict[str, dict] = {}
    for path in paths:
        if path.exists():
            m = load_manifest(path)
            by_id[m["manifest_id"]] = m

    checked = 0
    problems: list[str] = []
    for path in paths:
        if not path.exists():
            continue
        manifest = load_manifest(path)
        for entry in manifest.get("derived_from_manifests") or []:
            target = by_id.get(entry.get("manifest_id"))
            if target is None:
                problems.append(
                    f"{path.name}: pins {entry.get('manifest_id')}, which is not among the "
                    "manifests being verified — cannot confirm the hash resolves"
                )
                continue
            actual = canonical_manifest_sha256(target)
            checked += 1
            if entry.get("sha256") != actual:
                problems.append(
                    f"{path.name}: predecessor pin for {entry['manifest_id']} is "
                    f"{str(entry.get('sha256'))[:16]}… but that manifest hashes to "
                    f"{actual[:16]}…. The pin identifies no manifest that exists."
                )

    if not checked and not problems:
        print("  NOTHING CHECKED — no predecessor pins found. That is not a pass.")
        return False
    if problems:
        for problem in problems:
            print(f"  {problem}")
        print("  A predecessor pin must be taken AFTER every mutation of the manifest it")
        print("  names. See _repin_predecessor in scripts/build_provenance_manifest.py.")
        return False
    print(f"  OK — all {checked} predecessor pin(s) recompute to the manifest they name.")
    return True


#: Markers that make a contradiction a QUOTATION of the past rather than an assertion.
#: Shared in spirit with retired_phrasings; kept local so this script stays importable
#: without the analysis package.
_HISTORY_MARKERS = (
    "CORRECTED", "corrected", "SUPERSEDED", "superseded", "RETRACTED", "retracted",
    "previously", "used to", "until 20", "was wrong", "no longer", "NARROWED",
    "reclassified", "Reclassified", "this said", "this read", "contradicted this",
    "not determinism", "AS RAISED", "AS ORIGINALLY",
)

_ASSERTS_DETERMINISM = re.compile(r"\bdeterministic\b", re.IGNORECASE)
_DESCRIBES_STOCHASTIC = re.compile(r"seeded|monte[- ]carlo|stochastic|default_rng", re.IGNORECASE)
#: "genuine 600 nm", "true 600 nm" — an assertion that a wavelength was OBSERVED.
_ASSERTS_OBSERVED_NM = re.compile(
    r"(genuine|true|verified|actual|confirmed|real)\s+(?:OD600\s+at\s+)?(\d{3})\s*nm"
    r"|round[- ]1,\s+(true|genuine)\s+(\d{3})\s*nm",
    re.IGNORECASE,
)


#: One declaration of a round-1 modality: (wavelength, quantity, evidence class).
_Round1Declaration = tuple[int, "str | None", "str | None"]


def _round1_declarations_in(manifest: Mapping[str, Any]) -> list[_Round1Declaration]:
    """The round-1 modalities one manifest declares."""
    declared: list[_Round1Declaration] = []
    for record in manifest.get("measurement_modalities") or []:
        if record.get("wavelength_nm") is None:
            continue
        if not any(str(context).startswith("round1") for context in record.get("contexts") or []):
            continue
        evidence = record.get("wavelength_evidence") or {}
        declared.append(
            (int(round(record["wavelength_nm"])), record.get("quantity"), evidence.get("evidence_class"))
        )
    return declared


def _round1_declarations_in_registry() -> list[_Round1Declaration]:
    """The round-1 modalities the checkout's registry declares."""
    from microgrowagents.provenance.modality import load_registry

    declared: list[_Round1Declaration] = []
    for mod in load_registry().modalities():
        if mod.wavelength_nm is None:
            continue
        if not any(context.startswith("round1") for context in mod.contexts):
            continue
        evidence_class = mod.wavelength_evidence.evidence_class if mod.wavelength_evidence else None
        declared.append((int(round(mod.wavelength_nm)), mod.quantity, evidence_class))
    return declared


def _round1_wavelengths_beyond_inference(
    own: Sequence[_Round1Declaration] = (),
    others: Sequence[_Round1Declaration] = (),
    sources: dict[int, str] | None = None,
) -> set[int]:
    """Round-1 wavelengths recorded as more than an inference.

    Read from the declarations, not assumed: round 1's 660 nm became
    ATTESTED_BY_PARTICIPANT on 2026-12-11 (#2075) and its 600 nm on 2026-12-14 (#2234),
    and a gap saying so is true (#2108).

    Decided per wavelength, by the first source that declares it (#2243, #2248):
    the manifest's own records (`own`), then the other supplied manifests' (`others`),
    then the checkout's registry. So a manifest is held to what it declares, one
    manifest's attestation does not excuse another's prose, and declaring one of round
    1's modalities does not switch the registry off for the other. Within a source,
    copies of one measurement's record that disagree are not support: a wavelength and
    quantity that any record declares inferred does not count.

    The result is wavelengths only. Which measurement an assertion is about is not
    read from the prose: that failed true statements (#2247). A gap states it as a
    field instead, checked by `check_wavelength_claims_across` (#2242).
    `sources`, when given, receives the source used for each wavelength.
    """
    registry = _round1_declarations_in_registry()
    ranked = (("its own records", own), ("the other supplied manifests", others),
              ("the checkout's registry", registry))
    supported: set[int] = set()
    for wavelength in sorted({w for _, declared in ranked for w, _, _ in declared}):
        name, declared = next((n, d) for n, d in ranked if any(w == wavelength for w, _, _ in d))
        if sources is not None:
            sources[wavelength] = name
        by_quantity: dict[str | None, set[str | None]] = {}
        for w, quantity, evidence_class in declared:
            if w == wavelength:
                by_quantity.setdefault(quantity, set()).add(evidence_class)
        if any(not classes & {None, "INFERRED_NOT_OBSERVED"} for classes in by_quantity.values()):
            supported.add(wavelength)
    return supported


#: What a modality record says of its wavelength: (wavelength, evidence class).
_ModalityRecord = tuple["float | None", "str | None"]


def _modality_records_in(manifest: Mapping[str, Any]) -> dict[str, set[_ModalityRecord]]:
    """Each modality a manifest declares, by id, with every distinct record it gives it."""
    records: dict[str, set[_ModalityRecord]] = {}
    for record in manifest.get("measurement_modalities") or []:
        if not isinstance(record, Mapping) or not isinstance(record.get("modality_id"), str):
            continue
        evidence = record.get("wavelength_evidence")
        evidence_class = evidence.get("evidence_class") if isinstance(evidence, Mapping) else None
        wavelength = record.get("wavelength_nm")
        records.setdefault(record["modality_id"], set()).add(
            (
                float(wavelength) if _is_number(wavelength) else None,
                evidence_class if isinstance(evidence_class, str) else None,
            )
        )
    return records


def _is_number(value: object) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _every_round_supplied(paths: Sequence[Path]) -> bool:
    """True for the default run, which verifies every built round together."""
    return [Path(path).resolve() for path in paths] == [path.resolve() for path in DEFAULT_MANIFESTS]


def check_wavelength_claims_across(paths: list[Path], every_round_supplied: bool = False) -> bool:
    """Every wavelength claim a gap states as fields must equal the modality's record.

    A gap's prose can say how a wavelength is known in any words, and the prose check
    exempts a whole record that carries a history marker. So a gap may state the claim
    in `wavelength_claims`: the modality, its wavelength and its evidence class. Each is
    compared here with the modality's record, whatever the prose says, for open and
    closed gaps alike (#2242). When the registry changes a class, the records that
    state the old one fail until they are brought up to date.

    The record is found in the manifest's own modality records, then the other supplied
    manifests'. A source that declares the modality in more than one way supports no
    claim. A malformed claim is a reported problem (#2257).

    The checkout's registry is not consulted (#2258): a manifest is held to the records
    it is verified with, so a frozen manifest verified alone cannot fail because the
    registry moved after it was made. A claim whose modality no supplied manifest
    declares is counted and named as not checked. The tracked gap records are compared
    with the registry by tests/test_gap_wavelength_claims_2242.py, which also catches a
    modality id that does not exist.

    With `every_round_supplied`, as in the default run, a claim that cannot be checked is
    a problem: every round is there, so the modality is misspelt or belongs to a round
    with no built manifest (#2259).

    Not checked: that the prose agrees with the fields. A record whose fields are right
    and whose sentence gives a wavelength to the wrong measurement still passes; reading
    that from free text failed true statements (#2247).
    """
    print("\nWavelength claims (a gap's stated claims against the modality records)")
    manifests = {path: load_manifest(path) for path in paths if path.exists()}
    declared = {path: _modality_records_in(manifest) for path, manifest in manifests.items()}
    problems: list[str] = []
    checked = 0
    sources: dict[str, int] = {}
    unchecked: dict[str, int] = {}
    for path, manifest in manifests.items():
        for gap in manifest.get("gaps") or []:
            claims = gap.get("wavelength_claims")
            if claims is None:
                continue
            where = f"{path.name}: {gap.get('gap_id')}"
            if not isinstance(claims, list):
                checked += 1
                problems.append(f"{where}: wavelength_claims is not a list of claims: {claims!r}")
                continue
            for claim in claims:
                checked += 1
                # The verifier does not validate against the schema first, so a
                # malformed claim is reported here, not raised (#2257).
                if not isinstance(claim, Mapping):
                    problems.append(f"{where} has a wavelength claim that is not a mapping: {claim!r}")
                    continue
                modality_id = claim.get("modality")
                wavelength, evidence_class = claim.get("wavelength_nm"), claim.get("evidence_class")
                if (
                    not isinstance(modality_id, str) or not modality_id
                    or not _is_number(wavelength)
                    or not isinstance(evidence_class, str) or not evidence_class
                ):
                    problems.append(
                        f"{where} has a wavelength claim without a modality id, a numeric "
                        f"wavelength or an evidence class: {dict(claim)!r}"
                    )
                    continue
                elsewhere: set[_ModalityRecord] = set()
                for other, records in declared.items():
                    if other != path:
                        elsewhere |= records.get(modality_id, set())
                if modality_id in declared[path]:
                    found, source = declared[path][modality_id], "its own records"
                elif elsewhere:
                    found, source = elsewhere, "the other supplied manifests"
                else:
                    checked -= 1
                    unchecked[modality_id] = unchecked.get(modality_id, 0) + 1
                    continue
                if len(found) > 1:
                    problems.append(
                        f"{where} claims {modality_id}, which {source} declare in more "
                        "than one way"
                    )
                    continue
                sources[source] = sources.get(source, 0) + 1
                recorded_nm, recorded_class = next(iter(found))
                if recorded_nm is None or float(recorded_nm) != float(wavelength):
                    problems.append(
                        f"{where} claims {wavelength} nm for {modality_id}, but {source} "
                        f"give {recorded_nm} nm"
                    )
                if recorded_class != evidence_class:
                    problems.append(
                        f"{where} claims {modality_id}'s wavelength is {evidence_class}, but "
                        f"{source} give {recorded_class}"
                    )
    not_checked = ""
    if unchecked:
        not_checked = (
            f"  {sum(unchecked.values())} claim(s) not checked: no supplied manifest declares "
            f"{', '.join(sorted(unchecked))}. Verify together with the manifest that does."
        )
    if unchecked and every_round_supplied:
        problems.append(
            f"{sum(unchecked.values())} claim(s) name a modality that no built manifest declares "
            f"({', '.join(sorted(unchecked))}): misspelt, or of a round with no built manifest"
        )
        not_checked = ""
    if problems:
        for problem in problems:
            print(f"  {problem}")
        print(f"  {len(problems)} wavelength claim problem(s). Correct the claim, or the record it is about.")
        if not_checked:
            print(not_checked)
        return False
    if not checked:
        print(not_checked or "  OK — no gap declares a wavelength claim.")
        return True
    read_from = "; ".join(f"{count} from {source}" for source, count in sorted(sources.items()))
    print(f"  OK — {checked} claim(s) agree with the modality records ({read_from}).")
    if not_checked:
        print(not_checked)
    return True


def check_record_self_consistency(paths: list[Path]) -> bool:
    """Catch a record whose PROSE contradicts the structured fields beside it.

    The numeric gate (`pinned_figures`) covers figures that drift from their source. This
    covers the other half an audit found: text that disagrees with its own declared field,
    where no number is wrong.

    Both rules come from defects that were live:

    - `act:r2_metric_sensitivity` was reclassified SEEDED_STOCHASTIC while its description
      still opened "Deterministic despite containing Monte-Carlo work", and
      `act:r2_nd_within_plate` stayed DETERMINISTIC while describing a seeded
      `scipy.stats.dunnett`. A reader takes the sentence, not the enum.
    - The od600-placeholder gap called round-1 growth "genuine OD600 at 600 nm" and "round
      1, true 600 nm" while the registry classes that wavelength INFERRED_NOT_OBSERVED —
      and while the same gap said it could not be settled without the bench.

    ROUND-AWARE on wavelengths, deliberately. Round 2's 600 nm is ATTESTED_BY_PARTICIPANT,
    which is weaker than an instrument record but is not an inference. Within round 1 the
    rule asks the declarations: since #2075 the 660 nm is ATTESTED_BY_PARTICIPANT, and since
    #2234 the 600 nm is too (it was INFERRED_NOT_OBSERVED until then, #2108). A rule keyed
    on the number alone would flag the wrong one; a round-1 wavelength the declarations do
    not record, or record as an inference, is still flagged.

    The declarations are read per wavelength from the manifest's own modality records,
    then the other supplied manifests', then the checkout's registry (#2243, #2248).
    The number alone is checked here: which measurement a sentence is about is not
    read from prose (#2247); a gap states it in `wavelength_claims`, which
    `check_wavelength_claims_across` checks (#2242). Which words count as an assertion
    is unchanged: "genuine" passes for an attested wavelength as "confirmed" does
    (#2236, open). Telling them apart from prose failed true statements (#2256).
    """
    print("\nRecord self-consistency (prose against the fields beside it)")
    problems: list[str] = []
    checked = 0
    manifests = {path: load_manifest(path) for path in paths if path.exists()}
    declared = {path: _round1_declarations_in(manifest) for path, manifest in manifests.items()}

    for path, manifest in manifests.items():
        others = [d for other, ds in declared.items() if other != path for d in ds]
        sources: dict[int, str] = {}
        round1_supported = _round1_wavelengths_beyond_inference(declared[path], others, sources)
        print(
            f"  {path.name}: round-1 wavelengths read from "
            + ("; ".join(f"{nm} nm, {src}" for nm, src in sorted(sources.items())) or "no declaration")
            + "."
        )
        for activity in manifest.get("activities") or []:
            text = " ".join(str(activity.get("description") or "").split())
            if not text:
                continue
            checked += 1
            if any(marker in text for marker in _HISTORY_MARKERS):
                continue
            determinism = activity.get("determinism", "")
            if determinism != "DETERMINISTIC" and _ASSERTS_DETERMINISM.search(text):
                problems.append(
                    f"{path.name}: {activity['activity_id']} is {determinism} but its "
                    "description asserts it is deterministic"
                )
            if determinism == "DETERMINISTIC" and _DESCRIBES_STOCHASTIC.search(text):
                problems.append(
                    f"{path.name}: {activity['activity_id']} is DETERMINISTIC but its "
                    "description describes seeding or Monte-Carlo work — a seeded result "
                    "is SEEDED_STOCHASTIC, because the reproducibility comes from the seed"
                )

            # STRUCTURAL, and the rule that actually catches this. The description-only
            # version above missed the real case: act:r2_nd_within_plate was DETERMINISTIC
            # while its seeding lived in `parameters` and the replay note, not in the
            # description. Found by reintroducing the defect and watching the gate stay
            # silent — a check written from the shape of a bug rather than the bug itself.
            replay_spec = activity.get("replay") or {}
            if determinism == "DETERMINISTIC" and (replay_spec.get("random_seeds") or []):
                names = ", ".join(
                    str(seed.get("name")) for seed in replay_spec["random_seeds"]
                )
                problems.append(
                    f"{path.name}: {activity['activity_id']} is DETERMINISTIC but records "
                    f"random seed(s) ({names}). Recording a seed is the definition of "
                    "SEEDED_STOCHASTIC — nothing needs a seed to be deterministic"
                )

            # And the converse: a seeded class with no seed recorded is unreplayable. The
            # schema already errors on this; repeated here so the two halves fail together
            # rather than one silently passing.
            param_text = " ".join(
                str(p.get("value", "")) + " " + str(p.get("note", ""))
                for p in (activity.get("parameters") or [])
            )
            if (determinism == "DETERMINISTIC"
                    and _DESCRIBES_STOCHASTIC.search(param_text)
                    and not any(m in param_text for m in _HISTORY_MARKERS)):
                problems.append(
                    f"{path.name}: {activity['activity_id']} is DETERMINISTIC but a "
                    "recorded parameter describes seeding or simulation"
                )

        for gap in manifest.get("gaps") or []:
            blob = " ".join(
                str(gap.get(k) or "") for k in ("description", "consequence", "remediation")
            )
            blob = " ".join(blob.split())
            if not blob:
                continue
            checked += 1
            if any(marker in blob for marker in _HISTORY_MARKERS):
                continue
            if not re.search(r"round[- ]?1|r1_", blob, re.IGNORECASE):
                continue
            # Every assertion, not the first: a supported one must not hide an
            # unsupported one beside it (#2241).
            for match in _ASSERTS_OBSERVED_NM.finditer(blob):
                nm = int(match.group(2) or match.group(4))
                if nm not in round1_supported:
                    problems.append(
                        f"{path.name}: {gap['gap_id']} asserts a round-1 wavelength was "
                        f"observed ({match.group(0)!r}), but the registry records {nm} nm "
                        "for round 1 as INFERRED_NOT_OBSERVED or not at all"
                    )

    if not checked:
        print("  NOTHING CHECKED — no activity or gap prose found. That is not a pass.")
        return False
    if problems:
        for problem in problems:
            print(f"  {problem}")
        print(f"  {len(problems)} record(s) contradict their own fields. Fix the prose, or")
        print("  mark it as a quotation of the superseded text.")
        return False
    print(f"  OK — {checked} activity/gap record(s); none contradicts its own fields.")
    return True


def check_narrative_docs_across(paths: list[Path]) -> bool:
    """Run the narrative-doc check against facts computed from ALL manifests.

    These documents describe the campaign, not one round, so a per-manifest view of
    gap severities would miss shared gaps. Replay counts are deliberately NOT
    computed here any more (#331): they are machine-local, and the count check is
    now the dating rule, which needs nothing from the manifests.
    """
    import yaml

    severities: dict[str, str] = {}
    for path in paths:
        if not path.exists():
            continue
        doc = yaml.safe_load(path.read_text())
        for gap in doc.get("gaps") or []:
            sev = gap.get("severity")
            if sev:
                severities[gap["gap_id"]] = sev

    computed = {"gap_severity": severities}
    problems: list[str] = []
    checked: list[str] = []
    missing: list[str] = []
    for doc_path in _NARRATIVE_DOCS:
        if not doc_path.exists():
            # Not relative_to() — it RAISES for any path outside the repo, so a
            # relative or external entry in _NARRATIVE_DOCS would crash the checker
            # rather than report the missing file it exists to report.
            missing.append(os.path.relpath(doc_path, REPO_ROOT))
            continue
        checked.append(doc_path.name)
        problems += check_narrative_doc(doc_path, computed)

    print("\nNarrative documents (checked against computed manifest facts)")

    # A gate that reports success having checked nothing is the failure this whole
    # subsystem exists to prevent — and this one did exactly that: with the document
    # renamed it printed "OK —  agrees with the manifests" and returned True. A missing
    # document is not a passing document; it is an unanswered question.
    if missing:
        for m in missing:
            print(f"  MISSING  {m} — declared in _NARRATIVE_DOCS but not on disk")
        print("  Cannot verify a document that is not there. If it was renamed, update")
        print("  _NARRATIVE_DOCS; if it was deleted, remove it from that tuple. Refusing")
        print("  to report OK for a check that did not run.")
        return False

    if not checked:
        print("  NOTHING CHECKED — _NARRATIVE_DOCS is empty. That is not a pass.")
        return False

    if problems:
        for problem in problems:
            print(f"  {problem}")
        print(f"  {len(problems)} contradiction(s). These documents restate values the")
        print("  manifests compute; either correct them or stop restating.")
        return False

    print(f"  OK — {', '.join(checked)}: gap severities agree with the manifests, and "
          "every replay count/denial is dated or quoted (#331).")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "manifests",
        nargs="*",
        type=Path,
        default=list(DEFAULT_MANIFESTS),
        help="Manifest files to verify (default: both round manifests)",
    )
    parser.add_argument(
        "--replay-plan",
        action="store_true",
        help="Print the ordered replay plan for each manifest's deterministic closure",
    )
    args = parser.parse_args()

    results = [verify(path, args.replay_plan) for path in args.manifests]
    results.append(check_activity_references_across(args.manifests))
    results.append(check_gap_references_across(args.manifests))
    results.append(check_narrative_docs_across(args.manifests))
    results.append(check_wavelength_evidence_across(args.manifests))
    results.append(check_predecessor_pins_across(args.manifests))
    results.append(check_record_self_consistency(args.manifests))
    results.append(
        check_wavelength_claims_across(args.manifests, _every_round_supplied(args.manifests))
    )
    print("=" * 78)
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
