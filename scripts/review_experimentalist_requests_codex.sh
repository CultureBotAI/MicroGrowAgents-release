#!/usr/bin/env bash
# Independent Codex review of the open-requests document sent to the experimentalists.
#
# The point of this script is that Claude is NOT in the loop. docs/BENCH_GAPS.md and the
# provenance manifests were produced by Claude; having Claude then run, mediate and
# relay their audit would defeat the purpose. This runs `codex exec` directly and
# writes the verdict to a file. Read that file yourself.
#
# Usage:
#   just review-requests                             # reviews the live document
#   just review-requests "focus on section B"        # optional extra focus
#   scripts/review_experimentalist_requests_codex.sh --snapshot path/to/snapshot.md
#   scripts/review_experimentalist_requests_codex.sh --model gpt-5-pro "focus text"
#   scripts/review_experimentalist_requests_codex.sh --dry-run  # check plumbing only
#
# Exit codes: 0 ran, 1 setup problem (missing prompt, codex, or stale record).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$REPO_ROOT"

PROMPT_FILE=".claude/prompts/VALIDATE_EXPERIMENTALIST_REQUESTS.md"

# The live open-requests document. Named here rather than in a snapshot filename so a
# new version does not require editing this script — that pinning is what
# gap:hand_compressed_collaborator_docs_unchecked was about.
# Its identifier is set per machine, not stored in the repository (#1602).
LIVE_DOC_ID="${MGA_REQUESTS_DOC_ID:-}"
OUT_DIR="outputs/experimentalist_reviews"

MODEL=""            # empty -> codex uses the default in ~/.codex/config.toml
FOCUS=""
DRY_RUN=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --snapshot) SNAPSHOT="${2:-}"; shift 2 ;;
    --doc-id)   DOC_ID="${2:-}"; shift 2 ;;
    --model) MODEL="${2:-}"; shift 2 ;;
    --model=*) MODEL="${1#*=}"; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) FOCUS="${FOCUS:+$FOCUS }$1"; shift ;;
  esac
done
: "${FOCUS:=No extra focus provided.}"

command -v codex >/dev/null || { echo "codex CLI not found on PATH" >&2; exit 1; }
[[ -f "$PROMPT_FILE" ]] || { echo "missing $PROMPT_FILE (review prompts are untracked; restore it as docs/RELEASE_CONTENT_POLICY_AUDIT.md describes)" >&2; exit 1; }

# The record is generated. Auditing a stale copy would be auditing a fiction, so
# refresh it — but never silently: if the manifests cannot be built (they live under
# gitignored data/ and may not exist on this machine) say so and stop, rather than
# letting the gap section render empty and read as "no gaps".
# RESTORED 2026-07-29. This was `if false; then` in three of the four runners — a dead
# branch under a comment promising the opposite, so the "refusing to audit a fiction"
# guarantee was decorative. A review of a stale record is worse than no review, because
# its verdict header asserts independence.
#
# The check verifies FRESHNESS rather than rebuilding: rebuilding inside a review would
# mutate the thing under review, which is its own problem.
if [[ ! -f data/provenance/round2_manifest.yaml ]]; then
  echo "data/provenance/ holds no manifests. They live under gitignored data/ and may" >&2
  echo "not exist on this machine. Run \`just build-provenance-manifest\` first —" >&2
  echo "without them the gap sections render EMPTY, which is not the same as having no" >&2
  echo "gaps. Refusing to run an audit that would look clean." >&2
  exit 1
fi
if [[ scripts/build_provenance_manifest.py -nt data/provenance/round2_manifest.yaml ]]; then
  echo "scripts/build_provenance_manifest.py is NEWER than the manifests it produces," >&2
  echo "so the record under review is stale. Run \`just build-provenance-manifest\`." >&2
  echo "Refusing to audit a fiction." >&2
  exit 1
fi
# Reviewing a draft instead of the published text would miss anything the publish step
# mangled, which is precisely the class of error worth catching here. Until 2026-07-28
# the snapshot path was HARDCODED to v3.2, so this runner could not review the document
# that was actually live — the control existed but pointed at history.
: "${DOC_ID:=$LIVE_DOC_ID}"
if [[ -z "${SNAPSHOT:-}" ]]; then
  if [[ -z "$DOC_ID" ]]; then
    echo "No live document: set MGA_REQUESTS_DOC_ID, pass --doc-id, or pass --snapshot <path> (#1602)." >&2
    exit 2
  fi
  SNAPSHOT="outputs/experimentalist_reviews/live_open_requests_snapshot.md"
  echo "Snapshotting the live document ${DOC_ID}…" >&2
  uv run python scripts/gdoc/snapshot_gdoc.py "$DOC_ID" "$SNAPSHOT" >&2 || {
    echo "Could not snapshot the live document. Pass --snapshot <path> to review a" >&2
    echo "saved copy instead, but note that reviewing a stale snapshot answers a" >&2
    echo "question about the past, not about what a collaborator will open." >&2
    exit 1; }
