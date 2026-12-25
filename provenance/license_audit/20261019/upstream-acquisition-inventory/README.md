# Draft upstream and transitive acquisition inventory

This #1457 packet describes the retained candidate's complete **locked runtime
dependency closure** for Linux ARM64 and macOS ARM64 on CPython 3.13. Each profile
has 70 dependencies, excluding the project archive. Both closures match their
retained installed-package version audits. The explicit marker environments,
source forks, dependency edges and empty selected-extra sets are recorded.

This is **not an installable release manifest**. Artifact proposals, retained
archives, installed metadata and historical identity are separate fields. The
project wheel, host Python/installer and build environment are outside this
runtime dependency inventory. The candidate's declared project-build requirements
are recorded separately; they do not establish its historical build environment.

The five modified custom artifacts reuse the unchanged
[custom acquisition contract](../custom-acquisition-contract/README.md).
Requests applies to both profiles; the Linux profile has three additional custom
numerical wheels and the macOS profile has one. Their project-hosted delivery
route is recorded, but URLs, publisher/trust details and release approval remain
unresolved. No upstream substitute or source-build fallback is authorized.

## Evidence and proposals

| Evidence basis | Linux entries | macOS entries | What it establishes |
|---|---:|---:|---|
| Retained installed wheel tags joined to the lock | 50 | 0 | A tag-matched acquisition proposal, not the original ZIP identity |
| Reviewed native artifact selection | 15 | 17 | Exact retained wheel plus the previously recorded native-member comparison scope |
| Reviewed custom contract | 4 | 2 | Reuse of exact custom artifact identity and its existing receipt |
| Unique locked pure wheel, installed version only | 0 | 49 | A proposed acquisition artifact, not historical archive proof |
| Upstream source-build archive unresolved | 1 | 1 | The pytest-logging source pin and two retained Linux-built wheel alternatives |
| Multiple locked wheel choices unresolved | 0 | 1 | The macOS Multiprocess wheel choice remains open |

Every reviewed native/custom archive used by this producer was read passively
and checked against its fixed whole-file SHA256 and size. No candidate code was
imported or executed. `retained_archive: null` means that this producer did not
inspect an archive for that entry; it is not an exhaustive absence claim.
Installed Linux METADATA, WHEEL and RECORD hashes are recorded separately.

The following boundaries are material:

- **pytest-logging 2015.11.4:** the lock supplies an sdist, not a published wheel.
  Two retained built wheels have different whole-ZIP hashes but identical eight
  member payloads. All seven non-RECORD members also match the retained Linux
  installation. RECORD is excluded from that installed-payload comparison
  because an installer adds its own records. Neither the historical ZIP nor a
  future release artifact is selected. This upstream source build is distinct
  from the five modified custom variants.
- **Multiprocess 0.70.18:** Linux's retained WHEEL identifies the `py313` tag.
  macOS's audit identifies the installed version but does not identify a unique
  wheel. Compatibility alone does not resolve that historical choice. The
  macOS proposal remains null.
- **macOS NumPy:** the selected wheel remains
  `numpy-2.2.6-cp313-cp313-macosx_14_0_arm64.whl`, SHA256 `f1372f041402…`.
  Its 19 recorded dynamic members match the candidate audit. The two static
  archives were omitted from that original audit; their wheel hashes are
  retained with `candidate_identity_verified: false`. Explicit checks of three
  recorded installation roots found no remaining environment there. These
  ignored-path checks are not a whole-filesystem absence claim.
- A wheel tag or a sole compatible lock entry does not demonstrate that all
  installed files came from that archive. Earlier installation records allowed
  source builds. No all-wheel historical installation is inferred.

## Files and offline verification

- `candidate.lock` and `candidate-profile.toml` preserve the exact accepted
  software-profile bytes, independently pinned by the producer.
- `observations.json` retains the passive metadata/archive observations and
  their source paths/hashes. Its digest is pinned in the helper for independent
  review; changing both an observation and an editable receipt cannot silently
  change its interpretation.
- `inventory.json` is a deterministic join of those observations, the lock and
  the existing reviewed native/custom records.
- `receipt.json` binds every packet file, producer/reused helper fingerprints,
  source inputs, row counts and observation scopes.
- This README is the only narrative exception to the packet file inventory.

From the repository root, using an ordinary development environment:

```bash
UV_NO_SYNC=1 UV_CACHE_DIR="$PWD/tmp/uv-cache" \
  MPLCONFIGDIR="$PWD/tmp/matplotlib" \
  uv run --no-sync python \
  -m scripts.adhoc.build_upstream_acquisition_inventory_20261019 \
  --verify-packet provenance/license_audit/20261019/upstream-acquisition-inventory
```

Offline verification checks the committed packet, the exact source-profile
pins, source-record/helper bindings and recomputed entry-level inventory/counts.
It **does not reopen the original installed files or retained wheel archives**.
The producer's before/after source-hash check is reported as a recorded
observation, not as a newly performed raw-byte comparison.

Passive regeneration requires the retained evidence root. Choose fresh output
directories; existing destinations and symlink paths are refused:

```bash
UV_NO_SYNC=1 UV_CACHE_DIR="$PWD/tmp/uv-cache" \
  MPLCONFIGDIR="$PWD/tmp/matplotlib" \
  uv run --no-sync python \
  -m scripts.adhoc.build_upstream_acquisition_inventory_20261019 \
  --evidence-root /path/to/retained/repository \
  --output tmp/acquisition-canary --canary six

UV_NO_SYNC=1 UV_CACHE_DIR="$PWD/tmp/uv-cache" \
  MPLCONFIGDIR="$PWD/tmp/matplotlib" \
  uv run --no-sync python \
  -m scripts.adhoc.build_upstream_acquisition_inventory_20261019 \
  --evidence-root /path/to/retained/repository \
  --output tmp/acquisition-full
```

The initial canary, subsequent full runs and red/green test evidence remain in
the owned worktree's ignored `tmp/` records for retention with the audit.
Fresh-clone tests validate the committed packet without those raw inputs.

This packet neither completes #1457 nor settles source-incorporation,
licensing or release-publisher decisions. In particular, the unresolved
upstream-build delivery choice, historical identity limits, host/toolchain
coverage and publication/trust specification remain visible. No package
rebuild, candidate installation, artifact upload or licence election occurred.
