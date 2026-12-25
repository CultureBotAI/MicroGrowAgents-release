# Correlated Linux header crosswalk

This packet extends the retained source-incorporation investigation under
[#1457](https://github.com/CultureBotAI/MicroGrowAgents/issues/1457). It joins the
four previously recovered Debian development-package header inventories to the
retained Linux ARM64 NumPy, SciPy and scikit-learn compilation and link records.
It makes no change to candidate artifacts or scientific results.

The [summary](summary.json) owns the coverage counts. The
[integrity index](index.json) binds the compressed crosswalk, its expanded bytes,
the inspected input records and every literal notice excerpt. Original input
files were rehashed after reading. The source records are the existing
[Debian header recovery](../debian-headers/README.md),
[compilation ledgers](../incorporation-index.json) and
[Linux link-lineage records](../link-lineage/README.md).

## Evidence layers

`crosswalk.json.gz` contains these separate layers:

- `headers`: each recovered historical path, declared package consumers,
  recovered member hash, whole-member locator, literal notice-block byte ranges
  and hashes, and exact references to compiled objects or generated outputs.
- `objects`: one record per compiled object, including objects outside final
  shared-link input lists. Header references do not duplicate these records.
  `link_roles` distinguishes direct object inputs, members of submitted archives
  whose linker extraction remains unverified, and separately shipped archives.
  Objects with no header from this recovered scope remain in the table with an
  explicit status.
- `wheel_bindings`: the existing retained target/raw-wheel and
  raw/repaired/candidate relationships. A shared library and a shipped static
  archive remain different artifacts.
- `debian_packages`: exact package/source identities and references to the
  retained package-wide notices; those notices are not silently assigned as
  a file's licence.

`notices/` contains unmodified comment-block bytes. Multiple notice-bearing
comments in a header are preserved, alongside leading comments. Copies with
identical bytes share a digest-named file; each original location remains
recorded separately. SPDX expressions are recorded as written. Other marker
fields identify observed text for review and do not elect a licence or assert a
complete interpretation. Licence-like text inside quoted C strings is excluded.
Comment scanning does not evaluate preprocessor conditions or macro expansion.

Unmarked files and unresolved package symlinks retain explicit unresolved states.
They do not inherit a top-level package licence. Referenced grant texts,
exceptions, multiple notices and file-specific conditions still require review.

## Limits

The recovered header bytes belong to the exact Debian package versions already
recorded in the recovery receipts. They are correlated with historical include
paths; they are **not** recovered original installed-header bytes. Historical
header equality, archive extraction and final machine-code survival remain
unverified. A dependency record is not evidence that every header byte became
machine code. This packet does not fill the separate CPython-header, other
external-input or macOS SDK/header gaps, and does not verify the source-package
PGP signatures that the recovery records leave unresolved.

No licence election, redistribution decision or legal clearance is made here.
The scope is the four recovered Debian package inventories, rather than all
headers used by the selected software. Full package sources and binary archives
remain in retained local evidence, outside this tracked packet.

## Reproduction

The [producer](../../../../scripts/adhoc/build_header_crosswalk_20261019.py) uses
only retained files and the standard library. Its
[tests](../../../../tests/test_header_crosswalk.py) check exact path joins,
missing and duplicate coverage, distinct link roles, generated-only references,
literal notice preservation, string/comment separation and compact references.

From an owned checkout with its development environment prepared:

```bash
uv run --no-sync python scripts/adhoc/build_header_crosswalk_20261019.py \
  --worktree . \
  --recovered-root /path/to/retained/link-lineage-tmp/debian-header-records-v2 \
  --output tmp/header-crosswalk-replay
```

The recovered root contains the unchanged recovery receipts and
`matched-headers/` copies named in `input-bindings.json`; its current retention
location is under the repository's ignored
`tmp/handoffs/codex-upstream-binary-source-20261019/link-lineage-tmp/` directory.
Outputs must be new. Use `--package numpy` for the canary before the complete
three-package pass. No candidate binary is imported, installed, rebuilt or run.

The [offline verifier](../../../../scripts/adhoc/verify_header_crosswalk_20261019.py)
and its [packet tests](../../../../tests/test_header_crosswalk_packet.py) need only
committed evidence. They check the exact payload set, file sizes and hashes,
producer fingerprint, expanded crosswalk hash, coverage totals, every
header-to-object join and the source/link/wheel bindings. `README.md` is the
explicit human-maintained exception to the generated payload inventory.

```bash
uv run --no-sync python scripts/adhoc/verify_header_crosswalk_20261019.py \
  --worktree . \
  --packet provenance/license_audit/20261019/header-crosswalk
```

The verifier separately pins the reviewed extraction records: recovered whole
header identities, excerpt positions, literal hashes and observed markers. This
prevents a self-consistent replacement notice from becoming a new grant under
the same header identity. It rechecks that reviewed derivation; only the
producer replay with recovered headers can repeat the actual extraction.
The reported input-rehash count remains the recorded producer result, not a
claim that the offline verifier reopened those original files. A changed
extraction fingerprint requires renewed source-byte review before updating its
pin; the fingerprint-printing option alone performs no validation or approval.
