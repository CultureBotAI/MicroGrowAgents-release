#!/usr/bin/env bash
# Regenerate the round-1 vs round-2 report into a NEW directory and diff it against the copy
# on disk, which stays untouched.
#
# Purpose: #2132 changed the report template of scripts/compare_round1_vs_round2.py (round
# 1's growth wavelength is quoted through describe_wavelength()). The copy on disk,
# outputs/round1_vs_round2/REPRODUCIBILITY_REPORT.md, is pinned by sha256 in
# provenance/prereg/historical_activities_v1.json and historical_activities_codex_v2.json,
# so it is not regenerated in place. This shows what a fresh run would change.
# Inputs:  $1 = the checkout whose outputs/ holds the four replicate-statistics tables and
#          the pinned report (read only); $2 = a new, absent output directory.
# Outputs: the regenerated files in $2, then a diff of report and tables against $1's copies.
# Exit:    0 when both tables are identical (the report may differ; that is what it shows),
#          1 when a table differs, 2 when an input cannot be read or compared (#2165).
# Run from the repository root of the change under test. Date: 2026-12-13.
set -euo pipefail
src=${1:?checkout with outputs/}; out=${2:?new output directory}
[[ -e "$out" ]] && { echo "refusing: $out exists" >&2; exit 2; }
o="$src/outputs"
for f in growth_compare.tsv nd_compare.tsv REPRODUCIBILITY_REPORT.md; do
  [[ -r "$o/round1_vs_round2/$f" ]] || { echo "NOT COMPARED: cannot read $o/round1_vs_round2/$f" >&2; exit 2; }
done
# A failed run is an input that could not be compared, not a difference (#2179).
rc=0
uv run --no-sync python scripts/compare_round1_vs_round2.py \
  --r1-growth "$o/plate_designs_v10_maxprooptblock_long__results_experimental_analysis_absolute/v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv" \
  --r1-nd "$o/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/v10_maxprooptblock_long__results_asezuran_replicate_statistics_absolute.tsv" \
  --r2-growth "$o/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis_absolute/v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv" \
  --r2-nd "$o/plate_designs_v10_maxprooptblock_long__round2_results_asezuran_experimental_analysis_absolute/v10_maxprooptblock_long__round2_results_asezuran_replicate_statistics_absolute.tsv" \
  --endpoint-timepoint t2 --allow-cross-wavelength --output-dir "$out" || rc=$?
(( rc == 0 )) || { echo "NOT COMPARED: the comparison run failed (exit $rc)" >&2; exit 2; }
status=0
for f in growth_compare.tsv nd_compare.tsv; do
  rc=0; cmp -s "$o/round1_vs_round2/$f" "$out/$f" || rc=$?
  case $rc in
    0) echo "IDENTICAL $f" ;;
    1) echo "DIFFERS $f"; status=1 ;;
    *) echo "NOT COMPARED $f (cmp exit $rc)" >&2; exit 2 ;;
  esac
done
echo "--- report diff (pinned copy vs regenerated) ---"
rc=0; diff "$o/round1_vs_round2/REPRODUCIBILITY_REPORT.md" "$out/REPRODUCIBILITY_REPORT.md" || rc=$?
(( rc <= 1 )) || { echo "NOT COMPARED REPRODUCIBILITY_REPORT.md (diff exit $rc)" >&2; exit 2; }
exit $status
