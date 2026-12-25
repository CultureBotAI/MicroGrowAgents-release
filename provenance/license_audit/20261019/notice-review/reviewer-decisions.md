# Technical disposition draft for the retained binary candidate

Prepared 2026-10-19 for #1457 while the link-lineage follow-up is under review.
This is a technical decision map, not legal clearance, a licence election or a
replacement component inventory. It uses existing records only; no new downloads,
candidate execution, rebuilds or external contact occurred.

The selected scope is the retained Linux ARM64 and macOS ARM64 candidate, including
its custom variants. The proposal is MGA plus installation instructions, with users
obtaining dependencies and supplying Python/OS. The exact acquisition route for the
custom variants remains to be specified. Ordinary PyPI replacements are not the
selected candidate. Source: `provenance/license_audit/20261019/audit-scope.json` and
`docs/UPSTREAM_BINARY_SOURCE_AUDIT.md` delivery section.

## How to classify the remaining questions

- **Historical reproduction:** missing invocation details, a PGO profile or original
  build context can limit reproduction of a historical build. A missing linker or
  final section map instead limits attribution of the code retained in a binary;
  it does not alone prevent an identical rebuild when the required inputs are known.
  These absences alone do not identify a new component, missing notice or
  incompatibility. They are not reasons to discard verified artifact identity.
- **Incorporation ambiguity:** a missing version, feature choice, generated output,
  patched header or optional-library selection can change the component inventory.
  This needs upstream evidence, a reviewer-approved conservative source scope, or
  a separately approved controlled build. It cannot be closed by relabeling the
  uncertainty as historical only.
- **Notice/distribution disposition:** known source notices, licence alternatives,
  exceptions and delivery conditions still need a reviewed packaging contract.
  More linker evidence does not itself assemble or approve the accompanying material.

These categories overlap. A missing linker map is most useful to resolve a specific
source-selection question; it is not a stand-alone compatibility test. Likewise,
including a conservative notice collection does not prove which sources were used
or settle conditions beyond notice retention.

## Package decisions

Paths below are relative to `provenance/license_audit/20261019/`. The JSON fields
identify the authoritative evidence, including component-specific terms; this table
does not duplicate those inventories. Both profiles are covered unless stated.

