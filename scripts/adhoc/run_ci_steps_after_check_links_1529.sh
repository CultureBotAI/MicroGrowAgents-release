#!/usr/bin/env bash
# Run locally the CI steps that .github/workflows/main.yaml skips while `just check-links`
# fails on main (#1522), so a PR's evidence is not limited to the steps before it.
#
# SUPERSEDED (#1877, #1890, 2026-12-02): CI now picks a PR's tests with
# scripts/select_pr_tests.py. The "tier + changed tests" list below is the selection of
# #1529/#1535, kept as their record; it runs less than CI does today.
#
# Purpose: #1529 finding 7. CI on PR #1528 (and #1523) stopped at "Check markdown links",
#          so none of the later steps ran. #1535 F1/F2/F7: exit non-zero when a step fails,
#          build the test list and environment as CI does, run the two gates that are
#          prerequisites of test-critical-plus, and refuse a dirty tree.
# Inputs:  run from the root of a fresh clone on the PR branch (a worktree may hold ignored
#          local copies a clone lacks); the project venv must be synced with
#          --all-extras --group dev (as CI does). LOG_DIR must lie outside the repository.
# Outputs: one line per step with its exit code; full logs under $LOG_DIR; exit status 1
#          if any step failed.
# Skipped: "Download public data" (network) and steps that need it beyond what is local.
# Date:    2026-11-07; revised 2026-11-08 (#1535).
set -uo pipefail

LOG_DIR=${LOG_DIR:?set LOG_DIR to a directory outside the repository}
mkdir -p "$LOG_DIR"
TOP=$(git rev-parse --show-toplevel)
case "$(cd "$LOG_DIR" && pwd -P)/" in
  "$(cd "$TOP" && pwd -P)"/*) echo "LOG_DIR is inside the repository: $LOG_DIR" >&2; exit 2 ;;
esac
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "tracked changes (staged or not) present; commit them first" >&2; exit 2
fi
git fetch -q origin main || { echo "could not fetch origin/main" >&2; exit 2; }

FAILED=()
step() {
  local name=$1; shift
  "$@" > "$LOG_DIR/$name.log" 2>&1
  local rc=$?
  [ "$rc" -eq 0 ] || FAILED+=("$name")
  printf '%-28s exit=%s  (%s)\n' "$name" "$rc" "$(tail -1 "$LOG_DIR/$name.log" | cut -c1-110)"
}

echo "branch $(git rev-parse --abbrev-ref HEAD) @ $(git rev-parse --short HEAD); origin/main @ $(git rev-parse --short origin/main)"
step release-archives          bash -c 'rm -rf "$0" && uv build -q --out-dir "$0" && uv run --no-sync python scripts/check_release_artifacts.py "$0"' "$LOG_DIR/dist"
step check-docs                just check-docs
step build-provenance          just build-provenance-manifest
step format                    just format
step check-phrasings           just check-phrasings
step check-advertised-outputs  just check-advertised-outputs
step check-license-consistency just check-license-consistency
step check-instrument-assay    just check-instrument-assay
step verify-frozen-baseline    just verify-frozen-baseline
step mypy-scopes               just mypy-scopes
step check-critical-tier       just check-critical-tier
# `just test-critical-plus` has check-links as a prerequisite, so call its pytest directly:
# the critical tier plus the test files this branch adds or changes (not deleted ones),
# built as main.yaml builds them, with CI's environment.
CHANGED=$(git diff --name-only --diff-filter=d origin/main...HEAD -- tests/ \
            | grep '\.py$' | grep -v '\.bak$' || true)
TESTS=$( { grep -vE '^\s*(#|$)' tests/critical_modules.txt; printf '%s\n' "$CHANGED"; } \
           | grep -v '^$' | sort -u | tr '\n' ' ')
step critical-tier-tests env MGA_REQUIRE_PROVENANCE_MANIFESTS=1 MGA_CHECKOUT_WRITE_GUARD=1 \
  MGA_REQUIRE_ALL_EXTRAS=1 bash -c "uv run --no-sync pytest -q $TESTS"

if [ "${#FAILED[@]}" -gt 0 ]; then
  echo "FAILED: ${FAILED[*]}"
  exit 1
fi
echo "all steps passed"
