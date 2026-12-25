# Design directory names vs. what actually generated the designs

**Purpose.** One directory name in this repository describes a sampler that produced none
of the reported designs. This page is the tracked record of that, of why the name has not
been changed, and of how the warning reaches someone reading the archived data rather than
the repository. Issue: **#593**.

## The short version

`data/designs/MP_latinhypercube/` holds **Sobol → MaxPro** designs: a Sobol candidate
pool and unblocked MaxPro selection by Fedorov exchange. Despite the `maxprooptblock` in
the subdirectory names, the reported designs do
not use the blocked optimizer: their generators call the agent with `"generate design"`,
and only the superseded v7 and v8 generators call `"optimize blocked design"`. It does not
hold Latin hypercube designs, except for superseded early work.

| Directory | Generator | Sampler actually used | Role |
|---|---|---|---|
| `plate_designs_v10_maxprooptblock_long/` | `scripts/generate_v10_maxpro_design_long.py` | Sobol pool → MaxPro selection | the Round-1 design (methanol bound 150 mM); not the matrix Round 2 executed |
| `plate_designs_v16_maxprooptblock_long/` | `scripts/generate_v16_maxpro_design_long.py` | Sobol pool → MaxPro selection | the Round-3 proposal (computational only, not run) |

Both generators pass `candidate_method="sobol"` and call `candidate_gen.generate_sobol()`.
Every other `generate_v*_maxpro_design_long.py` in `scripts/` also passes
`candidate_method="sobol"`.

**Round 2 executed a matrix that is not in this directory** (#1216). It re-used the v10
condition IDs at the levels of the 2026-01-29 design, whose methanol bound is 500 mM. That
matrix is the `design_matrix_v10.csv` member of the repository-root archive
`MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz` and is byte-identical to
`design_matrix_v9.csv` in `MP_latinhypercube_v9_maxprooptblock_long_20260127.tar.gz`, the
archive `scripts/generate_v9_maxpro_design_long.py` writes. Neither archive was unpacked
into `data/designs/`. The archive binding and its checks are in
[the delivered-coverage record](V10_DELIVERED_COVERAGE.md); the lineage records that still
point Round 2 at the round-1 files are listed in
[the design-lineage errata](DESIGN_LINEAGE_ERRATA.md).

## Why the name is stale rather than wrong

`scripts/generate_lhs_plate_design.py` is real and really does use
`scipy.stats.qmc.LatinHypercube`. It wrote into `plate_designs/` inside this same parent
directory. That was the earlier approach; the MaxPro pipeline replaced it, kept writing
into the same parent, and the parent kept its name. So the name was accurate for the
directory's first contents and has been wrong for every design this project reports.

The same legacy shows up in file names: `lhs_scatterplot_matrix_v10_*.png` / `.pdf` render
the v10 **Sobol→MaxPro** design. The figure's in-render title was corrected to say so under
#594; the file name was left alone, because it is referenced by path.

## Why it has not been renamed

`MP_latinhypercube` appears in roughly 100 files: about 28 scripts, the docs, the
`.claude/` prompts and skills, and — the binding constraint — both
`data/provenance/round1_manifest.yaml` and `round2_manifest.yaml`, which record
checksummed paths. Renaming means rewriting provenance records whose value is that they do
not change, then re-verifying the frozen baseline. That is a migration with a review of its
own, not a cleanup; it stays tracked in #593.

## How the warning reaches a reader of the archived data

This is the part that needed design, because the obvious answer does not work.

`data/` is gitignored in its entirety — policy set 2026-06-15, stated in `.gitignore`
itself — and there are **zero tracked files under `data/`**. So a `README.md` authored
directly into `data/designs/MP_latinhypercube/` is not committed, is not reviewed, and
travels nowhere. It would satisfy the letter of "add a README" and none of its purpose.

What does travel is the **data deposit**, which is built from the working directory. So the
note is a generated artifact:

```bash
python scripts/write_design_dir_readme.py               # write it into the default dir
python scripts/write_design_dir_readme.py --check       # verify it is present and current
python scripts/write_design_dir_readme.py --dir <path>  # write into a staged deposit tree
```

`scripts/write_design_dir_readme.py` is the tracked, reviewable source of that text, and
`tests/test_scripts/test_write_design_dir_readme.py` holds it to naming Sobol and MaxPro
and to not crediting LHS with any reported design.

**Run `--check`, or regenerate, as part of preparing any deposit or archive of `data/`.**
A deposit made without it ships a directory whose name is the only thing a reader has to
go on.

## Related

- **#593** — this issue.
- **#594** — the same legacy name in the rendered scatterplot-matrix title; fixed.
- **#83** — the Zenodo deposit that makes this reachable by DOI.
- **#1216** — which matrix each round executed, and the design-type labels; the records
  that cannot change before submission are in
  [the design-lineage errata](DESIGN_LINEAGE_ERRATA.md).
