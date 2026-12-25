#!/usr/bin/env python3
"""Build the citation updates of the two ingredient tables, beside them and without changing them.

Purpose: list, per cited statement, whether its DOI exists, which notices Crossref lists for it,
         and whether the source review of corpus 2026-09-19.1 used the cited paper, another paper
         or none. The frozen tables are not changed: as in provenance/curated_inputs/ERRATA.json,
         the updates are published beside them. A different paper is only a candidate until a
         person has checked it, because the review was model-assisted and read only the abstract
         for 127 of its 240 evidence items.
Inputs:  the review ledger and the roles table's tracked copy (historical.csv), both in
         provenance/corpus/ingredient_properties/2026-09-19.1/; the original sheet,
         data/raw/mp_medium_ingredient_properties_original.csv under --data-root (refused unless it
         matches ORIGINAL_SHA256); doi_lookups.json, from scripts/adhoc/lookup_ingredient_dois_20261204.py.
Outputs: in provenance/deposit/ingredient_citation_updates_2026-12-04/:
         roles_table_citation_updates.tsv, original_sheet_citation_updates.tsv and summary.json.
         --check rebuilds them in memory and fails if a committed file differs; without the
         original sheet it checks the roles table's files only.
Method:  the roles table's rows and statuses follow the manuscript session's listing of
         2026-12-04 (403 rows). A statement of the original sheet takes the review's result only
         when its ingredient, statement and citation cell are those of a reviewed roles-table
         cell; its "Metabolic Role" column is the roles table's "Cellular Role". Any other cited
         statement of the original sheet has its DOI checked only.
Serves:  the citation updates of the ingredient tables (#1411, #1917). Date: 2026-12-04.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
CORPUS = REPO_ROOT / "provenance/corpus/ingredient_properties/2026-09-19.1"
LEDGER = CORPUS / "ledger.json"
ROLES = CORPUS / "historical.csv"
ROLES_SHA256 = "67e0fe413ac879005eb878f49879e54b1673ec8299dba729bb3bed184918804e"
ORIGINAL = "data/raw/mp_medium_ingredient_properties_original.csv"
ORIGINAL_SHA256 = "2f04e9e8014c1e7891e1344b147f35612aa3b3183a4194c66a6a335b2b223b3c"
OUT = REPO_ROOT / "provenance/deposit/ingredient_citation_updates_2026-12-04"
LOOKUPS = OUT / "doi_lookups.json"
DOI = re.compile(r"10[.][0-9]{4,9}/[^\s;,]+")
#: The original sheet's column name -> the roles table's, where they differ.
RENAMED = {"Metabolic Role": "Cellular Role"}
#: Dispositions under which the review kept a (narrowed) statement.
KEPT = {"retain_scoped", "revise_scoped", "secondary_context"}
SUPPORTS = "cited paper supports the (narrowed) claim"
#: What to do with the citation, by citation_status. It concerns the citation only; what the review
#: did to the statement itself is statement_in_review (#1934).
CITATION_UPDATE = {
    SUPPORTS: "keep the cited paper",
    SUPPORTS + "; extra paper also used": "keep the cited paper",
    "reviewed source is a different paper": "candidate: cite other_supporting_doi instead (not checked by a person)",
    "dead DOI, reviewed source exists": "candidate: cite other_supporting_doi instead; the cited DOI does not exist (not checked by a person)",
    "dead DOI, no reviewed source": "the cited DOI does not exist and the review used no other paper",
    "no reviewed support": "none proposed: the review set the statement aside",
}
#: What the review did to the statement, by disposition (docs/INGREDIENT_CORPUS.md). A kept citation
#: supports the review's narrowed statement, or serves as background, not the table's wording (#1934).
STATEMENT = {
    "retain_scoped": "kept, within its recorded scope",
    "revise_scoped": "narrowed: the review adopted a revised statement",
    "secondary_context": "background only: the source is secondary",
    "exclude_unsupported": "set aside: unsupported",
    "exclude_conflict": "set aside: the evidence conflicts",
    "exclude_pending_primary_review": "set aside: awaiting a primary source",
    "exclude_unresolved": "set aside: unresolved",
}
ROLES_COLUMNS = ["row_id", "ingredient", "property", "cited_doi", "review_disposition", "citation_status",
                 "other_supporting_doi", "cited_doi_not_found", "notices", "statement_in_review",
                 "citation_update", "checked_by_person"]
ORIGINAL_COLUMNS = ["ingredient", "property", "cited_doi", "cited_doi_not_found", "notices",
                    "same_cell_in_roles_table", "roles_table_row_id", "review_disposition", "citation_status",
                    "other_supporting_doi", "statement_in_review", "citation_update", "checked_by_person"]
NOT_REVIEWED = "not reviewed: the roles table cites another paper for this statement; the DOI was checked only"
#: Columns of the original sheet that hold statements but have no citation column (#1936).
NO_CITATION_COLUMN = ["Concentration", "Solubility"]


def normalise(doi: str) -> str:
    return doi.lower().rstrip(".)")


def cited(cell: str) -> list[str]:
    """The DOIs of a citation cell, sorted, once each (as the listing of 2026-12-04 has them)."""
    return sorted({normalise(d) for d in DOI.findall(cell or "")})


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_table(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.reader(handle))


def statements(table: list[list[str]]) -> dict[tuple[str, str], tuple[str, str]]:
    """(ingredient, property) -> (statement, citation cell), for every column followed by its citation column."""
    head, cells = table[0], {}
    for row in table[1:]:
        if not row[1]:
            continue
        for index, name in enumerate(head[:-1]):
            if name not in ("Priority", "Component") and "DOI" not in name and "DOI" in head[index + 1]:
                cells[(row[1], name)] = (row[index], row[index + 1])
    return cells


def uncited_columns(table: list[list[str]]) -> list[str]:
    """Statement columns with no citation column after them."""
    head = table[0]
    return [name for index, name in enumerate(head) if name not in ("Priority", "Component") and "DOI" not in name
            and (index + 1 == len(head) or "DOI" not in head[index + 1])]


class Lookups:
    """The DOI look-ups: whether a DOI exists, and the notices Crossref lists for it."""

    def __init__(self, records: dict[str, Any]) -> None:
        self.records = records

    def found(self, doi: str) -> bool:
        record = self.records[doi]
        if record["crossref"] == 200:
            return True
        if record["crossref"] == 404 and record.get("doi_org") == 404:
            return False
        raise SystemExit(f"{doi} is not settled in {LOOKUPS.name}; rerun the look-up")

    def not_found(self, dois: list[str]) -> str:
        return "; ".join(d for d in dois if not self.found(d))

    def notices(self, dois: list[str]) -> str:
        """Notices other than a record's pointer to itself, as "doi: type notice-doi"."""
        found = []
        for doi in dois:
            for update in self.records[doi].get("updated_by") or []:
                if normalise(update.get("DOI") or "") != doi:
                    found.append(f"{doi}: {update['type']} {normalise(update.get('DOI') or '')}")
        return "; ".join(dict.fromkeys(found))


