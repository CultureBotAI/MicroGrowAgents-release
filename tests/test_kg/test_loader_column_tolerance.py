"""#232: KGLoader must load any KG export carrying the REQUIRED columns.

The Binder Error that hid 40 tests ("Referenced column 'description' not
found") was not only a fixture problem: the loader's INSERT hardcodes a
column list including `iri`, and the CURRENT real merged-kg_nodes.tsv has no
`iri` column (it has `same_as` instead) — so the production path would fail
on the real file exactly the way the test fixture did. The loader now
validates required columns loudly, fills absent optional ones with NULL,
and ignores extras.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from microgrowagents.database.schema import create_schema
from microgrowagents.kg.loader import KGLoader


def _write(path: Path, header: list[str], rows: list[list[str]]) -> Path:
    lines = ["\t".join(header)] + ["\t".join(r) for r in rows]
    path.write_text("\n".join(lines) + "\n")
    return path


def _db(tmp_path: Path) -> Path:
    db = tmp_path / "kg.duckdb"
    conn = duckdb.connect(str(db))
    create_schema(conn)
    conn.close()
    return db


def test_minimal_fixture_shaped_files_load(tmp_path):
    """The exact shape of the test_kg_reasoning_agent fixture that Binder-failed."""
    nodes = _write(tmp_path / "nodes.tsv", ["id", "category", "name"],
                   [["CHEBI:1", "biolink:ChemicalSubstance", "heme"],
                    ["NCBITaxon:562", "biolink:OrganismTaxon", "E. coli"]])
    edges = _write(tmp_path / "edges.tsv", ["subject", "predicate", "object"],
                   [["CHEBI:1", "biolink:subclass_of", "NCBITaxon:562"]])
    loader = KGLoader(_db(tmp_path))
    loader.load_kg_microbe(nodes, edges, build_hierarchies=False)
    n, = loader.conn.execute("SELECT COUNT(*) FROM kg_nodes").fetchone()
    e, = loader.conn.execute("SELECT COUNT(*) FROM kg_edges").fetchone()
    desc, = loader.conn.execute(
        "SELECT description FROM kg_nodes WHERE id='CHEBI:1'").fetchone()
    loader.close()
    assert (n, e) == (2, 1)
    assert desc is None, "absent optional columns load as NULL"


def test_current_real_export_shape_loads(tmp_path):
    """The 2026 merged-kg_nodes.tsv header: same_as present, iri ABSENT.

    This is the production half of #232 — the hardcoded list would have
    Binder-failed on the real file over `iri`.
    """
    header = ["id", "category", "name", "description", "xref", "provided_by",
              "synonym", "deprecated", "same_as", "subsets"]
    nodes = _write(tmp_path / "nodes.tsv", header,
                   [["CHEBI:1", "biolink:ChemicalSubstance", "heme", "a cofactor",
                     "x", "src", "syn", "False", "CHEBI:9", "s"]])
    edges = _write(tmp_path / "edges.tsv",
                   ["id", "subject", "predicate", "object", "relation",
                    "knowledge_source", "primary_knowledge_source"],
                   [["e1", "CHEBI:1", "biolink:subclass_of", "CHEBI:1", "r", "ks", "pks"]])
    loader = KGLoader(_db(tmp_path))
    loader.load_kg_microbe(nodes, edges, build_hierarchies=False)
    iri, desc = loader.conn.execute(
        "SELECT iri, description FROM kg_nodes WHERE id='CHEBI:1'").fetchone()
    loader.close()
    assert iri is None and desc == "a cofactor"


def test_missing_required_column_fails_loudly(tmp_path):
    nodes = _write(tmp_path / "nodes.tsv", ["id", "name"], [["CHEBI:1", "heme"]])
    edges = _write(tmp_path / "edges.tsv", ["subject", "predicate", "object"],
                   [["a", "b", "c"]])
    loader = KGLoader(_db(tmp_path))
    with pytest.raises(ValueError, match="category"):
        loader.load_kg_microbe(nodes, edges, build_hierarchies=False)
    loader.close()


def test_edges_without_ids_get_deterministic_ones(tmp_path):
    """kg_edges.id is a NOT NULL PRIMARY KEY: NULL ids raise ConstraintException
    (INSERT OR IGNORE suppresses only conflicts, never NOT NULL — #380 corrected
    the earlier 'silently dropped' claim). An id-less export must still load
    every distinct triple rather than abort."""
    nodes = _write(tmp_path / "nodes.tsv", ["id", "category", "name"],
                   [["a", "c", "n"], ["b", "c", "n"]])
    edges = _write(tmp_path / "edges.tsv", ["subject", "predicate", "object"],
                   [["a", "p1", "b"], ["a", "p2", "b"]])
    loader = KGLoader(_db(tmp_path))
    loader.load_kg_microbe(nodes, edges, build_hierarchies=False)
    e, = loader.conn.execute("SELECT COUNT(*) FROM kg_edges").fetchone()
    ids = [r[0] for r in loader.conn.execute("SELECT id FROM kg_edges").fetchall()]
    loader.close()
    assert e == 2 and all(ids), f"both triples must load with non-null ids: {ids}"


def test_a_mid_header_carriage_return_does_not_derail_tokenization(tmp_path):
    """#379: THE real edges-file shape — a lone \r in the MIDDLE of the header
    (`...agent_type\r\tknowledge_level...`), with bare-\n line ends. Under
    pandas' default universal newlines that \r reads as a line break, the header
    tokenizes short, and the whole file dies with 'Expected N fields' — the
    exact #232 error. The end-of-line-\r fixture below does NOT pin this
    (defaults already handle it); this one goes red if lineterminator='\n' is
    dropped."""
    nodes = _write(tmp_path / "nodes.tsv", ["id", "category", "name"],
                   [["a", "c", "n"], ["b", "c", "n"]])
    edges = tmp_path / "edges.tsv"
    edges.write_bytes(
        b"id\tsubject\tpredicate\r\tobject\n"
        b"e1\ta\tp1\tb\n"
        b"e2\tb\tp2\ta\n"
    )
    loader = KGLoader(_db(tmp_path))
    loader.load_kg_microbe(nodes, edges, build_hierarchies=False)
    rows = loader.conn.execute(
        "SELECT id, predicate FROM kg_edges ORDER BY id").fetchall()
    loader.close()
    assert rows == [("e1", "p1"), ("e2", "p2")], rows


def test_crlf_files_load_with_clean_values(tmp_path):
    """#232: the real nodes export is CRLF THROUGHOUT (the edges export has a lone
    \r on its header). Neither a '\r'-suffixed last column name nor '\r'-suffixed
    last-column values may survive loading — the latter would silently corrupt
    every `subsets` value and turn empty fields into non-NULL '\r' strings."""
    nodes = tmp_path / "nodes.tsv"
    nodes.write_bytes(
        b"id\tcategory\tname\tsubsets\r\n"
        b"CHEBI:1\tbiolink:ChemicalSubstance\theme\ts1\r\n"
        b"CHEBI:2\tbiolink:ChemicalSubstance\tiron\t\r\n"
    )
    edges = tmp_path / "edges.tsv"
    edges.write_bytes(
        b"subject\tpredicate\tobject\r\n"
        b"CHEBI:1\tbiolink:subclass_of\tCHEBI:2\n"
    )
    loader = KGLoader(_db(tmp_path))
    loader.load_kg_microbe(nodes, edges, build_hierarchies=False)
    rows = dict(loader.conn.execute("SELECT id, subsets FROM kg_nodes").fetchall())
    e, = loader.conn.execute("SELECT COUNT(*) FROM kg_edges").fetchone()
    loader.close()
    assert rows["CHEBI:1"] == "s1", f"trailing CR corrupted a value: {rows!r}"
    assert rows["CHEBI:2"] is None, f"an empty CRLF field must be NULL: {rows!r}"
    assert e == 1


def test_hierarchies_tolerate_diamond_paths(tmp_path):
    """#232 (third defect, exposed by the real-data canary): the transitive
    closure reaches the same (ancestor, descendant) pair via multiple paths,
    and kg_hierarchies' per-pair PRIMARY KEY made the INSERT crash on the real
    graph ('duplicate key CHEBI:48120, CHEBI:28748'). Keep one row per pair —
    the shortest path, deterministic tie-break — instead of crashing."""
    nodes = _write(tmp_path / "nodes.tsv", ["id", "category", "name"],
                   [[x, "biolink:ChemicalSubstance", x] for x in "abcd"])
    edges = _write(tmp_path / "edges.tsv", ["subject", "predicate", "object"],
                   [["d", "biolink:subclass_of", "b"],
                    ["d", "biolink:subclass_of", "c"],
                    ["d", "biolink:subclass_of", "a"],   # direct shortcut, length 1
                    ["b", "biolink:subclass_of", "a"],
                    ["c", "biolink:subclass_of", "a"]])
    loader = KGLoader(_db(tmp_path))
    loader.load_kg_microbe(nodes, edges, build_hierarchies=True)
    length, = loader.conn.execute(
        "SELECT path_length FROM kg_hierarchies "
        "WHERE ancestor_id='a' AND descendant_id='d'").fetchone()
    pairs, = loader.conn.execute(
        "SELECT COUNT(*) FROM kg_hierarchies "
        "WHERE ancestor_id='a' AND descendant_id='d'").fetchone()
    loader.close()
    assert pairs == 1 and length == 1, (
        f"one row per pair, shortest path kept: pairs={pairs}, length={length}"
    )


def test_partially_missing_edge_ids_are_synthesized_not_fatal(tmp_path):
    """#380(b): synthesis was gated on isna().all() PER CHUNK — a file whose ids
    stop partway loaded its early chunks and then aborted on the NOT NULL PK,
    leaving a partially populated database. fillna handles both shapes."""
    nodes = _write(tmp_path / "nodes.tsv", ["id", "category", "name"],
                   [["a", "c", "n"], ["b", "c", "n"]])
    edges = _write(tmp_path / "edges.tsv", ["id", "subject", "predicate", "object"],
                   [["e1", "a", "p1", "b"], ["", "b", "p2", "a"]])
    loader = KGLoader(_db(tmp_path))
    loader.load_kg_microbe(nodes, edges, build_hierarchies=False)
    rows = sorted(r[0] for r in loader.conn.execute("SELECT id FROM kg_edges").fetchall())
    loader.close()
    assert len(rows) == 2 and "e1" in rows and all(rows), rows
