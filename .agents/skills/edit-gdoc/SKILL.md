---
name: edit-gdoc
description: Apply programmatic edits to a Google Doc via the Docs API with a built-in workaround for the LBNL Workspace replaceAllText block. Supports service-account or OAuth2 auth, dry-run preview, self-reverting probe, automatic text backup, JSON edit-plan format covering find/replace and end-of-doc insertion.
arguments:
  - name: document_id
    description: Google Doc ID (from the URL after /document/d/). Required.
    required: true
  - name: credentials
    description: Path to credentials.json (service-account JSON or OAuth2 installed-app JSON). Defaults to the culturebot SA at ~/Documents/VIMSS/ontology/KG-Hub/KG-Microbe/CultureBotHT/CultureBotHT/credentials/service_account.json
    required: false
  - name: edits
    description: Path to a JSON edit plan. Required unless --probe is used.
    required: false
  - name: dry_run
    description: Print what would be sent without mutating the doc.
    required: false
  - name: probe
    description: Run a self-reverting round-trip edit to verify read+write access and exit.
    required: false
  - name: strategy
    description: replace_all execution path. auto (default) tries replaceAllText then falls back to delete+insert when occurrences_changed < expected. delete-insert is the LBNL-safe path that bypasses replaceAllText entirely.
    required: false
  - name: backup_dir
    description: Directory to write pre-edit text backup. Default proposals/<proj>/gdoc_backups.
    required: false
  - name: report
    description: Path to write a JSON report of applied edits.
    required: false
allowed-tools: Bash, Read, Write
---

# Edit Google Doc

## Purpose

Apply programmatic edits to a Google Doc owned anywhere in Drive — including LBNL-Workspace-owned docs where `replaceAllText` is silently blocked. The script auto-detects the block and falls back to `deleteContentRange` + `insertText`, so it just works.

Adapted from `repo-research-writer/.claude/skills/rrwrite-edit-gdoc`. The underlying logic is identical; this skill is the proposal-wizard-tuned entry point.

## When to use

- Reviewer/PI feedback or a critique pass has been turned into a list of find/replace edits (e.g. forbidden-term fixes, title rename, terminology standardization, paragraph inserts).
- You want to apply those edits to a Google Doc that lives in Drive — not to a local `.md` or `.docx` checkout.
- The doc is owned by an LBNL account (`*@lbl.gov`) — the script's `--strategy auto` (default) handles the LBNL block automatically.

Do **not** use this for whole-paragraph replacements where Paperpile/citation footnotes sit *inside* the paragraph — both `replaceAllText` and `deleteContentRange` delete the entire run, dropping link objects. For those, fall back to manual paste.

## What it does

1. **Authenticates** via the Docs API. Auto-detects service-account vs OAuth2 from the `type` field of the credentials file. OAuth2 caches tokens to `token.json`. Default scope: `https://www.googleapis.com/auth/documents`.
2. **`--probe`** inserts a unique sentinel via `insertText`, re-fetches to confirm, then tries `replaceAllText` to clean it up. If that fails (LBNL block), falls back to `deleteContentRange`. Reports `[probe] sentinel cleaned: True` on success. Pure round-trip; doc is unchanged after success.
3. **Pre-edit backup** (skipped on `--dry-run` or `--no-backup`): saves doc body text to `{backup_dir}/gdoc_{doc_id_prefix}_{timestamp}.txt`.
4. **`--dry-run`**: prints expected per-edit match counts, names the strategy that would be used, exits without mutating.
5. **Apply**: pass 1 sends `replaceAllText` for all `replace_all` edits in one `batchUpdate`. For each edit where `occurrencesChanged < expected` (the LBNL silent-block signature), pass 2 retries via `deleteContentRange` + `insertText` (sorted reverse-position so indices stay valid). Reports `strategy_used` per edit.

## Edit-plan JSON schema

```json
{
  "edits": [
    {
      "type": "replace_all",
      "find": "exact text to find (case-sensitive when match_case=true)",
      "replace": "replacement text",
      "match_case": true,
      "description": "human-readable note shown in the report"
    },
    {
      "type": "insert_at_end",
      "text": "\nNew paragraph appended at end of body.\n",
      "description": "..."
    }
  ]
}
```

Only `replace_all` and `insert_at_end` are supported. Both survive Google Docs' positional index recomputation cleanly. Range-based insertions/deletions at caller-specified indices are not exposed because the indices shift after each preceding mutation in the same batch.

## Credentials

**Service account (preferred, non-interactive):**
- Default: `~/Documents/VIMSS/ontology/KG-Hub/KG-Microbe/CultureBotHT/CultureBotHT/credentials/service_account.json` — the project's downloader service account (its address is the `client_email` in that file).
- The target Google Doc must be shared with the SA's `client_email` as **Editor**.
- For LBNL-owned docs, edit attribution in revision history will read as the SA email — this is generally fine; comments / collaborators still see who triggered the run via the script's report.

**OAuth2 (interactive, single-user):**
- Pass `--credentials path/to/oauth-client.json --token path/to/token.json`.
- First run opens a browser; token cached locally.
- See [[reference-lbnl-workspace-sa-write-block]] for why OAuth2 via gcloud ADC is blocked by Google for the `documents` scope.

