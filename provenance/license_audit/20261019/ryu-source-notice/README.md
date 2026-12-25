# Ryu source and licence-text correspondence

This source-only supplement to #1462 recovers the full upstream Apache text
referenced by SciPy's retained Ryu headers. It preserves the original numerical
notice packet, both upstream alternatives and the selected binary identities.
It does not elect a licence, approve distribution or establish a historical build.

## Exact recovered relationship

The retained `scipy-1.16.3.tar.gz` has SHA256
`01e87659402762f43bd2fee13370553a17ada367d42e7487800bf2916535aecb`.
Its twelve files under
`scipy/io/_fast_matrix_market/fast_matrix_market/dependencies/ryu/ryu/`
are byte-identical to the corresponding files at each of these immutable commits:

| Source | Commit | Meaning |
| --- | --- | --- |
| SciPy import | `7e96eff33bb864a6413ea1475b3b1cb486e652b5` | The retained files match the original SciPy import. |
| fast_matrix_market import | `363264229a5552a81139981dd3e28282ae5265cb` | The same source files and full upstream licence texts coexist in this import. |
| Ryu comparison | `75d5a85440ed356ad7b23e9e6002d71f62a6255c` | A byte-identical comparison revision selected as the upstream tip preceding the fast_matrix_market import; not a recovered consumed checkout. |

The full `LICENSE-Apache2` at both upstream comparison commits is byte-identical,
SHA256 `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4`.
The exact upstream filename ends in `Apache2`, although the source headers refer
to `LICENSE-Apache`. Neither filename is present in the scoped Ryu directory of
the pinned SciPy archive; the helper checks that inventory directly.

Primary immutable locations:

- [fast_matrix_market import](https://github.com/alugowski/fast_matrix_market/commit/363264229a5552a81139981dd3e28282ae5265cb)
- [Its full Apache text](https://raw.githubusercontent.com/alugowski/fast_matrix_market/363264229a5552a81139981dd3e28282ae5265cb/dependencies/ryu/LICENSE-Apache2)
- [Ryu comparison's full Apache text](https://raw.githubusercontent.com/ulfjack/ryu/75d5a85440ed356ad7b23e9e6002d71f62a6255c/LICENSE-Apache2)
- [SciPy import](https://github.com/scipy/scipy/commit/7e96eff33bb864a6413ea1475b3b1cb486e652b5)

SciPy's pinned `LICENSES_bundled.txt` still describes Ryu as `BSL-1.0` and points
to `LICENSE-Boost`; its full file is retained under `materials/` with SHA256
`191e182f2187a6818ffe02264d1efd4a4c8f527432c8f13099aea0022f8b1696`.
The Boost text in the SciPy archive matches the import's text. This is recorded
publisher/import evidence, consistent with
[SciPy's integration description](https://github.com/scipy/scipy/pull/18631),
which identifies use under Boost. It is not a licence election by this audit.

## Evidence and limits

`acquisition.json` binds exact immutable URLs, retrieval time, byte counts and
SHA256 values. `receipt.json` binds the producer, source comparisons, sanitized
commit metadata and every retained material. Raw API responses remain in local
scratch; personal API metadata is not copied into this packet. TLS retrieval and
hashes are not signature verification. The whole SciPy archive was rechecked
after inspection and remained unchanged.

Matching source bytes can exist in many upstream commits. These comparisons do
not prove which Ryu revision was originally copied, whether additional sources
were consumed, or which source sections survived in a particular binary. The
existing numerical lineage supplies the separate binary/source-role evidence.
The full Apache text is now source-bound reference material; applicable terms,
notice placement and release approval remain for the designated reviewer.

## Reproduce

Run from the repository root in an ordinary development environment, using a
retained copy of the pinned archive and new output directories. No candidate
library is imported, executed, installed or rebuilt.

```bash
uv run --no-sync python scripts/adhoc/recover_ryu_source_notice_20261019.py \
  --scipy-archive /path/to/scipy-1.16.3.tar.gz \
  --output tmp/ryu-new-canary --canary
uv run --no-sync python scripts/adhoc/recover_ryu_source_notice_20261019.py \
  --scipy-archive /path/to/scipy-1.16.3.tar.gz \
  --output tmp/ryu-new-full
uv run pytest -q tests/test_ryu_source_notice.py
```

The first command compares `ryu.h` through the same path used by the full
twelve-file batch. Offline replay additionally accepts `--replay-acquisition`
pointing to the original raw run and `--acquisition-sha256` specifying its
independently checked receipt hash. For the retained full run that hash is
`4abe7fa37dea4ba540afd20f79212d134b05bcea2f7358a3c00be2c22be58b69`.
Offline replay preserves the original acquisition time; it performs no network
request. The committed regression pins the reviewed packet and checks every
material and comparison binding without requiring private raw artifacts.
