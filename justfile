# ============ Hint for for Windows Users ============

# On Windows the "sh" shell that comes with Git for Windows should be used.
# If it is not on path, provide the path to the executable in the following line.
#set windows-shell := ["C:/Program Files/Git/usr/bin/sh", "-cu"]

# ============ Variables used in recipes ============

# Set shebang line for cross-platform Python recipes (assumes presence of launcher on Windows)
shebang := if os() == 'windows' {
  'py'
} else {
  '/usr/bin/env python3'
}


# ============== Project recipes ==============

# List all commands as default command. The prefix "_" hides the command.
_default: _status
    @just --list

# Initialize a new project (use this for projects not yet under version control)
[group('project management')]
setup: _git-init _ai-instructions install _git-add
  git commit -m "Initialise git with minimal project" -a

  
# Install project dependencies
[group('project management')]
install:
  uv sync --all-extras --group dev

# Download all data from Google Drive (requires shared access)
[group('project management')]
download:
  uv run downloader download.yaml --output-dir data/raw
  uv run python scripts/setup_collaborator.py --extract-only

# Download public data only (no Google Drive auth needed)
[group('project management')]
download-public:
  uv run downloader download_public.yaml --output-dir data/raw

# Download BER-CMM-AM1 project data (designs, results, analysis)
[group('project management')]
download-project:
  uv run downloader download_ber_cmm_am1.yaml --output-dir data/raw
  uv run python scripts/setup_collaborator.py --extract-only

# Fetch the pinned PaperBLAST/GapMind snapshot (optional; only for GapMind
# pathway-analysis workflows — not needed for core install or tests). Extracts to
# external_tools/gapmind/PaperBLAST, where the GapMind wrapper finds it automatically.
# Fetch and extract the pinned PaperBLAST/GapMind snapshot.
[group('project management')]
setup-gapmind:
  uv run downloader download_gapmind.yaml --output-dir external_tools/gapmind
  mkdir -p external_tools/gapmind/PaperBLAST
  tar -xzf external_tools/gapmind/PaperBLAST.tar.gz --strip-components=1 -C external_tools/gapmind/PaperBLAST
  rm -f external_tools/gapmind/PaperBLAST.tar.gz
  @echo "GapMind ready at external_tools/gapmind/PaperBLAST (auto-detected by find_gapmind_installation)."
  @echo "Note: GapMind also needs its reference databases (curated proteins/HMMs) at run time — see its upstream docs."

# Build a new DuckDB database from raw data; refuses an existing database
[group('project management')]
build-db:
  # Every stage writes one private candidate; only a verified new DB is published.
  uv run python "{{justfile_directory()}}/scripts/build_database.py" --root .

# Per-table verdict on the built DB: REQUIRED tables must be non-empty (#443)
[group('project management')]
verify-db:
  uv run python scripts/verify_db_tables.py

# Export the BER-CMM "Data for AI" Google Sheet tabs -> data/sheets_cmm/*.tsv (#508).
# Refreshes from the LIVE sheet; needs the culturebot-data-downloader SA key
# (--credentials to override the default path). This is an explicit refresh action.
# build-db preserves local exports or uses the 16 pinned tracked TSVs plus the
# tracked publications tab metadata, never publication full texts (#1039).
# Export the BER-CMM "Data for AI" Google Sheet tabs to data/sheets_cmm/*.tsv (#508).
[group('project management')]
export-cmm-sheets *ARGS="":
  uv run python scripts/export_cmm_sheets.py {{ARGS}}

# Run automated collaborator setup (checks env, downloads data, builds DB)
[group('project management')]
setup-collaborator:
  uv run python scripts/setup_collaborator.py

# Per-round knowledge-state JSON (#12): the DBTL round-to-round hand-off,
# DERIVED from the built manifests + gap store (never hand-curated — a curated
# state file would drift like the counts #391/#428 gate). Requires
# `just build-provenance-manifest` first; writes outputs/knowledge_state/.
# Derive per-round knowledge-state JSON from built manifests and gap store (#12).
[group('project management')]
build-knowledge-state:
  uv run python scripts/build_knowledge_state.py

# (Re)compute the SHA256 provenance manifest of curated input data.
# Purely additive: reads input files, writes data/input_data_manifest.json.
# Run after any intentional change to the ingredient CSV / references / schema.
# Recompute the SHA256 provenance manifest of curated input data.
[group('project management')]
hash-input-data:
  uv run python scripts/hash_input_data.py

# Hash the wet lab's DELIVERED round-2 data — Biolog raw reads, the arsenazo plate and
# the 48-well check. A different provenance class from the curated inputs: no code
# regenerates it. The manifest also records where each group can be re-obtained, because
# verifying bytes you cannot re-acquire tells you the copy is intact, not that the data
# is safe. Two of the three groups are publicly archived; the arsenazo plate is not.
# Hash the delivered round-2 primary experimental data.
[group('project management')]
hash-round2-data:
  uv run python scripts/hash_input_data.py --dataset round2-primary

# Hash the wet lab's DELIVERED round-3 (dbtl2) data — Biolog raw reads, OD600 workbooks,
# arsenazo workbook, well assignments and external analysis. Delivery-only (#1302, #1314).
# Hash the delivered round-3 (dbtl2) primary experimental data (#1302, #1314).
[group('project management')]
hash-round3-data:
  uv run python scripts/hash_input_data.py --dataset round3-primary

# Precision sensitivity and unbound complete-block slots for #730; requires a new output path.
[group('project management')]
bench-preparation *ARGS:
  uv run python scripts/prereg/bench_power.py {{ARGS}}

# Independent Codex audit of docs/BENCH_GAPS.md. Claude is NOT in the loop: this runs
# `codex exec` directly and writes a timestamped verdict to outputs/gap_reviews/.
# Optional FOCUS narrows the audit. Model comes from ~/.codex/config.toml.
# Needs the untracked .claude/prompts/VALIDATE_PROVENANCE_GAPS.md prompt; docs/RELEASE_CONTENT_POLICY_AUDIT.md says how to restore it.
# Run an independent Codex audit of docs/BENCH_GAPS.md.
review-gaps FOCUS="":
    bash scripts/review_gaps_codex.sh {{FOCUS}}

# Independent Codex review of the open-requests document sent to the experimentalists,
# checked against the PUBLISHED gdoc snapshot rather than the draft — accuracy of every
# asserted number, soundness of the statistics, internal logic, and whether each request
# is worth a collaborator's time. Verdict lands in outputs/experimentalist_reviews/.
# Needs the untracked .claude/prompts/VALIDATE_EXPERIMENTALIST_REQUESTS.md prompt; docs/RELEASE_CONTENT_POLICY_AUDIT.md says how to restore it.
# Run an independent Codex review of the experimentalist open-requests document.
review-requests FOCUS="":
    bash scripts/review_experimentalist_requests_codex.sh {{FOCUS}}

# Independent Codex review of the OPEN TECHNICAL gaps: is each one real and still open,
# and is its "what closing it takes" correct, sufficient, necessary and actionable?
# Judges remediations against WHAT REMAINS for partially-resolved gaps. Verdict lands in
# outputs/technical_gap_reviews/.
# Needs the untracked .claude/prompts/VALIDATE_TECHNICAL_GAP_REMEDIATIONS.md prompt; docs/RELEASE_CONTENT_POLICY_AUDIT.md says how to restore it.
# Run an independent Codex review of open technical gap remediations.
review-technical-gaps FOCUS="":
    bash scripts/review_technical_gaps_codex.sh {{FOCUS}}

