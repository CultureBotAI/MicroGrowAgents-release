# Proposed notice collection for four inspected wheels

This draft prepares accompanying materials for the two retained Matplotlib 3.10.8
wheels and two DuckDB 1.4.3 wheels, covering Linux aarch64 and macOS arm64 CPython
3.13. [recipe.json](recipe.json) owns their exact identities, source/member hashes,
selected notice bytes and component mappings. The four-wheel scope comes from the
[technical evidence bindings](../notice-review/evidence-bindings.json); it is not
an exhaustive collection for either package or the eighteen-native-package
candidate.

[selection.json](selection.json) is the authored input for scope, applicability
and unresolved reviewer choices. The source-inventory helper combines it with
verified archive/member observations to generate the recipe; change the selection
and regenerate rather than independently editing both copies. The generated
[payload receipt](payload/receipt.json) binds the recipe to the proposed files.

Approval is pending, the delivery route is undecided, and incorporation remains
incomplete. No licence alternative is elected by this collection. The older
Matplotlib component record's FTL route is a proposed audit route, not a final
distributor election. The existing candidate, its original wheels and scientific
artifacts are unchanged. These local materials have not been published, uploaded
or approved as release packaging.

## What is preserved

The recipe retains existing notice files from each exact wheel and adds the
source-backed material identified by [the technical obligation
inventory](../notice-review/technical-obligation-inventory.md). Wheel material is
kept per artifact even when two notice files have equal bytes. It is not replaced
by the supplemental source collection.

| Material | Scope and boundary |
| --- | --- |
| Matplotlib and existing font/data notices | Preserve the wheel materials and project grant; unchanged collection does not establish that every third-party obligation was already satisfied. |
| AGG 2.4 and copied Tcl/Tk header notice | Preserve the retained version's complete grant and disclaimer. A different AGG release's licence or a separately obtained Tcl/Tk runtime is not substituted. |
| FreeType 2.6.1 | Retain FTL, the GPLv2 text and the version's choice/exception notice together, plus identified BDF, PCF, gzip and other source-specific material. File exceptions are not replaced by the top-level alternatives. The GPL text's presence does not elect the GPL route. |
| FreeType and Qhull modification references | Retain Matplotlib's source-selection/overlay references. These identify upstream packaging changes; they do not invent an MGA patch history or supply an approved modification statement. |
| Qhull 8.0.2 | Preserve the complete source notice, including modification and source-availability conditions, without reducing it to an existing marker in the wheel licence. |
| libpg_query, PostgreSQL-origin material and Bison skeleton | Keep the wrapper notice, separately recovered PostgreSQL grant, and generated parser's grant/exception distinct. The full GPLv2 text accompanies the Bison version-2-or-later grant; the skeleton's special exception remains with its original header. A GCC exception is not substituted. |
| jemalloc | Associate this supplemental notice with the Linux DuckDB wheel only. Its source presence does not establish macOS incorporation; the macOS release recipe excludes it. |
| ICU combined notice | Preserve the entire combined file, including nested data/software terms. Conservative notice retention does not establish that every named ICU component was compiled or determine which nested conditions apply. |

The full original bytes control these descriptions. Whole-file material is copied
unchanged; an explicitly selected line range retains the original bytes and line
endings. No spelling, encoding, copyright, contact text or licence language is
normalized. A line excerpt records both the complete source-member hash and the
selected-byte hash. Source archives and wheel binaries remain local audit inputs;
the proposed collection contains their selected notices and references.

## Decisions still required

The designated reviewer must determine:

1. The actual delivery contract: user downloads, any redistributed or mirrored
   wheel, and the custom-variant acquisition route. This draft does not settle
   compatibility merely because customers obtain dependencies themselves.
2. Applicable licence alternatives, source-specific exceptions, acknowledgments,
   source delivery and modification statements, and where approved materials must
   accompany the selected artifacts.
3. Whether this supplemental material and existing publisher documentation satisfy
   the chosen contract. Exact historical header/generated-source selection,
   optional components, later PostgreSQL-origin changes and full ICU selection
   remain within [the completeness ledger](../completeness-ledger.json).
4. The final notice/obligation matrix and packaging checks for the complete
   selected candidate. Customer-supplied Python/OS does not remove incorporated
   headers, generated helpers or runtime code from that review.

The component `applicability` and `open_actions` fields retain these qualifications
next to the concrete materials. Successful assembly proves that the proposed
bytes match the recipe; verification does not approve a licence election, prove
exhaustive incorporation, or establish legal sufficiency. The parent source audit
remains [#1457](https://github.com/CultureBotAI/MicroGrowAgents/issues/1457), and
notice/delivery disposition remains
[#1462](https://github.com/CultureBotAI/MicroGrowAgents/issues/1462).

## Rechecking and replay

Check the committed payload against its recipe:

```bash
uv run python scripts/adhoc/assemble_notice_collection_1462.py verify \
  --recipe provenance/license_audit/20261019/notice-collection/recipe.json \
  --output provenance/license_audit/20261019/notice-collection/payload
```

This checks the proposed notice bytes and recorded bindings. To recheck a selected
wheel too, add `--artifact ARTIFACT_ID=PATH` for each local wheel. It does not
download missing audit inputs or assert that historical compilation is reproduced.

To assemble again, use the same helper's `assemble` subcommand with `--recipe`, a
new `--output` directory, and one `--input SOURCE_ID=PATH` for every source ID in
the recipe. Source entries include the four wheels, the four source archives and
the retained PostgreSQL COPYRIGHT file. Each supplied file must match its recorded
hash; each archive member and selected output has its own binding. Existing
destinations are refused. The original binary/source archives are retained local
audit evidence and are not included in this repository's proposed payload.
