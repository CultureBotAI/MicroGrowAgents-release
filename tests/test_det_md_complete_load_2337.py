"""#2337, #2338, #2341: what a complete KG-Microbe load changes in the Det-MD outputs, as a tracked record.

The frozen database was loaded in part (gap:kg_edges_production_load_loss) and stays the database
of record (owner decision of 2026-12-23). Neither it nor the rebuilt database is distributed, so
CI checks the record against itself and against tracked files: the archived outputs' hashes in
the current deposit candidate, the reported counts, the design file's tracked copy and the gap
record. scripts/adhoc/compare_det_md_on_rebuilt_database_20261223.py recomputes the record where
both databases are present.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

import pytest
import yaml

from scripts.adhoc import compare_det_md_on_rebuilt_database_20261223 as compare

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / compare.RECORD
DESIGN = ROOT / "provenance/ablation_prereg_v1/factors_v15_maxpro.json"
DESIGN_SHA256 = "5ccb0083e382b5ece7381e115e5b979c8c96456c3b7935f09b5fc4ad174614d4"
GAP = ROOT / "provenance/gaps/kg_edges_production_load_loss.yaml"
COUNTS = ROOT / "provenance/reproduction/reported_counts_2026-12-03.json"
REGISTRY = ROOT / "provenance/deposit/release_scope_2026-11-16.json"
FACTORS = ["Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ"]
#: outputs/ablation_det_md_chemical_identity/METRICS.json, as provenance/exploratory/
#: knowledge_layer_attribution_v1.yaml also records it.
METRICS_SHA256 = "e32e62c464082e869e8a7c20ac50119a7136d1ba25be69bdd1e51686d2f315f2"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def arm(media: int, factors: list[tuple[str, int, int, float]]) -> dict:
    return {"media_count": media, "factors": [
        {"name": name, "n_media": n_media, "n": n, "p25": median / 2, "median": median, "p75": median * 2}
        for name, n_media, n, median in factors
    ]}


def test_differences_say_what_changed_and_what_did_not() -> None:
    same = arm(3, [("Phosphate", 3, 5, 2.0)])
    frozen = {"A": same, "B": arm(10, [("Phosphate", 9, 7, 1.0), ("Sulfide", 5, 4, 0.5), ("Methanol", 4, 3, 8.0)])}
    rebuilt = {"A": same, "B": arm(14, [("Phosphate", 12, 7, 1.0), ("Methanol", 8, 3, 8.0), ("Sulfide", 6, 4, 0.5)])}
    assert compare.differences(frozen, rebuilt) == {
        "A": {"equal": True},
        "B": {
            "equal": False,
            "media_count": {"frozen": 10, "rebuilt": 14},
            "factor_order": {"frozen": ["Phosphate", "Sulfide", "Methanol"],
                             "rebuilt": ["Phosphate", "Methanol", "Sulfide"]},
            "same_factors": True,
            "n_media": {"Phosphate": {"frozen": 9, "rebuilt": 12}, "Sulfide": {"frozen": 5, "rebuilt": 6},
                        "Methanol": {"frozen": 4, "rebuilt": 8}},
            "value_statistics_equal": True,
        },
    }


def test_differences_report_a_changed_statistic_and_a_changed_factor_set() -> None:
    frozen = {"B": arm(10, [("Phosphate", 9, 7, 1.0), ("Sulfide", 5, 4, 0.5)])}
    rebuilt = {"B": arm(10, [("Phosphate", 9, 8, 1.5), ("Chloride", 5, 4, 0.5)])}
    found = compare.differences(frozen, rebuilt)["B"]
    assert found["same_factors"] is False and found["value_statistics_equal"] is False
    assert found["n_media"] == {"Phosphate": {"frozen": 9, "rebuilt": 9}}


def test_has_part_edges_are_counted_with_carriage_returns_inside_rows(tmp_path: Path) -> None:
    """The edge files carry a carriage return inside some rows; a row ends only at a line feed."""
    edges = tmp_path / "edges.tsv"
    edges.write_bytes(
        b"id\tsubject\tpredicate\tobject\trelation\tagent_type\r\tsource\n"
        b"1\tmedium:1\tbiolink:has_part\tCHEBI:1\tx\ty\r\tz\n"
        b"2\tmedium:1\tbiolink:has_part\tCHEBI:2\tx\ty\tz\n"
        b"3\tmedium:2\tbiolink:has_part\tCHEBI:1\tx\ty\tz\n"
        b"4\tmedium:2\tbiolink:has_part\tCHEBI:1\tx\ty\tz\n"
        b"5\tCHEBI:1\tbiolink:subclass_of\tCHEBI:9\tx\ty\tz\n"
    )
    found = compare.has_part_edges(edges)
    assert (found["edge_rows"], found["has_part_rows"], found["distinct_pairs"]) == (5, 4, 3)
    listing = b"medium:1\tCHEBI:1\nmedium:1\tCHEBI:2\nmedium:2\tCHEBI:1"
    assert found["pairs_sha256"] == hashlib.sha256(listing).hexdigest()


@pytest.mark.parametrize("folder", ["outputs/rerun", "data/rerun"])
def test_the_comparison_never_writes_among_the_archived_results(tmp_path: Path, folder: str) -> None:
    with pytest.raises(SystemExit, match="must not be under"):
        compare.main(["--repository", str(tmp_path), "--out", str(tmp_path / folder)])
    assert not (tmp_path / folder).exists()


def test_the_comparison_refuses_a_folder_that_exists(tmp_path: Path) -> None:
    (tmp_path / "out").mkdir()
    with pytest.raises(SystemExit, match="exists already"):
        compare.main(["--repository", str(tmp_path), "--out", str(tmp_path / "out")])


SCHEMA = """
create table kg_edges (subject varchar, predicate varchar, object varchar);
create table media_ingredients (id bigint primary key, media_id varchar, ingredient_id varchar, amount double,
                                unit varchar, grams_per_liter double, mmol_per_liter double, role varchar);
