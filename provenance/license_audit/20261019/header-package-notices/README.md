# Draft notices for nine retained native packages

This proposed collection binds accompanying materials to the selected Linux
AArch64 and macOS ARM64 CPython 3.13 wheels for charset-normalizer 3.4.4,
contourpy 1.3.3, fonttools 4.61.1, kiwisolver 1.4.9, pandas 2.3.3, PyYAML 6.0.3,
RapidFuzz 3.14.3, statsmodels 0.14.6 and wrapt 2.0.1. [recipe.json](recipe.json)
records each exact wheel and selected source/member identity. This is a draft for
[#1462](https://github.com/CultureBotAI/MicroGrowAgents/issues/1462), within the
incomplete [source-incorporation audit](../completeness-ledger.json).

[selection.json](selection.json) owns the authored scope, source selections,
applicability and unresolved reviewer actions. The adapter derives wheel
identities from the existing incorporation ledgers, checks retained source/wheel
hashes, and uses the unchanged notice collector to generate the recipe and
[payload receipt](payload/receipt.json). [build-receipt.json](build-receipt.json)
binds the adapter, reused helper code, source inputs and observed unchanged
identities from the generation run.

Approval remains pending, the delivery route is undecided, and no licence route
or eligibility conclusion is selected. Candidate wheels, scientific data and
prior audit materials are unchanged. These draft notices have not been uploaded
or approved as release packaging.

## Preserved scope and limits

Original wheel notices remain separate for every wheel, even when their bytes
match another platform's. The scan recognizes explicit licence/copying/copyright/
notice filenames, including `COPYRIGHTS.txt`; this is not exhaustive discovery of
every obligation embedded anywhere in a wheel. Supplemental source material does
not replace the original notices. Exact original bytes, line endings and text
are preserved. Each excerpt binds both its full source member and selected bytes.

| Material | Boundary retained for review |
| --- | --- |
| charset-normalizer and candidate mypyc runtime | Preserve the project MIT notice and the full candidate mypy 1.18.2 MIT/PSF/historical terms. The separate pythoncapi header excerpt records its 0BSD declaration. Mypy 1.18.2 remains a version candidate; emitted runtime and generated inputs are not recovered by collecting its notice. The header declaration is source evidence, not an approved complete delivery notice. |
| contourpy and pybind11 | Both wheel build configurations identify pybind11 3.0.0. Preserve separate BSD notices; the recovered release headers remain correlated with unverified historical consumed bytes. |
| fonttools | Preserve project MIT and the entire external notice, including OFL, Adobe AGL/AGLFN BSD and Apache text. Selected cu2qu and qu2cu source headers explicitly declare Apache-2.0; their exact header excerpts accompany the full grant. Their generated C/C++ identity remains unresolved. Notice presence does not establish incorporation of every test font or data component. See [#1469](https://github.com/CultureBotAI/MicroGrowAgents/issues/1469). |
| kiwisolver and cppy | Keep separate BSD notices. Cppy 1.3.0 and 1.3.1 remain candidates even though recorded headers and notices match; matching published copies do not prove the historical installation or rule out local patches. |
| pandas | Preserve its complete wheel aggregation and selected NumPy datetime, UltraJSON/MODP/Tcl, klib, musl and PSF source notices. Full compound notices remain intact. Musl-derived character macros do not establish incorporation of every component described by the full musl notice. |
| PyYAML and LibYAML | Preserve both distinct MIT notices. LibYAML 0.2.5 and the recovered source commit are correlated with recipe/version evidence; the consumed cache, patches and object binding remain unresolved. |
| RapidFuzz, rapidfuzz-cpp and Taskflow | Keep all three distinct notices. The vendored versions do not prove system-versus-vendored header selection. Taskflow's complete notice includes the Illinois/NCSA section for the build-only CheckAtomic script; that section does not assert emitted runtime code. |
| statsmodels | Keep the BSD notice and all discovered original wheel notices. Retained generated source and native Cython markers do not establish historical header/generated-byte identity. SciPy runtime BLAS interfaces are not proof of static BLAS-source incorporation into this wheel. |
| wrapt | Preserve BSD-2-Clause terms. External Python/compiler/SDK headers have separate terms and historical-byte gaps. |
| Cython 3.1.3, 3.1.4 and 3.2.2 | Keep the complete output-permission statement and companion Apache text separately. The permission concerns Cython snippets; it does not assign Apache terms to an entire extension or license third-party project inputs. Native ABI markers do not recover the exact original generated code. |

The complete source grant texts control these summaries. Copyright attribution,
no-endorsement restrictions, applicable PSF change summaries, Tcl modification
scope, Apache notices/changes and other source-specific conditions still require
review against the actual delivery contract. No blanket package-level label
replaces them. Original build records, generated source/header selection and
source-to-binary limits remain in the incorporation ledgers; notice collection
does not close them.

## Offline verification and replay

Verify the committed draft bytes and recorded recipe bindings:

```bash
uv run python scripts/adhoc/assemble_notice_collection_1462.py verify \
  --recipe provenance/license_audit/20261019/header-package-notices/recipe.json \
  --output provenance/license_audit/20261019/header-package-notices/payload
```

This does not reopen all source archives or recover a historical build. Add
`--artifact ARTIFACT_ID=PATH` to recheck individual retained wheel identities.
The focused packet test also checks all eighteen identities against the current
incorporation ledgers and binds the generation receipt to its current inputs and
helpers. These integrity checks are not legal approval or independent proof that
the original upstream compiler consumed every described source byte.

Recreate from the existing retained input layout into a new destination:

```bash
uv run python scripts/adhoc/build_header_package_notices_20261019.py \
  --selection provenance/license_audit/20261019/header-package-notices/selection.json \
  --repo-root . --evidence-root /path/to/retained-audit-repository \
  --output tmp/header-package-notice-replay
```

Use `--package wrapt` for a one-package canary through the same path. The adapter
refuses an existing destination, mismatched input hashes, missing/duplicate
platform coverage and unbound or improperly classified source materials. It
rechecks observed input hashes after reading and assembly. Archive acquisition
is not replayed and missing local inputs are not downloaded. The retained source
trees and wheel binaries are local audit inputs, not included in this payload.

The release reviewer must still approve the exact delivery profile, accompanying
material placement, applicable source-specific conditions and sufficiency of
correlated or candidate evidence. No missing historical field is invented or
backdated by this collection.
