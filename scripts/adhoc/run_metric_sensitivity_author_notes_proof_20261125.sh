#!/usr/bin/env bash
# Purpose: run the metric-sensitivity script three ways, to show that moving the
#   author-facing section of its report into its own module changes no output (#1778).
#     before  the script as it was at the base commit, before the move
#     after   the script now, with the section's module present
#     absent  the script now, with the section's module file set aside
#   Compare the three folders with
#   scripts/adhoc/compare_metric_sensitivity_author_notes_runs_20261125.py.
# Inputs: the five gitignored files the script reads, at their usual paths under
#   outputs/ in this checkout. BASE_COMMIT names the commit before the move
#   (default f9b5bcc1). An optional argument picks one phase: before, after or absent.
# Outputs: outputs/reproduction/metric_sensitivity_author_notes_1778/{before,after,absent}/
#   and absent_stdout.txt beside them. Nothing outside that folder is kept: the "before"
#   copy of the script and the set-aside module are put back or removed on exit.
# Notes: SOURCE_DATE_EPOCH is fixed so the PDF's creation date is the same in every run.
#   UV_OFFLINE keeps uv from the network. --write-baseline is never passed, so the
#   tracked baseline at the repository root is not written.
# Issue: #1778. Date: 2026-11-25.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

BASE="${BASE_COMMIT:-f9b5bcc1}"
OUT="outputs/reproduction/metric_sensitivity_author_notes_1778"
SCRIPT="scripts/build_metric_sensitivity_table.py"
MODULE="scripts/metric_sensitivity_author_notes.py"
# The "before" copy sits beside the script, so its REPO_ROOT and sys.path[0] are the same.
BEFORE_COPY="scripts/before_move_build_metric_sensitivity_table.py"
SET_ASIDE="$OUT/module_set_aside.py"
PHASE="${1:-all}"

export SOURCE_DATE_EPOCH=1795564800
export UV_OFFLINE=1

restore() {
  rm -f "$BEFORE_COPY"
  if [[ -f "$SET_ASIDE" ]]; then mv "$SET_ASIDE" "$MODULE"; fi
}
trap restore EXIT

fresh() {
  if [[ -e "$OUT/$1" ]]; then
    echo "refusing to reuse $OUT/$1; remove it first" >&2
    exit 1
  fi
  mkdir -p "$OUT"
}

run_before() {
  fresh before
  git show "$BASE:$SCRIPT" > "$BEFORE_COPY"
  uv run python "$BEFORE_COPY" --output-dir "$OUT/before"
  rm -f "$BEFORE_COPY"
}

run_after() {
  fresh after
  test -f "$MODULE"
  uv run python "$SCRIPT" --output-dir "$OUT/after"
}

run_absent() {
  fresh absent
  mv "$MODULE" "$SET_ASIDE"
  uv run python "$SCRIPT" --output-dir "$OUT/absent" | tee "$OUT/absent_stdout.txt"
  mv "$SET_ASIDE" "$MODULE"
}

case "$PHASE" in
  before) run_before ;;
  after) run_after ;;
  absent) run_absent ;;
  all) run_before; run_after; run_absent ;;
  *) echo "unknown phase: $PHASE" >&2; exit 2 ;;
esac
