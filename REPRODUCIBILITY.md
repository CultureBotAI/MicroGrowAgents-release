# Artifact reproducibility index

This index links analysis artifacts to their maintained producers, inputs and
historical accounts. Artifact keys are source identities, not document display
numbers. Draft text, captions and placement decisions are maintained outside this
repository.

## Execution and preservation

Use the environment and installation instructions in [GETTING_STARTED.md](docs/GETTING_STARTED.md)
and the tracked `uv.lock`. Run commands from the repository root. Campaign inputs
under `data/` and `outputs/` are often retained locally; a path in this index does
not establish public access. Restore the declared inputs before attempting a replay.

Use a **new output directory** for verification. Paths under `outputs/reproduction/`
below are examples and must be unused. For producers with fixed output paths, use a
disposable checkout containing copies of the necessary inputs. Never overwrite
retained artifacts to test whether they reproduce. The static command check does
not execute a producer or validate its scientific interpretation.

## Recorded replay evidence

The [2026-10-05 replay receipt](provenance/reproduction/producer_replays_2026-10-05.json)
records producer-specific comparisons, source revisions, retained evidence hashes
and limits. These runs used isolated source trees and copied inputs, with separate
output directories. They complement the installed-data acceptance recorded in
[#985](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/985).

The [2026-10-21 dependency rerun](provenance/reproduction/dependency_rerun_2026-10-21.json)
([#1500](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1500)) repeats code paths
affected by the COBRApy 0.32.1/optlang 1.9.1 and rapidfuzz changes against retained outputs
from the earlier stack. The archived-model FBA scenarios, the consensus-model FBA validation
report, the curated-model FBA summary and the 590 nm held-out benchmark reproduce exactly;
the ChEBI fuzzy matcher did not
([#1501](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1501)) until
[PR #1506](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/1506) restored
fuzzywuzzy-equivalent matching with thefuzz. The record lists
what was not rerun, including GEMsemblerAgent, the gene-deletion skill and the 740 nm
benchmark's FBA baseline.

Numerical identity, rendered-file identity and public input acquisition are separate
checks. Several numerical outputs match exactly while image files differ; the
receipt states those differences without treating successful execution as identity.
The original current-record library and Pareto render-only receipts remain unchanged.
Later records separately capture the archived-record reconstruction, matched-culture
numerical recalculation, and the accepted historical producers, including the explicit
Sobol-input route. Each record identifies its executed source or working-tree overlay,
comparison reference, preservation scope and limits; a later replay does not establish
an unknown historical invocation.

### Accepted current-run provenance

The [current-run adoption record](provenance/reproduction/current_run_adoption_2026-10-06.json)
applies the owner's decision to use recorded rerun provenance for data that reproduce.
It selects named numerical components and comparison criteria from the unchanged,
hash-bound replay receipt. Use that recorded run's source, inputs, command, environment
and output evidence where available as provenance for those reproduced components.
Missing original-run records do not by themselves invalidate the accepted reproduction.

The adoption retains every source overlay, missing binding and comparison qualification.
It does not fill missing fields from a current environment or claim the later run generated
the historical artifact. Exact bytes and agreement within the existing tolerance remain
distinct. Rendering, coordinate checks and selected-field reconstructions remain scoped
verification evidence; a current record that differs from its historical reference is
current-only. These checks do not establish unrecorded model calls or AM1/cofactor inputs.

The adoption date records this decision, not a new execution of the producers. Frozen
originals, comparison references, pins, tolerances and the original replay receipt remain
unchanged. [#20](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/20) retains its
remaining acquisition, release and unverified-producer requirements. Local evidence files
named by the receipt are gitignored maintainer records; their hashes identify reviewed
evidence without making those files available to a fresh clone.

### Dated embedding identity verification

The [embedding identity record](provenance/reproduction/embedding_identity_2026-10-06.json)
records a new SHA256 verification of the retained February source, reconstructed v13 index
and April source against their existing pins. All three match. This establishes the bytes
read at the recorded verification time; it does not recover the overwritten original v13
index or show which bytes a historical invocation consumed.

The record also links the contemporaneous upstream attribution of the April source to
`20260423_nometatraits`. That graph label is documented; exact training-graph bytes, the
executed training command and a named frozen MGA consumer remain unverified. The source
files and derived index retain separate hashes and provenance roles.

## Maintained producers

| Artifact | Inputs and identity | Command |
|---|---|---|
| architecture-concept | `docs/architecture/architecture_concept.json`; outputs `docs/architecture/microgrow_agents_architecture_fig1_concept.{svg,png}`. Fixed output paths: disposable checkout only. | `uv run python scripts/generate_architecture_fig1_concept.py` |
| architecture-detailed | Layout defined in the maintained producer; outputs `docs/architecture/microgrow_agents_architecture_v3.{svg,png}`. Fixed output paths: disposable checkout only. | `uv run python scripts/generate_architecture_diagrams_v3.py` |
| delivered-v10-coverage | Original pinned January scientific members from the approved public derivative, executed well table and condition rollup. Prepare the extracted members using the linked acquisition procedure. Source hashes and acquisition: [V10_DELIVERED_COVERAGE.md](docs/V10_DELIVERED_COVERAGE.md), [source binding](provenance/v10_delivered_source.json), [retained-data validation](provenance/v10_delivered_coverage_validation.json). Activity: `act:r2_design_coverage_matched_20260129`. | `uv run python scripts/regenerate_v10_scatterplot_matrix.py --coordinates delivered --design-dir outputs/reproduction/delivered-v10-source/plate_designs_v10_maxprooptblock_long --no-title --output-dir outputs/reproduction/delivered-v10-coverage` |
| growth-auc-primary | `data/experimental/round2_validation/48well/omics_growth_long.csv` plus `data/experimental/plate_designs_v10_maxprooptblock_long__results/plate{1,2,3}.tsv`. Outputs `48well_per_well.csv`, `48well_contrasts.csv`, `round1_per_well.csv`, `round1_contrasts.csv`, `48well_auc_primary.{png,pdf}` and `RUN_METADATA.json`. [Definitions and validation](docs/GROWTH_AUC_ANALYSIS.md). | `uv run python scripts/analyze_growth_auc_primary.py --data-root . --out-dir outputs/reproduction/growth-auc-primary` |
| screen-kinetics-590 | Raw reads in `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/`. Outputs include `per_well_gompertz_590nm.tsv`; measured AUC and fitted maximum OD slope retain distinct definitions. | `uv run python scripts/fit_kinetic_curves.py data/experimental/plate_designs_v10_maxprooptblock_long__round2_results --wavelength 590 --output outputs/reproduction/screen-kinetics-590` |
| round2-screen-own-plate-590 | The four raw-read files and `well_assignment.xlsx` in `data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/`. Wells: the 292 assigned to `ctrl_media` or a designed medium; the 48 `Nd_` calibration wells are not used. Per well: trapezoidal 590 nm AUC above the first read over 144 reads (0 to 47.67 h), on the recorded read timestamps; this is the `AUC_above_baseline` of `screen-kinetics-590`, recomputed so the output stays byte-comparable with the original. Per designed medium: two-sided Welch test of its four wells against the four `ctrl_media` wells on the same plate; Holm correction across 69 tests. Outputs `round2_own_plate_contrasts_590.tsv`, `figure_round2_screen.{png,pdf}` and `summary.json`. The [reproduction record](provenance/reproduction/round2_screen_own_plate_590_2026-11-16.json) names the display item and holds the input, generator and output hashes and the byte-for-byte comparison with the original outputs. The chart now ranks the media from the highest change (1) to the lowest (69); [the record of 2026-12-04](provenance/reproduction/round2_screen_own_plate_590_2026-12-04.json) holds the new generator and chart hashes and shows the table's bytes unchanged. The producer refuses to overwrite existing outputs and stops on a non-finite value. | `uv run python scripts/figures/round2_screen_own_plate_590.py --data-root . --output-dir outputs/reproduction/round2-screen-own-plate-590` |
| pqq-evidence-provenance | Tracked copies of the PQQ evidence record in `provenance/reproduction/pqq_evidence_record/` (`evidence_sources_pqq.tsv` and `pqq_evidence_details.json`, byte-identical to the gitignored originals named in its `record_hashes.json`, which also hashes the record's narrative files that are not copied), and the record of the agent's run named below; every input hash is pinned. The heatmap row is read from the TSV; its 10 drawn columns must equal the JSON scores and `REE_Chemistry` must be 0 in the TSV (its JSON score is not read; the record of 2026-11-19 lists it). The JSON also scores `CHEBI_Classification`, which is not a TSV column and is neither drawn nor checked; the record of 2026-11-19 lists it. The chart has three rows: data resources, the agent's steps that used them (the row was labelled "Agents and tools" until 2026-12-08), and the evidence categories. A box is labelled as the Claude agent's work only if [the record of that agent's run](provenance/reproduction/pqq_evidence_agent_run_2026-02-25.json) holds such a search; reasoning needs none. That record also shows that the agent's prompt expected a score of 1 for every category that is marked, and fixed the others at 0, before any search. The chart shows what the record cites, not that the sources support it: [the record's stated limits](provenance/reproduction/pqq_evidence_record_limits_2026-12-07.json) list, for the record as a whole and for four of its categories, what the cited sources do not show, and say which statements were checked in tracked files (#1912). The 12 edges from components to categories are declared in the producer, each for a source of the matching `type` that the record cites; an edge of any other style stops the run. Every marked category needs an edge; 7 categories are marked. The record names `Established_Biochemistry` twice, and the first entry, which holds its sources, is read (#1909). Outputs `edges.tsv`, `pqq_evidence_provenance.{png,pdf}` and `summary.json`. The [current run's summary](provenance/reproduction/pqq_evidence_provenance_2026-12-08.json) holds the input, generator and output hashes and the boxes. Until 2026-12-08 the chart had two more boxes, the genome annotation (Bakta) and the curated fact sheet, with three dashed edges for repository content the record does not cite (15 edges; the producer at `d81afa14`, [summary of 2026-12-03](provenance/reproduction/pqq_evidence_provenance_2026-12-03.json)). The owner had them removed (#2044), because [the agent's run opened neither source](provenance/reproduction/pqq_fact_sheet_origin_2026-12-08.json). The tracked Bakta excerpt (`SAMN02604258_bakta_pqq_rows.tsv`) and `notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md` stay tracked and are no longer inputs. The [record of 2026-11-19](provenance/reproduction/pqq_evidence_provenance_2026-11-19.json) compares the earlier drawing (the producer at `b642aa53`) with the original outputs. That drawing had no resource row, 13 edges and no source for `Established_Biochemistry`. The producer refuses to run if any output name already exists, including as a dangling symlink. This is a different lineage from the legacy `pqq-provenance-heatmap` row. | `uv run python scripts/figures/pqq_evidence_provenance.py --output-dir outputs/reproduction/pqq-evidence-provenance` |
| response-surfaces-590 | The explicit inputs below chain the newly replayed `screen-kinetics-590` table to the pinned delivered condition rollup. The producer's default fit path remains `outputs/round2_kinetic_fits_590/per_well_gompertz_590nm.tsv`. Both reference modes, nested cross-validation diagnostics and per-condition residuals are written to the new directory. Each panel's slice maximum in `_panels.tsv` carries its plotted range, per-axis edge flag, the surface prediction at the reference condition, the prediction span along each axis through the maximum, the metric's held-out RMSE and how far the maximum rises above the nearer end of each axis. These describe the grid argmax: `--check-grid-factor K` locates it again on a K-times finer grid, which refines the location but cannot confirm it. `_render.json` records the SHA-256 of each input and of the generator, and the git commit only when that commit's copy of the generator is the code that ran. Selection scores are not held-out skill; no pointwise uncertainty band is produced. The figure is drawn at its 6.5 in printed width. `--design-rules mp_medium` greys out the concentrations the Round-2 osmolarity and carbon-to-nitrogen rules exclude in each slice, puts each star on the highest prediction they allow, and appends that maximum as the `feasible_*` columns; the original columns and the fitted surfaces are unchanged. Predictions above the colour scale are hatched and outlined. The main-text figure delivered on 2026-12-04 adds `--reference-mode raw --no-title --dpi 600 --check-grid-factor 10` to this command, and its slice maxima are the `feasible_*` and `fine_feasible_*` columns of that run's `_panels.tsv`. | `uv run python scripts/regenerate_response_surface_grid.py --fits outputs/reproduction/screen-kinetics-590/per_well_gompertz_590nm.tsv --conditions data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv --reference MPOB_008 --wavelength 590 --design-rules mp_medium --output-dir outputs/reproduction/response-surfaces-590` |
| held-out-benchmark-590 | Delivered condition rollup, optional channel-matched ART leaderboard and local consensus metabolic model, as declared by the producer. `AUC_590_mean` is the target; the naive predictor uses training-fold means. Outputs `benchmark_results.{tsv,md}` and `RUN_METADATA.json`. | `uv run python scripts/benchmark/run_dry_benchmark.py --target AUC_590_mean --naive fold --output-dir outputs/reproduction/held-out-benchmark-590` |
| held-out-benchmark-590-uncertainty | Same seeded leave-one-condition-out benchmark as `held-out-benchmark-590` (same inputs, models and seeds), keeping per-condition predictions and the Gaussian-process predictive SD; first verifies the archived `benchmark_results.tsv` R² values reproduce within ±0.003. Reports paired bootstrap intervals for R² and pairwise differences, GP held-out NLPD, interval coverage and a largest-residual sensitivity. Outputs `predictions.tsv`, `uncertainty_results.{json,md}` and `RUN_METADATA.json`; never writes the archived directory. | `uv run python scripts/benchmark/benchmark_uncertainty.py --merged data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/condition_design_outputs_merged.csv --archived provenance/reproduction/references/benchmark_results_590.tsv --output-dir outputs/reproduction/held-out-benchmark-590-uncertainty` |
| art-590-prediction-errors | Unchanged delivered files of ART's 590 nm run: its cross-validated metrics and training table, in [their own folder](provenance/art_590_prediction_errors/README.md). Checks them, the six factor columns against the 590 nm condition table (an input of the row below), then computes pooled RMSE/MAE with intervals from resampled designs, by the method of the row below. Also scores ART's ensemble beside the 590 nm benchmark's saved predictions (an input of the row below) on the 69 condition means both have, with paired differences in error. No model is fitted. | `uv run python scripts/summarize_art_590_prediction_errors.py --output-dir outputs/reproduction/art-590-prediction-errors --iterations 2000 --seed 0` |
| retained-prediction-error-supplement | Unchanged retained 590 nm benchmark and surface predictions, five populations and no ART population ([#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805)); verified source copies, precision and score definitions are in [the supplementary account](provenance/prediction_error_supplement/README.md). Computes pooled RMSE/MAE and conditional paired intervals without fitting models. | `uv run python scripts/summarize_retained_prediction_errors.py --output-dir outputs/reproduction/retained-prediction-errors --iterations 2000 --seed 0` |
| gp-calibration | The tracked copy of the retained 590 nm benchmark predictions in `provenance/prediction_error_supplement/inputs/benchmark_predictions_590.tsv`, verified against its recorded hash. Reports GP and naive interval coverage at 48 nominal levels, GP and naive NLPD, the NLPD-minimizing SD scale, mean absolute calibration errors and a 10-bin PIT histogram, without fitting models ([#1493](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1493)); GP coverage, the best scale and the GP calibration error are also reported without MPOB_009, the largest standardized residual. Reproduces the 2026-09-25 retained numbers; at 200 dpi with the locked matplotlib 3.10.8 and Pillow 12.3.0 on macOS its PNG was byte-identical to the retained image. Outputs `gp_calibration.{json,png,pdf}` and `RUN_METADATA.json`. | `uv run python scripts/plot_gp_calibration.py --output-dir outputs/reproduction/gp-calibration` |
| det-md-chemical-identity | Local DuckDB, ingredient corpus, configured factor inventory and retained response artifacts declared by the producer. Outputs `RESULTS.json`, `METRICS.json` and `figure_s2_factor_selection.{png,pdf}`. Chemical-identity overlap is distinct from the archived functional-bucket overlap. | `uv run python scripts/ablation/det_md_baseline.py --output-dir outputs/reproduction/det-md-chemical-identity` |

Run `screen-kinetics-590` before `response-surfaces-590`; the explicit `--fits`
path uses that newly generated table. The response-surface and uncertainty
commands explicitly name the pinned delivered condition rollup. Uncertainty also
requires the [tracked retained reference](provenance/reproduction/references/README.md)
named by `--archived`; its original identity and full checksum are recorded beside
the file. Use an unused replay destination:
the uncertainty producer refuses any existing output directory, including its
retained historical default. These paths keep the replay outputs separate from
the reference artifacts (issue #1139).

The 48-well primary response is the signed trapezoidal integral of blank-
corrected OD600 after subtraction of the first observed value. The blank is the
mean of eight wells that were left empty, not of uninoculated medium (operator,
2026-12-08; `docs/EXPERIMENTALIST_QS_RESOLVED.md`, section 0g); it cancels in this
response and not in the sensitivities that keep the first reading. Its metric choice
is retrospective and outcome-aware. The producer retains raw-blank-corrected AUC,
robust peak, raw peak and endpoint as separate sensitivities. Its Round-1 output is
a partial integral over sparse observations, not a full growth curve or a common
cross-round endpoint. These calculations do not replace the paired 6 h OD–Nd axis.

## Reasoning-record library example

Built `data/provenance/round{0,1,2}_manifest.yaml` files supply the deterministic
reasoning-record analysis. Claims are hand-curated into those manifests; this
operation audits the record rather than measuring autonomous detection.

From the clone's repository root, build the local-only manifests before running
the library example:

```bash
just build-provenance-manifest
```

This records the artifacts available in that checkout; it does not download
missing inputs or rerun the scientific analyses.

```python
from microgrowagents.skills.analysis.analyze_reasoning_trace import AnalyzeReasoningTraceSkill

AnalyzeReasoningTraceSkill().execute(
    rounds=[0, 1, 2], output_dir="outputs/reproduction/reasoning-trace"
)
```

The library examples here and under Matched-culture Pareto rendering are outside
the static CLI checker.
Their named APIs and output arguments must be checked against the corresponding
maintained source; a passing command gate does not verify them or their local inputs.

## Archived reasoning record

The [archived-record contract](provenance/reproduction/archived_reasoning_record.json)
pins the historical builder source, the reasoning core as it stood when the record was
made, and both retained output identities. That core is kept as
`src/microgrowagents/analysis/archived_reasoning_core.py`, a byte-identical copy that is
never edited; the live module, `reasoning_trace.py`, has changed since (#1781).

The replay needs the development repository: its Git history, or an exported copy of the
historical builder, which is not released. From the public release it cannot be run
(#1784); there the contract stands as the record of the two outputs' identities and of
the per-round counts.

In a checkout of the development repository, run this explicit command:

```bash
uv run python -m microgrowagents.analysis.archived_reasoning_replay --contract provenance/reproduction/archived_reasoning_record.json --repository . --output-dir outputs/reproduction/archived-reasoning-record
```

The command reads the pinned Git object without executing the historical builder
or fetching missing history. Git must support `--no-lazy-fetch`; otherwise use
the explicit builder-file route below. If the object is absent, it prints an explicit
`git fetch origin` command for the required revision. An exported copy of the
same builder can instead be supplied with `--builder-source PATH`; its full hash
must match the contract. The installed copy of the archived core must also match its pin.

Only consumed literal fields are reconstructed in memory. Unused attribution is
omitted, and expert-prior details are represented by their count alone. No local
provenance manifest, database or scientific input is read or regenerated. The
new directory receives `reasoning_trace.json`, `reasoning_trace.md`, and a technical
`REPLAY_RECEIPT.json`. Both record hashes must match before any output is written.
Existing destinations and symlink ancestors are refused. Publication uses a
private `.archived-record-*` staging directory and the operating system's
exclusive directory rename (macOS or Linux). If that primitive is unavailable
or concurrent interference is detected, the command fails and retains staged
or published files for inspection; it never removes a competing destination.

This verifies a rendering from reconstructed selected inputs. The original full
YAML bytes and the historical invocation's source revision remain unverified;
the source revision in the receipt identifies this reconstruction. It does not
repeat the underlying analyses or replace the current reasoning record. Keep the
retained output files and global frozen/input manifests unchanged (issue #1160).

## Matched-culture Pareto rendering

Matched-culture replay inputs are acquired by `just download-project` and installed by
`uv run python scripts/setup_collaborator.py --extract-only`. The separate
[replay-input contract](provenance/replay_inputs/matched_culture_pareto.json) pins the
archive and every member. It contains the retained membership table and both input
statistics tables, plus two separately named public modality declarations and their
notice and derivation record. No analysis is rerun during installation.

The original `measurement_modality.yaml` files remain private and unchanged. The
public files are named `measurement_modality.redacted.yaml`; only a missing original
permits this declared, hash-verified fallback. Existing originals keep precedence,
and the ordinary modality and column checks still apply. An invalid or linked
original is not hidden by a public view. Matching installed files are retained;
differing files and unsafe archive members are refused before any bundle writes.
The authoritative frozen and input manifests are not repinned.

The retained numerical input is
`outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv`. The `samewell` path is
a historical identifier: OD600 and residual Nd are from the **same source culture
at the same timepoint, split into two preparations**. The 600 nm preparation is
unprocessed; the 660 nm preparation is processed and receives arsenazo dye. See the
[instrument record](provenance/instruments/arsenazo_plate_reader.yaml) and
[assay record](provenance/assay_types/arsenazo_nd.yaml).

Render the frozen membership table without resampling or recalculating its values:

```python
from pathlib import Path

import pandas as pd

from scripts.mc_pareto_round2 import plot_mc_pareto

destination = Path("outputs/reproduction/matched-culture-pareto")
destination.mkdir(parents=True, exist_ok=False)
membership = pd.read_csv(
    "outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv", sep="\t"
)
plot_mc_pareto(
    membership,
    destination,
    timepoint="t2",
    biomass_label="600 nm, same source culture, separate preparations",
    bio="OD600",
)
```

This is the retained independent-normal Monte Carlo account, not a paired
bootstrap, biological recovery test or new AUC analysis. Absolute 6 h OD600 and
increment-based sensitivities remain different responses. Residual soluble Nd
does not by itself establish cellular uptake.

For **historical pixel replay only**, use a different new destination and the
explicit old label `biomass_label="600 nm, same well as the Nd read"`. That label is
historically inaccurate about the preparation and must not be used for a corrected
render. The equivalent CLI override is
`--biomass-label '600 nm, same well as the Nd read'`; it does not change the numerical
inputs or sample preparation. A historical pixel-identity receipt applies to that
label and its recorded rendering environment, not to the corrected text/layout.

## Historical and separately scoped producers

These identities remain available for inspection and replay. They are not aliases
for the maintained primary metrics above. Commands that fit or resample are replay
recipes, not instructions to launch a new study during documentation maintenance.

| Artifact | Inputs and historical scope | Command |
|---|---|---|
| validation-robust-peak | Retained `data/experimental/round2_validation/48well/` inputs. Produces `figure_48well_validation.{png,pdf}` and `validation_vs_control.csv` using the older robust-peak emphasis. Its significance annotations must not be transferred to the AUC-primary plot. | `uv run python scripts/analyze_round2_48well_validation.py --output-dir outputs/reproduction/validation-robust-peak` |
| matched-culture-pareto-recalculation | Retained 6 h OD600 statistics and the separate Nd assay TSV declared by the CLI defaults. Same source culture, separate preparations; two objectives, seed 0 and 1,000 independent-normal samples. The render-only procedure above is sufficient when the numerical table is already retained. | `uv run python scripts/mc_pareto_round2.py --seed 0 --n-samples 1000 --endpoint-timepoint t2 --no-abs590 --od600 outputs/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_samewell_od600_experimental_analysis_absolute/v10_maxprooptblock_long__round2_results_asezuran_samewell_od600_replicate_statistics_absolute.tsv --biomass-label '600 nm, same source culture, separate preparations' --output-dir outputs/reproduction/matched-culture-pareto-recalculation` |
| planned-v10-coverage | Later `data/designs/MP_latinhypercube/plate_designs_v10_maxprooptblock_long/` design, including the unsuffixed `design_matrix_v10.csv`; not the matching January delivered pool. Historical planned PNG sha256 prefix `5dcb904f` identifies the retained account. | `uv run python scripts/regenerate_v10_scatterplot_matrix.py --coordinates planned --output-dir outputs/reproduction/planned-v10-coverage` |
| held-out-benchmark-740 | Archived `AUC_740_mean` channel and leaky global-mean naive baseline. The latter includes the held-out observation and is preserved only for historical replay. Results and stochastic-estimator corrections: [external-review record](docs/EXTERNAL_REVIEW_2026-09-08_CORRECTIONS.md). | `uv run python scripts/benchmark/run_dry_benchmark.py --target AUC_740_mean --naive global --output-dir outputs/reproduction/held-out-benchmark-740` |
| pqq-provenance-heatmap | `docs/figures/explanatory_heatmap_pqq_baseline.png` and single-row `data/designs/MP_plus/MP_plus_PQQ_baseline_evidence/evidence_sources_pqq.tsv`. This producer's component inventory defines this lineage; a separately edited illustration is not reproducible merely by substituting it. The pre-#63 image and corrected arrow-family render are distinct. Fixed output path: disposable checkout only. | `uv run python scripts/generate_provenance_heatmap.py --heatmap-image docs/figures/explanatory_heatmap_pqq_baseline.png --tsv-path data/designs/MP_plus/MP_plus_PQQ_baseline_evidence/evidence_sources_pqq.tsv --row 1` |
| dbtl-summary | Default panel input is `outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv`, paired by source culture and timepoint. The command explicitly selects the [tracked, unchanged Sobol reference](provenance/reproduction/references/README.md); factor inventories and sensitivity values remain unchanged. Omitting `--sobol-file` keeps the original analysis-output path. `--mc-source published` selects a separate retracted cross-culture lineage. Outputs are redirected to a new directory. | `uv run python scripts/figures/dbtl_summary_figure.py --sobol-file provenance/reproduction/references/sensitivity_sobol_absolute.csv --output-dir outputs/reproduction/dbtl-summary` |

### Preserved identities and unresolved provenance

- `outputs/round2_design_coverage_delivered/` is the superseded mixed-design output;
  its pinned historical producer and replay are separate from the matched archive.
  The maintained delivered renderer protects that directory.
- `outputs/round2_mc_pareto/` and `outputs/round2_3way_pareto/` are retracted
  cross-culture accounts; see [retraction registry](provenance/retracted_outputs.yaml).
  Neither supplies the matched-culture membership table above.
- `outputs/round2_kinetic_fits/per_condition_compare_gompertz_740nm.tsv` is the
  historical 740 nm kinetic comparison, not a 590 nm output. The correctly named
  maximum-slope columns use OD/h and retain numerically equal legacy aliases.
  [Estimator definitions](docs/INSTRUMENT_ASSAY_MAP.md) distinguish those slopes
  from the collaborator’s log-linear rate estimates.
- `outputs/ablation_det_md/RESULTS.json` is the archived Det-MD account; the
  maintained chemical-identity producer writes a separate output. The preregistration
  tag `ablation-prereg-v1` already exists at commit `bbb1255`; a copy of the tagged script is in
  [`provenance/ablation_prereg_v1/`](provenance/ablation_prereg_v1/README.md), with the design file
  it reads (`factors_v15_maxpro.json`).
- `provenance/reproduction/det_md_on_complete_kg_load_2026-12-23.json` records the Det-MD baseline
  run on the frozen database and on a database with a complete KG-Microbe load (#2337). On the frozen
  database it writes the archived factor files byte for byte. On the complete load the first arm and
  the overlap metrics are identical; the second arm selects the same six factors from more entries.
  The frozen database stays the database of record
  ([load-loss record](provenance/gaps/kg_edges_production_load_loss.yaml)).
- `provenance/reproduction/reported_counts_2026-12-03.json` records reported numbers whose own
  outputs are not tracked: the Det-MD organism and recipe counts, the 2026-01-29 design archive's
  criterion, candidate count and run time, the Round-2 wells below the lowest Nd standard, and
  the 590 nm benchmark's R² intervals.
- Four more post-hoc records of 2026-12-03 are beside it. `recipe_score_controls_2026-12-03.json`
  shows that the registered recipe score can reach 1 and why every stored response scored 0. It also
  shows what the scores become when different forms of one factor's name count as one factor: agreement
  between runs rises, and the second model's exclusion score falls in two arms.
  `det_md_b_media_only_2026-12-03.json` reruns the Det-MD-B selection without the stock-solution entries.
  `round2_factor_associations_2026-12-03.json` relates Round-2 growth to each design factor.
  `round2_fit_quality_2026-12-03.json` and its table give the R² of the Gompertz fit of every Round-2 well.
- `scripts/adhoc/trial_record_20261203.py` checks a fault-trial or factor-selection record against the
  tracked run registers. Those records, of the Codex trials, are in the deposit and not in the repository.
  The records of the Claude fault trials are in `provenance/trial_records`, and
  `scripts/adhoc/claude_trial_record_20261204.py check` checks them.
- Historical raster splitting in `scripts/figures/split_figure5_further.py` operates
  on retained rasters rather than primary measurements and writes fixed paths. It
  is not a substitute for the maintained AUC or response-surface producers.
- The provenance of the earlier methanol/PQQ surface was inferred rather than
  recorded. `scripts/build_round2_replicate_statistics.py` is an adapter and has no
  `--pair` flag; do not claim it generated that surface. A native edited illustration
  or manually curated task table likewise requires its own external authoring record.

## Study accounts and release dependencies

The [original execution account](provenance/agentic_program_execution_account.json),
[stopped format account](provenance/agentic_program_units_896_v1_stopped_account.json)
and [completed amendment](provenance/agentic_program_units_v1_1_execution_account.json)
remain distinct. Their tracked indexes identify local ledgers, frozen reports and
preservation receipts; they do not contain every native response payload or provide
public access. No additional model execution is required to maintain this index.

The current repository remains private. The recorded release route uses a clean
tree in a new public repository; see the
[release-content decision](docs/RELEASE_CONTENT_POLICY_AUDIT.md#disposition-and-owner-decision)
and [deposit preparation](docs/ZENODO_DEPOSIT.md). The recorded licensing plan
retains the existing software terms and plans project-data CC BY 4.0 after
submission, subject to third-party terms. Source-specific review, actual artifact
access, deposit authorization and post-release fresh-clone reproduction remain
separate requirements. Local replay success is not evidence that an external reader
can acquire all inputs or reproduce the full study.
