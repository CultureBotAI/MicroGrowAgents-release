#!/usr/bin/env python3
"""Write the record of the terms the bench operator stated on 2026-11-30 (#1787, #1846).

Purpose: the person who ran ART's 590 nm run, who is also the bench operator
    (agent:expert_naseem), answered the owner's terms requests of 2026-11-30 in two
    replies the same day (US Pacific time). This script records both as their statements,
    with the identity of every file they cover: deposit members are read from the
    2026-11-26 candidate, tracked files are hashed here, and the Round-1 files are read from
    frozen_baseline.json where it pins them and checked against the local copies under
    --data-root. The three Nd plate tables are pinned nowhere, so their local identity is
    recorded and says so. The statements below are given as that person made them, in
    messages held outside this repository; what is this repository's own check, inference
    or the owner's decision is labelled as such.
Inputs:  --candidate  provenance/deposit/candidate_2026-11-26.json;
         --run-folder provenance/art_590_run/ (the five released run files);
         --tables     provenance/art_590_prediction_errors/inputs/ (the two tracked tables);
         --baseline   frozen_baseline.json (the pinned identities of the Round-1 files);
         --data-root  a checkout whose data/ holds the Round-1 files; each pinned file must
                      equal its pin, or the script stops;
         --output     the record; it refuses to overwrite an existing file unless --replace.
Output:  provenance/deposit/operator_terms_2026-11-30.json.
Serves:  #1787, #1846, #1853, #1411, #1572, #1778. Date: 2026-11-30.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

DATE = "2026-11-30"
REPO = Path(__file__).resolve().parents[2]
RUN_FILES = (
    "config_used.json",
    "state.json",
    "excluded_wells.csv",
    "environment_freeze.txt",
    "DECISION_RECORD.md",
)
TABLES = ("art_training_590.csv", "art_cv_590.csv")
R1_GROWTH = "data/experimental/plate_designs_v10_maxprooptblock_long__results"
R1_ND = "data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran"
ROUND1_WORKBOOKS = (
    f"{R1_GROWTH}/BER_CMM_results_v1.xlsx",
    f"{R1_ND}/plate_designs_v10_maxprooptblock_long__results_asezuran.xlsx",
)
ROUND1_GROWTH_PLATES = tuple(f"{R1_GROWTH}/plate{i}.tsv" for i in (1, 2, 3))
ROUND1_ND_PLATES = tuple(f"{R1_ND}/plate{i}.tsv" for i in (1, 2, 3))
PATCH_DESCRIPTION = (
    "The run used ART commit ac26b2a986ea6783d531affbfe0a9f4b54121154 with one uncommitted "
    "local change, which only lets the parallel-tempering search's temporary-file cleanup "
    "ignore files that are missing. It does not affect model fitting or cross-validation."
)
STATED = "stated by the operator"


def tracked(path: Path) -> dict[str, Any]:
    """Identity of a tracked file."""
    return {
        "repository_path": path.resolve().relative_to(REPO).as_posix(),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "size_bytes": path.stat().st_size,
    }


def member(item: dict[str, Any]) -> dict[str, Any]:
    """Identity of a deposit member, as the candidate records it."""
    return {key: item[key] for key in ("repository_path", "sha256", "size_bytes")}


def frozen_pins(baseline: Path) -> dict[str, str]:
    """Path to SHA-256 for every entity frozen_baseline.json pins."""
    pins: dict[str, str] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("path"), str) and isinstance(node.get("sha256"), str):
                pins[node["path"]] = node["sha256"]
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads(baseline.read_text()))
    return pins


def local(path: str, data_root: Path) -> dict[str, Any]:
    """Identity of a local file under the data root."""
    target = data_root / path
    return {
        "repository_path": path,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "size_bytes": target.stat().st_size,
    }


def pinned(path: str, pins: dict[str, str], data_root: Path) -> dict[str, Any]:
    """Identity of a pinned local file, checked against its pin."""
    entry = local(path, data_root)
    if pins.get(path) != entry["sha256"]:
        raise SystemExit(f"{path}: local SHA-256 does not equal frozen_baseline.json's pin")
    return entry


def unpinned(path: str, pins: dict[str, str], data_root: Path) -> dict[str, Any]:
    """Identity of a local file that nothing pins yet; stop if a pin has appeared."""
    if path in pins:
        raise SystemExit(f"{path}: now pinned in frozen_baseline.json; record it as pinned")
    return local(path, data_root)


def main() -> None:
    """Assemble the record."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    for name in ("candidate", "run_folder", "tables", "baseline", "data_root", "output"):
        parser.add_argument(f"--{name.replace('_', '-')}", dest=name, type=Path, required=True)
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    if args.output.exists() and not args.replace:
        raise FileExistsError(f"refusing to overwrite {args.output}")
    items = json.loads(args.candidate.read_text())["payload_items"]
    delivered = [member(i) for i in items if i["terms_profile"] == "round2_delivered_collection"]
    round1 = [member(i) for i in items if i["group"] == "round1_results"]
    inherited = [
        member(i)
        for i in items
        if any("#1411" in str(o) or "#1572" in str(o) for o in i.get("open_items", []))
    ]
    if (len(delivered), len(round1), len(inherited)) != (4, 5, 10):
        raise SystemExit(
            f"unexpected candidate groups: {len(delivered)}, {len(round1)}, {len(inherited)}"
        )
    pins = frozen_pins(args.baseline)
    workbooks = [pinned(path, pins, args.data_root) for path in ROUND1_WORKBOOKS]
    plates = [pinned(path, pins, args.data_root) for path in ROUND1_GROWTH_PLATES]
    plates += [unpinned(path, pins, args.data_root) for path in ROUND1_ND_PLATES]
    record = {
        "schema_version": 2,
        "record": "Terms stated on 2026-11-30 (US Pacific) by the bench operator, who also ran ART's 590 nm run",
        "issue": "#1787",
        "related": ["#1411", "#1439", "#1572", "#1778", "#1846", "#1850", "#1852", "#1853"],
        "stated_by": (
            "agent:expert_naseem: the bench operator, who also ran ART's 590 nm run "
            "(named by the owner on 2026-11-29, #1832)"
        ),
        "stated_on": DATE,
        "replies": {
            "first": {
                "sent_utc": "2026-11-30T20:02Z",
                "answers": "the owner's terms request of 2026-11-30",
            },
            "second": {
                "sent_utc": "2026-12-01T00:05Z",
                "answers": "the owner's follow-up of 2026-11-30 on the Round-1 data and on the ART files",
            },
        },
        "route": (
            "Two replies to the owner's requests of 2026-11-30, both sent on 2026-11-30 US Pacific "
            "time. The messages are held outside this repository; this record gives their content "
            "as that person's statements."
        ),
        "licence": "CC BY 4.0",
        "covered": [
            {
                "group": "round2_delivered_collection",
                "what": "The four Round-2 analysis files the operator delivered (the candidate's terms profile of that name).",
                "basis": STATED,
                "reply": "first",
                "files": delivered,
            },
            {
                "group": "round1_results",
                "what": (
                    "This project's five files computed from the Round-1 data, four tables and their "
                    "run record, which the request called five small tables (#1778)."
                ),
                "basis": STATED,
                "reply": "first",
                "files": round1,
            },
            {
                "group": "art_590_tables",
                "what": "The 590 nm run's training table and cross-validated metrics, tracked with the prediction-error analysis.",
                "basis": STATED,
                "reply": "first",
                "files": [tracked(args.tables / name) for name in TABLES],
            },
            {
                "group": "art_590_run",
                "what": (
                    "The run's configuration, its state record (the stage times), its excluded "
                    "wells, a package list written on 2026-11-28 from the ART image the operator "
                    "identifies as the run's, and its decision record."
                ),
                "basis": STATED,
                "reply": "first",
                "files": [tracked(args.run_folder / name) for name in RUN_FILES],
            },
            {
                "group": "round1_data",
                "what": (
                    "The two Round-1 (DBTL0) workbooks as delivered: the plate-reader (growth) "
                    "workbook and the arsenazo workbook. Identities are frozen_baseline.json's pins."
                ),
                "basis": STATED,
                "reply": "second",
                "note": (
                    "The follow-up said that the operator had already agreed the data can go into "
                    "the deposit and asked only about the licence; the reply confirms the licence "
                    "and does not dispute that premise."
                ),
                "checked_here": (
                    "This repository's own check, not the operator's statement: the arsenazo "
                    "workbook is byte-identical to the copy in the operator's dbtl0 folder "
                    "(docs/EXPERIMENTALIST_QS_RESOLVED.md, hashed on 2026-11-04). The plate-reader "
                    "workbook is linked to the reply by its name, BER_CMM_results_v1.xlsx."
                ),
                "files": workbooks,
            },
        ],
        "inherited": [
            {
                "group": "cited_results",
                "basis": (
                    "inference, not stated by the operator: these project-authored result files "
                    "derive from the delivered Round-2 collection, and their only open terms item "
                    "was that collection's (#1411, #1572)"
                ),
                "files": inherited,
            },
            {
                "group": "round1_plate_tables",
                "basis": (
                    "inference, not stated by the operator: that the two workbooks' CC BY 4.0 "
                    "carries over to the six plate tables this project extracted from them, which "
                    "the Round-1 analyses read: the growth tables from the plate-reader workbook "
                    "(scripts/extract_plate_sheets_to_tsv.py) and the Nd tables from the arsenazo "
                    "workbook (scripts/convert_ree_xlsx_to_plates.py). Depositing them is the "
                    "owner's decision of 2026-11-30 (#1846)."
                ),
                "notes": (
                    "The growth tables are pinned in frozen_baseline.json. The Nd tables are not "
                    "pinned anywhere; their identities here are the local files' on 2026-11-30. "
                    "The Nd tables name their columns OD600_t1 to OD600_t3 although they hold Nd "
                    "values; their folder marks its measurement type as Nd_uM."
                ),
                "files": plates,
            },
        ],
        "excluded": [
            {
                "file": "art_src_local_patch.diff",
                "where": "ART_590nm/results/dbtl3_590/ in the run's archive; not tracked here",
                "reply": "first",
                "reason_as_stated": (
                    "It contains lines of the ART source code, which is distributed by JBEI under a "
                    "non-commercial academic licence (patent pending), so I can't release it under "
                    "CC BY. Please leave it out of the deposit and describe it instead."
                ),
                "described_instead": PATCH_DESCRIPTION,
            },
            {
                "file": "ART_590nm_dbtl3_run.zip",
                "where": "the run's archive, kept outside this repository",
                "reply": "second",
                "reason_as_stated": (
                    "A copy is also inside ART_590nm_dbtl3_run.zip, so please don't deposit that "
                    "zip as it is."
                ),
                "scope": (
                    "Only the archive as it is. The run files released on 2026-11-30 are tracked and "
                    "deposited separately."
                ),
            },
        ],
        "not_covered": [
            {
                "what": "The Round-1 (DBTL0) data itself",
                "why": (
                    "The first request said that it was not in the deposit, so the first reply does "
                    "not cover it. The owner then decided to deposit it (#1846)."
                ),
                "superseded": "the second reply covers the two workbooks (group round1_data)",
            },
            {
                "what": "Attribution text",
                "why": (
                    "Not asked for in either request, and not given. The owner's decision of "
                    "2026-10-25 requires explicit operator terms and attribution text for the "
                    "delivered Round-2 files (#1411)."
                ),
            },
        ],
        "art_files": {
            "first_reply": (
                "The folder has some ART files which we may not be able to release; "
                "we will have to remove them."
            ),
            "second_reply": {
                "cannot_be_released": [
                    "results/dbtl3_590/art_src_local_patch.diff in the 590 nm run folder: it contains ART source lines",
                    "ART_590nm_dbtl3_run.zip as it is, because it holds a copy of that change",
                ],
                "may_also_be_left_out": [
                    "590 nm run: results/dbtl3_590/art_output/art.cpkl, art_exploitation.cpkl and "
                    "art_exploration.cpkl, and the checkpoints/ folder (the saved ART model objects)",
                    "740 nm run: REE/results/dbtl3/art.cpkl",
                ],
                "reason_given": (
                    "for the local change, which contains ART source lines (the first reply states "
                    "ART's licence), and for the archive, because it holds a copy of that change; "
                    "none is given for the model objects"
                ),
            },
            "note": (
                "Searched on 2026-11-30 by file name with git ls-files and in the 2026-11-26 "
                "candidate: none of these is a tracked file or named in that candidate. The "
                "operator's 740 nm model is presumably the same file as this repository's archived "
                "740 nm model in the frozen supporting-artifacts archive, which is shared by link; "
                "that identity is not checked. After a correction, the owner decided on 2026-11-30 "
                "that the archived model stays shared until submission (#1439); a removal plan "
                "(#1850) was closed. The owner also decided on 2026-11-30 to deposit the 590 nm "
                "run's three model objects (art.cpkl, art_exploitation.cpkl and "
                "art_exploration.cpkl) under CC BY 4.0, for which the operator has stated no terms, "
                "without the checkpoints/ folder (#1852)."
            ),
        },
        "derived_from": [
            "provenance/deposit/candidate_2026-11-26.json",
            "provenance/art_590_run/",
            "provenance/art_590_prediction_errors/inputs/",
            "frozen_baseline.json",
        ],
        "script": "scripts/adhoc/build_operator_terms_record_20261130.py",
    }
    args.output.write_text(
        json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
