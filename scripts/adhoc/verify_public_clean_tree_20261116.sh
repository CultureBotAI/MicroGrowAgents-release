#!/usr/bin/env bash
# Verify a built public clean tree in an isolated copy and write a gate table.
#
# Purpose: release work package 2 (#83, #722, #972; review fixes #1609, #1610, #1611, #1622;
#   2026-11-17: the default suite is expected to pass, after #1623 and the release_tree skips).
#   The built tree must stay pristine, so this script copies it, commits the copy to a
#   throwaway LOCAL repository (core.autocrlf off; never pushed), tags that commit v1.3.0 (#1603)
#   locally to check the package version, installs the copy into its own environment, and
#   runs the gates of the fresh-clone check recorded on #20 for an unpopulated clone, plus
#   the repository's own gates and the default test suite.
# Inputs:  $1 = built tree (read only)          $2 = work directory (must not exist)
#          $3 = expected tree_sha256, recorded from the build's output
# Outputs: $2/copy (the verification copy), $2/logs/<gate>.log, $2/gates.tsv
#          gates.tsv columns: gate, command, exit_status, expected_exit, result, explanation
#          The command column is written relative to the tree (no absolute path).
# Nothing is pushed, published or sent anywhere. Date: 2026-11-16.
set -u

TREE=$(cd "$1" && pwd)
WORK=$2
EXPECTED_TREE_SHA256=$3
if [ -e "$WORK" ]; then echo "refusing: $WORK exists" >&2; exit 2; fi
mkdir -p "$WORK/logs"
WORK=$(cd "$WORK" && pwd)
COPY=$WORK/copy
TSV=$WORK/gates.tsv
BUILDER=scripts/adhoc/build_public_clean_tree_20261116.py
printf 'gate\tcommand\texit_status\texpected_exit\tresult\texplanation\n' > "$TSV"

cp -a "$TREE" "$COPY"
cd "$COPY" || exit 2

# gate <name> <expected exit> <summary regex or ""> <explanation> -- <command...>
gate() {
  local name=$1 expected=$2 pattern=$3 explanation=$4; shift 5
  "$@" > "$WORK/logs/$name.log" 2>&1
  local status=$?
  local result=""
  if [ -n "$pattern" ]; then
    result=$(grep -E "$pattern" "$WORK/logs/$name.log" | tail -1)
  fi
  if [ -z "$result" ]; then
    result=$(grep -v '^[[:space:]]*$' "$WORK/logs/$name.log" | tail -1)
  fi
  result=$(printf '%s' "$result" | tr '\t' ' ' | sed 's/^[[:space:]]*//' | cut -c1-200)
  local shown="$*"
  shown=${shown//"$COPY"/.}
  shown=${shown//"$WORK"/<work>}
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$name" "$shown" "$status" "$expected" "${result:-(no output)}" \
    "$explanation" >> "$TSV"
  echo "$name exit=$status expected=$expected :: $result"
}

gate manifest_verify_working 0 'clear|tree_sha256_matches' \
  "Every file re-hashed; tree hash and totals recomputed from the manifest and compared with the build's." \
  -- python3 "$BUILDER" verify --tree . --expected-tree-sha256 "$EXPECTED_TREE_SHA256"

git init -q -b main .
git -c core.autocrlf=false add --force --all
git -c user.name="clean-tree verification" -c user.email="noreply@example.invalid" \
  commit -q -m "local verification copy; never pushed"
git -c user.name="clean-tree verification" -c user.email="noreply@example.invalid" \
  tag -a v1.3.0 -m "local rehearsal tag; never pushed"

gate manifest_verify_committed 0 'clear' \
  "The blobs of the local commit, which is what a push would send, checked against the manifest." \
  -- python3 "$BUILDER" verify --tree . --committed --expected-tree-sha256 "$EXPECTED_TREE_SHA256"
gate no_untracked_after_commit 0 '' \
  "git add --force --all left nothing behind." \
  -- bash -c 'n=$(git status --short | wc -l | tr -d " "); echo "untracked_or_modified=$n"; test "$n" -eq 0'
gate install 0 '' "Locked install with all extras and the dev group, in the copy's own environment." \
  -- uv sync --locked --all-extras --group dev
gate package_version 0 '' \
  "A Git checkout at the local v1.3.0 tag (#1603). A source archive without .git would differ (#1617)." \
  -- bash -c 'v=$(uv run python -c "import importlib.metadata as m; print(m.version(\"microgrowagents\"))"); echo "installed version: $v"; test "$v" = "1.3.0"'
# The gates of the fresh-clone check on #20, stage 1 (unpopulated clone).
gate setup_collaborator 0 'Setup complete|Next steps|complete' "#20 stage 1." \
  -- uv run python scripts/setup_collaborator.py --skip-download
gate check_figure_commands 0 '' "#20 stage 1." -- uv run python scripts/check_figure_commands.py
gate hash_input_data_verify 1 'verified|Combined' \
  "#20 stage 1 expects exit 1 in an unpopulated tree: the gitignored inputs are absent." \
  -- uv run python scripts/hash_input_data.py --verify
gate verify_frozen_baseline 0 'match ·' \
  "#20 stage 1. Missing entities are gitignored files absent from a fresh tree, not drift." \
  -- uv run python scripts/verify_frozen_baseline.py
# The repository's own gates.
gate check_manuscript_content 0 '' "" -- just check-manuscript-content
gate format 0 '' "" -- just format
gate check_links 0 '' "" -- just check-links
gate check_phrasings 0 '' "" -- just check-phrasings
gate check_instrument_assay 0 '' "" -- just check-instrument-assay
gate check_critical_tier 0 '' "" -- just check-critical-tier
gate check_license_consistency 0 '' "" -- just check-license-consistency
gate check_advertised_outputs 0 '' "" -- just check-advertised-outputs
gate mypy_scopes 0 'maintained-scripts|NEW' "" -- just mypy-scopes
gate pytest_default_suite 0 'passed|failed' \
  "No failure expected: history tests skip in a tree declaring no history (#1601, #1623); tests of left-out files skip (#1607, #1620)." \
  -- uv run pytest -q -p no:cacheprovider
echo "gate table: $TSV"
