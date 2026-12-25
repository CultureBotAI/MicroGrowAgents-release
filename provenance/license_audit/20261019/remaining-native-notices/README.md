# Draft notices for the remaining native package groups

This proposed collection covers the retained Linux AArch64 and macOS ARM64
CPython 3.13 wheels for Pillow 12.3.0, highspy 1.15.1, pydantic-core 2.41.5 and
rpds-py 0.30.0. It supplements the [earlier notice draft](../notice-collection/README.md)
under [#1462](https://github.com/CultureBotAI/MicroGrowAgents/issues/1462).
It does not complete the [incorporation audit](../completeness-ledger.json), elect
licence alternatives, approve a delivery model or establish legal eligibility.

[selection.json](selection.json) owns the reviewed scope and exact ledger
locators. [recipe.json](recipe.json) binds those selections to source archives,
whole notice files and exact output bytes. [build-receipt.json](build-receipt.json)
records input/helper hashes and unchanged-input checks. The original wheel
notices remain separate for each wheel, even when their bytes match. All full
texts retain their original bytes. Source trees, wheels and build environments
are local audit inputs and are not copied into this draft payload.

## Boundaries retained for review

| Group | Scope and unresolved conditions |
| --- | --- |
| Pillow and nested libraries | Preserve its full wheel aggregation and source notices. FreeType FTL/GPL and Linux zstd BSD/GPL alternatives remain unelected. HarfBuzz MIT-Modern-Variant and its distinct per-file MIT text, X11 name-use restrictions, JPEG API versus wrapper terms, codec patent grants and source-change conditions remain separate. Nested archive tool/test notices are source references; their presence does not prove incorporation. |
| Pillow platform differences | macOS bundles zlib-ng while Linux libz remains external; Linux FreeType has BZ2 evidence while macOS uses its OS library; Linux zstd is not attributed to macOS. The [Linux libXau supplement](../libxau-lineage/README.md) supplies the recovered 1.0.9 RPM/source correspondence, separate from macOS 1.0.12. Neither section matching nor notice retrieval reconstructs historical execution. |
| HiGHS | Preserve full root and `THIRD_PARTY_NOTICES.md` wheel files, the separate pdqsort Zlib grant and source-specific MIT/BSD/Apache notices. [#1471](https://github.com/CultureBotAI/MicroGrowAgents/issues/1471) corrects the pdqsort component summary. HIPO engine code and optional shared extras are distinct targets; AMD/METIS/RCM notices remain conditional. Pybind11's exact historical version and actual conditional zlib payload remain unresolved. The complete Apache standard text is separately identified reference material for the METIS grant, not evidence of backtrace incorporation into HiGHS. |
| Rust application dependencies | Retain exact selected Cargo-source notices with target-library, host build and proc-macro roles preserved. Unselected lockfile entries are explicitly excluded. Host-only code is not automatically shipped runtime, but generated target material remains a separate attribution question. The reconstructed source graph does not recover original expanded code, PyO3 configurations or PGO inputs. |
| Rust compiler/runtime | Preserve the distinct compiler revisions, all recorded alternatives, full compiler-builtins conjunction and LLVM exception, Unicode table exception, stdarch/SIMD/backtrace and additional runtime-crate terms. A compiler-library lock relationship is weaker than a positive native source reference; neither establishes exact surviving functions. The Unicode-3.0 standard text is supplied from an independently pinned notice as source-policy reference, without claiming the compiler consumed that crate. The unavailable original compiler library notice aggregation remains a review limitation. |

The complete grant texts control these summaries. Do not replace a source-specific
condition with a package's general BSD, MIT or Apache label. Notice collection
does not settle exact header/generated-source selection, archive member extraction,
linker dead-section survival, external runtimes, SDK terms or final distribution
obligations. No candidate binary was executed, installed or rebuilt; no new
source was downloaded and no scientific inputs or results changed.

Explicit selection exclusions include Pillow test/documentation notices, the
zero-byte upstream zstd build notice and Cargo entries absent from both selected
target graphs. These do not become runtime absence claims. Full nonempty source
alternatives and the original wheel aggregations remain available in the draft.

## Offline verification and passive replay

Verify the committed payload and recipe without reopening the raw sources:

```bash
uv run python scripts/adhoc/assemble_notice_collection_1462.py verify \
  --recipe provenance/license_audit/20261019/remaining-native-notices/recipe.json \
  --output provenance/license_audit/20261019/remaining-native-notices/payload
```

The focused test also checks current ledger/selection/helper bindings. This is
recorded-byte verification, not acquisition replay or independent reconstruction
of a historical build. Original material extraction can be replayed from the
retained local inputs into a new destination:

```bash
uv run python scripts/adhoc/build_remaining_native_notices_20261019.py \
  --selection provenance/license_audit/20261019/remaining-native-notices/selection.json \
  --repo-root . --evidence-root /path/to/retained-audit-repository \
  --output tmp/remaining-native-notice-replay
```

Use `--package highspy` for the canary through the same path. The adapter rejects
existing destinations, changed input hashes, missing required notices, platform
relabeling, unknown locators and promotion of a host Cargo source to target code.
It derives Cargo role/target bindings from the archive's ledger identity rather
than relying solely on authored labels. Missing local sources are not downloaded.

The selection-authoring helpers are
`scripts/adhoc/draft_rust_notice_selection_20261019.py` and
`scripts/adhoc/prepare_remaining_notice_selection_20261019.py`. They preserve
reviewed package-specific scope; re-running them is not permission to change
that scope or silently adopt changed upstream records. Release reviewers still
need to decide the actual delivery contract, notice placement, applicable
source-change/attribution conditions and sufficiency of remaining evidence.
