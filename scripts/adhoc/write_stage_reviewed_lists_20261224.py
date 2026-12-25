#!/usr/bin/env python3
"""Write the two reviewed lists of the 2026-12-24 stage from its scans and the 2026-12-23 lists.

Purpose: the stage checks compare two scans with reviewed lists. The new stage holds the members of
    the 2026-12-23 one, with the five manifest copies and their record built again (#2337) and one
    member added: the archive of the evaluation reports that the units account indexes (#2338).
    The copies have the matches they had, under their new names. The archive is stored
    uncompressed, so both scans read its files, and each match in it was read in place:
      - one figure label of the 740 nm scan, in the completed-execution report's summary. It is a
        value of the project's own reference surface, which the code release also ships;
      - two places where the private-strings scan leaves out the release's placeholder for a user
        name: the masked copy of the preservation receipt, and the README that describes it.
    Each scan must find what the 2026-12-23 list records, these matches, and nothing else. Any other
    difference is refused, because a new match needs a review. The streams of the archive's two PDF
    files are compressed, so their text is taken out and scanned too, and a match there is refused.
Inputs:  --scans, the folder the driver's step ``scans`` made; the tracked 2026-12-23 lists.
Outputs: provenance/deposit/art_740_stage_mentions_20261224.json and
         provenance/deposit/private_strings_stage_mentions_20261224.json (must not exist).
It runs in the development repository only: the public tree has neither the earlier lists nor the scans.
Serves:  #2338 (deposit #1411). Date: 2026-12-24.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from scripts.adhoc.prepare_deposit_candidate_20261224 import (  # noqa: E402
    CANDIDATE_ID,
    RECORDED,
    REPORTS_ARCHIVE,
)

LISTS = {
    "740": "provenance/deposit/art_740_stage_mentions_{}.json",
    "private": "provenance/deposit/private_strings_stage_mentions_{}.json",
}
EARLIER, NOW = "20261223", "20261224"
KINDS = ("hashes", "names", "records", "phrases", "figures")
#: What the driver takes out of the archive's two PDF files: the text and the document information of each.
PLOT_TEXT_FILES = 4
#: The one label of the 740 nm scan that the new archive matches, and how often.
NEW_FIGURE = ("reported feature importance of one factor", 1)
NEW_NOTE = (
    "Unrelated: the reports are stored uncompressed, so the scan reads them. The one match is in the "
    "summary of the completed-execution report (summary.json): a PQQ value of the project's reference "
    "surface, the loss of R2 when the factor leaves a quadratic fit, which begins with the same "
    "digits. The code release ships the same value in "
    "provenance/prereg/response_surface_reference_v1.json, frozen on 2026-09-11, and the reviewed list "
    "of the public tree records it as unrelated. Read in place on 2026-12-24."
)
#: What the private-strings scan leaves out in the new archive, by part: one placeholder in each.
NEW_NOT_COUNTED = {
    "README.txt": (
        "The archive's README gives the masked form of a home path once, where it says how the copy "
        "of the preservation receipt differs from the held file (read in place on 2026-12-24)."
    ),
    "outputs/913-completed-ladder-preservation-20260915T0546Z.masked.json": (
        "The masked copy's one home path, with the release's placeholder in place of the user name "
        "(owner decision of 2026-12-23, #2338)."
    ),
}
#: Text replaced in both earlier lists: the candidate, its driver, the copies and their record, and
#: what the 740 nm list says of the archives.
RENAMED = (
    ("stage of the 2026-12-23 deposit candidate", "stage of the 2026-12-24 deposit candidate"),
    ("mint_deposit_candidate_20261223.sh", "mint_deposit_candidate_20261224.sh"),
    ("data/provenance/deposit_views/2026-12-21/", "data/provenance/deposit_views/2026-12-24/"),
    ("provenance/deposit/manifest_views_2026-12-22.json", "provenance/deposit/manifest_views_2026-12-24.json"),
    (
        "The archive of trial records, the archive of the ingredient tables' terms and the archive of "
        "the fault-review surveys are stored uncompressed",
        "The archive of trial records, the archive of the ingredient tables' terms, the archive of "
        "the fault-review surveys and the archive of the evaluation reports are stored uncompressed",
    ),
    (
        "their 34 parts were unzipped and searched with the same scan on 2026-12-23, and nothing was found.",
        "their 34 parts were unzipped and searched with the same scan on 2026-12-23, and nothing was "
        "found. The fourth is new on 2026-12-24: its JSON and TSV files and its README are searched in "
        "it and have one match (notes). The streams of its two PDF files are compressed: their text "
        "and document information were taken out and searched with the same scan on 2026-12-24, and "
        "nothing was found. Its two PNG files show the same two plots as images, which no scan reads; "
        "both were looked at: they plot the cohort's factor-selection scores and rule components and "
        "name neither ART run.",
    ),
    (
        "The hits in the archive of trial records were read in place (notes).",
        "The hits in the archive of trial records and the one hit in the archive of the evaluation "
        "reports were read in place (notes).",
    ),
)


def earlier(text: str) -> dict[str, Any]:
    """An earlier list, with this candidate's names."""
    for old, new in RENAMED:
        text = text.replace(old, new)
    return {**json.loads(text), "reviewed": RECORDED}


