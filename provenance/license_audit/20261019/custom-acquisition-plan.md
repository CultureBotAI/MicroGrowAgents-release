# Selected custom-artifact acquisition plan

The owner selected **separate project-hosted downloads pinned by hash** on
2026-10-19, with MGA providing installation instructions. This records a planning
decision for #1457. It does not authorize hosting, uploading, public access,
installation, a release, dependency substitution or a licence change.

The retained candidate is the October 14 publication profile at MGA code
`8a85667ce82e3a4648c2dc5c525bcfd51d0b5702`, for Linux ARM64 and macOS ARM64 with
CPython 3.13. Customers obtain dependencies separately and supply Python and the
operating system. The current full development lock is a different environment.

## Artifacts covered

Use the existing exact filenames, SHA256 values and byte counts in
`records/binary-audit-prior/local-bundle.json`, `records/binary-audit-prior/scope.json`
and the platform incorporation records. No new artifact identity is created by
this plan.

| Profile | Retained custom distribution |
| --- | --- |
| Both platforms | Requests `2.34.2+mga.truststore1` |
| macOS ARM64 | SciPy `1.16.3+mga.flang1` |
| Linux ARM64 | NumPy `2.2.6+mgallvm1` |
| Linux ARM64 | SciPy `1.16.3+mga.flang1` |
| Linux ARM64 | scikit-learn `1.8.0+mga.llvm1` |

The combined Linux profile requires glibc 2.39. The retained macOS SciPy wheel
requires macOS 26. Other ABIs, architectures and platforms are not covered.
Ordinary upstream wheels and newly compiled substitutes are different artifacts.

## Planned installation contract

Assign immutable project-hosted objects to the five retained artifacts. MGA's
instructions will identify the selected platform profile and authenticated
manifest. Before installation, verify each downloaded artifact against its
approved filename, size, SHA256, distribution/version and platform metadata.
Preserve the existing frozen dependency selection and its transitive hashes.
Unsupported platforms, unavailable custom artifacts and mismatches must fail
clearly; no implicit upstream-wheel substitution or source-build fallback.

Reuse the retained candidate installation and comparison contracts when a hosted
release is authorized. This plan neither reruns them nor claims that a hosted
installation has passed acceptance. A later installation receipt must identify
the actual downloaded artifacts and customer-provided environment.

## Still required before release

- Select the specific hosting service, authorized publisher, access model,
  retention owner, immutable URLs and manifest-authentication mechanism.
- Obtain component-specific licensing and notice/source-delivery dispositions
  under #1457/#1462, and bind approved materials to the exact artifacts.
- Finalize the MGA release identity, feature scope and complete installation
  manifest; review the installer instructions and fail-closed behavior.
- Obtain explicit publication/hosting authorization, then perform and retain
  fresh acquisition and installation acceptance on both declared platforms.
- Assign maintenance, revocation and replacement-artifact responsibilities.

Customer acquisition does not resolve source incorporated into a binary or
determine compatibility. The source-incorporation and licensing-review fields
in `audit-scope.json` remain incomplete. The selected route removes the open
planning choice about separate project hosting; it does not close #1457/#1462.
