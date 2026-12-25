# Draft custom-artifact acquisition contract

This #1457 packet makes the selected separate project-hosted download plan concrete
for the five retained custom wheels. It is **non-installable**: every download URL,
publisher, manifest trust anchor, release approval and hosting/access owner remains
unset. It neither publishes files nor provides an installer. The owner decision is
recorded separately in `../custom-acquisition-plan.md`.

[manifest.json](manifest.json) records exact filenames, SHA256 values, byte counts,
distribution/version metadata, wheel tags, declared Python/dependency requirements
and permitted profile membership. [receipt.json](receipt.json) binds the generator,
prior inventory, selected plan, source profile/lock and every wheel read. All consumed
input hashes matched before and after generation.

| Artifact ID | Selected distribution | Profile |
| --- | --- | --- |
| `requests` | `requests==2.34.2+mga.truststore1` | Both |
| `numpy-linux` | `numpy==2.2.6+mgallvm1` | Linux ARM64 |
| `scipy-linux` | `scipy==1.16.3+mga.flang1` | Linux ARM64 |
| `scikit-learn-linux` | `scikit-learn==1.8.0+mga.llvm1` | Linux ARM64 |
| `scipy-macos` | `scipy==1.16.3+mga.flang1` | macOS ARM64 |

Both profiles require CPython 3.13 and its standard `cp313` ABI. Linux requires
`aarch64` and glibc 2.39 or newer; macOS requires `arm64` and macOS 26 or newer.
These floors describe the retained wheel/profile compatibility, not a claim that
every later OS or Python patch release has been tested. The universal Requests
wheel does not expand the accepted profile scope. PyPy, other Python minor versions,
free-threaded/debug ABIs, x86_64, musl and other platform combinations are refused.

The candidate is MGA code `8a85667ce82e3a4648c2dc5c525bcfd51d0b5702`, project version
`0.0.0+publication.20261014`. Its retained source profile and lock are identified
without changing them. This is separate from the current development environment.
Archived-model prediction and selected numerical workflows do not imply support for
all source-tree functionality. Optional extras, reconstruction, embedding training
and data provisioning remain outside this profile.

## What the checks establish

The [generator](../../../../scripts/adhoc/build_custom_acquisition_contract_20261019.py)
first checks the independently pinned bundle inventory and owner plan, then reads
only the selected local files. It hashes the whole wheel and bounded `METADATA` and
`WHEEL` members; distribution, version and expanded wheel tags must agree with the
expected artifact. It rejects altered bytes, renamed artifacts, symlink inputs,
ambiguous metadata and unsupported profile declarations. No candidate code is
imported or executed, and no dependency resolver or network operation runs.

`check_profile` checks supplied environment fields only; it does not discover a
customer environment or prove installation acceptance. `validate_contract` checks
the fixed planning scope and artifact identities. `require_installable` always
refuses this draft. The pinned packet regression also protects the complete retained
manifest and receipt, including descriptive metadata and source bindings.

The first canary inspected only Requests and emitted an explicitly partial draft at
`tmp/custom-acquisition-canary`. After its output was inspected, the full run at
`tmp/custom-acquisition-full-v1` checked all five wheels. The portable files are exact
copies of that full run. Raw binary artifacts remain in their retained local paths.

## Reproduce

Use an ordinary development environment and retained evidence root. `--owner-plan`
must identify the reviewed plan with SHA256
`b37aebb7dbdab0800bce90b6639d99602821b1b17f8f0a5e069dc8736b9e35c6`.
The retained source tree is located by the inventory's existing relative paths.
Use new output directories and run the one-artifact canary before a full replay:

```bash
uv run --no-sync python -m scripts.adhoc.build_custom_acquisition_contract_20261019 \
  --evidence-root /path/to/retained/repository \
  --owner-plan provenance/license_audit/20261019/custom-acquisition-plan.md \
  --output tmp/custom-acquisition-new-canary --canary
uv run --no-sync python -m scripts.adhoc.build_custom_acquisition_contract_20261019 \
  --evidence-root /path/to/retained/repository \
  --owner-plan provenance/license_audit/20261019/custom-acquisition-plan.md \
  --output tmp/custom-acquisition-new-full
uv run pytest -q tests/test_custom_acquisition_contract.py
```

## Still unresolved

This is not the complete installation manifest. Before an executable installation
specification is approved, the accepted upstream artifacts must also be bound by
exact identity: a version pin or the set of all wheel hashes in a lock can admit
different platform builds. Preserve the accepted candidate and its dependency
selection; do not substitute ordinary upstream wheels or build replacements.

The owner must still designate hosting/access and publication authority, the
manifest trust anchor, retention and revocation responsibilities, and authorize
publication. Component-specific licence and notice/source dispositions remain under
#1457/#1462. Any future downloader or installer needs a separate implementation,
review and authorized hosted-acquisition/installation acceptance. Editing this
draft's approval fields does not enable installation.
