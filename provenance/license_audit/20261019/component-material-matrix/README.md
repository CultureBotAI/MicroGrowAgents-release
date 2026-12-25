# Draft component and material matrix

This passive evidence join supports issue #1462. The generated
[matrix](packet/MATRIX.md) summarizes the retained native artifact profiles;
[matrix.json](packet/matrix.json) indexes bounded plain JSON shards containing exact
artifact, component, material, source-pointer and pending-decision records. It does not approve a licence route,
establish complete incorporation, or provide an approved release notice package.

The input inventory is pinned to source revision
`53e949fab8d3cfb22021cf3d1bd489c7d00f900b`.
[input-bindings.json](input-bindings.json) binds complete retained source and notice
records. The completeness ledger is bound at its `/requirements` field; its original
whole-file identity is also recorded. Later unrelated `followup_records` additions
are allowed, while changing those requirements fails verification. Historical source
packets remain unchanged.

The generator enumerates the schema-specific component roots of the incorporation
ledgers, including Rust target, host, compiler and per-file source records. It refuses
unhandled component inventories and checks the complete package/profile inventory.
Every component retains its complete source-record hash and exact JSON pointer.
Short scalar summaries do not replace nested terms or source-selection conditions.
Native-member records retain original identity qualifications, including explicit
unverified flags.

Two associations remain distinct: equal retained bytes within an artifact's
investigation scope, and an exact source selector already declared by a notice recipe.
Neither establishes licence applicability or final binary incorporation. Broad
source context and unresolved associations remain visible. Existing notice collections
are verified with their collector before joining; supplementary source/header/comment
materials are labeled as context rather than silently promoted to full notices.

Bison's parser-skeleton exception, the GCC Runtime Library Exception and the LLVM
exception have separate pending review records bound to retained texts. Compiler,
CPython, SDK, generator and static-source selection limits remain in scope even when
the customer supplies Python and the operating system. Native artifact coverage is
not complete Python-distribution coverage: the custom Requests wheel has an explicit
out-of-native-scope row linked to the acquisition contract.

The owner selected separate project-hosted hash-pinned downloads. Hosting details,
publisher authentication, approved material placement, source/change summaries, any
source-delivery obligations, FreeType acknowledgment, Qhull modification/source
availability conditions and release authorization remain pending. This matrix is not
installable and does not supersede those decisions.

## Reproduce or verify

Run from an owned checkout with its ordinary development environment. No retained
candidate package is imported, installed, executed or rebuilt. All inputs are tracked
records; the operation performs no network retrieval and does not reopen wheels.
Choose new output directories: the builder refuses existing destinations and writes
only inside owned `tmp/` or this new packet directory.

```bash
UV_CACHE_DIR="$PWD/tmp/uv-cache" UV_NO_SYNC=1 MPLCONFIGDIR="$PWD/tmp/matplotlib" uv run --no-sync python \
  scripts/adhoc/build_component_material_matrix_20261019.py build \
  --bindings provenance/license_audit/20261019/component-material-matrix/input-bindings.json \
  --package wrapt --output tmp/component-matrix-canary

find tmp/component-matrix-canary -type f -print

UV_CACHE_DIR="$PWD/tmp/uv-cache" UV_NO_SYNC=1 MPLCONFIGDIR="$PWD/tmp/matplotlib" uv run --no-sync python \
  scripts/adhoc/build_component_material_matrix_20261019.py build \
  --bindings provenance/license_audit/20261019/component-material-matrix/input-bindings.json \
  --output tmp/component-matrix-full

UV_CACHE_DIR="$PWD/tmp/uv-cache" UV_NO_SYNC=1 MPLCONFIGDIR="$PWD/tmp/matplotlib" uv run --no-sync python \
  scripts/adhoc/build_component_material_matrix_20261019.py verify \
  --bindings provenance/license_audit/20261019/component-material-matrix/input-bindings.json \
  --output provenance/license_audit/20261019/component-material-matrix/packet
```

The canary validates the complete input inventory before selecting one package.
Its global exception and delivery-review context is not a wrapt-specific assertion.
Full verification derives the packet again from the independently pinned input
inventory and compares every output byte and the complete output-file inventory.
The index binds each shard's path, bytes, hash and row count, plus the hash of the
reconstructed logical matrix. Every JSON file remains below the repository's text
scan limit. The helper's `read_packet_matrix` function reconstructs the logical
matrix and rejects missing, repeated, truncated or altered shards.
Changing the packet and its self-receipt together cannot substitute new evidence.
The receipt binds the generator, inputs and generated outputs; the tests separately
pin the reviewed receipt. The input-capture command is retained for provenance, but
adopting a changed source inventory requires a new reviewed binding and helper pin.
