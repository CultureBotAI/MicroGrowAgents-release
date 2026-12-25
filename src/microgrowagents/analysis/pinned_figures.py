"""Headline figures that prose quotes, and a check that they still match their source.

`check_phrasings` catches a retired WORDING coming back. Nothing caught a retired NUMBER,
and that is the defect three consecutive document audits found: a figure is recomputed, the
nearest document is updated, and the four or five other copies are not. Each audit found the
same shape in a different place —

- the Dunnett count moved 37/2-upward to 33/4 and reached the manuscript audit only; the
  manifest, the generated gap register and the PUBLISHED questions document kept 37/2;
- the Nd primary count was right in the Results section and wrong in the paste-ready
  paragraph above it;
- the per-plate degrees of freedom were corrected in four places and left in a fifth.

So each figure here names ONE source of truth, computed from the artifact rather than
retyped, and the patterns that claim it in prose. A claim that disagrees with its source is
reported with both numbers.

HISTORICAL QUOTATIONS ARE EXPECTED. These documents narrate their own corrections, so a
superseded figure appearing beside a marker like "CORRECTED" or "previously read" is the
record working. The same allowance list as `retired_phrasings` applies, matched
paragraph-wise so the marker and the number can sit on different lines.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from microgrowagents.analysis.retired_phrasings import RetiredPhrasing, _excused

#: Reuse the phrasing gate's history markers verbatim rather than maintaining a second list
#: that drifts from it. They mark the same thing: a literal quoting the past on purpose.
#: The excusal WINDOW is shared too (#416/M2) — same semantics, one definition.
_ALLOW = RetiredPhrasing(name="_", pattern="", why="", instead="").allow_if

_EMPHASIS = re.compile(r"[*_`~]+")


@dataclass(frozen=True)
class PinnedFigure:
    """A number prose is allowed to quote, and where its truth lives."""

    name: str
    #: Returns the current value from the artifact. Raises FileNotFoundError if absent.
    source: Callable[[Path], int]
    #: The artifact the source callable reads — ONE source of truth (#384): the
    #: callable and the baseline writer both use this field (via the shared module
    #: constants below), so the recorded sha cannot belong to a different file
    #: than the value was computed from.
    source_path: str
    #: Human description of where the number comes from, printed on a mismatch.
    source_note: str
    #: Regexes with exactly one capture group holding the claimed integer.
    patterns: tuple[str, ...]


_DUNNETT_TSV = "outputs/round2_metric_sensitivity/primary_endpoint_dunnett.tsv"
_ND_PRIMARY_TSV = "outputs/round2_nd_within_plate/nd_within_plate_t2.tsv"
_SOBOL_R1_CSV = (
    "outputs/plate_designs_v10_maxprooptblock_long__results_experimental_analysis"
    "_absolute/optimization/sensitivity_sobol_absolute.csv"
)
_SOBOL_R2_CSV = (
    "outputs/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis"
    "_absolute/optimization/sensitivity_sobol_absolute.csv"
)


def _sobol_pqq_st_milli(repo: Path, relpath: str) -> int:
    """PQQ's Sobol total-order index in integer thousandths (0.244 -> 244).

    Thousandths because the pin machinery compares integers; prose quotes the
    value as three decimals, so the capture group holds exactly these digits.
    The two rounds differ 4x (244 vs 60) and each pin's patterns are anchored
    to its own round's phrasing so they cannot cross-match (#501).
    """
    import pandas as pd

    d = pd.read_csv(repo / relpath)
    st = d.loc[d["ingredient"] == "PQQ_first", "ST"].item()
    return int(round(float(st) * 1000))


def _dunnett(repo: Path, which: str) -> int:
    import pandas as pd

    path = repo / _DUNNETT_TSV
    d = pd.read_csv(path, sep="\t")
    rej = d["reject_at_alpha"]
    if which == "reject":
        return int(rej.sum())
    if which == "up":
        return int((rej & (d["delta_vs_control"] > 0)).sum())
    if which == "worse":
        return int((rej & (d["delta_vs_control"] < 0)).sum())
    raise ValueError(which)


def _nd_primary(repo: Path, which: str) -> int:
    import pandas as pd

    path = repo / _ND_PRIMARY_TSV
    d = pd.read_csv(path, sep="\t")
    sig = d["q_plate_local_bh"] < 0.10
    if which == "worse":
        return int((sig & (d["delta_abs660"] > 0)).sum())
    if which == "better":
        return int((sig & (d["delta_abs660"] < 0)).sum())
    raise ValueError(which)


PINNED: tuple[PinnedFigure, ...] = (
    PinnedFigure(
        name="dunnett_significant",
        source=lambda r: _dunnett(r, "reject"),
        source_path=_DUNNETT_TSV,
        source_note="primary_endpoint_dunnett.tsv, rows with reject_at_alpha",
        patterns=(r"(\d+)\s+of\s+69\s+conditions\s+differ\s+from",),
    ),
    PinnedFigure(
        name="dunnett_upward",
        source=lambda r: _dunnett(r, "up"),
        source_path=_DUNNETT_TSV,
        source_note="primary_endpoint_dunnett.tsv, rejected with delta > 0",
        # Three phrasings, because the first two missed a live drift. The relay list said
        # "only 2 significantly above (MPOB_020, MPOB_008)" — no "of 69", no "of them
        # upward" — so the gate scanned the file and saw nothing while the number was four
        # months of analysis out of date. A pattern gate only catches the wordings someone
        # thought of; every miss should add one rather than be explained away.
        patterns=(
            r"only\s+(\d+)\s+of\s+them\s+upward",
            r"only\s+(\d+)\s+of\s+69\s+conditions\s+are\s+significantly\s+ABOVE",
            r"only\s+\**(\d+)\s+significantly\s+above",
            r"(\d+)\s+are\s+significantly\s+above\s+it",
        ),
    ),
    PinnedFigure(
        name="nd_primary_worse",
        source=lambda r: _nd_primary(r, "worse"),
        source_path=_ND_PRIMARY_TSV,
        source_note="nd_within_plate_t2.tsv, q_plate_local_bh < 0.10 with delta > 0",
        patterns=(
            r"(\d+)\s+of\s+69\s+are\s+significantly\s+WORSE",
            r"0\s+beating\s+control,\s+(\d+)\s+significantly\s+worse",
        ),
    ),
    PinnedFigure(
        name="sobol_pqq_st_round1",
        source=lambda r: _sobol_pqq_st_milli(r, _SOBOL_R1_CSV),
        source_path=_SOBOL_R1_CSV,
        source_note="round-1 sensitivity_sobol_absolute.csv, PQQ_first ST in thousandths",
        # The sampler is unseeded (#503), so a re-run legitimately moves this value;
        # that is exactly when `just pin-figures` should be a deliberate act.
        patterns=(
            r"PQQ:\s+ST=0\.(\d{3})\s+\(LOW IMPACT\)",
            r"\|\s*5\s*\|\s*PQQ\s*\|\s*0\.(\d{3})\s*\|",
        ),
    ),
    PinnedFigure(
        name="sobol_pqq_st_round2",
        source=lambda r: _sobol_pqq_st_milli(r, _SOBOL_R2_CSV),
        source_path=_SOBOL_R2_CSV,
        source_note="round-2 sensitivity_sobol_absolute.csv, PQQ_first ST in thousandths",
        patterns=(
            r"PQQ collapses to ST=0\.(\d{3})",
            r"PQQ ST=0\.(\d{3})\)",
        ),
    ),
    PinnedFigure(
        name="nd_primary_better",
        source=lambda r: _nd_primary(r, "better"),
        source_path=_ND_PRIMARY_TSV,
        source_note="nd_within_plate_t2.tsv, q_plate_local_bh < 0.10 with delta < 0",
        patterns=(r"(\d+)\s+beating\s+control,\s+\d+\s+significantly\s+worse",),
    ),
)


@dataclass(frozen=True)
class FigureMismatch:
    path: Path
    figure: PinnedFigure
    claimed: int
    actual: int
    context: str
    #: Where the gating value came from — "live artifact" or the committed
    #: baseline with its recorded date. In CI the artifact does not exist, so
    #: advising "recompute" while naming a local-only file was a dead end (#385).
    origin: str = "live artifact"

    def render(self) -> str:
        return (
            f"{self.path}  [{self.figure.name}]\n"
            f"    claims  : {self.claimed}\n"
            f"    actual  : {self.actual}  ({self.figure.source_note}; via {self.origin})\n"
            f"    context : {self.context[:150]}"
        )


#: The committed derived-facts file (#109): each pinned figure's value plus a SHA256 of
#: the source it was read from, recorded by `just pin-figures`. This is what gives the
#: gate evidence in CI, where `outputs/` (local-only by policy) never exists. Re-running
#: `just pin-figures` is the deliberate re-baselining act — required exactly when a
#: figure legitimately changes, which is exactly when a human should be looking.
BASELINE_RELPATH = "docs/pinned_figures_baseline.json"


def load_baseline(repo: Path) -> tuple[dict[str, dict], list[str]]:
    """({figure name: record}, problems). A corrupt baseline is a loud gate
    problem, never a raw traceback and never silence (#385)."""
    path = repo / BASELINE_RELPATH
    if not path.exists():
        return {}, []
    try:
        data = json.loads(path.read_text())
        figures = {}
        for name, rec in data.get("figures", {}).items():
            if not isinstance(rec.get("value"), int):
                raise ValueError(f"{name}: value {rec.get('value')!r} is not an integer")
            figures[name] = rec
        return figures, []
    except (json.JSONDecodeError, ValueError, KeyError, TypeError) as e:
        return {}, [
            f"{BASELINE_RELPATH} is unreadable ({type(e).__name__}: {e}) — the gate "
            "cannot trust it; regenerate deliberately with `just pin-figures`"
        ]


def _live_sources(repo: Path) -> dict[str, int]:
    live: dict[str, int] = {}
    for figure in PINNED:
        try:
            live[figure.name] = figure.source(repo)
        except (FileNotFoundError, OSError):
            continue
    return live


def resolve_with_origin(repo: Path) -> dict[str, tuple[int, str]]:
    """{name: (value, origin)} — each pinned figure's gating value and where it came from.

    A scan is a snapshot, so re-reading a source per paragraph buys nothing. It used to:
    across the 82 scanned documents that was 7,925 paragraphs x 4 figures = up to 31,700
    `read_csv` calls, 23.2s of a 25s gate, for identical results (issue #113).

    Where the artifact is absent (`outputs/` is local-only, so on a fresh clone or in CI
    there is genuinely nothing to read) the COMMITTED baseline value stands in (#109) —
    previously the figure was silently dropped, and the gate printed "every pinned figure
    matches its source" over a tree where it had checked nothing.

    UNDER DRIFT (live and baseline both exist and disagree) the BASELINE wins (#383):
    resolving from the stale-or-moved live artifact made the gate flag CORRECT prose and,
    followed to the letter, its instructions converged on pinning the wrong number. The
    drift itself is a separate blocking problem from `baseline_drift`; the prose keeps
    being judged against the committed truth while a human sorts the artifacts out.

    A figure absent from both sides is genuinely uncheckable and is dropped;
    `figure_coverage_summary` says so out loud rather than letting silence read as
    coverage.
    """
    live = _live_sources(repo)
    baseline, _problems = load_baseline(repo)
    out: dict[str, tuple[int, str]] = {}
    for figure in PINNED:
        in_live, in_base = figure.name in live, figure.name in baseline
        if in_live and in_base and live[figure.name] != int(baseline[figure.name]["value"]):
            rec = baseline[figure.name]
            out[figure.name] = (
                int(rec["value"]),
                f"committed baseline ({BASELINE_RELPATH}, recorded "
                f"{rec.get('recorded_at', '?')}; live artifact DISAGREES — see the "
                "BASELINE DRIFT failure)",
            )
        elif in_live:
            out[figure.name] = (live[figure.name], "live artifact")
        elif in_base:
            rec = baseline[figure.name]
            out[figure.name] = (
                int(rec["value"]),
                f"committed baseline ({BASELINE_RELPATH}, recorded "
                f"{rec.get('recorded_at', '?')}); the artifact is local-only and absent "
                "here",
            )
    return out


def resolve_sources(repo: Path) -> dict[str, int]:
    """Back-compat view of :func:`resolve_with_origin`: {name: value}."""
    return {name: value for name, (value, _origin) in resolve_with_origin(repo).items()}


def baseline_drift(repo: Path) -> list[str]:
    """Blocking disagreements between the committed baseline and the live tree.

    Three kinds, none of which may pass silently (#109/#383): a corrupt baseline
    file; a live VALUE differing from the committed one (the analysis moved, or the
    local artifact is stale — both need a human); and a live artifact whose BYTES no
    longer match the recorded sha even though the value agrees — the recorded
    evidence would otherwise be decoration, the exact 'hash nobody recomputes'
    failure (#211) this gate's own history warns about.
    """
    baseline, problems = load_baseline(repo)
    out: list[str] = list(problems)
    live = _live_sources(repo)
    for figure in PINNED:
        rec = baseline.get(figure.name)
        if rec is None or figure.name not in live:
            continue
        if int(rec["value"]) != live[figure.name]:
            out.append(
                f"{figure.name}: committed baseline says {rec['value']}, live source "
                f"says {live[figure.name]} — prose is being judged against the BASELINE; "
                "if the analysis legitimately moved, re-run `just pin-figures` and "
                "review every document quoting it (#109/#383)"
            )
            continue
        artifact = repo / figure.source_path
        if artifact.exists() and rec.get("source_sha256"):
            actual = hashlib.sha256(artifact.read_bytes()).hexdigest()
            if actual != rec["source_sha256"]:
                out.append(
                    f"{figure.name}: the artifact's bytes no longer match the recorded "
                    f"source_sha256 (value agrees) — refresh the recorded evidence with "
                    "`just pin-figures` (#383)"
                )
    return out


def figure_coverage_summary(repo: Path) -> str:
    """One honest line about what the figure gate actually checked (#109).

    '0 of 4 checked' must be printed, never implied by silence — the gate previously
    reported "every pinned figure matches its source" on trees with no sources at all.
    """
    live = _live_sources(repo)
    baseline, _problems = load_baseline(repo)
    from_baseline = [f.name for f in PINNED if f.name not in live and f.name in baseline]
    unavailable = [f.name for f in PINNED if f.name not in live and f.name not in baseline]
    checked = len(PINNED) - len(unavailable)
    parts = [f"{checked} of {len(PINNED)} pinned figures checked"]
    if from_baseline:
        parts.append(f"{len(from_baseline)} against the committed baseline")
    if unavailable:
        parts.append(f"{len(unavailable)} unavailable (no source, no baseline): "
                     + ", ".join(unavailable))
    return "; ".join(parts)


def check_document(path: Path, repo: Path) -> list[FigureMismatch]:
    """Paragraph-wise, so a correction marker can sit on a different line to its number.

    Excusal is PER MATCH within the phrasing gate's proximity window, not per
    paragraph (#416/M2): one 'previously' anywhere in a 10k-char table-row
    paragraph used to amnesty every pinned number in it — the same whole-scope
    design #376 retired from the phrasing gate and #411/H1 saw realized in the
    gap-claim gate.
    """
    actuals = resolve_with_origin(repo)
    out: list[FigureMismatch] = []
    for para in re.split(r"\n\s*\n", path.read_text()):
        flat = _EMPHASIS.sub("", " ".join(para.split()))
        for figure in PINNED:
            if figure.name not in actuals:
                continue  # neither artifact nor baseline; nothing to check against
            actual, origin = actuals[figure.name]
            for pattern in figure.patterns:
                for m in re.finditer(pattern, flat, re.IGNORECASE):
                    if _excused(flat, m.start(), m.end(), _ALLOW):
                        continue
                    claimed = int(m.group(1))
                    if claimed != actual:
                        out.append(
                            FigureMismatch(path, figure, claimed, actual, flat, origin)
                        )
    return out