# List a Google Doc's COMMENTS before publishing (#238). publish-gdoc replaces the whole
# body and destroys every comment; snapshot-gdoc uses documents.readonly and cannot see
# them, so "the body is unchanged" says nothing about whether a collaborator answered in a
# comment -- which is how the 2026-07-27 answer arrived. Run this first, always.
#   just check-gdoc-comments <DOC_ID>                 -- list them
#   just check-gdoc-comments <DOC_ID> --fail-on-unresolved   -- refuse if any are open
# List a Google Doc's comments before publishing (#238).
check-gdoc-comments DOC_ID *ARGS="":
  uv run python scripts/gdoc/check_comments.py {{DOC_ID}} {{ARGS}}

# Reconcile a Google Doc's LIVE body against the tracked bench docs before publishing.
# Refuses (exit 7) if any substantive live-body line is recorded in neither the new body
# nor docs/EXPERIMENTALIST_QS_RESOLVED.md / docs/Qs_FOR_EXPERIMENTALISTS.md — the BODY half
# of the harvest guard (comments are the other half). This is the C5 near-miss, mechanised.
# publish-gdoc runs this automatically; run it standalone to check before you edit.
# Reconcile a Google Doc's live body against tracked bench docs before publishing.
reconcile-harvest DOC_ID *ARGS="":
  uv run python scripts/gdoc/reconcile_harvest.py {{DOC_ID}} {{ARGS}}

# Verify each local bench harvest-source snapshot has a byte-identical copy in the durable
# Google Drive folder. A human uploads the snapshots (the SA has no My-Drive quota); this
# is the SA's read-only half — it downloads each and compares SHA256. Exit 1 if any is
# missing or differs. See docs/BENCH_CORRESPONDENCE_RECOVERY.md.
# Verify local bench harvest-source snapshots match their Google Drive copies.
verify-bench-snapshots *ARGS="":
  uv run python scripts/gdoc/verify_drive_snapshots.py {{ARGS}}

# Replace a Google Doc's body IN PLACE from a local file, preserving its URL and —
# more importantly — its comment threads, which a new doc would lose. Backs up the old
# body to outputs/gdoc_backups/ first. The service account needs Editor access on the
# doc; a 403 means it was never shared, not that credentials are wrong.
# Replace a Google Doc's body in place from a local file, preserving comment threads.
publish-gdoc DOC_ID FILE *ARGS="":
    uv run python scripts/gdoc/publish_gdoc.py {{DOC_ID}} {{FILE}} {{ARGS}}

# Pull a Google Doc's current body to a local file for review, with its SHA256. Reviews
# read a snapshot taken back OUT of Drive, never the draft that was uploaded.
# Pull a Google Doc's current body and SHA256 to a local file for review.
snapshot-gdoc DOC_ID OUT:
    uv run python scripts/gdoc/snapshot_gdoc.py {{DOC_ID}} {{OUT}}

# Find/replace edits on a Google Doc via a JSON edit plan; handles the LBNL
# replaceAllText block. Use publish-gdoc for whole-body replacement instead.
# Apply find/replace edits to a Google Doc via a JSON edit plan.
edit-gdoc *ARGS="":
    uv run python scripts/gdoc/edit_gdoc.py {{ARGS}}

# Independently refit the arsenazo abs660->uM calibration from the 48 retained standards
# and compare against the collaborator's delivered Nd_uM_remaining. Writes to its own
# directory; touches no existing output.
# Independently refit the arsenazo abs660->uM calibration from retained standards.
refit-arsenazo-calibration *ARGS="":
    uv run python scripts/refit_arsenazo_calibration.py {{ARGS}}

# Independent Codex review of whether the technical gaps are VALID (real problems),
# CURRENT (not describing a state that no longer holds) and COMPLETE (nothing missing).
# Distinct from review-technical-gaps, which judges the remediations. Verdict lands in
# outputs/technical_gap_reviews/.
# Needs the untracked .claude/prompts/VALIDATE_TECHNICAL_GAP_STANDING.md prompt; docs/RELEASE_CONTENT_POLICY_AUDIT.md says how to restore it.
# Run an independent Codex review of whether technical gaps are valid, current, and complete.
review-gap-standing FOCUS="":
    bash scripts/review_technical_gaps_codex.sh --prompt standing {{FOCUS}}

# Capture a complete ExecutionEnvironment record from this machine. Emit one at the
# START of any analysis run so that run has a contemporaneous record rather than the
# post-hoc proxy in env:mga_current_2026_07.
# Capture a contemporaneous ExecutionEnvironment record from this machine.
capture-environment *ARGS="":
    uv run python scripts/capture_execution_environment.py {{ARGS}}

# Compare frozen boundary artifacts against the TRACKED baseline in
# frozen_baseline.json. Unlike the manifests (gitignored, rebuilt from disk) this
# cannot rotate silently, so an overwrite shows up as a diff instead of being blessed.
# Compare frozen boundary artifacts against the tracked baseline in frozen_baseline.json.
verify-frozen-baseline *ARGS="":
    uv run python scripts/verify_frozen_baseline.py {{ARGS}}

# Check that every CLOSED provenance gap actually did what it claims: cited paths and
# recipes exist, the description says HOW it was resolved, and neither the remediation
# nor the consequence still hedges. Run before any release.
# Verify that every closed provenance gap cites existing paths and recipes.
audit-closed-gaps *ARGS="":
    uv run python scripts/audit_closed_gaps.py {{ARGS}}

# Optional read-only GitHub audit. No credentials means explicitly unchecked coverage.
audit-issue-states *ARGS="":
    uv run python scripts/audit_issue_state_claims.py {{ARGS}}

# Regenerate docs/BENCH_GAPS.md (full record) AND docs/TECHNICAL_GAPS.md (ours to fix) from
# the built manifests plus the curated loss ledger. Run after build-provenance-manifest.
# Never edit either file by hand.
# Regenerate docs/BENCH_GAPS.md and docs/TECHNICAL_GAPS.md from manifests and gap store.
gaps:
    uv run python scripts/build_current_gaps.py

# Regenerate tests/critical_modules.txt from its rule (#216). See the script docstring:
# a module is critical if it names a regression or cites a gap -- it exists because
# something broke -- or is curated in with a reason; a bare issue number does not qualify
# (#1877). Generated, never hand-edited, so it cannot drift from its own rule.
# Regenerate tests/critical_modules.txt from regression and gap citations (#216, #1877).
critical-tier:
  uv run python scripts/build_critical_tier.py

# Fail if the committed critical-tier list no longer matches a fresh derivation.
check-critical-tier:
  uv run python scripts/build_critical_tier.py --check

# Regenerate docs/architecture/agent_inventory.{json,md} from the code (#726): one row
# per class under agents/ -- BaseAgent subclass?, taxonomy category, release status,
# calls a model? (none does), role class (curated overrides in agent_roles.yaml),
# campaign use from the manifests + v13 decision log, contribution-map verdict, skills.
# Regenerate docs/architecture/agent_inventory.{json,md} from the codebase (#726).
agent-inventory:
  uv run python scripts/build_agent_inventory.py

# Fail if the committed agent inventory no longer matches a fresh derivation.
check-agent-inventory:
  uv run python scripts/build_agent_inventory.py --check

# The generated CRITICAL tier runs on pull requests; the nightly workflow runs the full suite.
test-critical: format check-links check-phrasings check-advertised-outputs check-license-consistency verify-frozen-baseline check-critical-tier
  uv run pytest -q $(grep -vE '^\s*(#|$)' tests/critical_modules.txt | tr '\n' ' ')

