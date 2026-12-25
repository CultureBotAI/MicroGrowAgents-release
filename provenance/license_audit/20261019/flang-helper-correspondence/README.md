# Bounded Flang compiler-helper comparison

Issue #1457; passive inspection dated 2026-10-19. This packet compares exactly
`___divdc3` and `___divsc3` in the retained macOS ARM64 Flang package runtime,
its redistributed SciPy wheel runtime, and two members of the retained LLVM
compiler-builtins archive. No candidate binary was executed, imported, rebuilt
or installed. This is an additional inspection, not historical build evidence.

| Symbol | LLVM archive span (bytes) | Package span (bytes) | Wheel span (bytes) | Raw comparison |
| --- | ---: | ---: | ---: | --- |
| `___divdc3` | 1,400 | 1,412 | 1,412 | Archive differs; package and wheel identical |
| `___divsc3` | 1,344 | 1,360 | 1,360 | Archive differs; package and wheel identical |

The exact input hashes, architecture table, duplicate-preserving archive member
inventory, span boundaries and hashes, every differing byte position and every
differing four-byte word are in [comparison.json](comparison.json). Neither
archive span has a recorded relocation. Differences were preserved without
masking instructions or stripping padding. This is not an equivalence proof.
Different spans do not establish different source code: compilation,
optimization and linking can produce different implementations from the same
source. Matching spans likewise would not identify the original source release,
compiler or historical provider.

The universal archive contains five architectures. The comparison selects the
unique CPU ARM64, subtype ALL slice, keeping ARM64e separate. Each requested
archive member is uniquely identified by its full name, ordinal, occurrence,
size and hash. In these objects the target is the sole named callable symbol
in its text section; the full section bounds the inspected span. In each dylib
the target is an entry in `LC_FUNCTION_STARTS`, and the next recorded start
bounds its span. These are symbol/function spans, not a guarantee that every
byte is an instruction: alignment padding or literals remain included.

The producer fails on ambiguous architecture/member/symbol selection or
unbounded sections/functions. It rehashes all three complete inputs before and
after inspection. The original binaries and extracted spans stay in retained
local evidence; this packet contains comparison records only. The matched
package and wheel spans corroborate their implementation correspondence.
The historical provider of these helpers remains unresolved. No licence
alternative is elected and no redistribution or legal clearance is asserted.

## Reproduction and integrity

From an ordinary development environment, with the retained input directory
available, use a new output path for each run. `INPUT_DIR` refers to
`tmp/handoffs/codex-upstream-binary-source-20261019/flang-runtime-sources-tmp/flang-symbol-full-v3/selected`
in the evidence checkout. It contains the exact three filenames and hashes
listed in the comparison record. The producer accepts no substituted inputs.

```bash
uv run python scripts/adhoc/compare_flang_helper_functions_20261019.py \
  --input-dir "$INPUT_DIR" --output-dir tmp/helper-canary \
  --symbol ___divdc3
uv run python scripts/adhoc/compare_flang_helper_functions_20261019.py \
  --input-dir "$INPUT_DIR" --output-dir tmp/helper-full
uv run python scripts/adhoc/compare_flang_helper_functions_20261019.py \
  --verify-packet provenance/license_audit/20261019/flang-helper-correspondence
```

The final offline command checks the exact packet file set, producer/parser
fingerprints, serialized comparison hash, and a pinned digest of the reviewed
comparison records. It does **not** reopen the original binaries or independently
re-extract their spans. `inputs_unchanged_after_read` records the original
producer's before/after check. `README.md` is the sole intentionally unindexed
file. Full passive replay against the original pinned binaries is a separate
verification step. Tests also reject an altered conclusion even if the packet
index is changed to match the altered JSON.

Local evidence preserves the initial canary and full run, the final canary
`tmp/helper-divdc3-final-canary-v2`, and final full run `tmp/helper-full-final`.
These names identify this inspection's scratch records, not release artifacts.
