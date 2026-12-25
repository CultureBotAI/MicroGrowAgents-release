# Citation updates of the two ingredient tables (2026-12-04)

These files list, for every cited statement of the two ingredient tables, whether the cited DOI
exists, whether Crossref lists a notice for it, and what the source review of corpus 2026-09-19.1
found. They are published beside the tables in the post-submission release.

**The tables are unchanged.** As in [`ERRATA.json`](../../curated_inputs/ERRATA.json), the frozen
files keep their bytes and the corrections are published separately:

| Table | SHA-256 | Updates |
|---|---|---|
| `data/processed/mp_medium_ingredient_properties_with_roles.csv` (the roles table) | `67e0fe41…` | `roles_table_citation_updates.tsv` |
| `data/raw/mp_medium_ingredient_properties_original.csv` (the original sheet) | `2f04e9e8…` | `original_sheet_citation_updates.tsv` |

[`summary.json`](summary.json) has the full hashes and the counts.

## Use the candidates with care

A `citation_update` that starts with `candidate` names the paper the review used in place of the
cited one, in `other_supporting_doi`. That column holds a URL when the paper has no DOI. A candidate
stays a candidate until a person has checked it, so `checked_by_person` is `no`. The review was
model-assisted and is not an independent human validation (its `review_method`). It read only
the abstract for 127 of its 240 evidence items.

## A kept citation supports the review's statement, not always the table's

`citation_update` concerns the citation only. `statement_in_review` says what the review did to
the statement:
- `kept, within its recorded scope` (`retain_scoped`);
- `narrowed: the review adopted a revised statement` (`revise_scoped`);
- `background only: the source is secondary` (`secondary_context`);
- `set aside: …` (the `exclude_*` dispositions).

**Where a citation is kept**, the cited paper supports the narrowed statement or serves as
background. It does not support the table's own wording. The narrowed statements are in the
review ledger, under the same `row_id`.

| Kept citation, by statement | Roles table | Original sheet |
|---|---|---|
| kept, within its recorded scope | 11 | 6 |
| narrowed by the review | 108 | 102 |
| background only | 18 | 14 |
| **Kept citations** | **137** | **122** |

## What was checked

- **DOIs.** Every DOI the review's sources carry, and every DOI the original sheet cites, was
  looked up in Crossref on 2026-12-04, anonymously ([`doi_lookups.json`](doi_lookups.json)).
  - A DOI counts as absent only when Crossref and doi.org both answer 404. Twenty-two are
    absent, the 22 sources the ledger marks `identity_confirmed: false`.
  - Two retracted papers were looked up first as controls, and both came back with their
    retractions.
  - No cited DOI has a retraction. One has a correction notice: `10.1371/journal.pcbi.1008024`,
    on a statement the review set aside.
- **Roles table.** One row per statement of the review ledger (403). `citation_status` compares
  the cited DOIs with the papers the review used. Its first seven columns are those of the listing
  the manuscript session made on 2026-12-04, and they match it row for row.
- **Original sheet.** 400 statements have a citation column, of which 309 cite a DOI and 91
  cite "N/A". The sheet's `Concentration` and `Solubility` columns have no citation column and are
  not counted.
  - 308 cited statements have the same ingredient, statement and citation cell as a reviewed cell
    of the roles table, so they take that cell's result. Its "Metabolic Role" column is the roles
    table's "Cellular Role".
  - The remaining statement cites another paper than the roles table does. Its DOI was checked
    only.

| Citation update | Roles table | Original sheet |
|---|---|---|
| keep the cited paper (see above for what it supports) | 137 | 122 |
| candidate: the review used a different paper | 59 | 41 |
| candidate: the cited DOI does not exist, and the review used a different paper | 33 | 33 |
| none proposed: the review set the statement aside | 174 | 112 |
| not reviewed: DOI checked only | 0 | 1 |
| **Cited statements** | **403** | **309** |

## How they were made

1. `scripts/adhoc/lookup_ingredient_dois_20261204.py` looks up the DOIs.
2. `scripts/adhoc/build_ingredient_citation_updates_20261204.py` writes the two tables and the
   summary. `--check` rebuilds them and compares; `tests/test_ingredient_citation_updates.py`
   runs it.

## Licence

The owner decided on 2026-12-04 that the two tables can carry CC BY 4.0, the licence the project
gives its own data (the #722 plan). These update files carry it as well. The pinned
[`NOTICE.md`](../../curated_inputs/NOTICE.md) still calls CC BY 4.0 planned. It is not changed,
and for these tables the record below sets the terms. The decision is recorded in
[`ingredient_tables_licence_2026-12-04.json`](../ingredient_tables_licence_2026-12-04.json).
`doi_lookups.json` repeats Crossref's bibliographic metadata (titles, years and notices) as
facts, with attribution to [Crossref](https://www.crossref.org/).