| Package | Nature of remaining gap | Concrete next reviewer choice and source locator |
| --- | --- | --- |
| NumPy | Linux retained source/object/archive/link-recipe and candidate-byte relationships are now substantially documented. Final archive extraction and section survival remain attribution limits; external headers and runtime sources remain incorporation questions. macOS has weaker original build-input evidence. | Review a conservative scope covering submitted source/archive inputs and the separately shipped static archives; seek exact system/runtime evidence only where it changes that scope. Keep macOS separate. `incorporation/numpy-{linux,macos}.json`, `link-lineage/numpy/receipt.json`, `debian-headers/index.json`; `SOURCE_BINARY`, `NOTICES`. |
| SciPy | Linux lineage is documented, including objects outside the shared-link input lists. macOS receipt identifies the source and Flang runtime/notice, but the retained log reconfigures an existing build and can reuse objects. Full macOS object ancestry and nested/runtime inclusion remain mixed historical/incorporation gaps. | Preserve existing component notices and full embedded Flang notice. Decide whether conservative source scope is sufficient or exact reused-object evidence is required; if unavailable, an independently approved replacement build would be new evidence. `incorporation/scipy-{linux,macos}.json`, `link-lineage/scipy/receipt.json`; `SOURCE_BINARY`, `NOTICES`. |
| scikit-learn | Linux lineage is documented. The macOS supplement adds verified exact-wheel publisher provenance, matching staging metadata and a fixed OpenMP source-package/runtime-section correlation. These do not establish original compiler/header closure or replace a historical build attestation. | Review the recovered source archive, patch and complete runtime notice; abbreviated registry labels do not capture all source terms. Preserve libsvm/liblinear and runtime notices. `macos-publisher-lineage/README.md` supplements `incorporation/scikit-learn-{linux,macos}.json`; `SOURCE_BINARY`, `NOTICES`. |
| Pillow | Moving dependency-cache contents and nested codec source selection remain substantive incorporation gaps. Linux libXau now has exact declared RPM/source/spec records and bounded ELF-section correspondence; original image consumption and compilation remain unverified. The FriBiDi-shim clarification remains separate from external FriBiDi. | Review `libxau-lineage/README.md` and its complete source notices. The `pillow-build-metadata/` lookups narrow job/build-tool attribution but recover no historical cache. Seek the consumed cache digest/archive, or ask whether the recorded conservative codec scope and notices suffice; a replacement build needs separate approval. `incorporation/pillow.json` retains the broader codec inventory; `PILLOW_CODECS`, `NOTICES`. |
| DuckDB | Exact optional extensions, nested ICU selection, headers and compiler inputs remain incorporation questions. Full component notice aggregation is an independent open task. | Review the #1462 notice packet first, then target unresolved inclusion choices. Keep the PostgreSQL grant, wrapper notice and Bison exception distinct; do not substitute a GCC exception. `incorporation/duckdb.json` fields `selection`, `unresolved`, `bison_exception`; `notice-review/technical-obligation-inventory.md` E8–E11 and `postgresql-origin-resolution.json`; `EXCLUSIONS`, `NOTICES`. |
| Matplotlib | Static source recipes and component identities narrow attribution; original include/configuration closure is incomplete. Concrete notice/acknowledgment questions already exist independently of that limitation. | Review full AGG, version-specific FreeType, Qhull and Tcl material and its placement. Seek exact headers/configuration only for unresolved source exceptions. `incorporation/matplotlib.json` fields `components`, `unresolved`; notice packet E1–E7; `GENERATED_HEADERS`, `NOTICES`. |
| pydantic-core | Missing original PGO profile/action resolution primarily limits historical reproduction. Exact target features, generated/proc-macro output and compiler-library participation can change source scope. | Review a conservative target/generated/compiler component scope with the retained notices; seek original target/cfg/generated outputs if that scope is unacceptable. Preserve compiler-builtins' conjunctive terms and Unicode/per-file exceptions. `incorporation/pydantic-core.json` fields `release_build`, `remaining_evidence_needed`, `notice_findings`; `RUST_FEATURES`, `NOTICES`. |
| rpds-py | Exact target features, generated outputs and compiler-library inclusion remain incorporation questions. Missing invocation details limit historical reproduction; missing link maps limit final-inclusion attribution. | Same scoped source/notice decision as pydantic-core, without assuming its PGO gap applies here. `incorporation/rpds-py.json` fields `graph_resolution`, `remaining_evidence_needed`, `notice_findings`; `RUST_FEATURES`, `NOTICES`. |
| charset-normalizer | Exact mypyc version/runtime bytes are unresolved; the allowed version range and package SBOM do not select a historical embedded runtime. | Seek the build dependency lock or generated C/runtime manifest; otherwise review the conservative runtime notice scope, including PSF-derived portions rather than MIT alone. `incorporation/charset-normalizer.json` fields `components`, `remaining_gaps`; `GENERATED_HEADERS`, `NOTICES`. |
| contourpy | A declared pybind11 version narrows attribution, but historical header hashes and conditional includes remain unverified. | Preserve the pybind11 notice and ask whether matching-release conservative header scope suffices; exact include receipts are the narrower evidence request. `incorporation/contourpy.json` fields `recovered_evidence`, `components`, `remaining_gaps`; `GENERATED_HEADERS`. |
| kiwisolver | Equal published cppy headers narrow the version uncertainty but do not rule out historical local patches; macOS header closure remains separate. | Review cppy's own notice under a stated conservative scope, or seek the original cppy installation/header record. `incorporation/kiwisolver.json` fields `recovered_evidence`, `components`, `remaining_gaps`; `GENERATED_HEADERS`. |
| PyYAML | LibYAML version/recipe attribution exists; original cached archive/object and generated-C bytes do not. | Seek the actual LibYAML input hash; otherwise review the matching-version source/notice scope explicitly as correlated. Preserve LibYAML's notice and the separate Cython generated-output permission evidence. `incorporation/pyyaml.json` fields `components`, `remaining_gaps`; `LIBYAML`, `GENERATED_HEADERS`. |
| HiGHS/highspy | Core/HIPO source evidence does not establish optional extras, actual zlib linkage or exact generated configuration. | Specify optional-extras acquisition in the install contract and obtain CMake cache/configuration if those components matter. Preserve conditional component notices without declaring every optional source linked. `incorporation/highspy.json` fields `selection_findings`, `notice_actions`, `remaining_gaps`; `EXCLUSIONS`, `SCOPE`. |
| RapidFuzz | System-versus-bundled rapidfuzz-cpp/Taskflow and conditional headers remain incorporation ambiguity. Missing generated-source hashes are also historical limits. | Seek header resolution records or use a reviewed conservative header scope. Keep benchmark/source-only licence files separate from binary incorporation claims. `incorporation/rapidfuzz.json` fields `selection_findings`, `source_distribution_only_notices`, `notice_actions`; `EXCLUSIONS`, `GENERATED_HEADERS`. |
| pandas | Vendored source groups and notices are recorded; historical generated files and conditional header selection remain unresolved. | Review the existing nested notice scope rather than the top-level package label alone; request exact generated/header evidence if it can change component selection. `incorporation/pandas.json` fields `source_selection`, `components`, `remaining_gaps`; `SOURCE_BINARY`, `NOTICES`. |
| fonttools | The native Cython marker and declared extension inputs exist; original generated-C hashes and compiler dependencies are missing. This is mainly historical/generated-input uncertainty, plus shared header scope. | Preserve project notice and Cython output-permission evidence. Treat separately shipped fonts by their own identities, not as inferred compiled code. `incorporation/fonttools.json` fields `components`, `remaining_gaps`; `GENERATED_HEADERS`, `NOTICES`. |
| statsmodels | Retained generated C narrows attribution, but actual wheel-generated bytes and NumPy/SciPy declaration/header versions remain unbound. | Review the existing component notices and ask for the original build dependency/header manifest where it changes scope. `incorporation/statsmodels.json` fields `generated_translation_units`, `components`, `remaining_gaps`; `GENERATED_HEADERS`. |
| wrapt | One declared C source and Linux header references make the remaining gap primarily exact historical header/toolchain bytes, with macOS evidence weaker. | Preserve the project notice; use the shared CPython/compiler-header review rather than demand a new package-specific build solely because line tables are incomplete. `incorporation/wrapt.json` fields `source_selection`, `components`, `remaining_gaps`; `SOURCE_BINARY`, `NOTICES`. |

