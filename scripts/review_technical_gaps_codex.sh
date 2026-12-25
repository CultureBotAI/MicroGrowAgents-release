#!/usr/bin/env bash
# Independent Codex review of the open technical gaps and their remediations.
#
# The point of this script is that Claude is NOT in the loop. docs/BENCH_GAPS.md and the
# provenance manifests were produced by Claude; having Claude then run, mediate and
# relay their audit would defeat the purpose. This runs `codex exec` directly and
# writes the verdict to a file. Read that file yourself.
#
# Usage:
#   just review-technical-gaps                      # default model from ~/.codex/config.toml
#   just review-technical-gaps "focus on severity"  # optional extra focus
#   scripts/review_technical_gaps_codex.sh --model gpt-5-pro "focus text"
#   scripts/review_technical_gaps_codex.sh --dry-run     # check plumbing, do not call codex
#
# Exit codes: 0 ran, 1 setup problem (missing prompt, codex, or stale record).

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$REPO_ROOT"

# Which review to run. Two prompts share this runner because they share every input
# and differ only in what they ask: REMEDIATIONS judges whether each "what closing it
# takes" is correct/sufficient/necessary/actionable; STANDING judges whether each gap
# is still valid, still current, and whether the set is complete.
PROMPT_FILE=".claude/prompts/VALIDATE_TECHNICAL_GAP_REMEDIATIONS.md"
GAPS_FILE="docs/TECHNICAL_GAPS.md"
OUT_DIR="outputs/technical_gap_reviews"

MODEL=""            # empty -> codex uses the default in ~/.codex/config.toml
FOCUS=""
DRY_RUN=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --prompt)
      case "${2:-}" in
        remediations) PROMPT_FILE=".claude/prompts/VALIDATE_TECHNICAL_GAP_REMEDIATIONS.md" ;;
        standing)     PROMPT_FILE=".claude/prompts/VALIDATE_TECHNICAL_GAP_STANDING.md" ;;
        *)            PROMPT_FILE="${2:-}" ;;   # or an explicit path
      esac
      shift 2 ;;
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
# The manifests are the source of truth for the gap text and live under gitignored
# data/. Without them there is nothing to review, and a review that silently found
# no gaps would read as a clean bill of health.
shopt -s nullglob
MANIFESTS=(data/provenance/*_manifest.yaml)
(( ${#MANIFESTS[@]} )) || {
  echo "No manifests in data/provenance/ — run \`just build-provenance-manifest\` first." >&2
  echo "Reviewing nothing is NOT the same as finding nothing." >&2; exit 1; }

# Count OPEN, non-bench gaps the same way the review will scope them, so the header
# states what was actually reviewed rather than a number that merely looks precise.
OPEN_GAPS="$(uv run python -c '
import sys, yaml; sys.path.insert(0,"scripts")
from build_current_gaps import BENCH_GAPS
from pathlib import Path
g={}
for mf in sorted(Path("data/provenance").glob("*_manifest.yaml")):
    for x in yaml.safe_load(mf.read_text()).get("gaps",[]): g.setdefault(x["gap_id"],x)
o={k:v for k,v in g.items() if v.get("status")=="OPEN"}
print(f"{sum(1 for k in o if k not in BENCH_GAPS)} open technical gaps "
      f"({sum(1 for k in o if k in BENCH_GAPS)} bench, {len(o)} total)")
' 2>/dev/null || echo "gap count unavailable")"
STAMP=$(date +%Y%m%d_%H%M%S)
mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/TECHGAP_REVIEW_${STAMP}.md"   # timestamped: never overwrites a prior verdict

# Take the prompt body from <role> onward, dropping the human-facing header, and fill
# the focus placeholder. Using $'\x01' as the sed delimiter so focus text containing
# / or | is safe.
PROMPT=$(sed -n '/^<role>/,$p' "$PROMPT_FILE" \
         | sed "s${FOCUS_DELIM:-$'\x01'}{{EXTRA_FOCUS}}${FOCUS_DELIM:-$'\x01'}${FOCUS}${FOCUS_DELIM:-$'\x01'}")

MODEL_LABEL="${MODEL:-$(grep -m1 '^model' ~/.codex/config.toml 2>/dev/null | cut -d'"' -f2 || echo unknown)}"

{
  # Title follows the prompt actually used. A verdict file that misdescribes its own
  # question is the same class of defect these reviews keep finding.
  case "$PROMPT_FILE" in
    *STANDING*) _SUBJECT="whether the open technical gaps are valid, current and complete" ;;
    *)          _SUBJECT="the open technical gaps and their remediations" ;;
  esac
  echo "# Codex review of ${_SUBJECT}"
  echo
  echo "- **When:** $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "- **Model:** ${MODEL_LABEL}"
  echo "- **Record reviewed:** ${OPEN_GAPS:-unknown open-gap count}, sha256 $(shasum -a256 "$GAPS_FILE" | cut -c1-16)…"
  echo "- **Focus:** ${FOCUS}"
  echo "- **Prompt:** \`${PROMPT_FILE}\`"
  echo
  echo "Run by \`scripts/review_technical_gaps_codex.sh\` via \`codex exec\`. Claude did not"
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
