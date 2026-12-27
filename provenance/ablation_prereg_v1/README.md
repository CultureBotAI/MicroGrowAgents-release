# The Det-MD baseline script at the tag `ablation-prereg-v1`

`det_md_baseline.py.txt` is `scripts/ablation/det_md_baseline.py` exactly as it stood at the tag
`ablation-prereg-v1` (commit `bbb12552419b8b6ae0d99034983d06c0068de796`, 2026-06-27). A release
without Git history has no tags, so the copy is kept here. It ends in `.txt` so that no formatter or
check changes it. The supplementary numbering in its comments dates from June 2026.

Use the maintained script for new work. This version counts NH4Cl and (NH4)2SO4 as one factor, which
was [corrected later](../../docs/EXTERNAL_REVIEW_2026-09-08_CORRECTIONS.md).

Running this version needs the frozen database, which the release does not include
([not distributed](../../docs/DATABASE_SNAPSHOT.md)). Always name a new output folder: the default
one, `outputs/ablation_det_md`, holds the archived result and would be overwritten.

## The design file

`factors_v15_maxpro.json` holds the six design factors that the script compares its own selection
with. It is a byte-identical copy of `data/designs/MP_latinhypercube/factors_v15_maxpro.json`
(3,742 bytes, SHA-256 `5ccb0083e382b5ece7381e115e5b979c8c96456c3b7935f09b5fc4ad174614d4`), the file
that both versions of the script read by default. The release holds no `data/` folder, so the copy
is kept here ([#2338](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/2338), 2026-12-23).
Both versions read only each factor's `name`. The `notes` in the file were written with the design
(the file is dated 2026-04-24) and are not maintained: later corrections are in
[the design lineage errata](../../docs/DESIGN_LINEAGE_ERRATA.md).

```bash
cp provenance/ablation_prereg_v1/det_md_baseline.py.txt scripts/ablation/det_md_baseline_prereg_v1.py
uv run python scripts/ablation/det_md_baseline_prereg_v1.py \
  --mga-factors provenance/ablation_prereg_v1/factors_v15_maxpro.json \
  --output-dir outputs/ablation_det_md_prereg_v1_rerun
```

The maintained script takes the same option. Run on the frozen database with this copy, it writes the
archived factor files byte for byte
([comparison record](../reproduction/det_md_on_complete_kg_load_2026-12-23.json)).