## Recommended review order

1. Resolve `SCOPE`: immutable install manifest, features, and how users obtain the
   custom Requests, macOS SciPy, and Linux NumPy/SciPy/scikit-learn variants. Requests
   is outside this eighteen-native-package table. User downloads do not by themselves
   dispose of combined-software or custom-artifact questions.
2. Resolve concrete `NOTICES` choices from the existing #1462 packet and each ledger.
   Preserve complete source-specific material; do not flatten alternatives, compiler
   exceptions, patent grants or copied-source notices to a package-level label.
3. Prioritize evidence that can change incorporation scope: Pillow's consumed
   cache; DuckDB optional/nested sources; Rust generated/feature selection; mypyc
   and other ranged/system-selected headers. Read the new libXau and macOS OpenMP
   correlations before deciding which residual compiler/input evidence is needed.
4. For the remaining historical limits, ask the reviewer to record which conservative
   source scope is acceptable and which precise evidence is still necessary. A
   controlled build requires separate approval, a fixed input manifest, complete
   include/generated/link evidence, notices and candidate validation. It creates a
   new artifact; it cannot retroactively prove an old binary's exact inputs.

The four Debian records recover exact package/source identities and notices for
recorded include paths. They still do not prove original installed-header equality,
PGP authentication or surviving inline/template code. GCC runtime, Linux syscall,
LLVM and source-file exceptions remain distinct. The Linux link-lineage records
add actual link-recipe relationships; the older package ledgers' broad unresolved
statements must be read with this supplement rather than as evidence that no lineage
was recovered. Neither supplement closes `SOURCE_BINARY` or `REVIEW` automatically.

## Cross-package closure and stopping criteria

Engineering review must keep two shared source scopes explicit. Customer-supplied
Python and operating systems do not remove copied headers, inline code, generated
helpers or compiler-runtime contributions from this binary inspection. Original
CPython headers and macOS SDK inputs still need a coordinated disposition under
`SOURCE_BINARY`; the four Debian records do not establish those inputs for every
wheel. Separately shipped static archives remain artifacts in their own right,
including members not submitted to an extension link. An extension-only link
analysis cannot close their source scope.

The bounded technical packet is ready for disposition once every selected native
artifact has a component record, every unresolved field has an evidence locator
and concrete next action, and verified technical findings are fixed. Continue
passive recovery when a specific untried source or retained location can resolve
one of those fields. Once named retained locations and concrete leads are
exhausted, record that scoped search limit; further broad searching has no
guaranteed recovery outcome. This does not exclude undiscovered backup or cache
copies.

Exact incorporation closure remains distinct: actual source, generated code,
headers, static libraries and runtime contributions need sufficient build or
equivalent upstream evidence. Where that evidence cannot be recovered, a reviewer
may instead dispose of an open requirement under an explicitly conservative
scope. The licensing reviewer must decide grant alternatives,
exceptions, residual uncertainty and delivery obligations. Acceptance of a
conservative scope does not turn unknown historical inputs into verified facts.
Any replacement build is a separately approved new artifact requiring validation.

## Evidence state inspected

All paths below begin `provenance/license_audit/20261019/`:

- `completeness-ledger.json`: `7b274280d488699b76e033a43d98814aacdd16e3f23b9cf07b15f65a4bbd68fb`
- `incorporation-index.json`: `ba443980308f9fb6a7c160881b5dc5a129cc33a9b4d70e93a4f657d51255da9c`
- `link-lineage/index.json`: `36535ffbbc0a225876a515a29a6312d4c560b4a6f7885bcfad39ae6e5818eb45`
- `debian-headers/index.json`: `b61cb6a2456dcb159a85af2c7c7c9b813d1a550552cb86d250af477c3f384b97`
- `notice-review/evidence-bindings.json`: `ae944139e37c33ebc305d77ed24f020a09989bce4f19ab7e30b7f52028c5b700`

No eligibility decision is inferred from this classification, and no scientific
result or selected dependency was changed.