create table ingredients (id varchar, name varchar, chebi_id varchar);
create table organisms (id varchar, name varchar);
create table organism_media (organism_id varchar, media_id varchar);
"""
EDGES = [("medium:1", "CHEBI:1"), ("medium:2", "CHEBI:1"), ("medium:3", "CHEBI:2"), ("medium:4", "CHEBI:2")]
#: (medium, ingredient, grams per litre), in the order of the concentration table.
CONCENTRATIONS = [("medium:1", "CHEBI:3", 1.0), ("medium:2", "CHEBI:3", 2.0), ("medium:3", "CHEBI:3", 3.0),
                  ("medium:4", "CHEBI:3", 4.0)]


def _database(path: Path, edges: list[tuple[str, str]], edge_numbers: list[int], first_concentration: int,
              organisms: int) -> Path:
    """A small database shaped like the loader's: edge rows first, then the template row, then concentration rows.

    A later row whose number is taken is dropped, as ``INSERT OR IGNORE`` drops it in the loader.
    """
    import duckdb

    connection = duckdb.connect(str(path))
    connection.execute(SCHEMA)
    connection.executemany("insert into kg_edges values (?, 'biolink:has_part', ?)", edges)
    connection.execute("insert into kg_edges values ('NCBITaxon:1', 'METPO:2000517', 'medium:1')")
    rows: list[tuple[object, ...]] = [(number, medium, ingredient, None, None, None, None, None)
            for number, (medium, ingredient) in zip(edge_numbers, edges, strict=True)]
    rows += [(100_002, "medium:template", "CHEBI:9", 5.0, "mM", None, None, "essential")]
    rows += [(first_concentration + index, medium, ingredient, grams, "g/L", grams, None, None)
             for index, (medium, ingredient, grams) in enumerate(CONCENTRATIONS)]
    connection.executemany("insert or ignore into media_ingredients values (?, ?, ?, ?, ?, ?, ?, ?)", rows)
    connection.executemany("insert into ingredients values (?, ?, ?)",
                           [("CHEBI:1", "methanol", "CHEBI:1"), ("CHEBI:2", "salt", "CHEBI:2"), ("CHEBI:3", "water", None)])
    connection.executemany("insert into organisms values (?, ?)", [(f"NCBITaxon:{n}", f"Genus species {n}") for n in range(organisms)])
    connection.execute("insert into organism_media values ('NCBITaxon:0', 'medium:1')")
    connection.close()
    return path


@pytest.fixture
def two_databases(tmp_path: Path) -> tuple[Path, Path]:
    """A partly loaded database with the older numbering of concentration rows, and a complete one.

    In the first, the second concentration row's number (100,001) is held by an edge row and the
    third's (100,002) by the template row, so neither was stored.
    """
    frozen = _database(tmp_path / "frozen.duckdb", EDGES[:2], [7, 100_001], 100_000, organisms=2)
    rebuilt = _database(tmp_path / "rebuilt.duckdb", EDGES, [7, 8, 9, 10], 10_000_000, organisms=3)
    return frozen, rebuilt


def test_rows_of_the_table_are_counted_by_the_loader_step_that_wrote_them(two_databases: tuple[Path, Path]) -> None:
    frozen, rebuilt = two_databases
    assert compare.media_ingredient_sources(frozen) == {"has_part_edges": 2, "concentration_table": 2, "mp_template": 1}
    assert compare.media_ingredient_sources(rebuilt) == {"has_part_edges": 4, "concentration_table": 4, "mp_template": 1}


def test_concentration_rows_missing_from_the_partly_loaded_database_are_accounted_for(
    two_databases: tuple[Path, Path],
) -> None:
    frozen, rebuilt = two_databases
    assert compare.missing_concentration_rows(frozen, rebuilt) == {
        "in_rebuilt": 4,
        "same_in_frozen": 2,
        "missing_from_frozen": 2,
        "number_taken_in_frozen_by": {"has_part_edge_row": 1, "mp_template_row": 1, "another_row": 0, "no_row": 0},
        "in_frozen_only": 0,
    }


def test_the_scratch_database_is_the_frozen_tables_plus_the_missing_edge_rows(
    two_databases: tuple[Path, Path], tmp_path: Path,
) -> None:
    import duckdb

    frozen, rebuilt = two_databases
    before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in two_databases}
    target = tmp_path / "scratch.duckdb"
    assert compare.frozen_with_complete_has_part(frozen, rebuilt, target) == {
        "tables": list(compare.BASELINE_TABLES), "has_part_rows_added": 2, "media_ingredients_rows": 7,
    }
    connection = duckdb.connect(str(target), read_only=True)
    try:
        tables = {row[0] for row in connection.execute("show tables").fetchall()}
        added = connection.execute(
            "select media_id, ingredient_id, amount, role from media_ingredients where id >= ? order by id",
            [compare.ADDED_ROWS_FROM],
        ).fetchall()
        kept = connection.execute("select count(*) from media_ingredients where id < ?", [compare.ADDED_ROWS_FROM]).fetchone()
        organisms = connection.execute("select count(*) from organisms").fetchone()
    finally:
        connection.close()
    assert tables == set(compare.BASELINE_TABLES)
    assert added == [("medium:3", "CHEBI:2", None, None), ("medium:4", "CHEBI:2", None, None)]
    # Every other row and table is the partly loaded database's: no concentration row is added.
    assert kept == (5,) and organisms == (2,)
    assert before == {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in two_databases}
    with pytest.raises(SystemExit, match="exists already"):
        compare.frozen_with_complete_has_part(frozen, rebuilt, target)


def test_the_scratch_database_holds_every_table_the_baseline_reads() -> None:
    script = (ROOT / compare.SCRIPT).read_text(encoding="utf-8")
    assert set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_]+)\b", script)) == set(compare.BASELINE_TABLES)


def _current_candidate() -> dict:
    return load(ROOT / load(REGISTRY)["deposit_candidate"]["current"])


def test_the_frozen_run_reproduces_the_archived_outputs() -> None:
    """On the frozen database the three compared files are the deposit's members, byte for byte."""
    record = load(RECORD)
    deposited = {item["repository_path"]: item["sha256"] for item in _current_candidate()["payload_items"]}
    for name, entry in record["outputs"]["frozen"].items():
        assert entry["equals_archived"] is True, name
        # The two factor files are deposit members; the metrics file is not, and is pinned here.
        assert entry["sha256"] == deposited.get(entry["archived"], METRICS_SHA256), name
    assert {entry["archived"] for entry in record["outputs"]["frozen"].values()} - set(deposited) == {
        "outputs/ablation_det_md_chemical_identity/METRICS.json"
    }
    counts = load(COUNTS)["det_md_baseline"]
    frozen = record["databases"]["frozen"]
    assert frozen["sha256"] == counts["source"]["sha256"] and frozen["path"] == counts["source"]["path"]
    for name in ("Det-MD-A", "Det-MD-B"):
        assert frozen["arms"][name]["media_count"] == counts["selected_entries"][name]["total"]


