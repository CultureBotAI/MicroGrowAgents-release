# Pinned Ubuntu base runtime correspondence

This bounded #1457 supplement passively inspects the Ubuntu base recorded in the
retained Linux runtime-image build log. It does not load an image, start a
container, execute a native member or determine licence eligibility.

The [receipt](packet/receipt.json) binds the original evidence records, exact
registry index, unique Linux ARM64 manifest, configuration, compressed layer and
uncompressed layer digest. The selected layer's uncompressed digest also equals
the first RootFS entry in the retained final-image inspection record. These are
base-image and image-record correspondences; the tested runtime was not reopened.
The four original records are included verbatim under `packet/historical-records/`,
with their original paths, hashes and portable packet paths in the receipt. A
reviewer can therefore inspect the build log, final-image inspection, package
inventory and runtime notice manifest without the maintainer's filesystem.

| Selected base member | Bound result |
|---|---|
| `usr/lib/aarch64-linux-gnu/libgcc_s.so.1` | ELF64 AArch64; SHA256 `f2d3ad2bf0b61f6bc944cc37d7b6ab7f88d2582b41ff989ca164803f56cc5f20` |
| `usr/lib/aarch64-linux-gnu/libstdc++.so.6` | Archive symlink to `libstdc++.so.6.0.33`; SHA256 `6e3112d35cfc86db7ee85b27e1746f67408e2837ff8628b46386c3eabd5682a4` |
| Package records | Both identify `14.2.0-4ubuntu2~24.04.1`, architecture `arm64`, source field `gcc-14`; their native files match the in-layer package MD5 inventories. |
| Copyright records | Both archive paths resolve to `usr/share/doc/gcc-14-base/copyright`; the full retained bytes match SHA256 `20390f8a6f3b1e4d7cb45dd8652dabb259bbef688cbad839bcdb0b9ba7252f79` in the earlier runtime notice manifest. |

The package records and [complete notices](packet/notices/libgcc-s1-copyright.txt)
are preserved without normalizing the combined package copyright text. The
Ubuntu runtime version is distinct from the Debian `libstdc++-14-dev`
`14.2.0-19` build-header record. Neither version identifies an unmodified
upstream source tree by itself.

## Limits

- The retained final-image RootFS entry supports common base-layer lineage.
  Later layers, package scripts and configuration steps are not inspected here.
- Retained runtime package versions and notice hashes match this base. The
  record does not supply a post-test native-library hash or bind the test
  invocation to an inspected final-image digest.
- The hash-bound retained Dockerfile and logged instruction bodies are useful
  context, but are not asserted to be the exact Dockerfile bytes executed.
- The registry digest chain authenticates the selected bytes relative to the
  recorded index pin. It is not a package-source signature verification or proof
  of unmodified GCC sources. In-layer MD5 inventory matching is an internal
  correspondence check, not an independent authenticity mechanism.
- The exact Ubuntu package/source-version locator is now available for a
  separately scoped source/patch review. No such review or legal interpretation
  is included, and no release approval or licence election is made.

## Acquisition and replay

The helper uses Docker's documented [registry API](https://docs.docker.com/reference/api/registry/latest/)
and [pull-token protocol](https://docs.docker.com/reference/api/registry/auth/).
It retrieves the pinned index rather than resolving a mutable tag. Tokens remain
in memory; cross-host redirects lose the Authorization header, HTTP redirects are
refused, and signed query parameters are excluded from retained URLs.

The first metadata canary preceded the single-layer retrieval. Final generation
used the retained bytes offline: metadata canary first, then the same path with
the layer inspected. The [original acquisition record](packet/registry/original-acquisition.json)
retains its original retrieval times; the [current read record](packet/registry/current-read-receipt.json)
explicitly records offline replay. No archive is broadly extracted. Duplicate
members, unsafe paths, whiteouts, multiple layers, mismatched descriptors and
escaping/cyclic selected archive links are refused.

From an owned checkout with the ordinary development environment, provide the
evidence repository root and the retained raw-object directory. Choose new
destinations:

```bash
UV_CACHE_DIR="$PWD/tmp/uv-cache" UV_NO_SYNC=1 MPLCONFIGDIR="$PWD/tmp/matplotlib" \
  uv run --no-sync python scripts/adhoc/inspect_ubuntu_runtime_base_20261019.py \
  --evidence-root /path/to/evidence/repository \
  --cache /path/to/ubuntu-base-full-v1/raw \
  --acquisition-receipt /path/to/ubuntu-base-full-v1/acquisition.json \
  --acquisition-receipt-sha 1e3e465e5561d91cf25a538c0ff83875ad0257d3b94f80294e3a1952ea348e1c \
  --metadata-only --output tmp/ubuntu-metadata-canary

find tmp/ubuntu-metadata-canary -type f -print

UV_CACHE_DIR="$PWD/tmp/uv-cache" UV_NO_SYNC=1 MPLCONFIGDIR="$PWD/tmp/matplotlib" \
  uv run --no-sync python scripts/adhoc/inspect_ubuntu_runtime_base_20261019.py \
  --evidence-root /path/to/evidence/repository \
  --cache /path/to/ubuntu-base-full-v1/raw \
  --acquisition-receipt /path/to/ubuntu-base-full-v1/acquisition.json \
  --acquisition-receipt-sha 1e3e465e5561d91cf25a538c0ff83875ad0257d3b94f80294e3a1952ea348e1c \
  --output tmp/ubuntu-base-replay
```

Without local layers, the committed regression uses an independently reviewed
receipt digest to verify all retained packet files and the producer/utilities.
This offline packet check explicitly does **not** re-inspect layer bytes or
recover the final tested runtime.
