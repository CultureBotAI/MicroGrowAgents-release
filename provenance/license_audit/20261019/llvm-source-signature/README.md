# LLVM source archive signature verification

This #1457 supplement authenticates the already retained
`llvm-project-23.1.3.src.tar.xz`: 179,220,548 bytes, SHA256
`c44186a7762ed28954be72e5ff6df9808e0779d4f1bf014ecc4e7e211d31ee34`.
The native detached-signature check succeeded with signing and primary fingerprint
`D574BD5D1D0E98895E3BF90044F2485E45D59042`. Signature class `00` covers the exact binary
archive bytes, unlike a canonicalized cleartext descriptor signature. The signature's
own SHA256 is `301143b10b855170b8a159d2d0bdef00995a9fac71b77dfae352621c9e0568c0`.

The trust basis is the [official LLVM release page](https://releases.llvm.org/), which
links the [release key set](https://releases.llvm.org/release-keys.asc), retrieved over
HTTPS. The selected source and signature asset identities also match the observed
[LLVM 23.1.3 release metadata](https://github.com/llvm/llvm-project/releases/tag/llvmorg-23.1.3).
These mutable publication records are retained by acquisition time and content hash;
they are not treated as an immutable historical key-membership record. The signature's
initial issuer claim was only a candidate identifier until cryptographic verification
succeeded using the published key set.

[acquisition.json](acquisition.json) records the original acquisition at
2026-10-20 00:37 UTC (October 19 locally). Its status deliberately remains
`acquired-not-authenticated`.
[receipt.json](receipt.json) records the later, separate offline verification time,
full fingerprint binding, input and native-tool identities, and the successful result.
The verification rechecked key creation, expiration, revocation, signing capability and
disabled-key markers separately from `gpgv`, which does not enforce all key-validity
conditions. The observed primary key was neither expired nor revoked in those retained
metadata. This is not a user-keyring ownertrust decision or an independent personal
identity assessment. A later offline replay checks expiry at replay time but does not
refresh revocations or the published key set.

The [helper](../../../../scripts/adhoc/verify_llvm_source_signature_20261019.py) retains
both compressed HTTP transport and decoded response hashes when the server uses gzip.
The initial acquisition refused compressed HTML before authentication; its raw evidence
remains at `tmp/llvm-source-acquisition-canary`. The successful acquisition is
`tmp/llvm-source-acquisition-canary-v2`; the initial verification canary and final offline
verification are `tmp/llvm-source-verification-canary` and
`tmp/llvm-source-verification-final`. Full public keys, key user IDs, release metadata,
commands and native diagnostics stay in local raw evidence. These portable receipts
contain fingerprints and hashes without user IDs or local user paths. No source archive
was downloaded again, and no candidate software was installed, executed or rebuilt.

## Replay

Use an ordinary development environment with existing `gpg` and `gpgv`. The helper
creates an exclusive owned home for each operation; it neither imports keys into a
user keyring nor starts a key daemon. To repeat the recorded offline verification:

```bash
uv run --no-sync python -m scripts.adhoc.verify_llvm_source_signature_20261019 verify \
  --source /path/to/retained/llvm-project-23.1.3.src.tar.xz \
  --acquired /path/to/retained/llvm-source-acquisition-canary-v2 \
  --acquisition-sha c01ce64324a4a0981cdee4c49e7878bb4c413d4b90c2b59c9f59eda529d5ffa3 \
  --expected-signing-fingerprint D574BD5D1D0E98895E3BF90044F2485E45D59042 \
  --output tmp/llvm-source-verification-new
```

The acquisition hash is an externally reviewed input, not a hash inferred from whatever
cache happens to exist. The helper revalidates response and transport hashes, the official
link and release identities, and the source archive pin before native authentication.
A fresh `acquire` operation fetches only the small metadata, key set and signature into
a new output directory; changed acquisition bytes need a separate review and pin.

```bash
uv run --no-sync python -m scripts.adhoc.verify_llvm_source_signature_20261019 acquire \
  --source /path/to/retained/llvm-project-23.1.3.src.tar.xz \
  --output tmp/llvm-source-acquisition-new
uv run pytest -q tests/test_llvm_source_signature.py
```

The focused tests include native synthetic binary-signature verification, tampering,
incorrect keys, signature-class and key-state rejection, official URL/redirect bounds,
changed acquisition inputs and the pinned portable receipt contract. The portable
contract checks retained records; rerunning cryptography requires the raw acquired key
set/signature and the source archive.

## Remaining scope

This authenticates the downloaded source archive. It does not establish that a historical
Flang bottle consumed those exact source bytes, select archive objects for a shared
runtime, authenticate a Homebrew bottle, recover an executed build command, or establish
complete source incorporation. The separate source, package-lineage and symbol records
retain those distinctions. Applicable notices, licence choices and the selected
project-hosted dependency-download plan still require their existing review and hosting
approvals; this receipt makes no release-eligibility conclusion.