def test_the_complete_load_changes_only_the_second_arms_entry_counts() -> None:
    record = load(RECORD)
    frozen, rebuilt = record["databases"]["frozen"], record["databases"]["rebuilt"]
    assert record["differences"] == compare.differences(frozen["arms"], rebuilt["arms"])
    assert record["outputs_equal_between_databases"] == {
        "factor_Det_MD_A.json": True, "factor_Det_MD_B.json": False, "METRICS.json": True,
    }
    assert record["differences"]["Det-MD-A"] == {"equal": True}
    second = record["differences"]["Det-MD-B"]
    assert second["media_count"] == {"frozen": 301, "rebuilt": 439}
    assert second["same_factors"] is True and second["value_statistics_equal"] is True
    assert sorted(second["factor_order"]["frozen"]) == sorted(second["factor_order"]["rebuilt"])
    assert second["factor_order"]["frozen"][:3] == second["factor_order"]["rebuilt"][:3]
    assert second["factor_order"]["frozen"][3:5] == second["factor_order"]["rebuilt"][3:5][::-1]
    assert all(pair["rebuilt"] > pair["frozen"] for pair in second["n_media"].values())
    # The tables the script reads: more entries of media in the complete load, the same ingredients.
    assert rebuilt["rows"]["media_ingredients"] > frozen["rows"]["media_ingredients"]
    assert rebuilt["rows"]["ingredients"] == frozen["rows"]["ingredients"]
    assert rebuilt["rows"]["kg_edges biolink:has_part"] > frozen["rows"]["kg_edges biolink:has_part"]


