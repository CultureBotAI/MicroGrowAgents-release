# Flang runtime source and static-archive evidence

This #1457 supplement examines the exact LLVM 23.1.3 source archive declared by
the retained Flang bottle. It preserves source-specific evidence for review; it
does not establish the source bytes consumed by the historical compiler or
complete the binary-incorporation or licensing assessment.

## Bindings and scope

[receipt.json](receipt.json) binds the source archive, bottle, unchanged original
SciPy macOS ledger, producer, selection and every retained material. The archive
SHA256 matches the bottle formula's literal declaration. Both input archives and
the original ledger were rehashed after inspection. No candidate or upstream code
was executed, imported, installed or rebuilt.

[source-inventory.json](source-inventory.json) inventories the selected Flang
runtime source and headers, Decimal implementation and headers, Common headers,
the C interoperability header, build declarations, optional quadmath sources,
and the narrowly selected compiler-rt candidate files. Each record gives the
whole source-member hash, literal includes, keyword locators and any initial
comment block. These comments and keyword hits are navigation evidence, not a
complete determination of each file's applicable terms.

The full source `LICENSE.TXT` files for Flang-RT, Flang, LLVM and compiler-rt are
retained under `selected-source-materials/`, together with the selected CMake
files. The bottle's full notice and formula are retained separately. The
compiler-rt candidate source files and their selected internal headers are also
retained in full. Their literal SPDX headers identify
`Apache-2.0 WITH LLVM-exception`; this does not assign that grant to unexamined
third-party or system material. The LLVM notice itself preserves the separate
terms applicable to third-party components. No licence alternative is elected.

## Source declarations and archive membership

[cmake-source-declarations.json](cmake-source-declarations.json) preserves the
separate `supported_sources`, `host_sources` and `gpu_sources` lists, with source
locators and literal hashes. The complete runtime CMake file retains the branch
that selects those lists, optional `FortranFloat128MathILib` inputs and the
`Backtrace_LIBRARY` link declaration. These are source declarations; this packet
does not evaluate CMake or infer the historical configured options.

The quadmath directory is conditional source evidence. Its CMake file describes
alternative external-math routes and a separate static library on non-Windows
platforms. Merely retaining these sources does not establish that libquadmath,
GPU code or another optional provider was present in the macOS candidate.

[static-archive-members.json](static-archive-members.json) inventories the exact
bottle's `libflang_rt.runtime.a`: 88 ARM64 object members and one symbol-table
entry. Ordinals and name occurrences are preserved, including duplicate names
when present. The parser hashes each payload's actual bytes; it does not turn
archive membership into evidence of linker extraction.

[source-name-correlations.json](source-name-correlations.json) records every
matching basename and the corresponding literal CMake sets. All 88 object names
have candidate source paths in this selected source scope. Ambiguous matches are
retained. These are filename correlations, not verified source-to-object
relationships or evidence that all such code survives in the shipped shared
runtime.

The separately recorded native-symbol investigation motivated preserving
`compiler-rt/lib/builtins/divdc3.c`, `divsc3.c` and their selected internal headers.
These remain correlated source candidates. A helper symbol's name does not by
itself identify the original compiler archive, source version or implementation.
The static-archive inventory must not be treated as a complete list of the
shared runtime's inputs.

## What remains unverified

The original configured source tree, generated headers, compiler header inputs,
complete compilation commands and final link map remain unverified. Conditional
system headers and C/C++ library headers may contribute code; an independently
provided operating system or compiler does not establish their absence from a
binary. This source inspection does not change SciPy's separately recorded
Apple-Clang C/C++ compiler attribution or equate it with the Flang dependency.

Full notice files and literal source excerpts are evidence for review. This
packet is not an approved delivery notice bundle or legal clearance, and it does
not assert exhaustive incorporation closure.

## Replay

Use the ordinary project development environment. Supply the original pinned
archives and a new output directory:

```bash
uv run --no-sync python scripts/adhoc/inspect_flang_runtime_sources_20261019.py \
  --source /path/to/llvm-project-23.1.3.src.tar.xz \
  --bottle /path/to/flang--23.1.3.arm64_tahoe.bottle.1.tar.gz \
  --output tmp/flang-source-replay \
  --packet tmp/flang-source-portable-replay
```

Run once with `--canary`, a separate new output and no `--packet` first. The
canary uses the same exact-hash source-selection path for the complete runtime
notice. The focused test checks the committed receipt pin and all retained
material bytes offline; it does not claim to reread absent source archives.
