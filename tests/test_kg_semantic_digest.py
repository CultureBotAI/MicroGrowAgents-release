"""Tests for the sorted-triple semantic digest of KG snapshots (#447).

KG-Microbe merge outputs cannot be byte-reproducible: the edges `id` column
is a fresh urn:uuid per merge run, so two builds of the SAME graph differ on
every row and file SHA256 cannot answer "same graph?". The digest sorts the
content columns — (subject, predicate, object) for edges, id for nodes — and
hashes that: the only artifact-level identity check that survives per-run
UUIDs (demonstrated on #435: byte-disjoint files, identical triple digest
4ad4456b…).
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from hash_kg_artifacts import SEMANTIC_DIGESTS, compute_semantic_digest  # noqa: E402


def _expected(rows: list[str]) -> str:
    # independent reimplementation: C-locale sort = plain byte sort
    body = b"".join(sorted((r + "\n").encode() for r in rows))
    return hashlib.sha256(body).hexdigest()


def test_edges_digest_sorts_content_columns_and_ignores_ids(tmp_path):
    """Two files with the SAME triples but different per-run ids and row
    order must produce the SAME digest — the whole point of #447."""
    header = "id\tsubject\tpredicate\tobject\trelation\n"
    a = tmp_path / "a.tsv"
    a.write_text(header
                 + "urn:uuid:1111\tX\tp\tY\tr\n"
                 + "urn:uuid:2222\tY\tp\tZ\tr\n")
    b = tmp_path / "b.tsv"
    b.write_text(header
                 + "urn:uuid:9999\tY\tp\tZ\tother\n"
                 + "urn:uuid:8888\tX\tp\tY\tother\n")
    cols = (2, 3, 4)
    da = compute_semantic_digest(a, cols)
    db = compute_semantic_digest(b, cols)
    assert da == db, "same triples, different ids/order must agree"
    assert da == _expected(["X\tp\tY", "Y\tp\tZ"])


def test_digest_detects_a_changed_triple(tmp_path):
    header = "id\tsubject\tpredicate\tobject\n"
    a = tmp_path / "a.tsv"
    a.write_text(header + "u1\tX\tp\tY\n")
    b = tmp_path / "b.tsv"
    b.write_text(header + "u2\tX\tp\tZ\n")
    assert compute_semantic_digest(a, (2, 3, 4)) != compute_semantic_digest(b, (2, 3, 4))


def test_tracked_kg_snapshots_declare_their_digest_columns():
    """Every merged-kg_{nodes,edges} entry in TRACKED must have a digest
    spec — a new snapshot added without one silently loses graph identity."""
    from hash_kg_artifacts import TRACKED

    kg_tsvs = [p for p in TRACKED if p.endswith(("merged-kg_nodes.tsv", "merged-kg_edges.tsv"))]
    assert kg_tsvs, "no KG snapshot entries found?"
    for p in kg_tsvs:
        assert p in SEMANTIC_DIGESTS, f"{p} lacks a semantic-digest spec (#447)"


def test_verify_paths_subset_checks_only_the_named_entries(tmp_path):
    """#443 DONE-WHEN 4: build-db verifies exactly the TSVs it loads."""
    import json

    from hash_kg_artifacts import compute_sha256, verify

    good = tmp_path / "good.tsv"
    good.write_text("id\tsubject\n1\ta\n")
    drifted = tmp_path / "drifted.tsv"
    drifted.write_text("original\n")
    manifest = tmp_path / "m.json"
    manifest.write_text(json.dumps({
        "checksums": {
            "good.tsv": {"sha256": compute_sha256(good)},
            "drifted.tsv": {"sha256": compute_sha256(drifted)},
        },
        "n_present": 2,
        "combined_sha256": "0" * 64,
    }))
    drifted.write_text("changed\n")

    # The subset that excludes the drifted file passes...
    assert verify(tmp_path, manifest, paths=["good.tsv"]) == 0
    # ...the drifted file fails when asked for...
    assert verify(tmp_path, manifest, paths=["drifted.tsv"]) == 1
    # ...and a typo is an error, never a silent "verified".
    assert verify(tmp_path, manifest, paths=["no_such.tsv"]) == 1


def _manifest(tmp_path, entries):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({
        "checksums": entries, "n_present": len(entries), "combined_sha256": "0" * 64,
    }))
    return path


@pytest.mark.parametrize("kind", ["nodes", "edges"])
def test_downloaded_snapshot_resolves_legacy_pin(tmp_path, kind, capsys):
    """#967: verify the delivered layout without changing any pinned bytes."""
    from hash_kg_artifacts import verify

    legacy = f"data/raw/kg_microbe_core/historical/merged-kg_{kind}.tsv"
    delivered = f"data/raw/kg_microbe_core_2026-01-24/merged-kg_{kind}.tsv"
    payload = b"id\tsubject\tpredicate\tobject\n1\tA\tp\tB\n"
    path = tmp_path / delivered
    path.parent.mkdir(parents=True)
    path.write_bytes(payload)
    manifest = _manifest(tmp_path, {
        legacy: {"sha256": hashlib.sha256(payload).hexdigest(), "distributed_path": delivered},
    })
    assert verify(tmp_path, manifest, paths=[legacy]) == 0
    assert delivered in capsys.readouterr().out
    path.write_bytes(payload + b"2\tB\tp\tC\n")
    assert verify(tmp_path, manifest, paths=[legacy]) == 1


def test_regenerable_cache_is_reported_but_not_required_by_default(tmp_path, capsys):
    """#967: optional caches are not verified when absent; explicit requests stay strict."""
    from hash_kg_artifacts import verify

    cache = "derived.npz"
    payload = b"pinned derived content"
    manifest = _manifest(tmp_path, {cache: {
        "sha256": hashlib.sha256(payload).hexdigest(), "regenerable": True,
        "rebuild_command": "uv run python scripts/filter_embeddings.py --help",
    }})
    assert verify(tmp_path, manifest) == 0
    output = capsys.readouterr().out
    assert "REGENERABLE" in output and "uv run python" in output
    assert "0 verified" in output and "1 regenerable" in output
    assert verify(tmp_path, manifest, paths=[cache]) == 1
    (tmp_path / cache).write_bytes(payload)
    assert verify(tmp_path, manifest) == 0
    (tmp_path / cache).write_bytes(b"drifted")
    assert verify(tmp_path, manifest) == 1


def test_missing_source_still_fails(tmp_path):
    """A missing source cannot acquire the optional derived-cache policy."""
    from hash_kg_artifacts import verify

    manifest = _manifest(tmp_path, {"source.tsv": {"sha256": "a" * 64}})
    assert verify(tmp_path, manifest) == 1


def test_rebuilding_manifest_retains_distribution_metadata(tmp_path):
    """#967: recomputing a manifest must not discard its install contract."""
    from hash_kg_artifacts import build

    checksums = build(tmp_path)["checksums"]
    historical = [path for path in checksums if "/historical/" in path]
    assert len(historical) == 2, historical
    for path, record in checksums.items():
        if "/historical/" in path:
            assert record["distributed_path"].startswith("data/raw/kg_microbe_core_2026-01-24/")
        if path.startswith("data/cache/"):
            assert record["regenerable"] is True
            assert "scripts/filter_embeddings.py" in record["rebuild_command"]
            assert "--force" not in record["rebuild_command"]
