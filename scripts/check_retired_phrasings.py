"""Fail if a retired phrasing has come back in text this repository GENERATES.

Corrections in this project kept landing in prose while the same wording survived in report
builders and figure captions. Prose gets read in review; a rendered caption does not. One
retired phrasing reached a Figure 8 caption and was still there after the modality registry,
the plot axis labels and the surrounding prose had all been corrected.

Scans string literals only (see `retired_phrasings`), so comments and docstrings explaining
why a phrasing was retired are untouched — those are the record and must stay.

Usage::

    just check-phrasings              # scripts/ and src/, the default
    uv run python scripts/check_retired_phrasings.py --list
    uv run python scripts/check_retired_phrasings.py path/to/file.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.analysis.pinned_figures import (  # noqa: E402
    PINNED,
    baseline_drift,
    check_document as check_figures,
    figure_coverage_summary,
)
from microgrowagents.analysis.sha_anchors import (  # noqa: E402
    anchor_coverage_summary,
    check_document as check_sha_anchors,
    known_hashes,
    missing_artifacts as missing_pinned_artifacts,
    split_problems as split_anchor_problems,
    unexplained_anchors,
)
from microgrowagents.analysis.retired_phrasings import (  # noqa: E402
    RETIRED,
    scan_markdown,
    scan_paths,
)
from microgrowagents.provenance.gap_claims import (  # noqa: E402
    check_gap_claims,
    check_gap_status_claims,
    load_gap_store,
    load_open_gap_counts,
)
from microgrowagents.provenance.closure_claims import (  # noqa: E402
    check_closure_claims,
    load_closure_counts,
    load_pin_coverage,
)

#: Where generated text comes from.
DEFAULT_ROOTS = ("scripts", "src")

#: Prose that carries the same claims. Originally excluded on the assumption that flagging
#: historical quotations would be too noisy to live with. Measured instead of assumed: the
#: whole of docs/ and the repo root produced FIVE hits, all legitimate, and four were
#: absorbed by markers the prose already used. Two of the four class-sweep findings were in
#: markdown, so excluding it would have left half the problem uncovered.
MARKDOWN_ROOTS = ("docs",)

#: Files OUTSIDE `MARKDOWN_ROOTS`. Keep it to exactly that — entries already covered by a
#: root are not just redundant, they hid a real regression: when STATUS.md moved from docs/
#: to the repo root on 2026-07-31, the three docs/* names here were updated to their new
#: docs/ paths while STATUS.md, which moved the other way, fell out of every list. The gate
#: then silently stopped scanning the one document the README calls READ THIS FIRST, and
#: reported clean. `test_production_default_set_covers_every_hand_maintained_document`
#: now fails if that recurs.
#:
#: REPRODUCIBILITY.md joined the list under #748. It was in no root and no list, so no
#: phrasing, figure, gap or closure check had ever read the document that records, per
#: display item, what regenerates and from what -- which is exactly where #748's stale sha
#: anchor sat. It is not in the sync-project-docs ownership table either, so
#: `test_production_default_set_covers_every_hand_maintained_document` could not have
#: caught the omission; the table and this list are now both fixed.
MARKDOWN_FILES = ("CLAUDE.md", "README.md", "STATUS.md", "NEXT_TASKS.md", "REPRODUCIBILITY.md")

#: Hand-authored narrative reports living under gitignored ``outputs/``. They are
#: local-only, so neither the markdown roots nor any PR diff covers them — which is how
#: PRECIPITATION_RISK_REPORT.md still carried retired pellet-ICP-MS phrasings when #388
#: was worked (2026-08-07): the #292/#299 terminology correction had reached tracked
#: prose, but nothing scanned this file. Scanned exactly when present, the same
#: existence-guarded way the figure check has always reached METRIC_SENSITIVITY_REPORT.
#: Generated reports do NOT belong here (fix the generator instead); this is for
#: narratives a human authored directly into the output directory.
LOCAL_NARRATIVE_REPORTS = (
    "outputs/round2_metric_sensitivity/METRIC_SENSITIVITY_REPORT.md",
    "outputs/round2_precipitation_risk/PRECIPITATION_RISK_REPORT.md",
    # Added under #687. Hand-authored 2026-05-19 and cited by
    # provenance/builder/round2.py as an entity, so the manuscript's provenance points at
    # it, yet nothing scanned it. Its mu_max line describes the COLLABORATOR's column and
    # is therefore correct on the facts -- which is exactly why it needed reaching rather
    # than rewriting: an unqualified "maximum specific growth rate" beside
    # mu_max_{740,590}_mean_per_h leaves a reader unable to tell which of the two mu_max
    # quantities is meant (#691).
    "outputs/round2_recommendations/v16_revised_recommendation.md",
)

#: Files this gate CANNOT reach, by design, and the mechanism that covers them instead.
#: Recorded so the absence reads as a decision rather than an oversight, and so nobody
#: "fixes" a delivered file whose wording is the collaborator's own (#687).
#:
#: ``data/experimental/round2_validation/48well/README.md`` — the collaborator's delivered
#: description, gitignored and hash-pinned. Its "specific growth rate" wording is CORRECT
#: for their column (a sliding 4-h log-linear regression on ln(delta abs), genuinely 1/h).
#: The mechanism for delivered files is the ``errata`` field on the recovery group in
#: ``round2_primary_data_manifest.json``, which already records that distinction (#683).
#: Do not edit the delivered file and do not add it here.
OUT_OF_SCOPE_BY_DESIGN = (
    "data/experimental/round2_validation/48well/README.md",
)


def default_markdown_targets() -> list[Path]:
    """The markdown `just check-phrasings` scans when given no arguments.

    Exposed so the tests can assert against what production actually scans instead of
    restating the list. Restating it is how STATUS.md fell out of the gate unnoticed: the
    tests named it directly, so they passed while the command ignored it.
    """
    md: list[Path] = []
    for root in MARKDOWN_ROOTS:
        md.extend(sorted((REPO / root).rglob("*.md")))
    md.extend(REPO / f for f in MARKDOWN_FILES if (REPO / f).exists())
    md.extend(REPO / f for f in LOCAL_NARRATIVE_REPORTS if (REPO / f).exists())
    return md


def default_gap_store_targets() -> list[Path]:
    """The provenance gap store, scanned as prose.

    Gap prose lived in scripts/build_provenance_manifest.py as Python string
    literals, where the ``scripts/`` scan covered it. #219 moved it to one YAML
    file per gap under ``provenance/``; the gate must follow the prose (#316) —
    a retired phrasing reintroduced into a gap record would otherwise pass the
    PR gate silently, the same way STATUS.md once fell out of the scanned set.
    """
    return sorted((REPO / "provenance").rglob("*.yaml"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", type=Path,
                    help="files or directories to scan (default: scripts/ and src/)")
    ap.add_argument("--list", action="store_true",
                    help="print the registry and exit")
    args = ap.parse_args()

    if args.list:
        print(f"{len(RETIRED)} retired phrasings:\n")
        for p in RETIRED:
            print(f"  {p.name}\n    why     : {p.why}\n    instead : {p.instead}\n")
        return 0

    targets = args.paths or [REPO / r for r in DEFAULT_ROOTS]
    files: list[Path] = []
    for t in targets:
        files.extend(sorted(t.rglob("*.py")) if t.is_dir() else [t])

    hits = scan_paths(files)

    md = default_markdown_targets() if not args.paths else [t for t in targets if t.suffix == ".md"]
    # The gap store is prose, not code: scanned like markdown, but kept out of `md`
    # so the pinned-figure number check below does not run against gap records whose
    # whole point is to DISCUSS a wrong figure (e.g. figure3_generated_from_wrong_design).
    #
    # #753: on a TARGETED run the gap store used to be dropped entirely, so a `.yaml`
    # target landed in neither `md` nor `prose` and every check below saw an empty set --
    # printing its clean message over nothing. Targeting a gap record became a natural
    # thing to do once #751 brought the store into the anchor gate, and it was exactly
    # the case that silently passed. Named YAML targets now count as prose.
    if args.paths:
        prose = md + [t for t in targets if t.suffix in (".yaml", ".yml")]
    else:
        prose = md + default_gap_store_targets()
    for doc in prose:
        hits.extend(scan_markdown(doc.read_text(), doc))

    # Retired NUMBERS, not just retired wording. Three consecutive document audits found
    # a headline figure recomputed in one place and left stale in four others; a phrasing
    # gate cannot see that, because the words are fine and the number is wrong.
    # The figure check reaches the local narrative reports UNCONDITIONALLY — even when
    # explicit paths were given (the pre-#388 code appended METRIC_SENSITIVITY_REPORT
    # outside the args.paths branch, and the PR #392 review caught that folding it into
    # `md` silently dropped that reach for targeted runs). dict.fromkeys dedupes the
    # default-run overlap while preserving order.
    figure_docs = dict.fromkeys(
        list(md) + [REPO / f for f in LOCAL_NARRATIVE_REPORTS if (REPO / f).exists()]
    )
    figure_hits = []
    for doc in figure_docs:
        if doc.exists():
            figure_hits.extend(check_figures(doc, REPO))

    # Gap-COUNT claims, not just retired wording (#391): "One BLOCKING gap is
    # open" outlived its gap by six weeks in the honest-limits list the
    # manuscript copies from, and "Five MAJOR gaps stay open" sat beside a
    # store holding twelve. Any "<N> <SEVERITY> gap(s) <open>" claim in the
    # markdown set must match provenance/gaps/ — or name its subset of gap
    # ids, or carry a correction marker. Same markdown set as the phrasings
    # scan; the gap store itself is excluded (its records DISCUSS counts).
    # Same unconditional reach into the local narrative reports as the figure
    # check above (#411/N1) — figure_docs already carries md + present reports.
    gap_counts = load_open_gap_counts(REPO)
    gap_store = load_gap_store(REPO)
    gap_claim_problems: list[str] = []
    for doc in figure_docs:
        if doc.exists():
            gap_claim_problems.extend(
                check_gap_claims(doc.read_text(), doc, gap_counts, gap_store)
            )

    # Gap STATUS claims (#535): the count gate above checks "N MAJOR gaps are
    # open"; it does not check "gap:x is CLOSED". B0's status was asserted in
    # four places -- the store, and three passages of one document -- and a PR
    # updating one of them would have shipped the other three contradicting it.
    # A stale-OPEN claim is noise; a stale-CLOSED claim retires work never done,
    # so the closed direction is the one worth a gate.
    gap_status_problems: list[str] = []
    for doc in figure_docs:
        if doc.exists():
            gap_status_problems.extend(
                check_gap_status_claims(doc.read_text(), doc, gap_store)
            )

    # Closure-COUNT claims (#428): "Round 1: 6 of 13 activities replayable"
    # outlived two reclassifications because nothing compared it to the built
    # manifests. Closure membership derives from tracked builder code, so the
    # numbers are the same on any checkout that has built the manifests; when
    # they are absent (fresh clone before `just build-provenance-manifest`),
    # say so rather than silently skipping. Replay VERIFIED counts stay under
    # the #211 dating rule — a different gate's business.
    closure_counts = load_closure_counts(REPO / "data" / "provenance")
    closure_problems: list[str] = []
    if closure_counts:
        for doc in figure_docs:
            if doc.exists():
                closure_problems.extend(
                    check_closure_claims(doc.read_text(), doc, closure_counts)
                )

    # Quoted sha ANCHORS (#748): REPRODUCIBILITY.md's Figure 3 row carried
    # `sha256 a1e61f28…` for a figure that had been legitimately regenerated two
    # days earlier and was by then `5dcb904f…`. The claim it supported stayed
    # true; only the number did not, and because the PNG is gitignored nothing
    # on any checkout compared the two. Same document set as the figure check.
    # Suspension is per anchor (#750): a manifest-backed anchor stays checked on a
    # fresh clone, where the pinned artifacts are all gitignored and absent. Only an
    # unresolved anchor is indeterminate there, and it is counted rather than failing.
    #
    # The gap store IS scanned here (#751), unlike in the figure check above. It was
    # excluded at first on the assumption that gap anchors are historical by design;
    # measuring reversed that -- six of its seven anchors already resolved, and the one
    # that did not was #748's own stale value, in a CLOSED record and therefore invisible
    # to every other gate. `prose` already carries the gap store on a default run.
    anchor_pool = known_hashes(REPO)
    anchor_docs = dict.fromkeys(list(figure_docs) + list(prose))
    all_anchor_problems: list = []
    for doc in anchor_docs:
        if doc.exists():
            all_anchor_problems.extend(check_sha_anchors(doc, REPO, anchor_pool))
    anchor_problems, anchor_indeterminate = split_anchor_problems(all_anchor_problems)
    # #2311: an absent pinned artifact excuses one unchecked anchor, not any number.
    anchor_excess = unexplained_anchors(anchor_indeterminate, REPO)

    # Live-vs-baseline drift is a blocking state of its own (#109/#383): either the
    # analysis legitimately moved (re-baseline deliberately, reviewing every quoting
    # document) or a local artifact is stale. Neither may pass silently — and it is
    # printed FIRST: the #367 review showed that with the prose mismatches printed
    # first, a contributor following the messages in order edited CORRECT prose down
    # to a stale value and then pinned it. Under drift the prose is judged against
    # the BASELINE (see resolve_with_origin), so drift is the only actionable item.
    drift = baseline_drift(REPO)

    print(f"Scanned {len(files)} Python files and {len(prose)} prose files "
          f"({len(md)} markdown, {len(prose) - len(md)} gap-store YAML) "
          f"for {len(RETIRED)} retired phrasings and {len(PINNED)} pinned figures.")
    # The coverage lines print on EVERY run (#385): on a failing run, how much
    # was actually checked is exactly what says whether to trust the failure.
    # Closure coverage joined this line with #430/F2+F3: a partial manifest
    # build used to half-disable the closure gate while the clean summary
    # claimed full coverage, and the not-checked state was invisible exactly
    # when the run failed.
    print(f"  Figure coverage: {figure_coverage_summary(REPO)}.")
    print("  Sha-anchor coverage: "
          f"{anchor_coverage_summary(REPO, len(anchor_indeterminate))}.")
    if closure_counts:
        checked = ", ".join(f"round {r}" for r in sorted(closure_counts))
        missing = [r for r in ("1", "2") if r not in closure_counts]
        tail = (f"; round {', '.join(missing)} manifest NOT built — its claims "
                "unchecked") if missing else ""
        # Pin coverage rides the same line (#467): closure figures are a
        # property of the artifact set the build hashed, so a claim checked
        # against a PARTIAL set must say so where the check reports itself.
        pins = load_pin_coverage(REPO / "data" / "provenance")
        pin_bits = []
        for r in sorted(pins):
            pinned, pinnable = pins[r]
            flag = "" if pinned == pinnable and pinnable else " PARTIAL — closure is a floor"
            pin_bits.append(f"round {r} pins {pinned}/{pinnable}{flag}")
        pin_note = f" ({'; '.join(pin_bits)})" if pin_bits else ""
        print(f"  Closure-count coverage: {checked} checked against built manifests{tail}{pin_note}.\n")
    else:
        print("  Closure-count coverage: NOT checked (manifests not built — "
              "`just build-provenance-manifest`).\n")

    if drift:
        print("  RESOLVE THIS FIRST — prose below is being judged against the "
              "committed baseline:")
        for problem in drift:
            print(f"  BASELINE DRIFT: {problem}")
        print()

    if figure_hits:
        for hit in figure_hits:
            print(f"  {hit.render()}\n")
        print(f"  {len(figure_hits)} figure claim(s) disagree with the gating value "
              "named above.")

    if gap_claim_problems:
        for problem in gap_claim_problems:
            print(f"  GAP-CLAIM DRIFT: {problem}")
        print(f"  {len(gap_claim_problems)} gap-count claim(s) disagree with "
              "provenance/gaps/ (#391).")

    if gap_status_problems:
        for problem in gap_status_problems:
            print(f"  GAP-STATUS DRIFT: {problem}")
        print(f"  {len(gap_status_problems)} gap-status claim(s) disagree with "
              "provenance/gaps/ (#535).")

    # Indeterminate anchors are NOT printed one by one: on CI every pinned artifact is
    # absent, so that is four identical lines on every green run, and a notice printed
    # on every run is a notice nobody reads. The coverage line above carries the count
    # and names the missing artifacts, which is the established channel for what was
    # not checked.
    if anchor_problems:
        for problem in anchor_problems:
            print(f"  {problem.render()}")
        print(f"  {len(anchor_problems)} quoted sha anchor(s) match no artifact of "
              "record (#748).")

    # The exception to the rule above: when the absent artifacts cannot explain every
    # unchecked anchor, the anchors ARE printed, because the run fails on them (#2311).
    if anchor_excess:
        absent = len(missing_pinned_artifacts(REPO))
        for problem in anchor_indeterminate:
            print(f"  {problem.render()}")
        print(f"  SHA-ANCHOR DRIFT: {len(anchor_excess)} distinct unchecked anchor(s) "
              f"({', '.join(anchor_excess)}), but only {absent} pinned artifact(s) are "
              "absent and each has one sha256: at least "
              f"{len(anchor_excess) - absent} of them match no artifact of record "
              "(#2311).")

    if closure_problems:
        for problem in closure_problems:
            print(f"  CLOSURE-COUNT DRIFT: {problem}")
        print(f"  {len(closure_problems)} closure-count claim(s) disagree with "
              "the built manifests (#428).")

    # #753: "clean" over an empty set is the one result that cannot be trusted. The
    # default run always has prose; a targeted run that resolved to none means the paths
    # matched nothing this gate reads, which is a usage error, not a pass.
    if not prose and args.paths:
        print("  NOTHING SCANNED: no prose target among "
              f"{', '.join(str(t) for t in targets)} — this gate reads .md and the "
              "provenance .yaml store. Refusing to report a clean run over an empty set.")
        return 1

    if not hits and not figure_hits and not drift and not gap_claim_problems \
            and not gap_status_problems and not closure_problems and not anchor_problems \
            and not anchor_excess:
        print("  No retired phrasing; no checked figure disagrees; gap-count and "
              "gap-status claims match the store; no closure-count drift; every "
              "quoted sha anchor names an artifact of record (coverage above).")
        return 0
    if not hits:
        return 1

    for hit in hits:
        print(f"  {hit.render()}\n")
    print(f"  {len(hits)} retired phrasing(s) present in text this repo emits.")
    print("  If one is a deliberate quotation of the old wording, say so IN THE LITERAL")
    print("  (e.g. 'CORRECTED …', 'previously read …') and it will be recognised as such.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
