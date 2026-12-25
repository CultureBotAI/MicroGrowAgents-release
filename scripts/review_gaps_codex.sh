#!/usr/bin/env bash
# Independent Codex audit of docs/BENCH_GAPS.md.
#
# The point of this script is that Claude is NOT in the loop. docs/BENCH_GAPS.md and the
# provenance manifests were produced by Claude; having Claude then run, mediate and
# relay their audit would defeat the purpose. This runs `codex exec` directly and
# writes the verdict to a file. Read that file yourself.
#
# Usage:
#   just review-gaps                       # default model from ~/.codex/config.toml
#   just review-gaps "focus on the ledger" # optional extra focus
#   scripts/review_gaps_codex.sh --model gpt-5-pro "focus text"
#   scripts/review_gaps_codex.sh --dry-run     # check plumbing, do not call codex
#
# Exit codes: 0 ran, 1 setup problem (missing prompt, codex, or stale record).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$REPO_ROOT"

PROMPT_FILE=".claude/prompts/VALIDATE_PROVENANCE_GAPS.md"
GAPS_FILE="docs/BENCH_GAPS.md"
OUT_DIR="outputs/gap_reviews"

MODEL=""            # empty -> codex uses the default in ~/.codex/config.toml
FOCUS=""
DRY_RUN=0
while [[ $# -gt 0 ]]; do
  case "$1" in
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
if ! just build-provenance-manifest >/dev/null 2>&1; then
  echo "Could not build the provenance manifests." >&2
  echo "They live under gitignored data/ and may not exist here." >&2
  echo "Without them docs/BENCH_GAPS.md renders an EMPTY gap section, which is not the" >&2
  echo "same as having no gaps. Refusing to run an audit that would look clean." >&2
  exit 1
fi
just gaps >/dev/null
[[ -f "$GAPS_FILE" ]] || { echo "missing $GAPS_FILE after regeneration" >&2; exit 1; }

OPEN_GAPS=$(grep -oE '\*\*[0-9]+ open gaps\*\*' "$GAPS_FILE" | head -1 || true)
STAMP=$(date +%Y%m%d_%H%M%S)
mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/GAP_REVIEW_${STAMP}.md"   # timestamped: never overwrites a prior verdict

# Take the prompt body from <role> onward, dropping the human-facing header, and fill
# the focus placeholder. Using $'\x01' as the sed delimiter so focus text containing
# / or | is safe.
PROMPT=$(sed -n '/^<role>/,$p' "$PROMPT_FILE" \
         | sed "s${FOCUS_DELIM:-$'\x01'}{{EXTRA_FOCUS}}${FOCUS_DELIM:-$'\x01'}${FOCUS}${FOCUS_DELIM:-$'\x01'}")

MODEL_LABEL="${MODEL:-$(grep -m1 '^model' ~/.codex/config.toml 2>/dev/null | cut -d'"' -f2 || echo unknown)}"

{
  echo "# Codex audit of docs/BENCH_GAPS.md"
  echo
  echo "- **When:** $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "- **Model:** ${MODEL_LABEL}"
  echo "- **Record reviewed:** ${OPEN_GAPS:-unknown open-gap count}, sha256 $(shasum -a256 "$GAPS_FILE" | cut -c1-16)…"
  echo "- **Focus:** ${FOCUS}"
  echo "- **Prompt:** \`${PROMPT_FILE}\`"
  echo
  echo "Run by \`scripts/review_gaps_codex.sh\` via \`codex exec\`. Claude did not"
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
