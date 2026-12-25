# Passive Flang runtime symbol observations

This #1457 supplement inspects the exact retained package and wheel runtime members
already bound by the [package-lineage packet](../flang-package-lineage/README.md).
It also inspects one archive from the separately pinned LLVM compiler bottle.
No candidate code was installed, imported, executed or rebuilt. The
[receipt](receipt.json) binds input hashes, invoked inspection tools and their reported
versions, full native-output hashes, compressed stream hashes and parsed observations.

## Observations and their scope

| Artifact | Observation | Limit |
| --- | --- | --- |
| Selected SciPy runtime and pre-repair Flang package runtime | Complete ARM64 `nm -m` output matches byte-for-byte. Both define `___divdc3` and `___divsc3` in text sections. | Matching symbols supplement the separately recorded matching file-backed sections; they do not recover historical source or linker inputs. |
| Separate Flang static runtime archive | The same two names are undefined references in `complex-powi.cpp.o`. | Its 88 object correlations do not exhaust the shared runtime's inputs. The archive is not asserted to be shipped or linked by SciPy. |
| LLVM 23.1.3_1 compiler bottle | `lib/clang/23/lib/darwin/libclang_rt.osx.a` contains ARM64 `divdc3.c.o` and `divsc3.c.o` defining those names. The extracted whole archive SHA256 is `7e86c7c2ae79f123e7eb640cb57d9ad094d06ebd5dbd68d96b1c791c06847f95`. | This identifies a retained candidate provider, not proof that this archive supplied the shared runtime's functions. No function-byte or source-to-object comparison is claimed. |

The two shared runtimes record load dependencies on `libc++.1.dylib` and
`libSystem.B.dylib`. `nm` attributes their backtrace imports and several other
compiler helper imports to `libSystem`. The load identity of the runtime itself is
recorded separately from dependencies. Decimal conversion names are defined in
the shared runtime and occur in the separately inspected static archive; the
[source packet](../flang-runtime-sources/README.md) retains related declared inputs.
Symbol names alone do not establish exact consumed source bytes.

The saved load-command outputs do not name a quadmath library. Searches of the
complete saved symbol records for `quadmath` and `FortranFloat128Math` produce no
matches. These are bounded observations, not exclusions of statically incorporated,
inlined, hidden or renamed source. Candidate compiler-rt source files and their
full grant text are retained in the source packet, without claiming provider identity
or making a licence election. The original Apple Clang attribution for SciPy's C/C++
build is unchanged and does not identify the compiler used to build the Flang bottle.

## Reproduce and verify

The helper is
[`inspect_flang_runtime_symbols_20261019.py`](../../../../scripts/adhoc/inspect_flang_runtime_symbols_20261019.py).
Use the owned ordinary development environment. It requires native `nm` and `otool`
already available at their fixed system paths and refuses mismatched input hashes.
Those paths can be macOS tool dispatchers; their identical executable hashes do not
mean `nm` and `otool` are the same tool. Reported versions identify this later
inspection, not historical compilation.

Run a new one-runtime canary first:

```bash
uv run --no-sync python -m scripts.adhoc.inspect_flang_runtime_symbols_20261019 \
  --package-dylib /path/to/retained/package/libflang_rt.runtime.dylib \
  --output tmp/flang-symbol-new-canary --canary
```

After inspecting its outputs, run the complete passive inspection into new paths:

```bash
uv run --no-sync python -m scripts.adhoc.inspect_flang_runtime_symbols_20261019 \
  --package-dylib /path/to/retained/package/libflang_rt.runtime.dylib \
  --wheel-dylib /path/to/retained/wheel/libflang_rt.runtime.dylib \
  --static-archive /path/to/retained/package/libflang_rt.runtime.a \
  --llvm-bottle /path/to/retained/llvm-bottle.tar.gz \
  --output tmp/flang-symbol-new-full --packet tmp/flang-symbol-new-packet
```

The retained final canary is `tmp/flang-symbol-canary-v4`; the complete run is
`tmp/flang-symbol-full-v3`. Input hashes matched before and after inspection. The
native tools read exact copies under `selected/` within the owned output directory,
so portable command arguments and archive headings contain relative paths only.
Complete raw streams remain in that local directory. Portable `.gz` streams are
deterministic, reversible compression of the exact output bytes, with no text
normalization. The expanded streams were also checked for local user paths.
Selected binary members remain local and are not in this packet.

Offline verification reparses these reviewed streams without original binaries:

```bash
uv run --no-sync python -m scripts.adhoc.inspect_flang_runtime_symbols_20261019 \
  --verify-packet provenance/license_audit/20261019/flang-runtime-symbols \
  --reviewed-receipt-sha 3f62633b5f8e0f76ea70c01460b69f5a51d61ac3736f293037662230e495d7f2
```

This checks the independently reviewed receipt, compressed and expanded bytes,
exact file set and observations. `README.md` is its hand-maintained exception.
It does not rerun native tools or rehash original inputs. The focused tests cover
member/definition/import distinctions, malformed output, changed input identity,
missing or altered captures and altered derived observations:

```bash
uv run pytest -q tests/test_flang_runtime_symbols.py
```

Historical provider identity, full source/object participation and applicable delivery
obligations remain open under #1457/#1462. This packet makes no eligibility conclusion.