def review(row: dict[str, Any], sources: dict[str, str], lookups: Lookups) -> list[str]:
    """[cited_doi, disposition, status, other_supporting_doi] for one ledger row, as the listing of 2026-12-04."""
    doi_list = cited(row["original"].get("citation_cell") or "")
    used = list(dict.fromkeys(sources.get(e["source_id"], e["source_id"]) for c in row["claims"]
                              for e in c["evidence"] if e.get("relation") == "supports"))
    used = [u for u in used if u]
    other = [u for u in used if u not in doi_list]
    dead = [d for d in doi_list if not lookups.found(d)]
    status = ("no reviewed support" if row["disposition"] not in KEPT else
              "dead DOI, reviewed source exists" if dead and used else
              "dead DOI, no reviewed source" if dead else
              "reviewed source is a different paper" if other and not set(used) & set(doi_list) else
              SUPPORTS + "; extra paper also used" if other else SUPPORTS)
    return ["; ".join(doi_list), row["disposition"], status, "; ".join(other)]


def checked(update: str) -> str:
    return "no" if update.startswith("candidate") else ""


def roles_rows(ledger: dict[str, Any], lookups: Lookups) -> list[list[str]]:
    sources = {s["source_id"]: (s["doi"].lower() if s["doi"] else s["url"]) for s in ledger["sources"]}
    rows = []
    for row in ledger["rows"]:
        doi_cell, disposition, status, other = review(row, sources, lookups)
        dois = cited(doi_cell)
        update = CITATION_UPDATE[status]
        rows.append([str(row["row_id"]), row["original"]["ingredient"], row["original"]["property"], doi_cell,
                     disposition, status, other, lookups.not_found(dois), lookups.notices(dois), STATEMENT[disposition],
                     update, checked(update)])
    return rows


