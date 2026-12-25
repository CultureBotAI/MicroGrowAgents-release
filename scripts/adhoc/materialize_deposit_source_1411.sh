#!/usr/bin/env bash
# Issues 1411/1415; 2026-10-13. Retained entry point for FD-bound pinned acquisition.
# URL remains on stdin; the Python implementation owns validation and publication.
set -euo pipefail
mga_repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export PYTHONPATH="$mga_repo_root/src:$mga_repo_root${PYTHONPATH:+:$PYTHONPATH}"
exec uv run --no-sync --project "$mga_repo_root" python \
    "$mga_repo_root/scripts/adhoc/materialize_deposit_source_1411.py" "$@"

