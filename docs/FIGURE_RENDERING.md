# Analysis figure rendering

The coverage and response-surface generators support `--no-title`. Full diagnostic
text remains in a sibling `_render.json`, and hiding the title leaves the
response-surface numerical tables unchanged. `--dpi 200` generates compact PNGs, and
each command also writes a vector PDF. These commands use a separate output directory
to preserve earlier artifacts.

The response-surface `_panels.tsv` also describes each panel's slice maximum in
columns appended after its original ones, and its `_render.json` records the identity
of the inputs and of the generator (the `inputs` and `generator` keys). The module
docstring of `scripts/regenerate_response_surface_grid.py` defines each column and key.

```bash
uv run python scripts/regenerate_v10_scatterplot_matrix.py \
  --coordinates delivered --no-title --dpi 200 \
  --output-dir outputs/figures_821_822/coverage

uv run python scripts/regenerate_response_surface_grid.py \
  --reference-mode both --no-title --dpi 200 \
  --output-dir outputs/figures_821_822/response
```

Delivered coverage reads factor coordinates from
`condition_design_outputs_merged.csv` and well membership from
`master_wide_with_nd_predictions.csv` in the Round-2 `results_asezuran` directory.
Use `--delivered-csv` and `--executed-csv` to supply alternate inputs explicitly.
It rejects missing columns, duplicate well identities, different condition sets,
replicate-count disagreement, and coordinate disagreement beyond the executed
table's six-decimal rounding in mM. Planned block assignments are used only by
`--coordinates planned`.

The executed data contain 276 designed wells: 72 on Plate 1 and 68 each on Plates
2–4. Controls and calibration wells are excluded from the coverage grid. The
response-surface fits retain their control anchor and their existing fit-quality
rule; title visibility and resolution affect only rendering.

The skill table records `minimum_wells_per_condition=1` and `requires_good_fit`.
The slope mean uses accepted fits; AUC uses all measured wells. This shares the
metric-sensitivity analysis's well-level fit gate, but its within-plate contrast
needs two condition wells and two control wells on the same plate (#840).
The metric-sensitivity report derives fit coverage separately for both channels
and labels the exclusions attached to each ranked measure (#841).

The validated PNG dimensions are 3576 × 3541 for delivered coverage, 3802 × 3859
for the raw response grid, and 3813 × 3859 for the plate-referenced response grid.
All are below 25 million pixels. Title visibility preserves the numerical tables;
the additional inclusion columns describe their existing condition rule.
Regression coverage lives in
`tests/test_scripts/test_regenerate_v10_scatterplot_matrix.py` and
`tests/test_scripts/test_regenerate_response_surface_grid.py`.

Tracked code fixes: [#821](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/821)
and [#822](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/822).