def original_rows(original: list[list[str]], roles: list[list[str]], ledger: dict[str, Any],
                  reviewed: list[list[str]], lookups: Lookups) -> list[list[str]]:
    """One row per cited statement of the original sheet, in the sheet's order."""
    roles_cells = statements(roles)
    by_key = {(r["original"]["ingredient"], r["original"]["property"]): r for r in ledger["rows"]}
    result = {row[0]: row for row in reviewed}
    rows = []
    for (ingredient, prop), (statement, citation) in statements(original).items():
        dois = cited(citation)
        if not dois:
            continue
        key = (ingredient, RENAMED.get(prop, prop))
        same = roles_cells.get(key) == (statement, citation) and key in by_key
        base = [ingredient, prop, "; ".join(dois), lookups.not_found(dois), lookups.notices(dois)]
        if same:
            line = result[str(by_key[key]["row_id"])]
            rows.append([*base, "yes", line[0], line[4], line[5], line[6], line[9], line[10], line[11]])
        else:
            rows.append([*base, "no", "", "", "", "", "not reviewed", NOT_REVIEWED, ""])
    return rows


def tsv(columns: list[str], rows: list[list[str]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter="\t", lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return buffer.getvalue()


def counts(rows: list[list[str]], column: int) -> dict[str, int]:
    return dict(sorted(collections.Counter(row[column] for row in rows).items()))


def summarise(ledger: dict[str, Any], lookups: Lookups, roles_out: list[list[str]],
              original_out: list[list[str]] | None, original_cells: int | None) -> dict[str, Any]:
    absent = sorted(d for d in lookups.records if not lookups.found(d))
    extents = collections.Counter(e["extent"] for r in ledger["rows"] for c in r["claims"] for e in c["evidence"])
    summary: dict[str, Any] = {
        "record": "ingredient_citation_updates",
        "date": "2026-12-04",
        "policy": "The frozen tables are not changed. As in provenance/curated_inputs/ERRATA.json, corrections are "
                  "published beside them, for the post-submission release.",
        "candidates": "A row whose citation_update starts with 'candidate' names a paper the review used instead of "
                      "the cited one. It stays a candidate until a person has checked it (checked_by_person = no).",
        "kept_citations": "'keep the cited paper' concerns the citation only. statement_in_review says what the "
                          "review did to the statement: a narrowed or background-only statement is supported in "
                          "the review's version, not as the table words it.",
        "review": {"ledger": LEDGER.relative_to(REPO_ROOT).as_posix(), "ledger_sha256": sha256(LEDGER),
                   "method": ledger["review_method"], "evidence_items": sum(extents.values()),
                   "evidence_by_extent": dict(sorted(extents.items()))},
        "doi_lookups": {"file": LOOKUPS.name, "dois": len(lookups.records), "absent": absent,
                        "rule": "absent = Crossref 404 and doi.org 404",
                        "controls": "two retracted papers, both reported with their retraction"},
        "roles_table": {
            "table": "data/processed/mp_medium_ingredient_properties_with_roles.csv", "sha256": ROLES_SHA256,
            "tracked_copy": ROLES.relative_to(REPO_ROOT).as_posix(),
            "file": "roles_table_citation_updates.tsv", "cited_statements": len(roles_out),
            "by_status": counts(roles_out, 5), "by_statement_in_review": counts(roles_out, 9),
            "by_citation_update": counts(roles_out, 10),
            "citing_an_absent_doi": sum(bool(row[7]) for row in roles_out),
            "with_a_notice": [row[0] + ": " + row[8] for row in roles_out if row[8]],
        },
    }
    if original_out is not None:
        summary["original_sheet"] = {
            "table": ORIGINAL, "sha256": ORIGINAL_SHA256, "file": "original_sheet_citation_updates.tsv",
            "statements_with_a_citation_column": original_cells,
            "columns_without_a_citation_column": NO_CITATION_COLUMN,
            "cited_statements": len(original_out),
            "statements_citing_no_doi": (original_cells or 0) - len(original_out),
            "same_cell_in_roles_table": counts(original_out, 5),
            "by_status": counts([r for r in original_out if r[5] == "yes"], 8),
            "by_statement_in_review": counts(original_out, 10),
            "by_citation_update": counts(original_out, 11),
            "citing_an_absent_doi": sum(bool(row[3]) for row in original_out),
            "with_a_notice": [f"{row[0]} / {row[1]}: {row[4]}" for row in original_out if row[4]],
        }
    return summary


def build(data_root: Path | None) -> dict[str, str]:
    """The output files' text, by name; the original sheet's only when data_root holds it."""
    if sha256(ROLES) != ROLES_SHA256:
        raise SystemExit(f"{ROLES} does not match its pin")
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    lookups = Lookups(json.loads(LOOKUPS.read_text(encoding="utf-8"))["records"])
    reviewed = roles_rows(ledger, lookups)
    files = {"roles_table_citation_updates.tsv": tsv(ROLES_COLUMNS, reviewed)}
    original_out = original_cells = None
    if data_root is not None:
        path = data_root / ORIGINAL
        if sha256(path) != ORIGINAL_SHA256:
            raise SystemExit(f"{path} does not match its pin {ORIGINAL_SHA256}")
        original = read_table(path)
        if uncited_columns(original) != NO_CITATION_COLUMN:
            raise SystemExit(f"the original sheet's uncited columns are {uncited_columns(original)}, not {NO_CITATION_COLUMN}")
        original_cells = len(statements(original))
        original_out = original_rows(original, read_table(ROLES), ledger, reviewed, lookups)
        files["original_sheet_citation_updates.tsv"] = tsv(ORIGINAL_COLUMNS, original_out)
        summary = summarise(ledger, lookups, reviewed, original_out, original_cells)
        files["summary.json"] = json.dumps(summary, indent=1, ensure_ascii=False) + "\n"
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the ingredient tables' citation updates.")
    parser.add_argument("--data-root", type=Path, default=Path(os.environ.get("MGA_DATA_ROOT", REPO_ROOT)))
    parser.add_argument("--check", action="store_true", help="compare with the committed files instead of writing")
    args = parser.parse_args()
    root = args.data_root if (args.data_root / ORIGINAL).exists() else None
    if root is None and not args.check:
        raise SystemExit(f"{ORIGINAL} is not under {args.data_root}; it is needed to write the files")
    files = build(root)
    if args.check:
        differ = [name for name, text in files.items() if (OUT / name).read_text(encoding="utf-8") != text]
        print(json.dumps({"checked": sorted(files), "differ": differ}))
        return 1 if differ else 0
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8")
    print(json.dumps({"written": sorted(files)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
