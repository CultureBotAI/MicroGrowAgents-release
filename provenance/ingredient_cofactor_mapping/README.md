# Historical ingredient-to-cofactor mapping

This directory distributes the retained runtime input for `CofactorMediaAgent`
(#1070, #985). [manifest.json](manifest.json) owns its exact byte identity, source
attribution and identifier errata. [NOTICE.md](NOTICE.md) records third-party terms.

`just download`, `just download-project` and collaborator setup install these tracked
bytes at `data/processed/ingredient_cofactor_mapping.csv`. To install or verify the
mapping and extract already-downloaded archives without downloading anything:

```bash
uv run python scripts/setup_collaborator.py --extract-only
```

The installer checks the source against its separate manifest. An identical installed
file keeps its bytes and timestamp; differing files and symlinks fail without being
replaced. Resolve a refusal by retaining and reviewing the existing file before any
manual change. Database adoption continues to use its own preservation guard.

The original execution command, runtime and hash seed were not retained. Source
attribution was reconstructed from the historical generator's literal rules, the
pinned ingredient-property input and the retained rows. This establishes semantic
agreement and source row order, not byte-identical regeneration. The generator was
committed after the retained file's timestamp; its commit identifies the matching
recorded rules, not a verified execution revision.

Keep these historical bytes during the freeze. Later producer corrections changed
two cofactor identifiers, and unordered set iteration can change serialized order.
Neither setup nor the installer calls that producer. The agent matches existing
coverage using cofactor keys and ingredient identifiers; the retained `Cofactor_IDs`
corrections remain explicit errata. Corrected data belongs in a separately reviewed
later version (#1040).

This distribution record is separate from `input_data_manifest.json`,
`frozen_baseline.json` and `kg_artifacts_manifest.json`; their bytes and inventories
are unchanged. The local corroborating receipt named in the record is not required
for installation and is not represented as distributed evidence.
