#!/usr/bin/env bash
# Purpose: search existing issue bodies before filing wheel-notice findings.
# Inputs: read-only GitHub issue search, open and closed; outputs: new JSON files.
# Serves #1457; date 2026-10-19. No issue, PR, comment or remote state is changed.
set -euo pipefail
notice_search_dir=${1:?new output directory required}
test ! -e "$notice_search_dir"
mkdir -p "$notice_search_dir"
gh issue list --repo CultureBotAI/MicroGrowAgents-dev --state all --search 'Matplotlib notice in:body' --limit 100 --json number,title,body,url > "$notice_search_dir/matplotlib-notice.json"
gh issue list --repo CultureBotAI/MicroGrowAgents-dev --state all --search 'FreeType in:body' --limit 100 --json number,title,body,url > "$notice_search_dir/freetype.json"
gh issue list --repo CultureBotAI/MicroGrowAgents-dev --state all --search 'DuckDB license in:body' --limit 100 --json number,title,body,url > "$notice_search_dir/duckdb-license.json"
gh issue list --repo CultureBotAI/MicroGrowAgents-dev --state all --search 'upstream notice in:body' --limit 100 --json number,title,body,url > "$notice_search_dir/upstream-notice.json"