## Standard invocation order

```bash
# 1. Verify access (no doc changes)
python3 scripts/edit_gdoc.py \
  --document-id <DOC_ID> \
  --probe

# 2. Preview edits
python3 scripts/edit_gdoc.py \
  --document-id <DOC_ID> \
  --edits proposals/<proj>/edit_plan.json \
  --dry-run

# 3. Apply (auto fallback enabled by default)
python3 scripts/edit_gdoc.py \
  --document-id <DOC_ID> \
  --edits proposals/<proj>/edit_plan.json \
  --backup-dir proposals/<proj>/gdoc_backups \
  --report proposals/<proj>/edit_report.json

# 3b. Force the LBNL-safe path (skips the wasted replaceAllText attempt)
python3 scripts/edit_gdoc.py \
  --document-id <DOC_ID> \
  --edits proposals/<proj>/edit_plan.json \
  --strategy delete-insert
```

If `--credentials` is omitted the script uses the default culturebot SA path. Override with `--credentials path/to/other.json`.

## Risk tiers (which edits are safe via API)

| Edit type | API-safe? | Notes |
|-----------|-----------|-------|
| Title rename (unique title string find/replace) | ✅ | No links inside |
| Terminology find/replace ("X" → "Y") | ✅ | Tiny spans; links survive |
| Single-sentence rewrite, no citations in span | ✅ | Use `replace_all` with enough context to be unique |
| Anchor + extend (insert paragraph after a unique sentence) | ✅ | The Round-1/Round-2 pattern used for BER CMM: `replace anchor → anchor + new sentence` |
| Paragraph rewrite with citations inside | ❌ | Both `replaceAllText` and `deleteContentRange` drop link objects. Manual paste only. |
| Reorder / move sections | ❌ | Not expressible as find/replace |
| Insert citation markers at specific positions | ❌ | Needs link-aware insertion at a specific index |

## LBNL-Workspace block specifics

The project's service account can `documents.get`, `insertText`, and `deleteContentRange` on LBNL-owned Gdocs but **cannot** `replaceAllText` (returns 500 INTERNAL, deterministically). See [[reference-lbnl-workspace-sa-write-block]] for full diagnostic notes.

The `auto` strategy handles this transparently — pass 1's `replaceAllText` returns `occurrencesChanged: 0` for each blocked edit, pass 2 retries those via delete+insert. The probe reports the same pattern: `sentinel inserted: True` then `replaceAllText removed 0 occurrence(s)` then `delete-insert removed 1 occurrence(s)`.

For LBNL docs, prefer `--strategy delete-insert` to skip the wasted pass-1 round-trip.

## Non-obvious behaviors

- **Multi-occurrence finds.** `replace_all` replaces *every* match in the doc. The `--dry-run` output shows the expected count per edit. Include surrounding context in `find` until the count is what you want.
- **`occurrences_changed: 0` is not always an error.** Could mean already-applied. Check the backup file.
- **`endIndex` invariant.** The probe verifies the doc's `endIndex` returns to its starting value after sentinel cleanup. A drift of 0 confirms clean round-trip.
- **Backup is plain text only.** No styling, no links. For a true structural backup, use Drive's "Make a copy" via UI.
- **No edit ordering across non-`replace_all` mutations.** `insert_at_end` indices resolve against the pre-batch doc state, so only one `insert_at_end` per plan is reliable. Chain multiple plans if you need more.
- **Delete-insert is reverse-sorted by position** within a batch so earlier-position edits' indices don't shift. This is handled inside the script.

## Output

- Stdout: backup path, per-edit results with `strategy_used` (`replace-all` / `delete-insert` / `insert`).
- Optional `--report report.json`: list of `{index, type, description, expected, occurrences_changed, occurrences_changed_fallback, strategy_used}`.
- Backup `.txt` file in `--backup-dir`.

## Related scripts / skills

- `scripts/edit_google_doc.py` — older, section-aware edit script. Predates the LBNL fallback. Use `edit_gdoc.py` (this skill) instead.
- `scripts/fetch_drive_file.py` — fetches a Gdoc as plain text (works for any doc shared with the SA, including read-only).
- `scripts/apply_v2_gdoc_edits*.py` — BER-CMM-specific batch scripts that generate Apps Script `.gs` files. Superseded by this skill for any future LBNL-owned-doc edits.
- `repo-research-writer/.claude/skills/rrwrite-edit-gdoc` — the original skill this was adapted from; identical logic, research-writer-tuned defaults.

## Example: BER CMM round-3 edit plan format

```json
{
  "edits": [
    {
      "type": "replace_all",
      "find": "MicroGrowAgents",
      "replace": "MGA",
      "match_case": true,
      "description": "Standardize abbreviation"
    },
    {
      "type": "replace_all",
      "find": "we will deploy in MGA multiple closed-loop optimization",
      "replace": "we will deploy in MGA multiple closed-loop optimization and a Thompson-sampling acquisition policy over a deep-ensemble surrogate",
      "match_case": true,
      "description": "Append acquisition function detail to BO-IED paragraph"
    }
  ]
}
```