fi
[[ -f "$SNAPSHOT" ]] || { echo "missing $SNAPSHOT" >&2; exit 1; }

# Bind the verdict to the exact bytes reviewed. A filename says nothing about whether
# the document changed after the review passed; a digest does.
#
# Bind to the BODY digest, not the file digest. The snapshot carries a provenance header
# containing the time it was taken, so hashing the FILE means re-snapshotting an
# UNCHANGED document produces a different hash and the binding breaks for no reason —
# which would train everyone to ignore it. snapshot_gdoc.py records `sha256(body):` in
# that header precisely so this comparison is stable.
SNAPSHOT_SHA="$(grep -m1 '^sha256(body): ' "$SNAPSHOT" | awk '{print $2}')"
if [[ -z "$SNAPSHOT_SHA" ]]; then
  # A snapshot made before this header existed, or by hand. Fall back to the file
  # digest and SAY SO, rather than emitting a digest whose meaning differs silently.
  SNAPSHOT_SHA="$(shasum -a256 "$SNAPSHOT" | awk '{print $1}') (file digest — this
    snapshot has no recorded body digest, so it is not stable across re-snapshots)"
fi
[[ -f outputs/round2_growth_axis_comparison/condition_effect_anova.tsv ]] || {
  echo "missing the ANOVA table the document's headline numbers come from;" >&2
  echo "run scripts/compare_round2_growth_axis.py first — otherwise Codex cannot" >&2
  echo "check the one thing most worth checking." >&2; exit 1; }

OPEN_GAPS="$(basename "$SNAPSHOT")"
STAMP=$(date +%Y%m%d_%H%M%S)
mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/REQUESTS_REVIEW_${STAMP}.md"   # timestamped: never overwrites a prior verdict

# Take the prompt body from <role> onward, dropping the human-facing header, and fill
# the focus placeholder. Using $'\x01' as the sed delimiter so focus text containing
# / or | is safe.
PROMPT=$(sed -n '/^<role>/,$p' "$PROMPT_FILE" \
         | sed "s${FOCUS_DELIM:-$'\x01'}{{EXTRA_FOCUS}}${FOCUS_DELIM:-$'\x01'}${FOCUS}${FOCUS_DELIM:-$'\x01'}")

MODEL_LABEL="${MODEL:-$(grep -m1 '^model' ~/.codex/config.toml 2>/dev/null | cut -d'"' -f2 || echo unknown)}"

{
  echo "# Codex review of the open-requests document sent to the experimentalists"
  echo
  echo "- **When:** $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "- **Model:** ${MODEL_LABEL}"
  echo "- **Document reviewed:** ${OPEN_GAPS}"
  echo "- **Snapshot body sha256:** \`${SNAPSHOT_SHA}\`"
  echo "- **Source document:** https://docs.google.com/document/d/${DOC_ID}/edit"
  echo "- **Focus:** ${FOCUS}"
  echo "- **Prompt:** \`${PROMPT_FILE}\`"
  echo
  echo "Run by \`scripts/review_experimentalist_requests_codex.sh\` via \`codex exec\`. Claude did not"
  echo "mediate this output — it is Codex's verbatim verdict."
  echo
  echo '---'
  echo
} > "$OUT"

if [[ $DRY_RUN -eq 1 ]]; then
  {
    echo "_DRY RUN — codex was not invoked. Prompt that would be sent:_"
    echo
    echo '```'
    printf '%s\n' "$PROMPT" | head -30
    echo "... ($(printf '%s' "$PROMPT" | wc -c | tr -d ' ') chars total)"
    echo '```'
  } >> "$OUT"
  echo "DRY RUN -> $OUT" >&2
  exit 0
fi

echo "Running Codex audit (model: ${MODEL_LABEL})…" >&2
set +e
if [[ -n "$MODEL" ]]; then
  printf '%s' "$PROMPT" | codex exec --model "$MODEL" - >> "$OUT" 2>"$OUT.stderr"
else
  printf '%s' "$PROMPT" | codex exec - >> "$OUT" 2>"$OUT.stderr"
fi
RC=$?
set -e

if [[ $RC -ne 0 ]]; then
  echo "codex exec exited $RC — see $OUT.stderr" >&2
  head -20 "$OUT.stderr" >&2 || true
  echo >> "$OUT"
  echo "> **Run failed** (exit $RC). Output above may be incomplete." >> "$OUT"
else
  rm -f "$OUT.stderr"
fi

echo "-> $OUT" >&2
exit $RC