def check_plot_text(report: dict[str, Any]) -> None:
    """Refuse the scan of the two plots' text unless it read every file and found nothing."""
    if report["files_read"] != PLOT_TEXT_FILES:
        raise ValueError(f"plot text: {report['files_read']} files read, not {PLOT_TEXT_FILES}")
    if report.get("skipped_large"):
        raise ValueError("plot text: a file was not read")
    found = {kind: {label: files for label, files in report[kind].items() if files} for kind in KINDS}
    if any(found.values()):
        raise ValueError(f"plot text: the scan finds {sorted(kind for kind in found if found[kind])}")


def list_740(report: dict[str, Any], plot_text: dict[str, Any], text: str) -> dict[str, Any]:
    """The 740 nm list: the earlier one and the archive's one match, if the scans find just that."""
    check_plot_text(plot_text)
    new = earlier(text)
    label, count = NEW_FIGURE
    new["figures"][label] = {**new["figures"].get(label, {}), REPORTS_ARCHIVE: count}
    new["notes"][REPORTS_ARCHIVE] = NEW_NOTE
    for kind in KINDS:
        found, reviewed = ({k: v for k, v in part[kind].items() if v} for part in (report, new))
        if found != reviewed:
            raise ValueError(f"740 scan: {kind} differ from the reviewed ones")
    skipped = [sorted(row["path"] for row in part["skipped_large"]) for part in (report, new)]
    if skipped[0] != skipped[1]:
        raise ValueError("740 scan: the members not read differ from the reviewed ones")
    return new


def list_private(report: dict[str, Any], text: str) -> dict[str, Any]:
    """The private-strings list: the earlier one and the archive's two placeholders, for this candidate."""
    if report["candidate_id"] != CANDIDATE_ID or not report["bound_to_candidate"]:
        raise ValueError(f"private strings: the report is not bound to {CANDIDATE_ID}")
    if report["errors"] or not report["every_member_read_whole"]:
        raise ValueError("private strings: a member was not read whole")
    new = {**earlier(text), "candidate_id": CANDIDATE_ID, "members_scanned": report["members"]}
    new["not_counted"][REPORTS_ARCHIVE] = {
        part: {"placeholder": {"count": 1, "note": note}} for part, note in NEW_NOT_COUNTED.items()
    }

    def counts(section: dict[str, Any]) -> dict[tuple[str, str, str], tuple[int, int | None]]:
        return {
            (member, part, kind): (entry["count"], entry.get("distinct"))
            for member, parts in section.items()
            for part, kinds in parts.items()
            for kind, entry in kinds.items()
        }

    for section in ("hits", "not_counted"):
        if counts(report[section]) != counts(new[section]):
            raise ValueError(f"private strings: {section} differ from the reviewed ones")
    return new


def main() -> int:
    """Write both lists."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--scans", type=Path, required=True)
    args = parser.parse_args()

    def report(name: str) -> dict[str, Any]:
        loaded: dict[str, Any] = json.loads((args.scans / f"scan-{name}.json").read_text(encoding="utf-8"))
        return loaded

    def tracked(name: str) -> str:
        return (REPO / LISTS[name].format(EARLIER)).read_text(encoding="utf-8")

    made = {
        "740": list_740(report("740"), report("740-report-plot-text"), tracked("740")),
        "private": list_private(report("private"), tracked("private")),
    }
    # Written only when both are accepted.
    for name, new in made.items():
        with (REPO / LISTS[name].format(NOW)).open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(new, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"written": [path.format(NOW) for path in LISTS.values()]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
