# Retained Linux OpenBLAS source and link evidence

This passive supplement to #1457 covers the OpenBLAS library in the retained
Linux ARM64 NumPy 2.2.6+mgallvm1 and SciPy 1.16.3+mga.flang1 candidates. It records
source, object, archive and wheel identities without running a candidate, building
source or changing scientific artifacts. It is evidence for review, not a release
approval or a complete source-incorporation conclusion.

## Recorded correspondence

| Evidence | Observation | Boundary |
| --- | --- | --- |
| Source archive | OpenBLAS commit `993fad6aebbce34a97d3f8c34d6d79d35b64cc48`, declared tag `v0.3.30`; SHA256 `568fc199ac74379e2cc359d2e20c6e6fbcb61f9b2c20fae0897217acdc6f2947` | Hash-bound source declaration; not a signed record of historical reads |
| Intermediate static archive | All 6,951 members match retained object names and SHA256 values | Member ordinal is preserved; identical candidates would remain ambiguous |
| Retained objects | 7,079 objects inspected, all ELF64 ARM64 relocatable files | This inventory is broader than the selected archive |
| Compile records | 5,105 intact command candidates parsed; 4,987 selected members have a unique record candidate, 1,964 have none resolved | Concurrent make-directory messages are not used to assign a working directory; interleaved diagnostics are not reconstructed |
| Resolved source files | 4,781 unique retained files match their exact pinned archive members | Output-token/path correspondence is a candidate attribution, not independent historical execution proof |
| Shared-library link | The recorded `flang-new-19` command submits the archive between `--whole-archive` and `--no-whole-archive` | Submission does not establish survival of every input section |
| Raw and installed library | Both SHA256 `0fc22ba4359864fa1e96a39f2303dde4fd1775e72087a31afb6f00d30869728d` | Exact whole-file correspondence within the retained evidence |
| Repaired and candidate wheels | Bundled library SHA256 `4628ef16365eaabb60f8ecfeed659b2ef853c7958a299fa63f0d7a74af8f48ef` in both packages and both stages | Complete wheel hashes and member paths are in the record |
| Raw-to-wheel ELF sections | Executable sections are byte-identical; `.dynamic`, `.dynstr`, `.dynsym` and `.symtab` differ | Every section is inventoried; no instruction masking or whole-file equality is claimed |

The build declaration selects LLVM 19 tools, ARMV8, threads enabled and OpenMP
disabled. The observed shared command names `-lm` and `-lpthread`. Its implicit
driver inputs remain unresolved. In particular, the generated configuration and
a separate link-test command mention FortranRuntime/FortranDecimal; that test
command must not be substituted for the actual shared-library invocation.

## Grants and remaining limits

Eight full source notice files are retained under `notices/`: OpenBLAS,
GotoBLAS, LAPACK, LAPACKE, reference BLAS, ReLAPACK and the two test directories.
The test-directory notices are explicitly test-only evidence. The compressed
record also retains complete lexical comment blocks containing legal markers
from the resolved source files, with whole-file hashes and byte locations.
These are literal source evidence, not a complete language parse or a licence
election. Missing command attribution, per-file exceptions, compiler-supplied
runtime code, original external headers and final section survival remain open.

Every observed input was hashed again after inspection. `input_bytes_unchanged`
is that recorded producer check. Offline packet verification checks the retained
record, its cross-references, exact notice bytes and reviewed extraction digest;
it does not reopen the original source tree or re-establish historical identity.
The trusted digest is a reviewed evidence pin, not a signature or an independent
derivation from a whole-file hash.

## Reproduction

From the repository root, set `OPENBLAS_RETAINED` to the retained
`tmp/license-linux-20261014` directory. Use new output paths:

```bash
uv run python scripts/adhoc/inspect_openblas_link_lineage_20261019.py \
  --retained-root "$OPENBLAS_RETAINED" --output tmp/openblas-canary --member saxpy.o
uv run python scripts/adhoc/inspect_openblas_link_lineage_20261019.py \
  --retained-root "$OPENBLAS_RETAINED" --output tmp/openblas-full
uv run python scripts/adhoc/inspect_openblas_link_lineage_20261019.py \
  --retain-result tmp/openblas-full --output tmp/openblas-portable
uv run python scripts/adhoc/inspect_openblas_link_lineage_20261019.py \
  --verify-packet provenance/license_audit/20261019/openblas-link-lineage
uv run pytest -q tests/test_openblas_link_lineage.py
```

The first two commands read only pinned retained artifacts and require them to
be available locally. The final two operate on the committed packet alone.
The index binds deterministic compressed and expanded JSON, eight full notices,
the producer and reused parser fingerprints. `README.md` is the sole explicitly
unindexed explanatory file. Source command paths beginning `/work/` describe
the recorded container; no local user paths are included.
