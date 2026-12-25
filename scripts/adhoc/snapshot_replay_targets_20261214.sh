#!/usr/bin/env bash
# Copy replay write targets (and the replay receipts and built manifests) aside with a
# SHA256SUMS list before a provenance replay, and check them afterwards.
#
# Usage:
#   scripts/adhoc/snapshot_replay_targets_20261214.sh save   BACKUP_DIR PATH...
#   scripts/adhoc/snapshot_replay_targets_20261214.sh verify BACKUP_DIR
#   scripts/adhoc/snapshot_replay_targets_20261214.sh changed MARKER_FILE
#
# save    copies each PATH (relative to the repository root) under BACKUP_DIR and writes
#         BACKUP_DIR/SHA256SUMS over every copied file, with repository-relative names.
# verify  re-hashes the live files named in SHA256SUMS and reports any that differ.
# changed lists files under outputs/ and data/ modified after MARKER_FILE, to catch a
#         replay writing outside its declared targets.
#
# Serves the replay of the 12 stale round-1/round-2 receipts after PR #2199 (2026-12-14).
# Run from the repository root. Writes nothing in the repository.
set -euo pipefail
mode=${1:?mode}; shift
case "$mode" in
  save)
    dest=${1:?backup dir}; shift
    mkdir -p "$dest"
    for p in "$@"; do
      mkdir -p "$dest/$(dirname "$p")"
      cp -Rp -- "$p" "$dest/$p"
    done
    find "$@" -type f -print0 | sort -z | xargs -0 shasum -a 256 > "$dest/SHA256SUMS"
    echo "saved $(wc -l < "$dest/SHA256SUMS" | tr -d ' ') files to $dest"
    ;;
  verify)
    dest=${1:?backup dir}
    shasum -a 256 -c --quiet "$dest/SHA256SUMS" && echo "all $(wc -l < "$dest/SHA256SUMS" | tr -d ' ') files unchanged"
    ;;
  changed)
    marker=${1:?marker file}
    find outputs data -type f -newer "$marker" \
      -not -path '*/__pycache__/*' -not -name '.DS_Store' | sort
    ;;
  *) echo "unknown mode: $mode" >&2; exit 2 ;;
esac
