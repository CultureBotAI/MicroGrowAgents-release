"""Report columns whose NAME asserts a wavelength their VALUES contradict (#203).

This is the half of the #203 guard that needs real data. The producer-side half lives in
`microgrowagents.analysis.wavelength_labels` and runs in CI against synthetic frames;
this one walks the output tree and asks the question a name cannot be trusted to answer:
which reference series do these numbers actually equal?

WHY IT IS NOT A CI TEST. `outputs/` is gitignored, so a pytest that walked it would find
nothing in CI and report green — the vacuous-gate failure recorded as #109, where a
pinned-figure check passed for weeks because the files it compared were never checked
out. A check that cannot fail is worse than no check, because it is mistaken for one.
So this runs locally and deliberately, and when it cannot check it says so loudly
instead of printing a clean result.

WHAT IT PROVES WHEN IT PASSES: only that no OD600-named column in the scanned tree holds
values exactly equal to a differently-declared reference. It cannot speak for derived
columns — a correlation coefficient or a membership flag equals no source series — and it
does not accuse them, because "sits in a suspect directory" is not evidence.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.analysis.wavelength_labels import (  # noqa: E402
    WavelengthLabelError,
    assert_labels_match_wavelength,
    columns_asserting_wavelength,
    declared_wavelength_for,
    scan_frame_for_contradictions,
)

#: Where the two round-2 growth references live, and the column that carries each.
#: These are the ground truth: one is the Biolog 740 nm read, the other the arsenazo
#: plate's own 600 nm cell-density channel. Both are legitimate; the defect is a column
#: NAMED for one while holding the other.
REFERENCE_SOURCES: dict[str, tuple[str, str]] = {
    "740nm": (
        "outputs/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis_absolute/"
        "v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv",
        "Abs740_t{t}_absolute_mean",
    ),
    "600nm": (
        "outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_samewell_od600_"
        "experimental_analysis_absolute/"
        "v10_maxprooptblock_long__round2_results_asezuran_samewell_od600_replicate_statistics_absolute.tsv",
        "OD600_t{t}_absolute_mean",
    ),
}

#: Directory-name markers for deliberately superseded artifacts. These are SUPPOSED to
#: keep the names they were published under — the artifact-loss ledger records them for
#: exactly that reason — so flagging them would argue against the repo's own policy.
ARCHIVE_MARKERS = ("_PRE_", "_SWAPPED_", "_INCORRECT_", "_RETRACTED", "_SUPERSEDED")


def load_references(repo: Path) -> dict[str, pd.Series]:
    """Every timepoint of both growth references, keyed by condition."""
    refs: dict[str, pd.Series] = {}
    for label, (rel, col_tpl) in REFERENCE_SOURCES.items():
        path = repo / rel
        if not path.exists():
            continue
        frame = pd.read_csv(path, sep="\t").drop_duplicates("Condition_ID")
        frame = frame.set_index("Condition_ID")
        # EVERY timepoint, not the first one that exists. Keeping only t1 made this
        # script report a clean tree over three columns already PROVEN contradicted:
        # joined_t2_means/joined_t3_means and mc_pareto_membership all match t2/t3, so a
        # t1-only reference set could not see any of them. Caught by running it against
        # known-bad data rather than trusting a green result — a check validated only on
        # data expected to pass is not validated at all.
        for t in (1, 2, 3):
            col = col_tpl.format(t=t)
            if col in frame.columns:
                refs[f"{label} t{t}"] = frame[col].dropna()
    return refs


def iter_tables(root: Path) -> list[Path]:
    """Every tabular artifact under `root`, archives excluded."""
    found = []
    for pattern in ("**/*.tsv", "**/*.csv"):
        for path in root.glob(pattern):
            if any(marker in str(path) for marker in ARCHIVE_MARKERS):
                continue
            found.append(path)
    return sorted(found)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="outputs", help="tree to scan (default: outputs)")
    ap.add_argument(
        "--must-check",
        action="store_true",
        help="exit non-zero if the references are missing, instead of reporting a loud skip",
    )
    args = ap.parse_args()

    root = (REPO / args.root) if not Path(args.root).is_absolute() else Path(args.root)
    refs = load_references(REPO)

    # Both WAVELENGTHS must be present, not merely two series — six series all from the
    # 740 nm file would satisfy a bare count while making every comparison one-sided.
    labels = {key.split()[0] for key in refs}
    if len(labels) < 2:
        print("  ⚠️  CANNOT CHECK — this is NOT a pass.")
        print(f"     Found {len(labels)} of 2 reference WAVELENGTHS ({sorted(labels) or 'none'});")
        print("     both are needed, since a contradiction is only visible as a mismatch.")
        print("     They live under outputs/, which is gitignored, so a fresh checkout has")
        print("     nothing to check. Run the round-2 analyses first, or pass --root.")
        return 1 if args.must_check else 0

    tables = iter_tables(root)
    if not tables:
        print(f"  ⚠️  CANNOT CHECK — no tables under {root}. This is NOT a pass.")
        return 1 if args.must_check else 0

    rel = lambda p: str(p).replace(f"{REPO}/", "")  # noqa: E731
    problems: list[tuple[Path, str]] = []
    unverifiable: list[tuple[Path, list[str]]] = []
    scanned = 0
    declaration_checked = 0
    for path in tables:
        try:
            frame = pd.read_csv(path, sep="\t" if path.suffix == ".tsv" else ",")
        except Exception:
            continue
        if "Condition_ID" not in frame.columns:
            # Value identity needs a shared key to join on. Report these rather than
            # dropping them: a file carrying a wavelength-asserting column that this
            # check CANNOT evaluate is a coverage limit, and a silent skip would let the
            # summary read as "clean" over files never examined — the shape of the claim
            # this whole guard exists to stop.
            named = columns_asserting_wavelength(frame.columns)
            if named:
                # #209 option 2: no key to value-join on, but an ancestor
                # sidecar's declared wavelength can still contradict (or
                # vindicate) the column NAMES — the producer guard applied
                # to nested files. Only files with neither key nor
                # declaration remain unverifiable.
                nm = declared_wavelength_for(path, stop=root)
                if nm is not None:
                    declaration_checked += 1
                    try:
                        assert_labels_match_wavelength(named, nm, context=rel(path))
                    except WavelengthLabelError as e:
                        problems.append((path, str(e)))
                else:
                    unverifiable.append((path, named))
            continue
        frame = frame.drop_duplicates("Condition_ID").set_index("Condition_ID")
        scanned += 1
        for hit in scan_frame_for_contradictions(frame, refs):
            problems.append((path, hit.render()))

    print(f"  Scanned {scanned} keyed table(s) under {rel(root)}; "
          f"{declaration_checked} more checked by directory declaration (#209); "
          f"{len(tables) - scanned - declaration_checked} had neither key nor declaration.")

    if unverifiable:
        print(
            f"\n  ⚠️  {len(unverifiable)} file(s) carry a wavelength-asserting column that "
            f"this check CANNOT evaluate,\n      because they have no Condition_ID to join "
            f"against the references. NOT a clean result for these:\n"
        )
        for path, named in unverifiable:
            print(f"    {rel(path)}\n        {named}")
        print(
            "\n      Some cannot be checked this way even in principle — a GP prediction "
            "grid\n      is indexed by design point, not by condition, so it equals no "
            "source series.\n      Their names are covered by #207 (the nested rename), "
            "not by value identity."
        )

    if not problems:
        print("\n  No column name asserts a wavelength its own values contradict.")
        return 0

    print(f"\n  ❌ {len(problems)} contradicted column(s) — the name claims one "
          f"wavelength, the values ARE another:\n")
    for path, detail in problems:
        print(f"    {rel(path)}\n        {detail}")
    print(
        "\n  These are not renamed by scripts/postprocess_measurement_data.py, which "
        "globs\n  top-level *.tsv only. Tracked as gap:od600_is_a_placeholder_name."
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