def test_both_snapshots_hold_the_same_has_part_edges() -> None:
    """So the newer snapshot is not what adds the edge rows; the attribution run covers the other causes."""
    record = load(RECORD)
    old, new = (record["has_part_edges_in_snapshots"][name] for name in ("ent:kg_microbe_0124", "ent:kg_microbe_0131"))
    assert old["pairs_sha256"] == new["pairs_sha256"] and old["distinct_pairs"] == new["distinct_pairs"]
    assert old["edge_rows"] != new["edge_rows"]
    rows = {label: body["rows"]["kg_edges biolink:has_part"] for label, body in record["databases"].items()}
    assert rows["rebuilt"] == new["has_part_rows"] and rows["frozen"] < old["has_part_rows"]


def test_the_table_rows_are_split_by_source_and_the_two_differences_add_up() -> None:
    """#2341: the table has three sources, and the complete load differs in two of them."""
    record = load(RECORD)
    frozen, rebuilt = record["databases"]["frozen"], record["databases"]["rebuilt"]
    for body in (frozen, rebuilt):
        by_source = body["media_ingredients_by_source"]
        assert set(by_source) == {"has_part_edges", "concentration_table", "mp_template"}
        assert sum(by_source.values()) == body["rows"]["media_ingredients"]
        assert by_source["has_part_edges"] == body["rows"]["kg_edges biolink:has_part"]
    assert frozen["media_ingredients_by_source"]["mp_template"] == rebuilt["media_ingredients_by_source"]["mp_template"]
    concentration = record["concentration_rows"]
    assert concentration["in_rebuilt"] == rebuilt["media_ingredients_by_source"]["concentration_table"]
    assert concentration["same_in_frozen"] == frozen["media_ingredients_by_source"]["concentration_table"]
    assert concentration["in_frozen_only"] == 0
    taken = concentration["number_taken_in_frozen_by"]
    assert (taken["another_row"], taken["no_row"]) == (0, 0)
    assert concentration["missing_from_frozen"] == taken["mp_template_row"] + taken["has_part_edge_row"] == 34
    edges = rebuilt["rows"]["kg_edges biolink:has_part"] - frozen["rows"]["kg_edges biolink:has_part"]
    assert rebuilt["rows"]["media_ingredients"] - frozen["rows"]["media_ingredients"] == edges + concentration["missing_from_frozen"]


