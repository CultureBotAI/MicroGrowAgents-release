#!/usr/bin/env bash
# Run the released verifier on the deposit copies of the manifests as a public reader would.
#
# Purpose: the deposit copies of the candidates since 2026-11-26 mark a file that is in neither the public tree nor the deposit NOT_RELEASED
#   (#1776), so that the released verifier passes for a reader who has only what is
#   released. This script tries it both ways:
#     case A: the public tree and the four manifest copies, nothing else;
#     case B: the public tree with every deposit member at its repository path.
#   It also validates the four copies against the released schema.
# Inputs:  $1 = a scratch directory that holds `tree/`, a public tree built by
#            scripts/adhoc/build_public_clean_tree_20261116.py from the commit under test;
#          $2 = a deposit stage's `repository_files/` directory (read only);
#          $3 = the date of the views folder the copies are in; the stage must hold it
#            (required since #1863, so no run silently checks a superseded candidate's copies).
# Outputs: under $1 only: `reader-a/`, `reader-b/` (copies of the tree; on macOS the files
#          are cloned where the file system can), and `reader-*.out`. Run on macOS only so far. A line per case on stdout. Exit 1 if a verifier run or
#          a validation fails. Nothing is written to the tree or the stage.
# Serves:  #1755 (and #1776, #1777). Date: 2026-11-26.
set -euo pipefail
R=$(cd "$1" && pwd); STAGE=$(cd "$2" && pwd)
for copy in reader-a reader-b; do
  if [ -e "$R/$copy" ]; then echo "refusing: $R/$copy exists" >&2; exit 2; fi
done
# One copy command, chosen once: on macOS `cp -c` clones files on APFS and copies them on
# other file systems; elsewhere a plain `cp`. A failed copy stops the script (#1819).
case "$(uname -s)" in
  Darwin) clone() { cp -c "$@"; } ;;
  *) clone() { cp "$@"; } ;;
esac
VIEWS_DATE="${3:?the date of the views folder, for example 2026-12-04}"
D=data/provenance/deposit_views/$VIEWS_DATE
[ -d "$STAGE/$D" ] || { echo "refusing: the stage holds no deposit copies for $VIEWS_DATE" >&2; exit 2; }
manifests="$D/round0_manifest.yaml $D/round1_manifest.yaml $D/round2_manifest.yaml"
SCHEMA=src/microgrowagents/schema/provenance_manifest.yaml
FAILED=0

# Case A: the public tree and the four manifest copies.
clone -R "$R/tree" "$R/reader-a"
cd "$R/reader-a"
uv sync --locked --all-extras --group dev > "$R/reader-sync.log" 2>&1
mkdir -p "$D"
clone "$STAGE/$D"/*.yaml "$D/"
# shellcheck disable=SC2086
if uv run python scripts/verify_provenance_manifest.py $manifests > "$R/reader-verify-a.out" 2>&1; then
  echo "case A (tree and copies): verifier passed"
else
  echo "case A (tree and copies): verifier FAILED"; FAILED=1
fi
for r in round0 round1 round2; do
  uv run linkml-validate --schema "$SCHEMA" --target-class ProvenanceManifest \
    "$D/${r}_manifest.yaml" > "$R/reader-linkml-$r.out" 2>&1 \
    || { echo "schema validation FAILED: $r"; FAILED=1; }
done
uv run linkml-validate --schema "$SCHEMA" --target-class CampaignIndex \
  "$D/campaign_index.yaml" > "$R/reader-linkml-index.out" 2>&1 \
  || { echo "schema validation FAILED: campaign index"; FAILED=1; }

# Case B: the public tree and every deposit member at its repository path. A member that
# the tree already holds must be the same bytes.
clone -R "$R/reader-a" "$R/reader-b"
cd "$R/reader-b"
(cd "$STAGE" && find . -type f) | while IFS= read -r f; do
  mkdir -p "$(dirname "$f")"
  if [ -e "$f" ]; then
    cmp -s "$STAGE/$f" "$f" || { echo "a deposit member differs from the tree's file: $f" >&2; exit 1; }
  else
    clone "$STAGE/$f" "$f"
  fi
done
# shellcheck disable=SC2086
if uv run python scripts/verify_provenance_manifest.py $manifests > "$R/reader-verify-b.out" 2>&1; then
  echo "case B (tree and every member): verifier passed"
else
  echo "case B (tree and every member): verifier FAILED"; FAILED=1
fi
exit "$FAILED"