# The critical tier PLUS explicitly named extra test files. PR CI passes the modules that
# scripts/select_pr_tests.py picks from the diff (#1877): every test module the PR adds or
# changes, and every module that names or imports a file it changes, even when they do not
# qualify for the tier. A new test that never runs on its own pull request is worse than no test:
# it reports green and is believed.
# Run the critical test tier plus explicitly named extra test files.
test-critical-plus EXTRA="": format check-links check-phrasings check-advertised-outputs check-license-consistency verify-frozen-baseline check-critical-tier
  #!/usr/bin/env bash
  set -euo pipefail
  # Union of the tier and the named extras, DEDUPED -- pytest collects a file passed
  # twice twice, which would double-count and confuse the summary.
  # The macOS system Bash 3.2 does not provide mapfile (#1118).
  TIER=()
  while IFS= read -r tier_module || [[ -n "$tier_module" ]]; do
    TIER+=("$tier_module")
  done < <(grep -vE '^\s*(#|$)' tests/critical_modules.txt)
  EXTRAS=()
  while IFS= read -r extra_module || [[ -n "$extra_module" ]]; do
    [[ -n "$extra_module" ]] && EXTRAS+=("$extra_module")
  done < <(tr ' \t' '\n' <<< "{{EXTRA}}")
  tier_union_file="$(mktemp "${TMPDIR:-/tmp}/mga_tier_union.XXXXXX")"
  trap 'rm -f -- "$tier_union_file"' EXIT
  printf '%s\n' "${TIER[@]}" "${EXTRAS[@]:-}" | sed '/^$/d' | sort -u > "$tier_union_file"
  uv run pytest -q $(tr '\n' ' ' < "$tier_union_file")

# The INNER LOOP (#216). Cheap gates plus the fast test tier: ~100 s against ~380 s for
# the full suite, measured 2026-08-05 (2246 tests vs 2563).
#
#   just quick                 -- gates + every module not listed in tests/slow_modules.txt
#   just quick tests/foo.py    -- gates + exactly the paths you name
#
# NOT a substitute for `just test`, which is what gates a merge and runs everything. The
# excluded set is passed as --ignore so pytest never IMPORTS those modules: marker
# deselection still collects them, and collection alone is ~28 s.
#
# It prints what it skipped. A fast green result that looks like a full one is how a
# partial check gets mistaken for a complete one.
# Run fast preflight gates and the non-slow pytest tier (#216).
quick *PATHS:
  @just format
  @just check-phrasings
  # The staleness preflight is IN the quick loop even though it costs ~5 s. The fast tier
  # excludes tests/test_provenance_manifest.py, which is precisely what covers the file
  # most often edited here -- so without this, `just quick` would be blind to the single
  # most common failure in this repo: a manifest change committed without a rebuild.
  @just check-provenance-current
  @if [ -n "{{PATHS}}" ]; then \
      echo "  quick: running only {{PATHS}}"; \
      uv run pytest -q {{PATHS}}; \
  else \
      n=$(grep -cvE '^\s*(#|$)' tests/slow_modules.txt); \
      echo "  quick: skipping $n slow module(s) from tests/slow_modules.txt — this is NOT a full run"; \
      uv run pytest -q $(grep -vE '^\s*(#|$)' tests/slow_modules.txt | sed 's|^|--ignore=|' | tr '\n' ' ') && \
      echo "  quick passed — $n module(s) were NOT run; use \`just test\` before merging"; \
  fi

# Fast preflight: are the built manifests and the generated gap docs current? (#220, #214)
# Answers in seconds what test_local_manifests_are_not_stale answers at ~69% of a six-minute
# suite. Read-only -- it never rebuilds, because a preflight that repaired the staleness it
# reports would erase the very thing the slow test then checks.
# Check that local provenance manifests and generated gap docs are current (#220, #214).
check-provenance-current:
  uv run python scripts/build_provenance_manifest.py --check
  uv run python scripts/build_current_gaps.py --check

# Install a built wheel with only the CLI dependency and exercise both console names
# outside the repository root (#600).
# Smoke-test a built wheel with only the CLI dependency outside the repo root (#600).
check-cli-wheel WHEEL:
  uv run --no-sync python scripts/smoke_test_cli_wheel.py {{WHEEL}}

# Fail when a tracked document cites a WITHDRAWN output as if it were current (#244).
# Retirement markers live INSIDE the artifact directory, which is where a reader arrives
# LAST -- after choosing it from the README or STATUS.md and citing it. That is how
# STATUS.md reported the retired three-way frontier's 8 winners for a week (#239).
#
# Two severities: RETIRED.md is enforced; RETRACTED_PAIRING.md ("some conclusions rest on
# the retracted pairing") is reported only. Demanding a status word on all 19 mentions of
# round2_recommendations would produce pressure to weaken the gate rather than heed it.
# Fail when a tracked document cites a retired output as current (#244).
check-retired-citations:
  uv run python scripts/check_retired_citations.py

# Fail if docs/BENCH_GAPS.md or docs/TECHNICAL_GAPS.md no longer match their builder (#214).
# Both are TRACKED and generated and both say "never edit by hand", but nothing verified
# that: the manifests had a staleness test, the two documents a reader actually reads had
# none. Rebasing #202 and #207 each produced a conflict in these files where taking either
# side left content no builder run reproduces.
#
# Read-only. It never rewrites what it inspects — a checker that repairs the drift it finds
# cannot fail twice, and turns "you forgot to regenerate" into "the file changed under you".
# Fail if docs/BENCH_GAPS.md or docs/TECHNICAL_GAPS.md differ from their builder (#214).
check-gap-docs:
    uv run python scripts/build_current_gaps.py --check

# Verify REPRODUCIBILITY.md's figure commands can actually reach their scripts (#175)
check-figure-commands:
    uv run python scripts/check_figure_commands.py

# Which factor to hold constant in round 3, and at what concentration, so Nd can vary
recommend-round3-fixed-factor:
  @if [ -f scripts/recommend_round3_fixed_factor.py ]; then \
    uv run python scripts/recommend_round3_fixed_factor.py; \
  else \
    echo "scripts/recommend_round3_fixed_factor.py is not part of this release; Round 3 belongs to the follow-up paper (#1670)" >&2; \
    exit 1; \
  fi

# Hash the KG-Microbe snapshots and DeepWalk embeddings that fed the agentic layer.
# Kept out of input_data_manifest.json because together they are ~5.8 GB and
# verify-input-data is meant to stay cheap.
# Hash the KG-Microbe snapshots and DeepWalk embeddings.
hash-kg-artifacts:
    uv run python scripts/hash_kg_artifacts.py compute

# Re-hash the KG/embedding artifacts and compare. Exits 1 on drift.
verify-kg-artifacts:
    uv run python scripts/hash_kg_artifacts.py verify

# Verify curated input data against the recorded provenance manifest.
# Fails (exit 1) if any manuscript-critical input file changed or is missing.
[group('project management')]
verify-input-data:
  uv run python scripts/hash_input_data.py --verify

# Verify data integrity. Cryptographically re-hashes the curated input files and
# compares them to data/input_data_manifest.json (the manuscript provenance
# baseline), then summarizes the per-analysis experimental checksums manifest.
# Verify curated and primary data manifests and summarize experimental checksums.
[group('project management')]
verify-data-integrity:
  @echo "== Curated input-data integrity (SHA256 manifest) =="
  uv run python scripts/hash_input_data.py --verify
  @echo ""
  @echo "== Round-2 primary (delivered) data integrity =="
  @if [ -f round2_primary_data_manifest.json ]; then \
    uv run python scripts/hash_input_data.py --dataset round2-primary --verify; \
  else \
    echo "(no manifest yet — run 'just hash-round2-data')"; \
  fi
  @echo ""
  @echo "== Round-3 primary (delivered) data integrity =="
  @if [ -f round3_primary_data_manifest.json ]; then \
    uv run python scripts/hash_input_data.py --dataset round3-primary --verify; \
  else \
    echo "(no manifest yet — run 'just hash-round3-data')"; \
  fi
  @echo ""
  @echo "== Per-analysis experimental checksums (data/checksums.txt) =="
  @if [ -f data/checksums.txt ]; then \
    echo "Recorded experimental analysis runs: $(grep -c '^Timestamp:' data/checksums.txt)"; \
  else \
    echo "(none yet — generated when experimental analyses run)"; \
  fi

