# Frozen supporting-artifact distribution

`manifest.json` selects retained analysis and provenance artifacts by entity ID from
the repository's unchanged `frozen_baseline.json`. Their paths and SHA256 values come
from that baseline. The separate distribution record binds archive bytes and member
sizes; it does not re-pin scientific inputs or declare missing artifacts withheld.

The selection covers interpretation records, historical recovery inputs, retained
recommendation reports, ART outputs, an assay CSV, and a source raster. The model is
opaque binary evidence: installation never deserializes it. Interpretation records
remain analysis outputs, without adding manuscript drafting material to this repository.

In the public clean tree, `manifest.json` is shipped without four of its members (#1759,
#1805): the model, the recommendations, the training-fit metrics and the cross-validated
metrics of the earlier ART run, whose files are not in the public release. That copy
selects 16 members and no longer describes the archive, so the
installer there refuses the archive. The public tree also withholds the archive's download
location (#1602); the bundle is for collaborators who work from the development repository.

`just download-project` downloads the archive and calls the guarded installer. For
an archive already at `data/raw/frozen_supporting_artifacts.tar.gz`, run
`uv run python scripts/setup_collaborator.py --extract-only` in the intended installation.
The project extractor checks the archive identity, exact member set, regular-file
types, sizes, and frozen hashes before creating any output. Matching installed files
are retained; differing files and symlinks are refused. Publication uses directory
descriptors and exclusive links so a concurrent directory change cannot redirect a
write through a symlink. If installation fails later, already published files and
newly created directories remain. A retry retains their matching bytes and resumes.
No published file is deleted: conditional rollback cannot safely distinguish a
concurrent replacement atomically. Post-hash identity and canonical-parent checks
establish a verification boundary; they cannot lock out later filesystem changes.

This bundle is only one part of frozen-data delivery. Other distribution manifests
provide additional artifacts. The private Nd-PQQ original remains represented by its
separate redacted view. This archive excludes the private originals of the workbook,
artifact index, and delivered design archive. Their separate redacted views have
independent identities and must never replace the frozen originals.
Run `just verify-frozen-baseline` to see the actual local coverage; installing
this bundle does not imply that every frozen entity is present.
