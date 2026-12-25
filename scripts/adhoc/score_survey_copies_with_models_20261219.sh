#!/usr/bin/env bash
# Score every copy of one fault-review survey, the returned ones and the model reviewers', with the frozen scoring script.
#
# Purpose: the addition recorded on #2019 on 2026-12-19 says the model reviewers' copies are transcribed by the same
#          reader and scored by the same scoring script with the same keys as the returned copies. This runs that
#          script once for one survey, over the returned copies named on the command line and over every model copy
#          found in the model reviewers' folder, and then lays every pair of copies side by side.
# Inputs:  $1 round (one or two); $2 output folder (must not exist, outside the repository); $3 the survey's key folder;
#          $4 the folder review_yes_no_surveys_with_models_20261219.py wrote for that survey;
#          then LABEL=marks.tsv for each returned copy, with the labels of the earlier scoring.
# Outputs: in $2, the scoring script's items.tsv, summary.json and scoring_receipt.json, and agreement_every_pair.json.
#          Nothing is changed elsewhere and no model is called.
# Serves:  #2019. Date: 2026-12-19.
# Usage:   scripts/adhoc/score_survey_copies_with_models_20261219.sh two OUT KEYDIR MODELS_DIR declared_reviewer=A/marks.tsv second_copy=B/marks.tsv
set -euo pipefail

absolute() { case "$1" in /*) printf '%s\n' "$1" ;; *) printf '%s\n' "$PWD/$1" ;; esac; }
# Every path is made absolute here, before the change of folder below, so a relative one means the same throughout.
round=$1 out=$(absolute "$2") keys=$(absolute "$3") models=$(absolute "$4")
shift 4
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
reader=b60ee30c4280e15454a6e908b6394e5fcb829e5ed1df696f05dc85188a5e2ca3
scoring=8e8dffe0cd9a45232aa47ffb52ff788bcf434791346951c6fb8f6412178abc1c
[ "$(shasum -a 256 "$here/transcribe_returned_survey_20261208.py" | cut -d' ' -f1)" = "$reader" ] || { echo "the reader is not the frozen one" >&2; exit 1; }
[ "$(shasum -a 256 "$here/score_returned_surveys_against_keys_20261209.py" | cut -d' ' -f1)" = "$scoring" ] || { echo "the scoring script is not the frozen one" >&2; exit 1; }

marks=()
for copy in "$@"; do marks+=(--marks "${copy%%=*}=$(absolute "${copy#*=}")"); done
for name in claude-opus-5-5 claude-fable-5-2 gpt-6.3-astra gemini-4-neon-xhigh; do
    # A table counts only with its checked copy beside it: the runner puts the copy in place last.
    if [ -f "$models/${name}_transcribed/marks.tsv" ] && [ -f "$models/review_${name}.docx" ]; then
        marks+=(--marks "$name=$models/${name}_transcribed/marks.tsv")
    elif [ -e "$models/${name}_transcribed" ]; then
        echo "$name has a table and no checked copy in $(basename "$models"); stopping" >&2
        exit 1
    else
        echo "no copy by $name in $(basename "$models")" >&2
    fi
done
case "$round" in
    one) key=(--key "$keys/flagged_responses.tsv") ;;
    two) key=(--key "$keys/key.tsv" --slots "$keys/slots_without_a_valid_answer.tsv" --faults "$repo/provenance/fault_round2/faults_v2.json") ;;
    *) echo "the round is one or two" >&2; exit 1 ;;
esac
cd "$repo"
uv run python "$here/score_returned_surveys_against_keys_20261209.py" --round "$round" "${marks[@]}" "${key[@]}" --reader-sha256 "$reader" --out "$out"
uv run python "$here/agreement_between_all_survey_copies_20261219.py" --summary "$out/summary.json" --out "$out/agreement_every_pair.json"
