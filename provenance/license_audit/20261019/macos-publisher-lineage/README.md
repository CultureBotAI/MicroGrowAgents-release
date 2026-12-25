# macOS scikit-learn publisher and OpenMP source lineage

This #1457 supplement concerns the retained `scikit_learn-1.8.0-cp313-cp313-macosx_12_0_arm64.whl`
with SHA256 `edec98c5e7c128328124a029bceb09eda2d526997780fef8d65e9a69eead963e`.
It narrows the earlier unidentified-runtime entry in the
[macOS incorporation ledger](../incorporation/scikit-learn-macos.json).
The earlier ledger is preserved as a checkpoint; this supplement supplies subsequent evidence.

## Verified records and limits

| Link | Evidence | Scope |
|---|---|---|
| Retained wheel to publisher | Official `pypi-attestations==0.0.30` verification succeeds for the exact wheel and independently selected source repository. | Publication provenance, not a complete build attestation. |
| Publisher to source workflow | Certificate/run metadata identifies commit `646da0f072a8afef6a980aa427a710311e67eb9d` and publication run `20090307137`. | The workflow fetches already-built wheels from staging. |
| Staging to retained artifact | Staging registry reports the same wheel SHA256 and size; upload occurred during the successful matching upload job. | Current registry identity matches; a signed historical job-output digest was not recovered. |
| Source workflow to platform build | Wheel-builder run `20070376948` and ARM64 CPython 3.13 job `57570488968` succeeded at the same commit. | The job artifact API currently returns zero artifacts; this is a recorded response, not a universal absence claim. |
| Build recipe to OpenMP package | The script pins `llvm-openmp-11.1.0-hf3c4609_1.tar.bz2` for `osx-arm64`. | Recovered package matches registry MD5 and size; its older registry entry has no SHA256. |
| Package runtime to wheel runtime | All 13 file-backed Mach-O sections match, including offsets, flags, lengths and hashes. No bytes differ outside headers/load commands and signature ranges. | Whole-file hashes differ. Changed command types are dylib identity, segment and code-signature metadata. No original repair invocation is asserted. |
| Package to source and patch | Embedded rendered recipe pins the OpenMP 11.1.0 archive and `darwin_arm64.patch`; downloaded source matches that pin. | Declared source/build dependencies, not an independent source-to-object or linker-selection attestation. |

The recovered package SHA256 is
`29763e493e46801c416f2e75f20e9183719bde3b727d8983b1917a480b4076fe`.
The source archive SHA256 is
`d187483b75b39acb3ff8ea1b7d98524d95322e3cb148842957e9b0fbb866052e`.
The package runtime is `e737d21d…`; the wheel runtime remains `7fe04d06…`.
Neither candidate binaries nor scientific outputs were executed, installed, rebuilt or modified.

## Source terms and retained evidence

The exact [OpenMP source notice](notices/openmp-11.1.0-LICENSE.txt) is byte-identical
to the package notice. It includes Apache-2.0 with LLVM exception, historical NCSA/MIT
terms and the Intel patent grant. Runtime and ITT source-file examples explicitly use
`Apache-2.0 WITH LLVM-exception`; the historical alternatives are not assumed to cover
every later source file. The package registry's `NCSA` label is incomplete as a
source-specific description. The wheel contains a generic LLVM notice; its complete
[COPYING file](notices/scikit-learn-wheel-COPYING.txt) is retained separately.
The exact [feedstock notice](notices/openmp-feedstock-LICENSE.txt),
[declared patch](source-records/darwin_arm64.patch) and
[build template](source-records/build-llvm-openmp.sh) are preserved unchanged.
These support release-notice aggregation under #1462 and do not provide blanket
closed-source release clearance.

[summary.json](summary.json) distinguishes verified identities, correlated historical
lineage and unresolved execution details. [runtime-comparison.json](runtime-comparison.json)
records all sections and load commands; [source-receipt.json](source-receipt.json)
records source-member hashes and runtime-file license declarations.
[index.json](index.json) binds ten generated evidence files; this explanatory README
is maintained separately. Full workflow/API bodies, archives and verifier logs remain
under the owned worktree's `tmp/macos-publisher-lineage/`, bound by original URL and hash.
Primary source notices are included, while account-bearing API fields and local
absolute paths are omitted from the portable summary.

The [recovery helper](../../../../scripts/adhoc/recover_macos_sklearn_publisher_20261019.py)
performs passive retrieval and comparison; the
[retainer](../../../../scripts/adhoc/retain_macos_publisher_lineage_20261019.py)
rechecks exact artifacts, certificate claims, source/patch/notice bindings and derived
comparisons before writing a new packet. #1465 records the adversarial substitution
and derived-record findings and their regression checks.

Exact historical compiler invocation, SDK/header incorporation, source selection and
linker-dead-section survival remain unproven. The complete upstream binary audit
therefore remains open under #1457.
