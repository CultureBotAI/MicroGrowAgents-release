# Bounded numerical notice associations

This additive #1462 supplement connects exact retained source records to notice
materials. It preserves the original incorporation ledgers, notice packets,
component/material matrix and scientific artifacts. It does not elect a licence,
approve release accompaniment, or resolve complete component obligations.

The [associations](packet/associations.json) bind each component pointer, profile,
retained candidate-wheel identity, source archive/member identity and material
selection. Only the two full Highway notice files are newly retained. Five existing
materials are referenced by exact path and hash, with their original receipts.

| Association kind | Bound scope and limit |
|---|---|
| NumPy Highway | Both profiles; the two complete source members `LICENSE` and `LICENSE-BSD3`. Linux compile/header references and macOS matching-release source candidates remain distinct. |
| SciPy Qhull | Both profiles; SciPy's complete `COPYING.txt` matches the retained Qhull source notice exactly. Equal notice bytes do not transfer Matplotlib applicability, modification evidence or source-version identity. |
| NumPy Sun/msun | Linux only; exact private-header input and its complete leading-comment excerpt, with separate source and excerpt hashes. |
| NumPy quickselect | Linux only; exact `selection.cpp` input and predecessor-attribution excerpt. This is not a public-domain grant for the complete modified file. |
| NumPy complex math | Linux only; exact retained generated C input, unique direct generation edge, source-template hash and FreeBSD notice excerpt. This does not regenerate the C source or prove final section survival. |
| scikit-learn MurmurHash3 | Linux only; exact source input and author-declared public-domain excerpt, without a jurisdictional conclusion. |

The six kinds yield eight profile-qualified rows. Every row remains partial:
source-path membership, a source notice or a matching excerpt cannot resolve all
sources and obligations in a broader component. Original direct compilation,
header, generated-input, submitted-archive and separately shipped archive roles
remain visible. An archive candidate is not an asserted extracted member.
Matching-release macOS source is not original compiler-input proof.

The [receipt](packet/receipt.json) binds the new packet bytes and producer.
Source replay rehashes the three local archives, independently pinned prior
records, exact selected source members and referenced existing materials.
It performs no network acquisition and executes no candidate package or build.
The complete old ledgers and receipts remain the authoritative context for
qualifications not transcribed into this finite supplement.

## Reproduce and verify

From an owned checkout with its ordinary development environment, supply the
directory containing the retained `numpy-2.2.6.tar.gz`, `scipy-1.16.3.tar.gz` and
`scikit_learn-1.8.0.tar.gz` archives. Their hashes are fixed in the reused numerical
source-notice producer. Choose new destinations; existing outputs are refused.

```bash
UV_CACHE_DIR="$PWD/tmp/uv-cache" UV_NO_SYNC=1 MPLCONFIGDIR="$PWD/tmp/matplotlib" \
  uv run --no-sync python scripts/adhoc/build_numerical_notice_associations_20261019.py \
  --archive-dir /path/to/retained/archives --highway-only \
  --output tmp/numerical-associations-canary

find tmp/numerical-associations-canary -type f -print

UV_CACHE_DIR="$PWD/tmp/uv-cache" UV_NO_SYNC=1 MPLCONFIGDIR="$PWD/tmp/matplotlib" \
  uv run --no-sync python scripts/adhoc/build_numerical_notice_associations_20261019.py \
  --archive-dir /path/to/retained/archives --output tmp/numerical-associations-full

UV_CACHE_DIR="$PWD/tmp/uv-cache" UV_NO_SYNC=1 MPLCONFIGDIR="$PWD/tmp/matplotlib" \
  uv run --no-sync python scripts/adhoc/build_numerical_notice_associations_20261019.py \
  --archive-dir /path/to/retained/archives --verify \
  --output provenance/license_audit/20261019/numerical-notice-associations/packet
```

Without local archives, `--reviewed-receipt-sha` verifies the retained packet,
current producer/utilities and referenced repository evidence against a separately
reviewed receipt digest. This mode explicitly does **not** recheck source-archive
bytes or replay source acquisition. The committed test supplies that independent
digest; changing a payload and its self-receipt together does not replace it.
