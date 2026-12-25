"""Truncated sha256 values quoted in prose, and a check that they still name something.

`pinned_figures` catches a retired NUMBER coming back. Nothing caught a retired HASH, and
that is the defect #748 records: `REPRODUCIBILITY.md`'s Figure 3 row carried
``sha256 a1e61f28…`` as the anchor for a figure that had been legitimately regenerated two
days earlier and was by then ``5dcb904f…``. The claim the anchor supported — "regenerates
byte-identically" — was still true; only the number beside it was not, and because the PNG
is gitignored, nothing on any checkout compared the two. It was found by someone
re-verifying the claim by hand.

WHAT THIS CHECKS, AND WHAT IT DOES NOT
--------------------------------------
An anchor passes if it is a prefix of a hash this repository can still account for:

* the sha256 of a **local artifact** listed in `PINNED_ARTIFACTS`, computed live;
* the sha256 of a **tracked file** listed in `TRACKED_ARTIFACTS`, computed live — prose
  also quotes the hash of files git itself holds (a registered reference, a pinned plan),
  and those can be hashed on every checkout (#2246); or
* any hash recorded in a **tracked manifest** (`TRACKED_MANIFESTS`) — the deposit bundles
  in `docs/ZENODO_DEPOSIT.md` are multi-gigabyte files that no checkout holds, but their
  checksums, semantic digests and combined fingerprints are committed, so the anchors
  remain checkable on a fresh clone. The records of the frozen baseline and of the
  curated inputs are read the same way (#2246).

This is membership, not correspondence: it proves the anchor still names *an* artifact of
record, not that it names *the* file the sentence around it names. Deliberately so — the
prose-to-path association would have to be parsed out of the sentence, and a wrong guess
there would fail correct prose. The failure mode #748 actually had is drift to a value
nothing has any more, and membership catches that. A hash that silently became a
*different* artifact's hash would pass; at 8 hex characters over the hundred-odd known
hashes (the coverage line prints the count) that is not a real risk, but it is a limit,
not an oversight.

NO PROXIMITY AMNESTY -- A HASH IS NOT A NUMBER
-----------------------------------------------
The phrasing and figure gates excuse a match when a history marker ("CORRECTED",
"previously", "no longer", "is not a", ...) sits within 600 characters of it, so prose can
narrate "this number used to be 37". Inheriting that here was tried first and silently
exempted the very anchor #748 is about: `a1e61f28…` lives in a multi-thousand-character
markdown table cell that documents its own correction history, so a marker is always within
the window. The amnesty is unusable for hashes, and it should be -- a superseded hash is
not informative the way a superseded count is. Nobody can verify anything with it; its only
job was to resolve, and it no longer does.

So every quoted anchor must resolve or be DECLARED in `UNCHECKABLE` with a reason. A
document that genuinely needs to quote a hash nothing holds says so in the registry, where
the reason is durable, rather than relying on a word that happens to sit nearby. The
declaration is SCOPED to the documents the reason covers -- see `UncheckableAnchor`.

AVAILABILITY IS REPORTED, NEVER IMPLIED
---------------------------------------
`PINNED_ARTIFACTS` live under gitignored `data/` and `outputs/`, so a fresh clone or CI has
none of them. Their absence must not turn correct anchors into failures — but the suspension
belongs PER ANCHOR, not per run (#750). An anchor backed by a tracked manifest is verified
whatever is missing from the working tree; only an anchor that resolves against nothing is
INDETERMINATE, and only while some pinned artifact could have accounted for it. Suspending
globally, as the first version did, threw away the 19 manifest-backed anchors on exactly the
checkouts where they were the only ones checkable. Same rule as `figure_coverage_summary`:
"0 of 4 checked" gets printed rather than implied by silence.

Absence excuses ONE anchor per absent artifact, not any number (#2311). Eight true anchors
that nothing accounted for sat in the documents as NOT CHECKED on every fresh clone, and
the gate failed only in the one checkout that holds every pinned artifact (#2246). An
artifact has one sha256: more distinct unchecked anchors than absent artifacts is drift
for certain, and `unexplained_anchors` reports it wherever the gate runs. For the count to
be exact, `PINNED_ARTIFACTS` lists only files whose hash some scanned document quotes and
no tracked record holds. `tests/test_sha_anchors.py` checks that per file where the files
are, and on every checkout that the anchors no tracked record explains are exactly as
many as the pinned artifacts (#2312).

THE GAP STORE IS SCANNED TOO (#751)
------------------------------------
It was excluded at first, by analogy with the figure check ("gap records DISCUSS a wrong
figure"), on the assumption that several gap anchors were historical by design and would
each need declaring. Measuring instead of assuming reversed that: of the seven anchors in
`provenance/gaps/`, six already resolved — three against tracked manifests, two against
round-1 files still on disk, one already declared — and the single exception was
`a1e61f28…` in `figure3_generated_from_wrong_design`, the very value #748 was filed about,
sitting in a present-tense claim that the figure "regenerates BYTE-IDENTICALLY".

That record also carried the figure's pixel dimensions, wrong in the same parenthesis and
by the same cause: one regeneration on 2026-09-08 invalidated three numbers across two
documents, and only the one in REPRODUCIBILITY.md was caught. So gap prose is scanned like
any other prose, which is also what the phrasing gate already does with it (#316, "the gate
must follow the prose"). Scoping by `status: OPEN` was considered and rejected: it would
have excluded that record precisely because it is CLOSED.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

_EMPHASIS = re.compile(r"[*_`~]+")

#: This repository truncates a quoted sha with an ellipsis -- `a1e61f28…`, occasionally
#: `f5d51d51...`. The trailing ellipsis is what separates a quoted hash from a git commit
#: (written bare, and 7 characters here) and from a hex colour (`#9467bd`, `#`-prefixed and
#: 6 characters). Requiring it keeps the scan free of false positives without a
#: hand-maintained exclusion list.
ANCHOR_RE = re.compile(r"(?<![0-9a-fA-F])([0-9a-f]{8,64})(?:…|\.\.\.)")


@dataclass(frozen=True)
class PinnedArtifact:
    """A local file whose sha256 prose is allowed to quote."""

    path: str
    why: str


#: Local artifacts whose hashes appear in prose. Gitignored, so present only on a working
#: checkout that has built or received them.
PINNED_ARTIFACTS: tuple[PinnedArtifact, ...] = (
    PinnedArtifact(
        path=(
            "data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long/"
            "lhs_scatterplot_matrix_v10_maxprooptblock_long.png"
        ),
        why="REPRODUCIBILITY.md Figure 3 — the anchor #748 found stale.",
    ),
    # Quoted in provenance/gaps/r1_pareto_inputs_superseded.yaml, which #576 wrote to
    # record that the round-1 frontier DOES regenerate bytewise once paired with the
    # round-1 input rather than the round-2 one. Verified present and matching when the
    # gap store was brought into scope (#751). The frontier itself, quoted beside it, is
    # in frozen_baseline.json and resolves there.
    #
    # Removed under #2311, because each absent entry excuses one unchecked anchor:
    # design_matrix_v10.csv, design_matrix_v10_CORRECTED.csv and
    # outputs/table_s2_benchmark/benchmark_results.md (no scanned document quotes their
    # hash any more) and the round-1 pareto_frontier_absolute.csv (frozen_baseline.json
    # records it).
    PinnedArtifact(
        path=(
            "outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental"
            "_analysis_absolute/v10_maxprooptblock_long__results_asezuran_replicate"
            "_statistics_absolute.tsv"
        ),
        why="gap:r1_pareto_inputs_superseded — the round-1 asezuran statistics (#576).",
    ),
    # #2246: quoted by the knowledge-layer attribution plan to say which Det-MD run it
    # does NOT use. The file is archival and left as reported (ent:r2_det_md_results).
    PinnedArtifact(
        path="outputs/ablation_det_md/RESULTS.json",
        why="knowledge_layer_attribution_v1.yaml — the older Det-MD run it sets aside.",
    ),
)

#: Tracked files whose own sha256 prose quotes (#2246). Git holds them, so they are
#: hashed live on every checkout and the anchor is checked in CI too. After an edit to
#: such a file the old anchor resolves against nothing: that is drift where the pinned
#: artifacts are present, and elsewhere one unchecked anchor more than the absent
#: artifacts explain, which fails as well (#2311). A file belongs here only while some
#: scanned document quotes its hash; `tests/test_sha_anchors.py` checks both that and
#: that git tracks it.
TRACKED_ARTIFACTS: tuple[PinnedArtifact, ...] = (
    PinnedArtifact(
        path="provenance/prereg/reference_v1.json",
        why="knowledge_layer_attribution_v1.yaml — the Sobol reference it reads.",
    ),
    PinnedArtifact(
        path="provenance/prereg/response_surface_reference_v1.json",
        why="knowledge_layer_attribution_v1.yaml — the response-surface reference it reads.",
    ),
    PinnedArtifact(
        path="provenance/exploratory/anova_composite_followup_v1.yaml",
        why="ANOVA_COMPOSITE_FOLLOWUP_20261007.md — the plan pinned before any fit.",
    ),
)

#: Committed records of hashes. The first two are of artifacts too large to retain in a
#: checkout. The last two (#2246) are of local files that gates of their own compare with
#: the record: `just verify-frozen-baseline` and `just verify-input-data`. Tracked, so
#: these anchors stay checkable on a fresh clone.
TRACKED_MANIFESTS: tuple[str, ...] = (
    "kg_artifacts_manifest.json",
    "round2_primary_data_manifest.json",
    "frozen_baseline.json",
    "input_data_manifest.json",
)


@dataclass(frozen=True)
class UncheckableAnchor:
    """An anchor no artifact of record can account for, and why that is correct.

    SCOPED TO PATHS, not global. An exemption is a hole in the gate, and a hole the
    width of the whole repository is bigger than any reason for it: exempting a prefix
    everywhere means that if the same value later appears somewhere it has no business
    being -- a stale copy in a reproduction ledger, say -- the gate stays silent about
    exactly the drift it exists to catch. ``where`` lists the documents the reason
    actually covers; anywhere else, the anchor must resolve like any other.
    """

    prefix: str
    #: Repo-relative POSIX paths this exemption covers. Listing several is right when one
    #: fact legitimately appears in several places -- a gap record and the register
    #: generated from it are the same statement, not two.
    where: tuple[str, ...]
    why: str

    def covers(self, relpath: str) -> bool:
        return relpath in self.where


UNCHECKABLE: tuple[UncheckableAnchor, ...] = (
    UncheckableAnchor(
        prefix="f5d51d51",
        where=(
            "provenance/gaps/r2_embedding_not_distributable.yaml",
            "docs/TECHNICAL_GAPS.md",  # generated from the record above
        ),
        why=(
            "Google-Drive-reported MD5 of the v2 embedding, recording that the transfer "
            "was byte-exact. It is an MD5 from an external service, not a sha256 of "
            "anything this repository holds, so no local artifact or manifest can "
            "confirm it. Scoped to the gap record that states it and the register "
            "generated from that record."
        ),
    ),
)


@dataclass(frozen=True)
class AnchorProblem:
    """One quoted hash that nothing in the repository accounts for.

    ``indeterminate`` marks the case where a pinned artifact is absent from this
    checkout, so the anchor MIGHT have been that artifact's hash. Reported and counted,
    but not a failure — the evidence to judge it is not here (#750).
    """

    path: Path
    anchor: str
    context: str
    indeterminate: bool = False

    def render(self) -> str:
        where = self.context
        if self.indeterminate:
            return (
                f"SHA-ANCHOR NOT CHECKED: {self.path}: `{self.anchor}…` matches no hash "
                "recorded in a tracked manifest, and the pinned artifact(s) that could "
                "account for it are absent from this checkout.\n"
                f"    in: {where}"
            )
        return (
            f"SHA-ANCHOR DRIFT: {self.path}: `{self.anchor}…` matches no artifact of "
            f"record — not the sha256 of any pinned local artifact or of any tracked "
            f"file hashed live, and not a hash recorded in "
            f"{' or '.join(TRACKED_MANIFESTS)}.\n"
            f"    in: {where}\n"
            "    Either the artifact was regenerated and the prose was not updated "
            "(#748), or a new anchor needs its artifact added to PINNED_ARTIFACTS, "
            "TRACKED_ARTIFACTS or UNCHECKABLE, or its record to TRACKED_MANIFESTS, in "
            "src/microgrowagents/analysis/sha_anchors.py."
        )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _harvest(value: object, origin: str, pool: dict[str, str]) -> None:
    """Every 64-hex string anywhere in a manifest is a hash it records."""
    if isinstance(value, str):
        if re.fullmatch(r"[0-9a-f]{64}", value):
            pool.setdefault(value, origin)
    elif isinstance(value, dict):
        for key, item in value.items():
            _harvest(item, f"{origin}[{key}]", pool)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _harvest(item, f"{origin}[{index}]", pool)


def missing_artifacts(repo: Path) -> list[PinnedArtifact]:
    """Pinned artifacts absent from this checkout, in declaration order."""
    return [a for a in PINNED_ARTIFACTS if not (repo / a.path).exists()]


def missing_tracked_artifacts(repo: Path) -> list[PinnedArtifact]:
    """Files declared in `TRACKED_ARTIFACTS` that this checkout does not hold.

    Unlike a pinned artifact, such a file is expected everywhere, so its absence is a
    wrong declaration and not a state of the checkout. It does not suspend any anchor;
    the coverage line names it.
    """
    return [a for a in TRACKED_ARTIFACTS if not (repo / a.path).is_file()]


def known_hashes(repo: Path) -> dict[str, str]:
    """Every hash this repository can still account for, mapped to where it came from."""
    pool: dict[str, str] = {}
    for manifest in TRACKED_MANIFESTS:
        path = repo / manifest
        if path.exists():
            try:
                _harvest(json.loads(path.read_text()), manifest, pool)
            except json.JSONDecodeError:
                continue
    for artifact in (*TRACKED_ARTIFACTS, *PINNED_ARTIFACTS):
        path = repo / artifact.path
        if path.is_file():
            pool.setdefault(_sha256(path), artifact.path)
    return pool


def accounted_for(anchor: str, pool: dict[str, str]) -> str | None:
    """The origin of the hash this anchor prefixes, or None."""
    for known, origin in pool.items():
        if known.startswith(anchor):
            return origin
    return None


def check_document(
    path: Path, repo: Path, pool: dict[str, str] | None = None
) -> list[AnchorProblem]:
    """Every anchor must resolve or be declared; see the module docstring on why the
    phrasing gate's proximity amnesty is deliberately NOT inherited here."""
    if pool is None:
        pool = known_hashes(repo)
    # #750: per anchor, not per run. A manifest-backed anchor stays verified on a fresh
    # clone; only an unresolved one is indeterminate, and only while a pinned artifact
    # that could have accounted for it is missing.
    indeterminate = bool(missing_artifacts(repo))

    try:
        relpath = path.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:  # a document outside the repo: no exemption can name it
        relpath = path.as_posix()
    exempt = {u.prefix for u in UNCHECKABLE if u.covers(relpath)}
    out: list[AnchorProblem] = []
    for para in re.split(r"\n\s*\n", path.read_text()):
        flat = _EMPHASIS.sub("", " ".join(para.split()))
        for match in ANCHOR_RE.finditer(flat):
            anchor = match.group(1)
            if anchor in exempt or accounted_for(anchor, pool):
                continue
            # A window around the match, not the paragraph: a markdown table has no
            # blank lines, so the whole table is one paragraph and quoting it showed the
            # header instead of the row the anchor sits in.
            lo = max(0, match.start() - 90)
            hi = min(len(flat), match.end() + 90)
            context = ("…" if lo else "") + flat[lo:hi] + ("…" if hi < len(flat) else "")
            out.append(AnchorProblem(path, anchor, context, indeterminate))
    return out


def split_problems(
    problems: list[AnchorProblem],
) -> tuple[list[AnchorProblem], list[AnchorProblem]]:
    """(drifted, indeterminate) — only the first should fail a run."""
    return (
        [p for p in problems if not p.indeterminate],
        [p for p in problems if p.indeterminate],
    )


def unexplained_anchors(indeterminate: list[AnchorProblem], repo: Path) -> list[str]:
    """The unchecked anchors, if absent pinned artifacts cannot explain all of them (#2311).

    An absent pinned artifact has one sha256, so it can stand behind one unchecked
    anchor. With more distinct unchecked anchors than absent artifacts, at least the
    difference match nothing, whatever the absent files contain. Which ones cannot be
    told without the files, so all of them are returned; an empty list means the count
    leaves nothing to report. One hash quoted at two lengths, or in two documents,
    counts once.
    """
    anchors = sorted({problem.anchor for problem in indeterminate})
    distinct = [a for a in anchors if not any(b != a and a.startswith(b) for b in anchors)]
    return distinct if len(distinct) > len(missing_artifacts(repo)) else []


def anchor_coverage_summary(repo: Path, indeterminate: int | None = None) -> str:
    """One honest line about what the anchor gate actually compared."""
    pool = known_hashes(repo)
    manifests = [m for m in TRACKED_MANIFESTS if (repo / m).exists()]
    missing = missing_artifacts(repo)
    present = len(PINNED_ARTIFACTS) - len(missing)
    absent = missing_tracked_artifacts(repo)
    parts = [
        f"{len(pool)} hashes of record from {len(manifests)} of "
        f"{len(TRACKED_MANIFESTS)} tracked manifests, "
        f"{len(TRACKED_ARTIFACTS) - len(absent)} of {len(TRACKED_ARTIFACTS)} tracked "
        f"files hashed live and {present} of {len(PINNED_ARTIFACTS)} pinned artifacts"
    ]
    if absent:
        parts.append(
            "declared as tracked but absent: " + ", ".join(a.path for a in absent)
        )
    if missing:
        count = "" if indeterminate is None else f"{indeterminate} anchor(s) "
        parts.append(
            f"{count}NOT CHECKED — pinned artifact(s) absent from this checkout: "
            + ", ".join(a.path for a in missing)
        )
    if UNCHECKABLE:
        parts.append(f"{len(UNCHECKABLE)} anchor(s) exempt by declaration")
    return "; ".join(parts)