# Rebuild the DBTL round-1 and round-2 provenance manifests from repository state.
# Re-run after any change to a manifest-referenced artifact; the checksums it
# records are what pin the reproducibility claim.
# Rebuild the DBTL provenance manifests from repository state.
[group('project management')]
build-provenance-manifest:
  uv run python scripts/build_provenance_manifest.py

# Verify the provenance manifests: reference integrity, determinism contracts,
# recorded checksums, and stored-vs-computed reproducibility summary.
# Exits 1 on any undeclared break. Pass --replay-plan to print the replay steps.
# Verify provenance manifests for reference integrity, checksums, and reproducibility.
[group('project management')]
verify-provenance-manifest *ARGS="":
  uv run python scripts/verify_provenance_manifest.py {{ARGS}}

# Validate the provenance manifests against their LinkML schema.
[group('project management')]
validate-provenance-manifest:
  uv run linkml-validate --schema src/microgrowagents/schema/provenance_manifest.yaml \
    --target-class ProvenanceManifest data/provenance/round0_manifest.yaml
  uv run linkml-validate --schema src/microgrowagents/schema/provenance_manifest.yaml \
    --target-class ProvenanceManifest data/provenance/round1_manifest.yaml
  uv run linkml-validate --schema src/microgrowagents/schema/provenance_manifest.yaml \
    --target-class ProvenanceManifest data/provenance/round2_manifest.yaml
  uv run linkml-validate --schema src/microgrowagents/schema/provenance_manifest.yaml \
    --target-class CampaignIndex data/provenance/campaign_index.yaml

