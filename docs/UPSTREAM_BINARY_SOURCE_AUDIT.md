# Upstream binary/source audit

Technical scope, source-incorporation evidence and remaining work for
[#1457](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1457), assessed
2026-10-19. This is a reconciliation of the retained October 14 publication
dependency candidate and October 15 source review, extended with passive source,
compiler-record and native-symbol inspections. Exhaustive source closure and
closed-source licensing clearance remain pending.

The owner's selected licensing model and newly relayed third-party distribution
conditions are recorded in [Licensing model and decision context](LICENSING_MODEL.md).
That policy includes an unmodified-library condition for the stated GCC exception
allowance; it does not settle the separately recorded Bison or LLVM exceptions.

## Candidate and delivery boundary

The [scope record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/audit-scope.json) identifies
candidate code `8a85667ce82e3a4648c2dc5c525bcfd51d0b5702`. The candidate is separate
from the current development environment. The owner intends to supply MGA and
installation instructions, with customers obtaining dependencies and supplying
Python and the operating system themselves. No bundled interpreter or container
is assumed. On October 19 the owner selected the retained Linux and macOS ARM64
profiles, including their custom builds, for this audit. This does not establish
support for other platforms or finalize a customer installation specification.

User downloads change which artifacts MGA redistributes. They do not, by
themselves, establish compatibility of the combined software or grant an exception
for unrelated code. The retained candidate also uses custom dependency builds:
Requests, SciPy on macOS, and NumPy, SciPy and scikit-learn on Linux. Ordinary PyPI
versions are not interchangeable with those exact candidate artifacts. An
immutable installation specification remains required before release. The
[selected acquisition plan](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/custom-acquisition-plan.md)
uses separate project-hosted, hash-pinned downloads for these five artifacts.
The specific host, URLs, approved accompanying materials and hosted-install
acceptance remain pending; planning approval does not authorize publication.
The [draft acquisition contract](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/custom-acquisition-contract)
binds those exact custom wheels and their metadata to supported profiles. It
refuses installation, leaves publication fields unset and does not replace the
still-required complete manifest of accepted upstream artifacts.
The [upstream acquisition inventory](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/upstream-acquisition-inventory)
adds the candidate's complete locked runtime dependency closure for each selected
profile. It distinguishes retained artifacts and reviewed metadata from proposed
downloads and unresolved archive choices. Its historical-identity limitations
remain explicit; this draft neither selects replacements nor authorizes installation.
No dependency or scientific-result change is made by this audit.

## What the evidence establishes

Fresh results are retained with their original-to-portable hash bindings in the
[retention manifest](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/records/retention.json):

| Check | Observed result | Receipt |
|---|---|---|
| Linux archives | 163/163 hashes match: 15 upstream wheels, 3 custom wheels, 18 package sources, 4 native sources, 123 crate sources | [Linux summary](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/records/upstream-audit-linux-full-v3/summary.json) |
| Linux native inventory | 332/332 previous hashes match; 334 native members detected | [Verification manifest](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/records/upstream-audit-linux-full-v3/verification-manifest.json) |
| macOS native inventory | 332/332 previous hashes match; 17/18 package inventories complete; NumPy has two extra archives | [macOS summary](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/records/mac-native-audit-final/summary.json) |
| Retained Linux publisher attestations | 9 cryptographically verified; 6 unavailable in the prior retrieval record; 3 independently scoped custom builds | [Publisher receipt](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/records/publisher-signature-new-final-v2.json) |

The six unavailable publisher records are not a claim that no attestations exist
today. No publisher-signature coverage is asserted for the macOS wheels by the
Linux verification run.

The previous Linux review records 18 compiled distributions and 332 native-file
entries. Its source inventory covers 18 package archives, four additional native
source components and 123 locked Rust crate versions. Those crate versions are a
conservative lockfile union, including development and other-target dependencies;
they are not a compiler inclusion graph. Representative runtime probes mapped
276 native records. The 56 not mapped by those probes cannot be excluded on that
basis.

Fresh wheel inspection checks every member for native signatures and library,
object or archive suffixes. It preserves the previous inventory and reports
unexpected members. The earlier native inventory omitted NumPy's
`numpy/_core/lib/libnpymath.a` and `numpy/random/lib/libnpyrandom.a` on both
platforms; this is tracked in
[#1458](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1458). Both comparison
runs correctly remain nonzero for that omission, even where every previously
recorded hash matches.

The matching macOS NumPy payload belongs to the `macosx_14_0_arm64` wheel. The
`macosx_11_0_arm64` alternative has different native bytes and additional GNU
runtime libraries. Platform compatibility alone does not establish historical
identity. The checks establish native-payload agreement with a retained installed
inventory, not recovery of an original installer log or proof that every Python
file in the original installation matched the selected wheel.

The omitted NumPy archives have identifiable source targets in the retained
`numpy/_core/meson.build` and `numpy/random/meson.build`. The source records include
NumPy BSD terms and relevant permissive notices for the math and random sources.
Their omission is not evidence of a newly discovered GPL component. Exact object,
generated-header and compiler-input attribution remains part of #1457.

Publisher verification uses the pinned official `pypi-attestations==0.0.30`
verifier against wheel bytes and retained provenance, with an independently
specified expected repository. Matplotlib's source repository and release
publisher repository differ: its
[official release guide](https://matplotlib.org/devdocs/devel/release_guide.html#build-binaries)
documents `matplotlib/matplotlib-release`. That relationship must be recorded
explicitly, not inferred solely from an attestation's own claim. As explained in
the [PyPI verification guide](https://docs.pypi.org/attestations/consuming-attestations/),
verification binds an artifact to its expected publisher. It does not supply a
complete list of inputs incorporated into a build.

## Exceptions are component-specific

The retained Linux profile contains GCC runtime libraries. The
[GCC Runtime Library Exception](https://gcc.gnu.org/onlinedocs/libstdc++/manual/license.html)
permits qualifying combinations with independent modules under other terms,
subject to its conditions. That is not an exception for every dependency.

DuckDB 1.4.3 also contains a generated Bison 2.3 parser skeleton. Its recorded
grant is `GPL-2.0-or-later WITH Bison-exception-2.2`, a separate
[Bison exception](https://spdx.org/licenses/Bison-exception-2.2.html). A description
limited to the GCC exception would omit this component. Notice, source-delivery
and exception requirements must be evaluated for the actual selected components
and delivery model by the designated licensing reviewer. MGA's licence is
unchanged.

## Source-incorporation investigation

The [component records](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/incorporation)
separate observed binary references, recorded build inputs, release-recipe
selection and unresolved historical inputs. A source listed in an archive is
not automatically a source compiled into the wheel. A compiled source is not
automatically code retained by the final linker. The records preserve these
distinctions and source-specific licence expressions for review.

The [component/material matrix](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/component-material-matrix)
joins the existing component records to exact artifact identities and retained
notice/source materials. Coverage of recorded components is separate from proof
that all historically incorporated sources are known. The matrix retains unresolved
bindings and reviewer actions; it does not elect grants or establish that approved
materials accompany an actual release.

The [numerical source-grant supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/numerical-source-notices)
preserves literal source-specific notices and alternatives from retained NumPy,
SciPy and scikit-learn sources. It joins those source identities to the recorded
Linux compile/link roles, retaining the weaker macOS source-correlation boundary.
Its receipt owns the exact selection and missing-text actions. It supplements the
project-level summaries without changing prior evidence, selecting a licence
alternative or claiming complete release-notice coverage.

The [bounded numerical notice associations](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/numerical-notice-associations)
connect specific retained component records to exact whole notices or selected
source excerpts. The packet records its finite scope, profile qualifications and
generated-input relationships. It supplements the original component/material
matrix without changing its recorded coverage or resolving complete component
obligations.

The [Ryu source-notice follow-up](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/ryu-source-notice)
recovers the full upstream Apache text at immutable source revisions whose
selected files match the pinned SciPy sources. SciPy's own pinned bundled-licence
record describes Ryu under Boost. Both facts are retained as source and publisher
evidence; this audit makes no licence election and does not identify a unique
historically consumed Ryu checkout. The original missing-text record is preserved.

| Components | Additional evidence | Remaining limit |
|---|---|---|
| Linux NumPy, SciPy and scikit-learn | Retained compiler databases, Ninja dependency records, source-member hashes and Meson installation maps bind respectively 21, 114 and 69 raw native wheel members to retained build outputs. All repaired native payloads match the final candidate. | System headers outside the retained build root, final static archive selection and some compiler-runtime contributions remain unresolved. Auditwheel changes raw bytes; raw-to-final equality is not asserted. |
| macOS numerical packages | Exact selected wheel identities and retained custom SciPy compiler/build records are assessed separately. NumPy's two additional static archives are retained in the inventory. | Linux build records do not establish macOS incorporation. The original macOS build directories were not present at their recorded paths; this is not a claim that no other copy exists. |
| Pillow | Exact source archives and release recipes identify nested libavif codecs, vendored sources and defined symbols. macOS zlib-ng and Linux's external zlib are distinguished. | The complete historical moving dependency cache, generated configuration and final link records remain unavailable. |
| Pydantic Core and rpds | Native references identify Rust compiler revisions; offline target graph resolution distinguishes libraries, host tools and generators. Compiler-library sources and their individual licence exceptions are retained separately from package lockfiles. | Current recipe resolution does not recover historical generated outputs, macro expansion, PGO data or every linked object. |
| Header and generated-code consumers | Wheel metadata, native version references, source recipes and vendored notices narrow Cython, mypyc, cppy, pybind11 and LibYAML attribution. | Version agreement alone does not prove the exact generated source and header bytes used historically. |
| DuckDB, Matplotlib, HiGHS and RapidFuzz | Release source selection, pinned subprojects and native observations distinguish incorporated components from optional targets and dynamically loaded extras. | Source configuration is conditional evidence; it does not alone prove every historical exclusion. Optional code remains scoped explicitly. |

The corrected NumPy compiler database contains **173 native object outputs and
nine generated-source outputs**, not 182 native objects. The corresponding SciPy
and scikit-learn databases contain 1,153 and 73 native object outputs. These are
build-database counts, not counts of distinct linked objects. Dependency headers
outside the retained `/work` tree were not substituted with files from this Mac.
The recorded Docker image could not be inspected because its daemon endpoint was
unavailable; no engine, container or candidate program was started.

A separate [retained-link feasibility record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/linux-link-feasibility.json)
identifies the explicit Ninja prerequisites for the final shared targets. The
subsequent [Linux link-lineage records](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/link-lineage)
verify supported retained link-command templates and distinguish actual object and
archive arguments from prerequisites and option operands. They join source and
generated-input identities, object bytes, regular/thin archive membership, final
targets and raw/repaired/candidate wheel payloads. The indexed records own the
package counts, including SciPy's compiled objects outside the shared-link input
lists. A compilation database is not the final inclusion list.

The [OpenBLAS supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/openblas-link-lineage)
joins the retained static archive to object bytes and the subset of intact logged
compile-command candidates whose source files match the pinned source archive.
It records explicit whole-archive submission and matching executable sections in
the raw and repaired libraries, while retaining every changed ELF section.
Unresolved command mappings, implicit LLVM runtime inputs and final source-section
survival remain separate limitations. Full selected notices accompany the record.

Link-recipe inputs do not establish which archive members were extracted or which
sections survived. A `find` search, including ignored files, found no retained
response files or link maps in the three inspected build trees. Supported response
contents are derived from the retained rule templates and bindings; they are not
recovered historical response-file bytes. No build command was executed.

The [Debian header records](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/debian-headers)
recover the exact declared Clang, glibc, Linux userspace and libstdc++ development
packages from the official snapshot service. Binary controls, source descriptor
identity and the selected source archive checksums agree. Matched header paths and
source notices narrow the external-input gap. They do not prove the original
installed header bytes or that inline/template code survived linking. Large
original-source archives were not downloaded. A later
[signature supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/debian-signatures)
authenticates all four retained source descriptors against the official Debian
key service, with separate current key-state checks. It preserves the earlier
unsigned-recovery receipts and does not authenticate source payloads, binary
packages or historical installed bytes. Complete byte-level historical
system-input closure remains open.

The [Ubuntu runtime base packet](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/ubuntu-runtime-base-lineage)
recovers the immutable image index recorded by the retained Linux runtime build,
its ARM64 manifest and base layer. The layer's uncompressed digest matches the
first layer in the retained final-image inspection. Its libgcc and libstdc++
members match their in-layer package inventories; full notices and the four
original build/image/package records accompany their hashes. These Ubuntu runtime
packages are distinct from the Debian development headers above. The packet does
not recover the final tested runtime's native bytes or establish that the upstream
GCC source was unmodified. No container or candidate binary was executed.

A [correlated header crosswalk](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/header-crosswalk)
joins the recovered Debian header-package paths to the recorded Linux compilation
and link inputs. It retains literal file-comment evidence and distinguishes direct object
inputs, submitted archive candidates, separately shipped archives and objects
outside the shared-link input lists. Unmarked files and unresolved package
symlinks remain explicit. Observed grant/exception text supports file-specific
review; it does not elect a licence or establish original installed-header
equality, archive extraction or final machine-code survival. The packet's summary
owns the coverage counts. Its offline verifier binds the reviewed extraction
record; repeating source extraction additionally requires the retained recovered
headers. CPython and macOS SDK/header questions remain separate.

A separate [package-symlink supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/header-symlink-targets)
resolves the seven recorded Linux userspace-header links within the same pinned
Debian archive, without following host filesystem links. It preserves the target
bytes and their literal notices. The crosswalk keeps its original unresolved-link
states; this supplementary package correlation does not establish historical
installed bytes or final code survival.

The separate review under [#1468](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1468)
checks duplicate-input handling, literal comment extraction and the offline
binding to independently reviewed source extractions. Failed probes and their
corrected outcomes remain in retained evidence.

Pillow's upstream [PR 10194](https://github.com/python-pillow/Pillow/pull/10194)
clarifies the FriBiDi shim's MIT-CMU licence and explicitly corrects the 12.3.0
SBOM's LGPL label. The audit retains that upstream statement and the exact
release-file evidence. It does not assert byte equality with the later shim:
intervening functional changes exist. This clarification does not change the
terms of an actual GNU FriBiDi library if one is separately incorporated.

All-member scans of the inspected Matplotlib and DuckDB wheels identify notice
aggregation questions under [#1462](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1462)
for the release reviewer. Those observations describe the
contents of the inspected archives; external documentation may supply notices,
and applicable obligations depend on the selected grants and delivery model.
They are not a finding that a permissively licensed component is GPL-covered.

A [technical notice packet](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/notice-review)
records source-specific conditions and a proposed PostgreSQL notice. The parser's
immutable import history identifies the PostgreSQL 10.x family; retrieved mutable
PR metadata identifies a libpg_query commit whose source declarations agree on
10.5. The corresponding upstream COPYRIGHT is retained at its exact hash. Later
imports, final binary selection and the applicable accompanying materials remain
for review. This notice does not replace the wrapper's BSD notice or the Bison
exception, and the packet is not an approved release-notice collection.

A separate [draft notice collection](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/notice-collection)
preserves the bound wheel notices and supplemental source notices as exact bytes.
Its recipe maps each material to the selected artifact and component, retaining
unelected alternatives, platform distinctions and unresolved delivery actions.
The offline verifier checks file integrity and those bindings; optional wheel
inputs are checked against their exact identities. This is a draft for the four
inspected Matplotlib/DuckDB wheels, not an approved or exhaustive release collection.
The selected distribution and licensing-review decisions remain required under #1462.

The [additional package notice draft](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/header-package-notices)
extends this review to the retained header/generated-code consumers. Its authored
selection owns the package scope, complete named wheel notices, source-specific
grants and candidate/build/generator roles. The FontTools entry preserves the
Apache declarations for the selected cu2qu and qu2cu sources and the complete
external notice already present in both wheels. Replay checks exact input and
output identities; it does not recover missing historical generated code or
approve the draft for distribution.

A [further draft notice collection](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/remaining-native-notices)
binds retained Pillow, HiGHS, Pydantic Core and rpds-py wheel notices and supplemental
source texts to their platform and component scopes. It keeps Cargo target, host
build and proc-macro roles distinct, preserves unelected alternatives and records
unavailable historical evidence. The HiGHS pdqsort grant correction is tracked in
[#1471](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1471); binding checks
and their review findings are tracked in
[#1472](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1472). Exact notice
bytes and source correspondence do not establish historical source selection or
approve the collection for a release.

The follow-up review under [#1463](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1463)
separately tests link-argument classification, source-descriptor identity/checksums
and metadata filename containment. Original receipts and failed probes are retained.

The [macOS publisher/runtime supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/macos-publisher-lineage)
binds the exact scikit-learn wheel to verified publisher provenance and matching
staging metadata. Its build recipe names a fixed OpenMP package. The recovered
package, source archive, patch and full notice are tied to byte-level runtime
section comparisons. Publication identity, matching payload sections and a source
recipe remain separate evidence; they are not a historical build attestation.

The [Flang package supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/flang-package-lineage)
recovers the exact cached macOS compiler-runtime package named by the original
acquisition record. Its file-backed runtime sections match the selected SciPy
wheel; whole-file differences remain confined to load-command/signature regions.
The full package and wheel notices match. This later evidence supersedes the
original ledger's unrecovered-package-runtime limitation without rewriting it.
Separately retained LLVM and Z3 formula/notice records concern compiler
dependencies. They do not replace SciPy's recorded Apple Clang C/C++ compiler or
establish Z3 inclusion in the wheel. Exact historical source/object participation,
package signature authentication and final delivery decisions remain unresolved.

The [runtime-source supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/flang-runtime-sources)
retains source-specific comments, complete notices and CMake declarations from
the exact archive named by that package's formula. Its separate static archive
has 88 object members with candidate source-name matches; these do not prove
source-to-object identity or final linker extraction. The
[passive symbol supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/flang-runtime-symbols)
shows matching complete runtime symbols and two complex-division helpers defined
in both shared runtimes, with matching names in a separately retained compiler-rt
archive. That archive is a candidate provider, not a verified historical input.
Full native captures and selected compiler-rt source/grant records preserve the
evidence without treating absent optional-library names as an exclusion proof.
Configured source trees, generated/header inputs and exact shared-runtime
incorporation remain unresolved.

The [bounded helper comparison](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/flang-helper-correspondence)
adds raw byte-span comparisons for the two candidate compiler helpers. Package
and wheel spans match, while both recovered archive spans differ. Padding and
literals remain included; no instruction differences were masked. This leaves
historical provider identity unresolved and does not establish different source
code. The [LLVM signature record](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/llvm-source-signature)
separately authenticates the package-declared source archive against a key in
the official release key set. It establishes archive authenticity within that
record's key-acquisition scope, not consumption by a historical build.

The [Linux libXau supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/libxau-lineage)
recovers the exact declared AlmaLinux binary/source packages, spec, source archive
and complete notices. ELF code/data/build-ID correspondence narrows Pillow's
libXau lineage while preserving the differing dynamic-link metadata. Original
image consumption, compiler execution and RPM signature verification remain
unestablished. The source's name-use restriction must not disappear behind the
short package licence label.

The [Pillow CI metadata supplement](https://github.com/CultureBotAI/MicroGrowAgents/tree/main/provenance/license_audit/20261019/pillow-build-metadata)
distinguishes successful platform build jobs from the aggregate run outcome and
records the pinned build-tool requirement and its image defaults. The current
artifact inventory yielded no cache recovery. Mutable job/tag metadata and
source-recipe defaults do not establish historical consumed inputs.

The separate review under [#1465](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1465)
checks those supplements' receipt, package-identity and redirect bindings. The
complete original notices control the source descriptions where abbreviated
registry labels are insufficient; final grant and delivery decisions remain open.

Separate adversarial review of this continuation found incorrect source-member
hash labelling, generated-source/object conflation, a wrong libsvm notice locator,
native-inventory validation gaps, a missing zlib-ng map entry, unbound derived
string evidence and licence expressions that omitted source-notice distinctions.
Findings and dispositions are tracked in
[#1461](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1461). Corrected
receipts are new artifacts; failed canaries and earlier records remain retained.

## Work still required

The [completeness ledger](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/completeness-ledger.json)
owns the detailed open requirements. The source-incorporation records narrow
these requirements but do not close them collectively. Principal gaps include
exact historical Pillow dependency-cache inputs; generated source/configuration
and selected headers; historical Rust build-script, PGO and final-link outputs;
historical LibYAML input binding; and final build-selection evidence for optional
or unexercised code. A matching-version source archive or package-level licence
cannot settle these questions alone.

Completion requires a per-component source, patch, generated-code, static-link,
licence and obligation ledger tied to the exact artifacts, followed by independent
technical review and the licensing reviewer's disposition. Source-pattern scans,
publisher signatures and passing functional probes are complementary evidence,
not substitutes for that ledger. Missing historical inputs may require upstream
confirmation or a separately approved controlled build; no replacement build is
authorized or represented as complete here.

The planning estimate is **5–10 engineer-days for the fixed Linux profile**, plus
**2–4 engineer-days for macOS**, using the retained material. This estimates
evidence assembly, incorporation and notice review, and independent technical
review. It excludes upstream response delays, unresolved historical recovery,
replacement builds and their validation, additional target profiles, and legal
review turnaround. It is not a guaranteed clearance date. #1457 remains open.

The technical reviewer handoff, `provenance/license_audit/20261019/REVIEW_HANDOFF.md`
(untracked; see `docs/RELEASE_CONTENT_POLICY_AUDIT.md` for how to restore it), maps the reviewed evidence to the remaining historical-input, notice and delivery
decisions for both retained platforms. It preserves the five custom-artifact
identities and does not authorize publication, substitution or licensing changes.

## Rechecking and retention

The dated helpers are under `scripts/adhoc/`:

- `audit_upstream_binary_evidence_20261019.py`: retained Linux archive/member
  identity and complete wheel-native membership comparison.
- `audit_macos_wheel_identity_20261019.py`: macOS native-payload reconciliation
  against exact downloaded or retained wheels; does not install them.
- `verify_publisher_attestations_20261019.py`: expected-publisher and cryptographic
  verification with recorded tool/environment identity.
- `retain_binary_audit_records_20261019.py`: portable JSON copies binding original
  and transformed record hashes; local root paths become explicit placeholders,
  and upstream document text is represented by its verified hash and immutable URL.

Each helper provides `--help`. Supply the retained local evidence root and a new
output path. The old evidence is local prior-session material; a fresh clone
does not contain its full archives. New JSON receipts preserve the inputs and
hashes actually checked. Binary/source archives remain local and are not included
in this PR. No audited package is installed or executed by these checks. No
production database, frozen output or source pin is touched.

Separate adversarial review found fail-closed input/classification defects and a
misleading aggregate count in the new helpers. They were reproduced with failing
tests and fixed under
[#1459](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1459). The original
nonzero inventory outcomes remain preserved. DuckDB, contourpy and publisher
canaries preceded their respective batches; input hashes and output paths were
checked before expanding each run. A retention canary produced only its JSON
copy and hash manifest, with the source unchanged.

The first publisher canary created Sigstore trust metadata under
`~/Library/Caches/sigstore-python` and
`~/Library/Application Support/sigstore-python`. These incidental caches were
left intact; subsequent runs confined trust caches to the owned worktree. They
contain verifier trust metadata, not installed candidate dependencies.

A scoped historical-workspace search was incomplete because this command met a
filesystem denial at `/private/tmp/codex-daemon-501`:

```bash
find /private/tmp -maxdepth 2 -type d -iname '*permissive*' -print
```

That path was not retried or bypassed. Archive verification used the retained
repository-side copies; availability of every old external build directory was
not established. The final portable records were searched with
`rg --no-ignore --hidden`; no user-home absolute paths or credential values were
found. The matched technical strings were a source annotation token and part of
a library member name.
