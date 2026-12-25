"""Pin the KG-Microbe snapshots and DeepWalk embeddings that fed the agentic layer.

These are the only manuscript-relevant inputs that were never checksummed. The
curated inputs (ingredient CSV, schema, corrections) are pinned by
``scripts/hash_input_data.py``; the design and result artifacts are pinned as
entities in the DBTL provenance manifests. The knowledge graph and its embeddings
were pinned by neither, even though ``AnalogyReasoningAgent`` -- a manuscript-included
component -- consumed an embedding index to produce ``recommendations_alternates_v13.tsv``.

They are kept out of ``input_data_manifest.json`` deliberately: together they are
~5.8 GB, and ``just verify-input-data`` is meant to be cheap enough to run often.
This manifest is separate so it can be verified on demand.

**What was lost, and what was recovered.** The v13 agentic run (2026-02-17)
recorded its source as ``data/cache/kg_microbe/combined_ingredients.npz`` with
**208,811** embeddings. That directory was destroyed by an in-place cache rebuild
on 2026-05-04. It has since been **regenerated** from the pinned 2026-02-01
embedding using the node-type prefixes in the cache metadata, reproducing exactly
208,811 nodes -- and is now tracked under a versioned path. The original was never
checksummed, so this is strong evidence of equivalence rather than proof of
byte-identity. The current cache is a different build (208,857 embeddings, from the
v2 embedding) and must not be mistaken for the v13 one.

Run::

    just hash-kg-artifacts     # compute / refresh
    just verify-kg-artifacts   # re-hash and compare, exit 1 on drift

Writes ``kg_artifacts_manifest.json`` at the repository root.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from microgrowagents.utils.checksums import compute_sha256  # noqa: E402

MANIFEST = Path("kg_artifacts_manifest.json")

# Curated, explicit paths -- deliberately NOT a glob. A glob over
# data/embeddings/DeepWalkSkipGram*.tsv.gz now matches two different embeddings,
# which is exactly the ambiguity this manifest exists to remove.
TRACKED: dict[str, str] = {
    "data/raw/kg_microbe_core/merged-kg_nodes.tsv": (
        "KG-Microbe core nodes, 2026-01-31 snapshot = upstream RELEASE 20260120. "
        "In force for the v13 agentic run (2026-02-17) and the v14 recommendation "
        "(2026-02-23). CONFIRMED 2026-07-27 to be the snapshot distributed in "
        "kg_microbe_core.tar.gz on Google Drive "
        "(gdrive:withheld-1602-11-not-public), by hashing the tarball members. "
        "Release id established 2026-08-10 (#435): SHA256-identical to the member "
        "20260120/merged-kg_nodes.tsv of the upstream 20260120.tar.gz."
    ),
    "data/raw/kg_microbe_core/merged-kg_edges.tsv": (
        "KG-Microbe core edges, 2026-01-31 snapshot = upstream RELEASE 20260120, "
        "SHA256-identical to that release's member (#435, 2026-08-10). Note the upstream "
        "release-diff report counts 6,325,020 edges for 20260120 while this file has "
        "6,134,514; the 190,506 difference equals the dangling-subject edge count that "
        "report gives, so the report ran on a fuller build than the tarball ships — VERIFIED ROW-WISE 2026-08-11 (#448): our 6,134,514 rows contain ZERO dangling-subject, zero dangling-object and zero no-prefix edges (full scan against the nodes id set), i.e. none of the class the report counts, and 6,134,514 + 190,506 = 6,325,020 exactly."
    ),
    "data/raw/kg_microbe_core/historical/merged-kg_nodes.tsv": (
        "KG-Microbe core nodes, 2026-01-24 snapshot. The only snapshot that existed "
        "when the v10 design was generated (2026-01-30T11:58:07), i.e. the graph round-1 "
        "design generation saw. Distributed since 2026-07-27 as "
        "gdrive:withheld-1602-06-not-public "
        "(kg_microbe_core_2026-01-24.tar.gz); before that it was a single local copy. "
        "Upstream RELEASE 20260117, but a strict SUBSET of that release's nodes (#435, "
        "2026-08-10): 1,509,390 rows against the release member's 1,509,418. The 28 "
        "missing ids are all GO/OBO annotation-property housekeeping terms (goslim_*, "
        "gocheck_*, OIO:status, IAO:0000233, RO:0002161, RO:0002175); none appears as a "
        "subject or object in the edges file, so no query can reach them. The deficit's "
        "origin is unexplained — gap:kg_snapshot_release_id_unrecorded."
    ),
    "data/raw/kg_microbe_core/historical/merged-kg_edges.tsv": (
        "KG-Microbe core edges, 2026-01-24 snapshot = upstream RELEASE 20260117. NOT "
        "byte-identical to that release's member (22ba418c… vs d3538fe4…) and CANNOT BE: "
        "the edge `id` column is a fresh `urn:uuid:` minted per merge run, so all "
        "6,369,983 rows differ on it and no two merge outputs of the same graph ever "
        "agree byte-for-byte. Equivalence established at the triple level instead (#435, "
        "2026-08-10): sorting (subject, predicate, object) over both files yields the "
        "same SHA256 4ad4456b…, zero triples unique to either side. Quote that digest, "
        "not byte-identity. NOTE: larger than the 01-31 edges file, so the newer snapshot "
        "is not a superset of the older one. NOTE: 425,974 of its data rows carry "
        "embedded carriage returns — the defect class behind the production DB's silent "
        "edge loss (#435, #443); a CR-tolerant read yields 6,795,958 rows from this "
        "6,369,983-row file."
    ),
    "data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01.tsv.gz": (
        "DeepWalk embedding, 2026-02-01. The only embedding that existed at the v13 "
        "agentic run, so the 208,811-embedding index v13 recorded was derived from "
        "this file. Postdates the 01-31 KG snapshot."
    ),
    "data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2_2026-04-25_20_44_08.tsv.gz": (
        "DeepWalk embedding v2, 2026-04-25. Round-2 era. Was a symlink into a sibling "
        "repository (CommunityMech) until 2026-07-27; now a real 5.69 GB copy held "
        "here, verified byte-identical to the original before the swap. The release is "
        "self-contained."
    ),
    "data/cache/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_"
    "2026-02-01_05_54_01/combined_ingredients.npz": (
        "REGENERATED 2026-07-27. The embedding index the v13 agentic run read, rebuilt "
        "from the pinned 2026-02-01 embedding with the node-type prefixes recorded in "
        "the cache metadata (CHEBI:, mediadive.ingredient:, mediadive.medium:). Yields "
        "exactly 208,811 nodes, matching record_count in "
        "recommendations_v13_agentic.yaml. Written to a versioned path so it cannot "
        "collide with the v2-derived index."
    ),
    "data/cache/embeddings/metadata.json": (
        "Build record for the CURRENT embedding cache: names its source embedding and "
        "per-domain node counts. Describes the 2026-05-04 rebuild, NOT the index used "
        "by v13."
    ),
}


#: Sorted-content digest columns per KG snapshot (#447): merge outputs cannot
#: be byte-reproducible (edge ids are per-run urn:uuid), so file SHA256 cannot
#: answer "same graph?". Sorting the CONTENT columns and hashing that can —
#: demonstrated on #435, where byte-disjoint files carried the identical
#: triple digest 4ad4456b…. 1-based column indices, cut(1) semantics:
#: edges (subject, predicate, object); nodes (id).
SEMANTIC_DIGESTS: dict[str, tuple[int, ...]] = {
    "data/raw/kg_microbe_core/merged-kg_nodes.tsv": (1,),
    "data/raw/kg_microbe_core/merged-kg_edges.tsv": (2, 3, 4),
    "data/raw/kg_microbe_core/historical/merged-kg_nodes.tsv": (1,),
    "data/raw/kg_microbe_core/historical/merged-kg_edges.tsv": (2, 3, 4),
}


# Install locations and optional derived artifacts (#967). Keep historical pins
# intact; a path alias changes where bytes are found, not which bytes are valid.
_EMBEDDING = "DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_2026-02-01_05_54_01"
_EMBEDDING_V2 = "DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2_2026-04-25_20_44_08"
INSTALL_METADATA: dict[str, dict[str, str | bool]] = {
    f"data/raw/kg_microbe_core/historical/merged-kg_{kind}.tsv": {
        "distributed_path": f"data/raw/kg_microbe_core_2026-01-24/merged-kg_{kind}.tsv",
    }
    for kind in ("nodes", "edges")
}
INSTALL_METADATA.update({
    f"data/cache/embeddings/{_EMBEDDING}/combined_ingredients.npz": {
        "regenerable": True,
        "rebuild_command": (
            f"uv run python scripts/filter_embeddings.py --input data/embeddings/{_EMBEDDING}.tsv.gz "
            f"--output data/cache/embeddings/{_EMBEDDING}/combined_ingredients.npz "
            "--node-types CHEBI: mediadive.ingredient: mediadive.medium:"
        ),
        "rebuild_note": "Verify the pinned source first. Existing cache files are never overwritten by this command.",
    },
    "data/cache/embeddings/metadata.json": {
        "regenerable": True,
        "rebuild_command": (
            f"uv run python scripts/filter_embeddings.py --input data/embeddings/{_EMBEDDING_V2}.tsv.gz "
            "--create-all"
        ),
        "regenerated_path": f"data/cache/embeddings/{_EMBEDDING_V2}/metadata.json",
        "rebuild_note": (
            "This pin identifies a historical build record. Rebuilding writes a new record under the "
            "versioned source directory; it does not recreate or replace the historical bytes. "
            "Verify the pinned source first."
        ),
    },
})


def _artifact_path(root: Path, rel: str, record: dict) -> Path:
    """Use a declared download location only when the original path is absent."""
    path = root / rel
    if not path.exists() and record.get("distributed_path"):
        return root / record["distributed_path"]
    return path


def compute_semantic_digest(path: Path, cols: tuple[int, ...]) -> str:
    """SHA256 over the byte-sorted selected columns, header excluded.

    Streams in Python rather than shelling to tail|cut|sort so the digest is
    platform-stable by construction (C-locale sort == plain byte sort, which
    is what ``sorted`` over bytes does). Validated against the recorded
    cross-file digest 4ad4456b… on the pinned 01-24 edges snapshot.
    """
    idx = [c - 1 for c in cols]
    rows: list[bytes] = []
    with open(path, "rb") as fh:
        next(fh)  # header
        for line in fh:
            fields = line.rstrip(b"\r\n").split(b"\t")
            rows.append(b"\t".join(fields[i] for i in idx) + b"\n")
    rows.sort()
    digest = hashlib.sha256()
    for row in rows:
        digest.update(row)
    return digest.hexdigest()


def _entry(path: Path, note: str) -> dict:
    """Hash one artifact, recording symlink status without following blindly."""
    is_link = path.is_symlink()
    exists = path.exists()  # follows the link
    out: dict = {"note": note, "is_symlink": is_link, "present": exists}
    if is_link:
        out["symlink_target"] = str(Path(path).readlink())
        out["external_to_repo"] = True
    if not exists:
        out["sha256"] = None
        out["size_bytes"] = None
        return out
    out["sha256"] = compute_sha256(path)
    out["size_bytes"] = path.stat().st_size
    return out


def _entry_with_semantics(root: Path, rel: str, note: str) -> dict:
    """_entry plus the sorted-content digest for KG snapshot TSVs (#447)."""
    metadata = INSTALL_METADATA.get(rel, {})
    path = _artifact_path(root, rel, metadata)
    out = _entry(path, note)
    out.update(metadata)
    cols = SEMANTIC_DIGESTS.get(rel)
    if cols and out.get("present"):
        out["semantic_digest"] = compute_semantic_digest(path, cols)
        out["semantic_digest_spec"] = (
            f"sha256 over byte-sorted columns {cols} (1-based, header excluded) — "
            "graph identity across per-run edge ids (#447)"
        )
    return out


def build(root: Path) -> dict:
    """Hash every tracked artifact and record what is known to be missing."""
    checksums = {rel: _entry_with_semantics(root, rel, note) for rel, note in TRACKED.items()}
    present = {k: v for k, v in checksums.items() if v["sha256"]}
    combined = compute_sha256_of_hashes([v["sha256"] for v in present.values()])
    return {
        "checksums": checksums,
        "combined_sha256": combined,
        "n_tracked": len(checksums),
        "n_present": len(present),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "regenerated": {
            "data/cache/kg_microbe/combined_ingredients.npz": (
                "The index the v13 agentic run read was destroyed by the 2026-05-04 "
                "in-place rebuild. It has since been REGENERATED from the pinned "
                "2026-02-01 embedding and yields exactly 208,811 nodes, matching "
                "record_count in recommendations_v13_agentic.yaml. The regenerated file "
                "is tracked above under its versioned path. Caveat: the original was "
                "never checksummed, so the node-count match is strong evidence of "
                "equivalence, not proof of byte-identity — the filter is deterministic "
                "given the same source and prefixes, and both are pinned."
            )
        },
    }


def compute_sha256_of_hashes(hashes: list[str]) -> str:
    """One fingerprint over the sorted per-file hashes, so the set can be cited once."""
    import hashlib

    h = hashlib.sha256()
    for value in sorted(hashes):
        h.update(value.encode())
    return h.hexdigest()


def verify(
    root: Path,
    manifest_path: Path,
    semantic: bool = False,
    paths: list[str] | None = None,
) -> int:
    """Re-hash and compare against the stored manifest.

    ``paths`` restricts the check to those manifest entries — the shape
    `just build-db` needs (#443 DONE-WHEN 4): verify exactly the two
    merged-kg TSVs it is about to load, without re-hashing the multi-GB
    embedding artifacts. Asking for an untracked path is an error, not a
    silent no-op — a typo must not read as "verified".
    """
    if not manifest_path.exists():
        print(f"✗ {manifest_path} not found — run `just hash-kg-artifacts` first")
        return 1
    stored = json.loads(manifest_path.read_text())
    checksums = stored["checksums"]
    if paths is not None:
        untracked = [rel for rel in paths if rel not in checksums]
        if untracked:
            print(f"✗ not in the manifest: {', '.join(untracked)}")
            return 1
        checksums = {rel: checksums[rel] for rel in paths}
    drift, missing, regenerable = [], [], []
    verified = 0
    for rel, rec in checksums.items():
        path = _artifact_path(root, rel, rec)
        if path != root / rel:
            print(f"  LOCATION {rel} -> {rec['distributed_path']}")
        if not path.exists():
            if rec["sha256"] is not None:
                if rec.get("regenerable") and rec.get("rebuild_command") and paths is None:
                    regenerable.append(rel)
                    print(f"  REGENERABLE (not present) {rel}\n    {rec['rebuild_command']}")
                    if rec.get("rebuild_note"):
                        print(f"    {rec['rebuild_note']}")
                else:
                    missing.append(rel)
            continue
        if rec["sha256"] is not None and compute_sha256(path) != rec["sha256"]:
            drift.append(rel)
            continue
        # --semantic (#447): the expensive graph-identity check, opt-in so the
        # default stays cheap. A file can drift bytewise (fresh merge run)
        # while the graph is identical — and vice versa; this catches the
        # second case, which file SHA256 structurally cannot.
        if semantic and rec.get("semantic_digest"):
            cols = SEMANTIC_DIGESTS.get(rel)
            if cols and compute_semantic_digest(path, cols) != rec["semantic_digest"]:
                drift.append(f"{rel} [SEMANTIC — the GRAPH differs]")
                continue
        if rec["sha256"] is not None:
            verified += 1
    for rel in missing:
        print(f"  MISSING  {rel}")
    for rel in drift:
        print(f"  DRIFT    {rel}")
    if drift or missing:
        print(f"✗ {len(drift)} drifted, {len(missing)} missing")
        return 1
    print(f"✓ {verified} verified · {len(regenerable)} regenerable (not present)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("command", choices=["compute", "verify"])
    p.add_argument("--manifest", type=Path, default=MANIFEST)
    p.add_argument("--root", type=Path, default=Path.cwd())
    p.add_argument("--semantic", action="store_true",
                   help="also recompute the sorted-content graph digests (#447; ~2 min/GB)")
    p.add_argument("--paths", nargs="+", default=None,
                   help="verify only these manifest entries (#443; e.g. the two "
                        "merged-kg TSVs build-db loads)")
    args = p.parse_args(argv)

    if args.command == "verify":
        return verify(args.root, args.manifest, semantic=args.semantic, paths=args.paths)

    manifest = build(args.root)
    args.manifest.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    for rel, rec in manifest["checksums"].items():
        state = (
            "missing"
            if not rec["present"]
            else f"{rec['size_bytes'] / 1e9:.2f} GB{' [SYMLINK]' if rec['is_symlink'] else ''}"
        )
        print(f"  {rec['sha256'][:12] if rec['sha256'] else '  --  '}  {state:>20}  {rel}")
    print(f"\n✓ {manifest['n_present']}/{manifest['n_tracked']} present")
    print(f"  combined_sha256: {manifest['combined_sha256']}")
    print(f"  -> {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
