# Delivered v10 design coverage

`scripts/regenerate_v10_scatterplot_matrix.py` binds delivered coordinates to the
January 29 archive identified in
[`provenance/v10_delivered_source.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/v10_delivered_source.json).
That tracked record owns the archive hash, member hashes, version, factor order and
row counts. The renderer verifies them before plotting.
The retained-data checks and corrected PNG identity are recorded in
[`v10_delivered_coverage_validation.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/v10_delivered_coverage_validation.json).

The later directory
`data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long` contains the
150 mM methanol design and its 1,402 candidates. It remains the input for
`--coordinates planned`. Combining that pool with the delivered coordinates caused
the apparent 45-condition overflow reported in #725/#747. The matching archive has
1,147 candidates and a 500 mM declared methanol bound; its selected rows agree with
the delivered table at the recorded precision. This is a source-version correction,
not evidence of a dispensing deviation (#929).

## Local inputs and reproduction

The approved project downloads include a separate redacted January archive at
`data/redacted/frozen/MP_latinhypercube_v10_maxprooptblock_long_20260129.redacted.tar.gz`.
Its three scientific source members retain the original member hashes in
`provenance/v10_delivered_source.json`. The original archive stays private and
unchanged; the derivative has its own hash in the
[distribution availability record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/frozen_distribution/availability.json).
Do not pass the derivative as `--source-archive`: that option verifies the original
archive hash. Use the existing `--design-dir` mode for the verified members.

After the documented `just download-project`, verify the installed distribution,
then extract only the three declared members into a new directory:

```bash
set -e
just verify-frozen-baseline
mkdir -p outputs/reproduction
mkdir outputs/reproduction/delivered-v10-coverage
mkdir outputs/reproduction/delivered-v10-source
tar -xzf data/redacted/frozen/MP_latinhypercube_v10_maxprooptblock_long_20260129.redacted.tar.gz \
  -C outputs/reproduction/delivered-v10-source \
  plate_designs_v10_maxprooptblock_long/candidate_points_v10.csv \
  plate_designs_v10_maxprooptblock_long/design_matrix_v10.csv \
  plate_designs_v10_maxprooptblock_long/factors_v10.json
uv run python scripts/regenerate_v10_scatterplot_matrix.py --coordinates delivered --no-title \
  --design-dir outputs/reproduction/delivered-v10-source/plate_designs_v10_maxprooptblock_long \
  --output-dir outputs/reproduction/delivered-v10-coverage
```

Both named destinations must be unused; choose new names for a later replay. The
renderer checks every member hash before plotting. Its sidecar records extracted
member verification and does not claim to have verified the private original archive.
The public-member [replay receipt](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/v10_public_replay_validation.json)
records the matching PNG and coordinate diagnostics under the recorded environment;
PDF byte identity and external document placement are outside that comparison.

A custodian can still use the retained, ignored original archive
`MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz` from the repository root,
or pass its location with `--source-archive`. That reader verifies the original
archive hash and reads only the three pinned regular members in memory. Do not
regenerate a design or substitute the later directory for either route.

The two additional project-download inputs are:

- `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv`
- `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/master_wide_with_nd_predictions.csv`

```bash
uv run python scripts/regenerate_v10_scatterplot_matrix.py --coordinates delivered --no-title
```

Outputs go to `outputs/round2_design_coverage_matched_20260129/`. The PNG uses
300 DPI by default; the PDF is vector. The `_render.json` sidecar records archive
and member identities, input hashes, membership and coordinate checks, plate counts,
precision-aware envelope counts, producer hash and both output hashes. PDF bytes and
their sidecar hash vary with the embedded creation timestamp; PNG byte identity
requires the same Matplotlib environment. `--output-dir` selects another directory.

Optional extraction, after verifying the archive hash against the tracked source
record, may be performed into a **new** local directory:

```bash
mkdir -p /private/tmp/v10-january-source
tar -xzf MP_latinhypercube_v10_maxprooptblock_long_20260129.tar.gz \
  -C /private/tmp/v10-january-source \
  plate_designs_v10_maxprooptblock_long/candidate_points_v10.csv \
  plate_designs_v10_maxprooptblock_long/design_matrix_v10.csv \
  plate_designs_v10_maxprooptblock_long/factors_v10.json
uv run python scripts/regenerate_v10_scatterplot_matrix.py --coordinates delivered \
  --design-dir /private/tmp/v10-january-source/plate_designs_v10_maxprooptblock_long --no-title
```

Extracted mode still verifies each member hash and records that the archive itself
was not inspected by that run. It does not require historical planned block
assignments: histogram membership comes from the executed well table.

## Coordinate validation

1. Each archived selected row must be an exact candidate member across all six
   factors. Decimal CSV values are compared directly, without float tolerances.
2. Delivered IDs must match the archived row-order IDs. Each delivered cell may
   differ by at most half one unit in its last recorded decimal place, including
   scientific notation. The allowance comes from the original CSV token, before
   float conversion.
3. Each executed well must agree with its delivered condition within 0.0000005 mM,
   half a six-decimal reporting unit. A direct well-to-archive comparison uses the
   sum of this allowance and the delivered cell's allowance, because two rounding
   steps occurred. It does not use a relative tolerance or a general epsilon.
4. Wells retain recorded plate membership; replicate counts must equal `n_reps`.
   `ctrl_media` has recorded coordinates but is excluded as a non-designed condition.

The same delivered-cell allowances govern envelope diagnostics. A tiny rounded
exceedance of a pool extremum is not called an out-of-pool design point. The original
delivered coordinates are plotted without rescaling, stretching or replacing them
with the full-precision archive values.

## Preserved outputs and provenance

The superseded output directory `outputs/round2_design_coverage_delivered/` is
protected from the corrected renderer. Its activity `act:r2_design_coverage_delivered`
is retained with an immutable pre-correction producer command for historical replay.
The corrected activity is `act:r2_design_coverage_matched_20260129`; its inputs
include the archive and tracked source binding instead of the later design files.
It is the only round-2 activity that does. Every other round-2 activity that cites a
design still cites the round-1 design entities; they are listed in
[the design-lineage errata](DESIGN_LINEAGE_ERRATA.md) (E2), pending the post-submission
re-pointing.

The later planned asset remains reproducible with:

```bash
uv run python scripts/regenerate_v10_scatterplot_matrix.py --coordinates planned
```

Use a separate `--output-dir` when verifying it against a frozen PNG. No optimization,
assay analysis or model study is run by this correction.
