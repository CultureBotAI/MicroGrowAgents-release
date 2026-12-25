# Taxonomy inputs for the recorded evidence run

[run_of_record.json](run_of_record.json) records the four files used by the
2026-01-08 evidence extraction. This is a separate inventory: it does not change
the locked evidence-source, input-data, frozen-baseline or KG manifests.

The verifier checks **all four files at their recorded sizes and SHA256 values**.
A fresh clone cannot match the full record because the original LPSN export is
withheld by project decision. It reports that absence as `withheld`, with a
reason; other absent files are `missing`, and differing bytes are `drifted`.
An unreadable file or symlink is reported separately and cannot pass.

## Verify or install in a fresh clone

Run from the repository root with its environment installed. Do not install over
the maintainer checkout's retained taxonomy inputs.

```bash
uv run python scripts/taxonomy_sources.py verify --root .
uv run python scripts/taxonomy_sources.py fetch-gtdb --root . --source ar53
uv run python scripts/taxonomy_sources.py fetch-gtdb --root . --source bac120
```

The first command prints JSON and exits nonzero unless all four files match.
`complete_pinned_sources` separately reports which complete sources match their
pins: the GTDB pair, LPSN, or NCBI. It does not relax the all-four-files check.
The test gate for `TestOrganismExtractor` is a different question: whether any
complete taxonomy source is available (PR #996). Passing that test gate does not
prove that an environment matches the recorded run. Missing-source behavior in
the extractor is tracked in #1027.

GTDB comes only from the immutable `release226/226.0/` path, never `latest/`.
Each file is decompressed into a temporary file alongside its destination, checked
against the recorded size and SHA256, and installed atomically only if the
destination remains absent. A matching existing regular file is retained.
Different bytes, symlinks and concurrent destination creation cause refusal.
A failed download or hash check leaves no installed partial file.

HTTPS downloads verify certificates and hostnames using Python's default trust
configuration, supplemented with certifi's CA bundle when neither
`SSL_CERT_FILE` nor `SSL_CERT_DIR` is explicitly set. This also supports
python.org macOS installations whose default CA directory has not been initialized.
Explicit CA settings remain authoritative; certificate failures cause refusal.

The published NCBI bundle is readable without signing in and contains only the
pinned nodes and their source notice. Use the existing downloader with the
dedicated [taxonomy manifest](../../download_taxonomy.yaml), then let the guarded
installer validate the archive and both members before writing taxonomy inputs:

```bash
mkdir -p tmp
taxonomy_download_dir="$(mktemp -d "$PWD/tmp/taxonomy-download.XXXXXX")"
uv run downloader download_taxonomy.yaml --output-dir "$taxonomy_download_dir"
uv run python scripts/taxonomy_sources.py install-ncbi --root . --bundle "$taxonomy_download_dir/ncbitaxon-nodes-20260108__sha256-af0dcf6a3ec1.tar.gz"
```

The installer adds `data/taxonomy/ncbitaxon_nodes.tsv` and `NCBI_NOTICE.txt`,
retains identical existing files and refuses differing files or symlinks. A
malformed archive creates no output. The compressed bundle and notice have
separate distribution pins; all four original source pins stay unchanged.
The existing `install-ncbi --root . --file /path/to/ncbitaxon_nodes.tsv` command
remains available for an already-extracted pinned source; keep the bundled
[NCBI notice](NCBI_NOTICE.txt) with it. Do not substitute nodes from the current
KG-Microbe checkout or from the graph archives. Do not distribute the LPSN export
or `ncbitaxon_edges.tsv`; the installer provides no LPSN action.
GTDB retains its own [CC BY-SA 4.0 notice](GTDB_NOTICE.txt). These source terms are
not replaced by a project-wide data licence.

## Which KG-Microbe content belongs to which result

The authoritative graph and embedding hashes remain in
[kg_artifacts_manifest.json](../../kg_artifacts_manifest.json).
The taxonomy file has a separate history and must not be inferred from the graph
release date.

| Artifact or recorded dependency | Content and attribution scope |
|---|---|
| Frozen production database | Retained state with documented partial-load lineage to `ent:kg_microbe_0124`, plus internal additions and unresolved residual rows. The [snapshot documentation](../../docs/DATABASE_SNAPSHOT.md#included-content) points to the authoritative load-loss evidence. Neither raw archive is an exact replacement. |
| Currently downloadable raw graph, `ent:kg_microbe_0131` | KG-Microbe release **20260120**, the “2026-01-31 snapshot”; Drive `withheld-1602-11-not-public`; nodes `8b4cda73…`, edges `d13812a4…`. Archive members match that upstream release byte-for-byte (#435); #448 records the release-report comparison. Availability by v13/v14 does not establish consumption or a database reload. |
| Recorded Round-1 v10 design dependency (2026-01-30) | `act:r1_range_selection` declares `ent:kg_microbe_0124`, the “2026-01-24 snapshot”; Drive `withheld-1602-06-not-public`; nodes `e7f82ff1…`, edges `22ba418c…`; downloaded to `data/raw/kg_microbe_core_2026-01-24/` (#967). Edges are triple-equivalent to release 20260117, not byte-identical; nodes are its recorded subset (#435). This retrospective dependency record does not recover an original byte-consumption receipt. |
| February embedding source and reconstructed v13 analogy index | Source built 2026-02-01; Drive `withheld-1602-02-not-public`; SHA256 `f95729c1…`. The separately pinned July reconstruction (`0ef4ab22…`) has the 208,811 nodes recorded by v13. The original index was overwritten without a checksum; matching the count and checking current bytes do not recover its identity. |
| April embedding source | Source built 2026-04-25; Drive `withheld-1602-30-not-public`; SHA256 `0de03c4d…`. The recovered contemporaneous graph-run label is **`20260423_nometatraits`**. The [identity record](../reproduction/embedding_identity_2026-10-06.json) links the primary commits and records the limits: exact training-graph bytes, an executed training command bound to this hash, and named frozen MGA consumers remain unverified. This label is not an established upstream release identity. |
| Organism names in the pinned evidence CSV (2026-01-08) | NCBITaxon nodes copied from the local 2026-01-08 KG-Microbe build, **before release 20260120**; SHA256 `af0dcf6a…`, 141,783,300 bytes. Never refresh from a newer build. |

The [Round-1 activity definitions](../../src/microgrowagents/provenance/builder/round1.py)
retrospectively declare `0131` for v13. The
[native tool audit](../historical_recovery/2026-10-06/README.md#v13-outcomes-and-attribution-correction)
establishes embedding queries and a `kg_nodes` database read; it does not establish
consumption of that raw archive or a reload from it.
The automated v14 activity declares the Nd Sobol and Bayesian-optimization
artifacts; it declares no direct graph or embedding input. These distinctions
do not change the accepted current-run numerical comparisons in
[the reproduction record](../reproduction/current_run_adoption_2026-10-06.json).

The [upstream evidence follow-up](../historical_recovery/2026-10-06/README.md#upstream-embedding-limits)
adds contemporaneous configuration and reported process/output observations;
it preserves the table's limits on exact training bytes and April result use.

The four taxonomy hashes describe the recorded environment; the GTDB pair alone
is sufficient for the six extractor tests once PR #996's test gate is available.
Downloaded papers are needed for separate corpus and integration tests. The GTDB
pair is not sufficient to reproduce all accepted names in the recorded evidence
extraction.