def test_the_missing_edge_rows_alone_give_the_complete_loads_outputs() -> None:
    """#2341: the frozen tables plus only the missing has_part rows reproduce the complete load's files."""
    record = load(RECORD)
    frozen, rebuilt = record["databases"]["frozen"], record["databases"]["rebuilt"]
    attribution = record["attribution"]
    assert attribution["tables"] == list(compare.BASELINE_TABLES)
    assert attribution["has_part_rows_added"] == (
        rebuilt["rows"]["kg_edges biolink:has_part"] - frozen["rows"]["kg_edges biolink:has_part"]
    )
    assert attribution["media_ingredients_rows"] == frozen["rows"]["media_ingredients"] + attribution["has_part_rows_added"]
    # No concentration row was added, so the scratch table is smaller than the complete load's by the 34.
    assert rebuilt["rows"]["media_ingredients"] - attribution["media_ingredients_rows"] == (
        record["concentration_rows"]["missing_from_frozen"]
    )
    assert set(attribution["outputs"]) == set(record["outputs"]["rebuilt"])
    for name, entry in attribution["outputs"].items():
        assert entry["sha256"] == record["outputs"]["rebuilt"][name]["sha256"], name
        assert entry["equals_complete_load"] is True, name
    assert attribution["arms"] == rebuilt["arms"]


def test_the_record_states_the_decision_and_its_limits_and_no_local_path() -> None:
    text = RECORD.read_text(encoding="utf-8")
    record = json.loads(text)
    assert record["decision"]["issue"] == "#2338" and record["decision"]["decided"] == "2026-12-23"
    assert record["issues"] == ["#2337", "#2341", "#435", "#437"]
    assert len(record["limits"]) >= 2
    assert record["script"] == "scripts/ablation/det_md_baseline.py"
    assert record["design_file"] == {"path": "provenance/ablation_prereg_v1/factors_v15_maxpro.json",
                                     "sha256": DESIGN_SHA256}
    for private in ("/Users/", "/home/", "/private/", "/tmp/", "@"):
        assert private not in text, private


def test_the_design_file_is_a_tracked_copy_with_the_bytes_the_runs_read() -> None:
    """#2338: the release holds no data/ folder, so the six factors ship beside the tagged script."""
    data = DESIGN.read_bytes()
    assert (hashlib.sha256(data).hexdigest(), len(data)) == (DESIGN_SHA256, 3742)
    assert [factor["name"] for factor in json.loads(data)] == FACTORS
    readme = (DESIGN.parent / "README.md").read_text(encoding="utf-8")
    assert "--mga-factors provenance/ablation_prereg_v1/factors_v15_maxpro.json" in readme
    assert DESIGN_SHA256 in readme
    assert "local files that the release does not include" not in readme


def test_the_gap_record_names_the_dependence_and_keeps_the_freeze() -> None:
    gap = yaml.safe_load(GAP.read_text(encoding="utf-8"))
    assert (gap["status"], gap["severity"], gap["gap_type"]) == ("OPEN", "MAJOR", "CONFLICTING_RECORD")
    consequence = " ".join(gap["consequence"].split())
    for needed in ("2026-12-23", "#2337", "Det-MD-B", "301", "439", compare.RECORD, "media_ingredients"):
        assert needed in consequence, needed
    # #2341: the table's three sources, the concentration rows production lacks, and the attribution run.
    full = load(RECORD)
    stated = [
        *(value for body in full["databases"].values() for value in body["media_ingredients_by_source"].values()),
        *(body["rows"]["media_ingredients"] for body in full["databases"].values()),
        full["concentration_rows"]["missing_from_frozen"],
        *(full["concentration_rows"]["number_taken_in_frozen_by"][key] for key in ("mp_template_row", "has_part_edge_row")),
        full["attribution"]["has_part_rows_added"],
    ]
    for number in stated:
        assert f"{number:,}" in consequence, number
    for needed in ("#2341", "#437", "three steps", "byte for byte"):
        assert needed in consequence, needed
    assert full["attribution"]["missing_has_part_rows_alone_give_the_complete_load_outputs"] is True
    # The earlier survey's wording is kept, and corrected where it said too much.
    assert "IngredientCooccurrenceAgent" in consequence
    remediation = " ".join(gap["remediation"].split())
    assert "DECIDED 2026-09-02: FREEZE, not rebuild" in remediation
    assert "2026-12-23" in remediation and "#2338" in remediation
    record = load(RECORD)["differences"]["Det-MD-B"]
    for count in (*record["media_count"].values(), *(v for pair in record["n_media"].values() for v in pair.values())):
        assert str(count) in consequence, count