# Execute the deterministic closure and verify each step against its recorded
# checksums. Backs up and restores every write target, so artifacts of record are
# never damaged. Writes data/provenance/replay_results.json, which
# build-provenance-manifest reads to stamp verification_status.
# The build runs even when replays FAIL, and the recipe still exits with the
# replay's code (#414/M2): with persistent FAILED stamps (#412), stopping at the
# first failing line meant the stamps never landed — sidecar/manifest drift by
# default, exactly when there was something new to stamp. Building after a
# failure is safe: the replay restores the working tree unconditionally, so the
# rebuild hashes unchanged artifacts and records the FAILED verdicts truthfully
# (it cannot bless a mismatch — the #347-era hazard predated the restore).
# The one exception (#2253): a step's write targets are not restored, now or from an
# earlier run. The replay then exits 3, or was killed and left its record; either way
# nothing is rebuilt, and the builder refuses too. The record names the backup.
# Exit 4 is a refused step (no free space): the run stopped there and nothing is
# rebuilt on a nearly full disk; build by hand once there is room.
# This RUNS every replay in place; with no arguments, all of them. To only SEE which
# receipts are verified or stale, use `just replay-status`, which runs nothing.
# Replay the deterministic closure and verify each step against recorded checksums.
[group('project management')]
verify-provenance-replay *ARGS="":
  #!/usr/bin/env bash
  uv run python scripts/run_provenance_replay.py {{ARGS}}; rc=$?
  if [ "$rc" -eq 3 ] || ls data/provenance/replay_not_restored/*.txt >/dev/null 2>&1; then
    echo "write targets not restored: manifests NOT rebuilt (#2253)" >&2
    [ "$rc" -ne 0 ] && exit "$rc"; exit 3
  fi
  if [ "$rc" -eq 4 ]; then
    echo "a step was refused, so the run stopped; steps before it are in the receipts. Manifests NOT rebuilt: run 'just build-provenance-manifest' when there is room (#2266)" >&2
    exit "$rc"
  fi
  uv run python scripts/build_provenance_manifest.py
  exit $rc

# Exits 1 if any replay is not VERIFIED. The stamps are computed as a build would
# give them now, in memory; no manifest, receipt or cache file is written.
# Show each replay's verification stamp; read-only, runs no replay.
[group('project management')]
replay-status:
  uv run python scripts/run_provenance_replay.py --status

# Print the ordered replay plan for the deterministic closure of each round.
[group('project management')]
provenance-replay-plan:
  uv run python scripts/verify_provenance_manifest.py --replay-plan

# Clean ephemeral artifacts (*.pkl, *.tmp, debug logs)
[group('project management')]
clean-ephemeral:
  @echo "Cleaning ephemeral artifacts (Tier 3)..."
  @find outputs/ -name "*.pkl" -o -name "*.tmp" -o -name "debug_*.log" | head -20
  @find outputs/ \( -name "*.pkl" -o -name "*.tmp" -o -name "debug_*.log" \) -delete
  @echo "✓ Ephemeral artifacts cleaned"

# Preview what would be cleaned by cleanup commands
[group('project management')]
cleanup-preview:
  @echo "Cleanup Preview - what would be deleted:"
  @echo ""
  @echo "Ephemeral artifacts (*.pkl, *.tmp, debug logs):"
  @find outputs/ -name "*.pkl" -o -name "*.tmp" -o -name "debug_*.log" | head -10
  @echo ""
  @echo "Old outputs (>90 days):"
  @uv run python scripts/cleanup_old_outputs.py --older-than 90 --dry-run | head -30

# Clean old outputs (DRY-RUN by default for safety)
[group('project management')]
clean-old-outputs DAYS="90" DRY_RUN="--dry-run":
  uv run python scripts/cleanup_old_outputs.py --older-than {{DAYS}} {{DRY_RUN}}

# Archive old outputs to monthly .tar.gz files
[group('project management')]
archive-outputs DAYS="90":
  uv run python scripts/archive_outputs.py --older-than {{DAYS}}


# Run all tests. check-phrasings and check-links are here rather than only on demand: both
# catch defects in text nobody is looking at — a CORRECTION that failed to reach generated
# text, and a link target nothing resolves because nothing reads rendered markdown — so they
# have to be checked by something that always runs.
#
# ORDER MATTERS, and it is cheapest-first on purpose. `just` stops at the first failing
# prerequisite, so a slow or permanently-red gate early in this list silently disables
# everything after it. That is not hypothetical: `mypy` used to sit second here and had
# been failing on documented debt for months, so `format`, `check-phrasings` and
# `check-links` never ran, and the ~437s pytest run was spent before anyone found out
# (issue #108). Fast gates now run first, and mypy is split by ownership via `mypy-scopes`
# so shipped source is baseline-free while remaining ledgers can only shrink. When adding
# a gate, put it before pytest unless it needs pytest to have run.
#
# verify-frozen-baseline added 2026-08-02. STATUS.md's manuscript-protection block
# claimed it "runs on every check"; it ran nowhere automatically — standalone recipe
# only, absent from this aggregate and from CI. The guarantee that no change alters a
# reported result rested on someone remembering to type it. It costs 0s.
# Run all fast quality gates, mypy scopes, and the default pytest suite.
[group('model development')]
test: format check-exception-policy check-manuscript-content check-links check-phrasings check-instrument-assay verify-frozen-baseline mypy-scopes pytest

test-full: test pytest-integration

[positional-arguments]
pytest *ARGS:
  uv run pytest "$@"

# Run slow and LLM integration tests via pytest.
pytest-integration:
	# Positive selection (#212): -m "" re-ran all ~2,658 default tests to pick
	# up exactly ONE (slow; llm counts zero). This runs just the markers the
	# default addopts exclude; pinned by test_slow_marker_policy.
	uv run pytest -m "llm or slow"

doctest:
  uv run pytest  --doctest-modules src

# Test media recommendation system (all 7 agents)
[group('model development')]
test-media-system:
  uv run python scripts/test_media_recommendation_system.py

# Outputs to: outputs/{source_data_id}_experimental_analysis_{mode}/
# Run dual experimental analysis (absolute + relative)
[group('experimental analysis')]
analyze-experimental DATA_DIR OUTPUT_BASE="outputs/":
  # Record the environment BEFORE the analysis, so the record describes the run that follows.
  # A control that cannot fail is not a control (#92). This used to be
  # `>/dev/null 2>&1 || true`, so a capture failure was silent and the analysis ran on
  # with no environment record at all — which is the state the record then described as
  # captured. Fail loudly instead: no record, no analysis.
  uv run python scripts/capture_execution_environment.py --write
  uv run python scripts/run_dual_analysis.py {{DATA_DIR}} --output-base {{OUTPUT_BASE}}

# Outputs to: outputs/{source_data_id}_experimental_analysis_absolute/
# Run only absolute analysis (raw OD600)
[group('experimental analysis')]
analyze-experimental-absolute DATA_DIR:
  uv run python scripts/analyze_plate_replicates.py {{DATA_DIR}} --mode absolute

# Outputs to: outputs/{source_data_id}_experimental_analysis_relative/
# Run only relative analysis (variation vs baseline)
[group('experimental analysis')]
analyze-experimental-relative DATA_DIR:
  uv run python scripts/analyze_plate_replicates.py {{DATA_DIR}} --mode relative

# Outputs to: {output_dir}/
# Run clustering on analysis results
[group('experimental analysis')]
cluster-experimental STATS_FILE OUTPUT_DIR MODE="absolute":
  uv run python scripts/cluster_heatmap_replicates.py {{STATS_FILE}} --output-dir {{OUTPUT_DIR}} --mode {{MODE}}

# Checks all 4 directories (absolute/relative analysis + clustering)
# Validate dual analysis outputs against schema
[group('experimental analysis')]
validate-experimental SOURCE_DATA_ID OUTPUT_BASE="outputs/":
  uv run python scripts/validate_analysis_outputs.py {{OUTPUT_BASE}} --source-data-id {{SOURCE_DATA_ID}} --dual --verbose

# Round-2 (DBTL2) adapter: build round-1-compatible analysis outputs from the
# pre-aggregated round-2 deliverables, then run the existing visualization step
# so the directory passes validation. Use for growth data (Biolog 740 nm).
# Outputs to: outputs/{source_data_id}_experimental_analysis_absolute/
# Build and visualize round-2 (DBTL2) growth experimental analysis outputs.
[group('experimental analysis')]
analyze-experimental-round2 DATA_DIR OUTPUT_BASE="outputs":
  # Record the environment BEFORE the analysis, so the record describes the run that follows.
  # A control that cannot fail is not a control (#92). This used to be
  # `>/dev/null 2>&1 || true`, so a capture failure was silent and the analysis ran on
  # with no environment record at all — which is the state the record then described as
  # captured. Fail loudly instead: no record, no analysis.
  uv run python scripts/capture_execution_environment.py --write
  uv run python scripts/build_round2_replicate_statistics.py growth {{DATA_DIR}} --output-base {{OUTPUT_BASE}}
  uv run python scripts/visualize_plate_data.py {{OUTPUT_BASE}}/$(basename {{DATA_DIR}})_experimental_analysis_absolute --mode absolute
  # Rename the generic OD600_* columns to Abs740_* — issue #84. Until 2026-07-29 the
  # growth path was the ONLY one that skipped this, so the one output holding 740 nm
  # was also the one whose columns claimed 600 nm. Consumers resolve either name via
  # microgrowagents.analysis.columns, so the rename is value-neutral.
  uv run python scripts/postprocess_measurement_data.py {{OUTPUT_BASE}}/$(basename {{DATA_DIR}})_experimental_analysis_absolute {{OUTPUT_BASE}}/$(basename {{DATA_DIR}})_experimental_analysis_absolute

# Round-2 (DBTL2) Nd-uptake adapter: build round-1-compatible analysis outputs
# from master_wide_with_nd_predictions.csv, run visualization, then postprocess
# to rename OD600_* -> Nd_uM_* columns.
# Build and visualize round-2 (DBTL2) Nd-uptake experimental analysis outputs.
[group('experimental analysis')]
analyze-experimental-round2-nd DATA_DIR OUTPUT_BASE="outputs":
  # Record the environment BEFORE the analysis, so the record describes the run that follows.
  # A control that cannot fail is not a control (#92). This used to be
  # `>/dev/null 2>&1 || true`, so a capture failure was silent and the analysis ran on
  # with no environment record at all — which is the state the record then described as
  # captured. Fail loudly instead: no record, no analysis.
  uv run python scripts/capture_execution_environment.py --write
  uv run python scripts/build_round2_replicate_statistics.py nd {{DATA_DIR}} --output-base {{OUTPUT_BASE}}
  uv run python scripts/visualize_plate_data.py {{OUTPUT_BASE}}/$(basename {{DATA_DIR}})_experimental_analysis_absolute --mode absolute
  uv run python scripts/postprocess_measurement_data.py {{DATA_DIR}} {{OUTPUT_BASE}}/$(basename {{DATA_DIR}})_experimental_analysis_absolute

# Round-2 (DBTL2) 590 nm adapter: parallel 590 nm channel from Biolog raw CSVs.
# 590 nm is a 2nd biomass OD wavelength (standard plates, no dye — NOT redox; #263);
# 'redox'/'_redox' in the command and output suffix are legacy names. Emits to a
# sibling output dir with a _redox suffix and renames OD600_* -> Abs590_* via postprocess.
# Build and visualize round-2 (DBTL2) 590 nm biomass experimental analysis outputs.
[group('experimental analysis')]
analyze-experimental-round2-redox DATA_DIR OUTPUT_BASE="outputs":
  # Record the environment BEFORE the analysis, so the record describes the run that follows.
  # A control that cannot fail is not a control (#92). This used to be
  # `>/dev/null 2>&1 || true`, so a capture failure was silent and the analysis ran on
  # with no environment record at all — which is the state the record then described as
  # captured. Fail loudly instead: no record, no analysis.
  uv run python scripts/capture_execution_environment.py --write
  uv run python scripts/build_round2_replicate_statistics.py growth-redox {{DATA_DIR}} --output-base {{OUTPUT_BASE}}
  uv run python scripts/visualize_plate_data.py {{OUTPUT_BASE}}/$(basename {{DATA_DIR}})_redox_experimental_analysis_absolute --mode absolute
  uv run python scripts/postprocess_measurement_data.py {{OUTPUT_BASE}}/$(basename {{DATA_DIR}})_redox_experimental_analysis_absolute {{OUTPUT_BASE}}/$(basename {{DATA_DIR}})_redox_experimental_analysis_absolute

# Outputs to: {OUTPUT_DIR}/euclidean_distance/
# Run Euclidean distance exploratory analysis
[group('experimental analysis')]
analyze-euclidean-distance STATS_FILE OUTPUT_DIR MODE="absolute" K="5":
  uv run python scripts/analyze_euclidean_distance.py {{STATS_FILE}} --output-dir {{OUTPUT_DIR}} --mode {{MODE}} --k-neighbors {{K}}

# Full experimental analysis with Euclidean distance analysis enabled
[group('experimental analysis')]
analyze-experimental-with-distance DATA_DIR OUTPUT_BASE="outputs/":
  uv run python scripts/run_dual_analysis.py {{DATA_DIR}} --output-base {{OUTPUT_BASE}} --enable-euclidean-distance

# Requires response surfaces to be generated first
# Outputs to: {ANALYSIS_DIR}/optimization/
# Generate optimization report from experimental analysis
[group('experimental analysis')]
generate-optimization-report ANALYSIS_DIR MODE="absolute":
  uv run python scripts/generate_optimization_report.py {{ANALYSIS_DIR}} --mode {{MODE}} --measurements OD600

# Outputs to: {OUTPUT_DIR}/recommendations_v14.yaml
# Generate v14 design recommendations from optimization report
[group('experimental analysis')]
recommend-v14-design OPTIMIZATION_DIR OUTPUT_DIR="outputs/recommendations/" MODE="absolute":
  uv run python scripts/recommend_v14_design.py {{OPTIMIZATION_DIR}} --mode {{MODE}} --output-dir {{OUTPUT_DIR}}

# This is the recommended command for complete analysis
# Run full pipeline with optimization and v14 recommendations (default)
[group('experimental analysis')]
analyze-experimental-full DATA_DIR OUTPUT_BASE="outputs/":
  uv run python scripts/run_dual_analysis.py {{DATA_DIR}} --output-base {{OUTPUT_BASE}}

# Run without optimization features (faster, for quick validation)
[group('experimental analysis')]
analyze-experimental-no-optimization DATA_DIR OUTPUT_BASE="outputs/":
  uv run python scripts/run_dual_analysis.py {{DATA_DIR}} --output-base {{OUTPUT_BASE}} --disable-optimization-report --disable-v14-recommendations

# Postprocess asezuran analysis outputs (rename OD600 -> Nd_uM columns)
[group('experimental analysis')]
postprocess-asezuran:
  uv run python scripts/postprocess_measurement_data.py \
    data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran \
    outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute \
    outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_relative

# Regenerate the round-1 asezuran directory's OWN standalone response-surface and
# optimization report correctly labelled Nd_uM (not run_dual_analysis.py's hardcoded
# OD600 default, which this directory has no such column for and which silently
# produced a stale, mislabelled report -- gap:od600_is_a_placeholder_name). Adds the
# calibration caveat via --context, since round-1 Nd is a rescaled absorbance, not a
# calibrated concentration.
# Regenerate the round-1 asezuran response-surface and Nd_uM optimization report.
[group('experimental analysis')]
optimization-report-asezuran MODE="absolute":
  #!/usr/bin/env bash
  set -euo pipefail
  DIR="outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_{{MODE}}"
  STATS="$DIR/v10_maxprooptblock_long__results_asezuran_replicate_statistics_{{MODE}}.tsv"
  uv run python scripts/analyze_response_surfaces.py \
    "$DIR" --mode {{MODE}} --measurements Nd_uM \
    --measurement-files "Nd_uM:$STATS" \
    --objectives Nd_uM:minimize
  uv run python scripts/generate_optimization_report.py \
    "$DIR" --mode {{MODE}} --measurements Nd_uM --context round1_nd

# Refit the round-1 Nd surrogate under three kernel families beside the frozen run (#770):
# held-out (leave-one-condition-out) R2, flatness over the box, seeded Sobol per arm.
# Writes outputs/round1_nd_surrogate_refit/ and never touches the frozen directory.
# Refit the round-1 Nd surrogate under three kernel families beside the frozen run (#770).
refit-r1-nd-surrogate *ARGS="":
  uv run python scripts/refit_r1_nd_surrogate.py {{ARGS}}

# Run combined OD600 + Nd_uM dual response surface analysis (produces Pareto frontier)
# Objectives: maximize OD600 (growth), minimize Nd_uM (lanthanide depletion)
#
# SOURCE_DATA_ID is the round-specific suffix (e.g. "results" for round 1,
# "round2_results" for round 2). The Nd dir is conventionally
# <SOURCE_DATA_ID>_asezuran. PREFIX defaults to v10_maxprooptblock_long_<SOURCE_DATA_ID>
# (matches the round-1/round-2 file-prefix convention).
#
# Usage: just analyze-response-surfaces-dual [SOURCE_DATA_ID] [MODE]
# Examples:
#   just analyze-response-surfaces-dual results absolute        # round 1
#   just analyze-response-surfaces-dual round2_results absolute # round 2
# Run combined OD600 + Nd_uM dual response surface analysis (Pareto frontier).
[group('experimental analysis')]
analyze-response-surfaces-dual SOURCE_DATA_ID="results" MODE="absolute":
  uv run python scripts/analyze_response_surfaces.py \
    outputs/plate_designs_v10_maxprooptblock_long__{{SOURCE_DATA_ID}}_experimental_analysis_{{MODE}} \
    --mode {{MODE}} --measurements OD600 Nd_uM \
    --objectives OD600:maximize Nd_uM:minimize \
    --measurement-files \
      OD600:outputs/plate_designs_v10_maxprooptblock_long__{{SOURCE_DATA_ID}}_experimental_analysis_{{MODE}}/v10_maxprooptblock_long__{{SOURCE_DATA_ID}}_replicate_statistics_{{MODE}}.tsv \
      Nd_uM:outputs/plate_designs_v10_maxprooptblock_long__{{SOURCE_DATA_ID}}_asezuran_experimental_analysis_{{MODE}}/v10_maxprooptblock_long__{{SOURCE_DATA_ID}}_asezuran_replicate_statistics_{{MODE}}.tsv

# Validate YAML/JSON files against LinkML schemas
# Usage: just validate-linkml TARGET [OPTIONS]
# Examples:
#   just validate-linkml data/designs/MP_plus/MP_plus_v13/recommendations_v13.yaml
#   just validate-linkml data/designs/MP_plus/MP_plus_v13/ --verbose
#   just validate-linkml decision_log.json --target_class ProvenanceMetadata
# Validate YAML/JSON files against LinkML schemas.
[group('experimental analysis')]
validate-linkml TARGET *ARGS="":
  uv run python scripts/validate_linkml_cli.py --target {{TARGET}} {{ARGS}}

# Audit LinkML schema coverage and generate remediation roadmap
# Usage: just review-schema [OUTPUT_DIR]
# Examples:
#   just review-schema
#   just review-schema outputs/schema_review_2026-03-06
# Audit LinkML schema coverage and generate a remediation roadmap.
[group('experimental analysis')]
review-schema OUTPUT_DIR="outputs/schema_review":
  uv run python -c "from pathlib import Path; from microgrowagents.agents.analysis.schema_review_agent import SchemaReviewAgent; agent = SchemaReviewAgent(); result = agent.run(); paths = agent.export_report(result, Path('{{OUTPUT_DIR}}')); print(f'\n✓ Schema review complete!'); print(f'  JSON report: {paths[\"json_report\"]}'); print(f'  Markdown report: {paths[\"markdown_report\"]}'); print(f'\nSummary:'); print(f'  Total schemas: {result[\"summary\"][\"total_schemas\"]}'); print(f'  Total findings: {result[\"summary\"][\"total_findings\"]}'); print(f'    Errors: {result[\"summary\"][\"findings_by_severity\"].get(\"error\", 0)}'); print(f'    Warnings: {result[\"summary\"][\"findings_by_severity\"].get(\"warning\", 0)}'); print(f'    Info: {result[\"summary\"][\"findings_by_severity\"].get(\"info\", 0)}')"

# The distributed package is baseline-free. This plain command is the blocking
# guarantee for shipped source; generated LinkML exclusions remain explicit in mypy.ini.
# Type-check the shipped src/microgrowagents package with mypy.
mypy:
  uv run mypy src/microgrowagents

# Full ownership-aware gate: plain source plus separate shrinking baselines for tests
# and maintained production/replay scripts. Historical scripts are exhaustively
# classified but are not presented as an equivalent supported surface (#607).
# Run ownership-aware mypy check across source, tests, and maintained scripts (#607).
[group('model development')]
mypy-scopes:
  uv run python scripts/check_mypy_scopes.py

# Bank reductions in the test and maintained-script ledgers. New signatures refuse.
[group('model development')]
mypy-scopes-update:
  uv run python scripts/check_mypy_scopes.py --update

format:
	uv run ruff check .

[group('model development')]
check-exception-policy:
  uv run python scripts/check_exception_policy.py

# Report paths and policy categories only; matched manuscript-facing text is never echoed.
[group('model development')]
check-manuscript-content *ARGS="":
  uv run python scripts/check_manuscript_content.py --tracked --staged {{ARGS}}

# ============== Hidden internal recipes ==============

_status:
  @echo "OK"

# Update project template
_update-template:
  copier update --trust --skip-answered


# Run documentation server
_serve:
  uv run mkdocs serve

# Build the exact site published by Pages. Strict mode turns every MkDocs warning
# (including an unresolved link or output-path collision) into a failed gate.
# Build the MkDocs site in strict mode and verify exported notebooks.
[group('model development')]
check-docs:
  #!/usr/bin/env bash
  set -euo pipefail
  site_dir="$(mktemp -d "${TMPDIR:-/tmp}/microgrowagents-docs.XXXXXX")"
  trap 'rm -rf "$site_dir"' EXIT
  uv run mkdocs build --strict --site-dir "$site_dir"
  test -f "$site_dir/notebooks/01_MaxPro_Basic_Usage.ipynb"
  test -f "$site_dir/notebooks/02_MaxPro_Advanced_Features.ipynb"

# Initialize git repository
_git-init:
  git init

# Add files to git
_git-add:
  git add .

# Commit files to git
_git-commit:
  git commit -m 'chore: just setup was run' -a

# Show git status
_git-status:
  git status

goosehints:
  [ -f .goosehints ] || ln -s CLAUDE.md .goosehints

copilot-instructions:
  # A public clean tree has no .github/ (#1607); there is nothing to link then.
  if [ -d .github ] && [ ! -e .github/copilot-instructions.md ]; then cd .github && ln -s ../CLAUDE.md copilot-instructions.md; fi

_ai-instructions: goosehints copilot-instructions

gh-add-topics:
  gh repo edit --add-topic "MicroGrowAgents,monarchinitiative,linkml"

# PAT_FOR_PR is deliberately absent: its only consumer was the Dragon-AI mention
# workflow, removed 2026-07-30 (issue #85). Setting a token nothing reads is a standing
# invitation to wonder what reads it.
# Configure GitHub repository secrets for API keys.
gh-add-secrets:
  gh secret set ANTHROPIC_API_KEY --body "$ANTHROPIC_API_KEY"
  gh secret set OPENAI_API_KEY --body "$OPENAI_API_KEY"
  gh secret set CBORG_API_KEY --body "$CBORG_API_KEY"
  gh secret set CLAUDE_CODE_OAUTH_TOKEN --body "$CLAUDE_CODE_OAUTH_TOKEN"

# ============== Include project-specific recipes ==============

import "project.justfile"

# Compare the record of the files the current (2026-12-24) deposit candidate carries with the
# local files (#1755, #1846, #1847, #1852, #2054, #2316, #2334, #2338). Its selection record
# repeats the 2026-12-01 one's rows with one line changed (#1866), with the bytes of two files
# regenerated for #2161, and with five files added since, one of which, the surveys archive, was
# replaced on 2026-12-23; the fifth is the archive of the evaluation reports (2026-12-24). It
# holds back the 590 nm run's three model objects, their record, the surveys archive that was
# replaced and the preservation receipt that ships as a masked copy inside the new archive. So
# this reads the local files as the 2026-12-01 selection did, against the manifests of record of
# 2026-12-24 (#2337), and compares the rows with that record apart from the two regenerated
# files, compares the added files with the local ones, and derives the records from 2026-12-02 to
# 2026-12-24 again.
# Main development checkout only, not a worktree
# or a clone: it reads gitignored files under outputs/ and data/, the manifests of record under
# tmp/handoffs/, and two files of a bundle payload there (they are absent at their own path,
# #1779). Prints one line for each check, or exits 1.
# Compare the deposit candidate's additions record with the local files.
check-successor-additions:
  @if [ -f scripts/adhoc/select_successor_additions_20261201.py ]; then \
    ROWS="$(mktemp -d)" && \
    uv run python scripts/adhoc/select_successor_additions_20261201.py \
      --data-root . \
      --manifests tmp/handoffs/deposit-staging-20261224/manifests-of-record \
      --alternate-root tmp/handoffs/codex-execution-2026-10-01/966-bundle-acceptance/payload \
      --recorded 2026-12-01 \
      --output "$ROWS/carried.json" > /dev/null && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261224.py carried --rows "$ROWS/carried.json" && \
    uv run python scripts/adhoc/derive_successor_additions_20261202.py --check && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261204.py selection --check && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261204.py added \
      --root tmp/handoffs/deposit-staging-20261204/added-sources && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261221.py selection --check && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261221.py added \
      --root tmp/handoffs/deposit-staging-20261221/added-sources --data-root . && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261222.py selection --check && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261222.py added \
      --root tmp/handoffs/fault-review-surveys-20261221-r2/added-sources && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261223.py selection --check && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261223.py added \
      --root tmp/handoffs/fault-review-surveys-20261223/added-sources && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261224.py selection --check && \
    uv run python scripts/adhoc/prepare_deposit_candidate_20261224.py added \
      --root tmp/handoffs/deposit-staging-20261224/added-sources --data-root .; \
  else \
    echo "scripts/adhoc/select_successor_additions_20261201.py is not part of this release; it imports the selection tools of superseded deposit candidates (#1805, #1713)" >&2; \
    exit 1; \
  fi

# Search a built public tree for ART's earlier (740 nm) run and compare the result with the
# reviewed list (#1805). Development repository only: the scan and its list are left out
# of the public tree. Exits 1 on any difference.
# Compare a built public tree with the reviewed list of mentions of ART's earlier run.
check-earlier-art-run TREE:
  @if [ -f scripts/adhoc/scan_built_tree_for_art_740_1805.py ]; then \
    uv run python scripts/adhoc/scan_built_tree_for_art_740_1805.py --tree "{{TREE}}" --repository . \
      --expect provenance/deposit/art_740_public_mentions_1805.json > /dev/null \
      && echo "the scan of {{TREE}} equals the reviewed list"; \
  else \
    echo "scripts/adhoc/scan_built_tree_for_art_740_1805.py is not part of this release (#1805)" >&2; \
    exit 1; \
  fi

# Rank round-2 media under every available growth measure, and score each measure's
# principledness. Closes the sensitivity-panel half of
# gap:metric_heterogeneity_across_layers. Wavelengths and elapsed times come from the
# tracked modality registry, so a bench correction propagates without editing the table.
# Rank round-2 media under every available growth measure and score principledness.
metric-sensitivity *ARGS="":
  uv run python scripts/build_metric_sensitivity_table.py --write-baseline {{ARGS}}

# Evidence for issue #90: is t2 (6 h) a defensible PRIMARY endpoint? Reads the same-well
# 600 nm axis, the Biolog 740 nm kinetic and the 48-well 600 nm kinetic, and reports where
# the curves actually peak. The short answer is that 6 h is ~25% of the way up the curve.
# Analyze kinetic curves to evaluate the 6 h (t2) primary endpoint choice (#90).
[group('analysis')]
endpoint-evidence *ARGS="":
  uv run python scripts/analyze_endpoint_choice.py {{ARGS}}

# Record the pinned headline figures (value + source SHA256) into the tracked
# baseline, so the figure gate has evidence in CI where outputs/ is absent (#109).
# Run ONLY when a figure legitimately changed; the gate fails loudly on drift.
# Record pinned headline figure values and SHA256 checksums into the tracked baseline (#109).
[group('provenance')]
pin-figures:
  uv run python scripts/pin_figures.py

# Fail if a phrasing this project has RETIRED has come back in text we GENERATE — report
# builders and figure captions. Corrections kept landing in prose while the same wording
# survived in rendered strings, because prose gets read in review and captions do not.
# Scans string literals only, so comments explaining why a phrasing was retired survive.
# Fail if a retired phrasing reappears in generated report builders or figure captions.
[group('analysis')]
check-phrasings *ARGS="":
  uv run python scripts/check_retired_phrasings.py {{ARGS}}

# Validate the instrument/assay-type/experiment-plan records (#254): dangling refs,
# wavelengths an instrument has no channel for, cross-instrument joint pairings
# (#241/B6's defect class), and coherence with measurement_modalities.yaml. Its first
# run caught the modality registry attributing the arsenazo-plate 600/660 nm reads to
# the Odin, whose attested channels are 590+740 only.
# Validate instrument, assay-type, and experiment-plan provenance records (#254).
[group('analysis')]
check-instrument-assay:
  uv run python scripts/check_instrument_assay_records.py

# Report columns whose NAME asserts a wavelength their VALUES contradict (#203) — an
# OD600_* column holding the Biolog 740 nm read. Classified by exact value identity
# against both growth references, never by the directory a file sits in.
#
# NOT in `test`, deliberately. It needs outputs/, which is gitignored, so in CI it would
# find nothing and report green — the vacuous-gate failure of #109. The half that CAN run
# everywhere is the producer guard in microgrowagents.analysis.wavelength_labels, which
# tests/test_wavelength_labels.py exercises against synthetic frames. When this one cannot
# check it says so and does not print a pass; `--must-check` turns that into an error.
# Report columns whose name asserts a wavelength their values contradict (#203).
[group('analysis')]
check-wavelength-labels *ARGS="":
  uv run python scripts/check_wavelength_labels.py {{ARGS}}

# Report which Google Drive each file in the download manifests lives on. Issue #132:
# two files sat on a personal My Drive while everything else was on the shared drive, so a
# collaborator with shared-drive membership got 21 of 23 files and 404s on exactly two —
# indistinguishable, from the repo, from a failed grant. --require-shared exits 1 while any
# file is still off the shared drive. Needs Drive credentials; reports and exits 0 without.
# Report which Google Drive each file in the download manifests lives on (#132).
[group('analysis')]
check-drive-locations *ARGS="":
  uv run python scripts/check_drive_locations.py {{ARGS}}

# Issue #509: on production, `WHERE table_id = 'cmm_assays'` returned 0 while the same
# predicate forced to a scan returned 17, over 1,746 real rows. A wrong index does not
# raise -- it under-reports -- so every sheet-query skill filtering on those columns had
# been silently returning empty, and a collection-scoped DELETE matched nothing and let a
# reload double the table. --check is read-only and exits 1 on disagreement; --repair
# drops and re-creates only the affected indexes, taking each definition live from
# duckdb_indexes() so a repair cannot restore a stale shape. No table data is touched.
# Compare index-served and scan-served counts on every indexed column; --repair rebuilds.
[group('analysis')]
check-indexes *ARGS="":
  uv run python scripts/repair_sheet_indexes.py {{ARGS}}

# Issue #135 found the download manifests' Drive sharing inconsistent under either reading
# of the policy: 20 of 23 files readable by anyone with the link and 3 not, which broke
# `just download` for a non-member of the shared drive whichever way it was meant. The
# decision (2026-09-08) is that link-readable IS intended, discovery off, and the three
# were opened. This keeps that from drifting back one file at a time. Read-only: it never
# changes a permission -- granting access is an owner action. Needs Drive credentials;
# reports and exits 0 without them, which is also why it is not a CI step.
# Check every manifest file's Drive sharing against the policy; --check exits 1 on drift.
[group('analysis')]
audit-sharing *ARGS="":
  uv run python scripts/audit_manifest_sharing.py {{ARGS}}

# Read-only deposit preparation checkpoint (#705): require a complete sharing audit.
[group('provenance')]
deposit-sharing-checkpoint:
  uv run python scripts/audit_manifest_sharing.py --check --require-complete

# Prove the trace hook can actually run the way .claude/settings.json invokes it (#798).
# The hook is wired as `python3 <repo>/scripts/provenance/harness_trace_hook.py`; where
# python3 is missing from the harness PATH the harness reports a hook error, continues,
# and the session silently leaves no trace. This feeds one synthetic event through the
# SAME command line and fails if no record appears. Writes to a temp dir, not to data/.
# Verify that the wired harness trace hook writes a tool-call record (#798).
[group('analysis')]
check-trace-hook:
  #!/usr/bin/env bash
  set -euo pipefail
  ROOT=$(mktemp -d)
  trap 'rm -rf "$ROOT"' EXIT
  CMD=$(python3 -c "import json,sys; s=json.load(open('.claude/settings.json')); \
    print(next(h['command'] for e in s['hooks']['PreToolUse'] for h in e['hooks'] if 'harness_trace_hook' in h['command']))")
  CMD=${CMD//\"\$CLAUDE_PROJECT_DIR\"/$PWD}
  echo '{"hook_event_name":"PreToolUse","session_id":"check","tool_name":"Bash","tool_input":{"command":"true"}}' \
    | eval "$CMD" --root "$ROOT" --strict
  test -s "$ROOT/check/tool_calls.jsonl" || { echo "trace hook wrote no record: $CMD" >&2; exit 1; }
  echo "trace hook OK: one record via the wired command line ($CMD)"

# Deposit a harness session's traces (#727): copy its transcript beside the tool-call log
# the hook in .claude/settings.json wrote, and derive the payload-free model-call log and
# summary. SESSION is the harness session id (the transcript path is read from the
# tool-call log); trace-session-from takes a transcript path directly. Format:
# docs/HARNESS_TRACES.md. Everything lands under data/provenance/harness_traces/ (local).
# Deposit a harness session's transcript and derived model-call trace (#727).
[group('analysis')]
trace-session SESSION:
  uv run python scripts/provenance/trace_session.py --session {{SESSION}}

# Deposit a harness session trace directly from a transcript path (#727).
[group('analysis')]
trace-session-from TRANSCRIPT:
  uv run python scripts/provenance/trace_session.py --transcript {{TRANSCRIPT}}

# Fail when tracked prose points a reader into a retracted output directory without a
# caveat (#723). outputs/ is gitignored, so the marker saying a directory was retracted
# never reaches a clone; provenance/retracted_outputs.yaml is the tracked copy of that
# fact and this gate enforces it. Where outputs/ IS present the registry is additionally
# checked against the disk in both directions.
# Fail when tracked prose cites a retracted output directory without a caveat (#723).
[group('analysis')]
check-advertised-outputs *ARGS="":
  uv run python scripts/check_advertised_outputs.py {{ARGS}}

# Fail when the repository's licence statements disagree with each other (#722, #636).
# The licence CHOICE belongs to Berkeley Lab; this only requires that pyproject.toml, the
# LICENSE file, the release-facing prose and every LICENSE file reference say one thing.
# Fail when the repository's licence statements disagree with each other (#722, #636).
[group('analysis')]
check-license-consistency *ARGS="":
  uv run python scripts/check_license_consistency.py {{ARGS}}

# Fail if a tracked markdown file links to a relative target that does not exist. The
# 2026-07-31 document move rewrote link LABELS and left the TARGETS, breaking eight links
# that every other gate passed — nothing here reads rendered markdown. Pre-existing breaks
# are recorded in docs/known_broken_links.txt (issue #107); that list only ever shrinks.
# Anchors are checked by GitHub's rule here, and by the built site's in check-docs (#2325).
# Fail if a tracked markdown file links to a relative target or anchor that does not exist (#107).
[group('analysis')]
check-links *ARGS="":
  uv run python scripts/check_markdown_links.py {{ARGS}}
