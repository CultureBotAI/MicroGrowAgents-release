#!/usr/bin/env bash
# Archive every committed version of the 14 session prompts PR #1528 untracked, and give
# the primary checkout an in-repo copy that survives branch switches.
#
# Purpose: after #1528, pulling main into a checkout that still tracks these files
#          deletes them from disk, and in-place restores are ignored files that git
#          overwrites on checkout of an older commit. History keeps every version, but a
#          version committed only on a local branch is lost if that branch is deleted.
#          This script (1) lists every distinct (path, blob) across all local and remote
#          branches, stashes and worktree HEADs, flags blobs not reachable from origin,
#          (2) writes every version to $OUT/versions/ with a manifest, and (3) copies the
#          primary checkout's on-disk files to tmp/handoffs/restored-20261108-<branch>/,
#          which is ignored and tracked on no branch.
# Inputs:  the repository at $REPO (default: this checkout's top level).
# Outputs: $OUT/versions/<path>/<blob12>, $OUT/versions/MANIFEST.tsv; the in-repo copy.
#          Writes nothing tracked; touches no branch, index or stash.
# Serves:  PR #1528 follow-up (owner request 2026-11-08: do not lose prompt content).
# Date:    2026-11-08.
set -euo pipefail

REPO=${REPO:-$(git rev-parse --show-toplevel)}
OUT=${OUT:-${HOME}/agent-work/MicroGrowAgents/untracked-prompts-20261107}
PATHS=(
  prompts/backlog-loop-goal.md
  prompts/manuscript-provenance-manifests.md
  .claude/prompts/REVIEW_BRANCH.md
  .claude/prompts/REVIEW_DOCUMENTS.md
  .claude/prompts/REVIEW_PR88.md
  .claude/prompts/REVIEW_PR95.md
  .claude/prompts/REVIEW_PR95_PASS3.md
  .claude/prompts/VALIDATE_EXPERIMENTALIST_REQUESTS.md
  .claude/prompts/VALIDATE_FRONTIER_CORRECTION.md
  .claude/prompts/VALIDATE_PROVENANCE_GAPS.md
  .claude/prompts/VALIDATE_TECHNICAL_GAP_REMEDIATIONS.md
  .claude/prompts/VALIDATE_TECHNICAL_GAP_STANDING.md
  notes/MICROGROWAGENTS_IMPLEMENTATION_PROMPT.md
  provenance/license_audit/20261019/REVIEW_HANDOFF.md
)
g() { git -C "$REPO" "$@"; }

# Starting points: every ref, every stash entry, every worktree HEAD (detached ones too).
STARTS=$( { g for-each-ref --format='%(objectname)' refs/heads refs/remotes refs/tags;
            g log -g --format=%H refs/stash 2>/dev/null || true;
            g worktree list --porcelain | awk '/^HEAD /{print $2}'; } | sort -u )
REMOTE_STARTS=$(g for-each-ref --format='%(objectname)' refs/remotes | sort -u)

mkdir -p "$OUT/versions"
MAN="$OUT/versions/MANIFEST.tsv"
printf 'path\tblob\tcommits_setting_it\ton_origin\tsame_as_1ab488d6\tsaved_as\n' > "$MAN"
total=0; local_only=0
for p in "${PATHS[@]}"; do
  ref_blob=$(g rev-parse -q --verify "1ab488d6:$p" 2>/dev/null || echo -)
  # Every commit reachable from any start that changes this path (--full-history keeps
  # side-branch commits a merge would otherwise hide), mapped to the blob it sets.
  # shellcheck disable=SC2086
  while read -r blob; do
    [ -n "$blob" ] || continue
    commits=$(g rev-list --full-history $STARTS -- "$p" | while read -r c; do
                b=$(g rev-parse -q --verify "$c:$p" 2>/dev/null || true)
                if [ "$b" = "$blob" ]; then echo "$c"; fi; done)
    n=$(printf '%s\n' "$commits" | grep -c . || true)
    on_origin=no
    for c in $commits; do
      for r in $REMOTE_STARTS; do
        if g merge-base --is-ancestor "$c" "$r"; then on_origin=yes; break 2; fi
      done
    done
    [ "$on_origin" = yes ] || local_only=$((local_only + 1))
    dest="versions/$p/${blob:0:12}"
    mkdir -p "$OUT/$(dirname "$dest")"
    g cat-file blob "$blob" > "$OUT/$dest"
    [ "$(git hash-object "$OUT/$dest")" = "$blob" ] || { echo "write mismatch $dest" >&2; exit 1; }
    same=$([ "$blob" = "$ref_blob" ] && echo yes || echo no)
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$p" "$blob" "$n" "$on_origin" "$same" "$dest" >> "$MAN"
    total=$((total + 1))
  done < <(g rev-list --full-history $STARTS -- "$p" | while read -r c; do
             g rev-parse -q --verify "$c:$p" 2>/dev/null || true; done | sort -u)
done
echo "versions archived: $total (not reachable from origin: $local_only) -> $MAN"

# In-repo copy of what this checkout has on disk, under an ignored, never-tracked folder.
BR=$(g rev-parse --abbrev-ref HEAD | tr '/' '-')
DEST="$REPO/tmp/handoffs/restored-20261108-$BR"
g check-ignore -q "tmp/handoffs/restored-20261108-$BR/x" || { echo "tmp/handoffs is not ignored here" >&2; exit 1; }
copied=0
for p in "${PATHS[@]}"; do
  [ -f "$REPO/$p" ] || continue
  mkdir -p "$DEST/$(dirname "$p")"
  cp -p "$REPO/$p" "$DEST/$p"
  cmp -s "$REPO/$p" "$DEST/$p" || { echo "copy mismatch $p" >&2; exit 1; }
  copied=$((copied + 1))
done
echo "on-disk files copied into the checkout: $copied -> $DEST"
