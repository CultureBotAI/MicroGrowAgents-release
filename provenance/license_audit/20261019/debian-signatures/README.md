# Retained Debian descriptor signature verification

This later verification supplement for #1457 authenticates the four retained Debian
source descriptors against public keys retrieved through the official Debian key service.
It leaves the [original recovery receipts](../debian-headers/index.json) unchanged.
Those receipts correctly describe their earlier checks as not including PGP verification.

[canary.json](canary.json) records the glibc descriptor canary; [remaining.json](remaining.json)
records the subsequent LLVM, GCC and Linux descriptors. Each binds the complete retained
DSC file hash to its previously reviewed recovery receipt, the exact public-key response
hash and acquisition time, the native tool identities, and the successful verification
status. The signing fingerprint is fixed independently of the retrieved key response.
GnuPG also reports the corresponding primary fingerprint, which must match its separately
inspected key inventory.

The [official Debian service](https://keyring.debian.org/) serves the current Debian
developer and maintainer keyrings. Acquisition used HTTPS full-fingerprint lookups;
redirects outside that exact service, scheme and lookup are refused. Current service
membership is the stated trust basis. The `-` marker in the retained machine listing
means unknown validity; ownertrust is a separate field. This check relies on the official
service and exact fingerprint binding and does not claim a local web of trust.

[GnuPG documents that gpgv does not itself check expired or revoked keys](https://www.gnupg.org/documentation/manuals/gnupg/gpgv.html).
The helper therefore separately checks the published primary and signing key's machine-readable
revocation state, expiry timestamps and signing capability using `gpg --show-keys`.
Both the modern capabilities-field `D` marker and the legacy validity-field `d` marker
cause disabled keys to be refused (#1474).
Expired, revoked, disabled or mismatched keys are refused even if cryptographic signature
verification succeeds. The receipts preserve the observed key state at the recorded check
time; they do not establish historical keyring membership or a complete historical
revocation timeline. The corrected check was rerun offline from the exact first-run
key responses. Their acquisition timestamps and trust basis remain unchanged; each
receipt separately records its later offline replay time. Offline replay checks expiry
at the new check time but does not refresh later revocations or keyring membership.

The whole-file SHA256 and the PGP signature have different scopes. SHA256 identifies the
entire retained DSC, including ASCII armor. The OpenPGP signature authenticates its
canonicalized cleartext descriptor and declared checksum inventory, not every armor or
transport byte. This supplement does not re-verify source archive payloads, authenticate
Debian binary packages, identify historical installed header bytes, prove a build consumed
the source, or establish final incorporated code. AlmaLinux RPM signature verification
remains outside this completed check. No license or delivery decision follows from it.

## Reproduce in an owned worktree

Use the ordinary development environment and existing native `gpg` and `gpgv`; the helper
does not install tools. Supply the retained `debian-header-records-v2` directory from the
local audit evidence archive. All output directories must be new.

```bash
uv run python scripts/adhoc/verify_debian_descriptor_signatures_20261019.py \
  --retained-root /path/to/debian-header-records-v2 \
  --output tmp/debian-signatures-new-canary --package libc6-dev
```

Inspect the canary receipt and owned output directory before the remaining descriptors:

```bash
uv run python scripts/adhoc/verify_debian_descriptor_signatures_20261019.py \
  --retained-root /path/to/debian-header-records-v2 \
  --output tmp/debian-signatures-new-remaining \
  --package libclang-common-19-dev --package 'libstdc++-14-dev' --package linux-libc-dev
```

Key responses, full native status/diagnostic output and exact commands stay in the owned
raw evidence directory because those records contain public-key user IDs. The committed
receipts contain fingerprints and verification metadata only. No user keyring is opened
or modified, and no keyserver or signing daemon is started. GnuPG's key inspection creates
an empty keybox and trust database in its explicitly owned home; the separate `gpgv` home
also stays inside the new output directory. The canary inspected these side effects
before the batch proceeded. Existing descriptors and recovery receipts were preserved.

The focused test uses artificial OpenPGP key/signature bytes and real `gpgv`, with no
key-generation daemon, to check successful verification, tampering and wrong-key refusal.
Additional tests enforce descriptor/receipt pins, exact fingerprint binding, current key
expiry/revocation checks and the committed four-descriptor receipt boundary:

```bash
uv run pytest -q tests/test_debian_descriptor_signatures.py
```

To replay the corrected checks without network access, add `--key-cache` pointing to the
retained original canary or remaining-run directory, respectively. This path accepts only
the two independently pinned first-run receipt hashes embedded in the helper, then
checks the exact armored response bytes before decoding, inspecting and verifying again.
Use a new `--output` directory. An edited receipt, substituted key response or mismatched
package/fingerprint is refused. Original raw runs and their first receipts remain retained;
the committed receipts here are the corrected offline re-verification.
