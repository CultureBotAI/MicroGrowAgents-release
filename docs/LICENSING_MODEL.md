# MGA licensing model and decision context

Recorded 2026-10-19, America/Los_Angeles. This maintained record preserves the
project owner's decisions and licensing guidance from Jean, relayed by the owner
in this session. It does not date the original correspondence or establish that
the selected dependency binaries have received final licensing clearance.

This document owns the intended model and decision context. The repository's
[LICENSE](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/LICENSE) owns the operative MGA licence text; the
[upstream audit](UPSTREAM_BINARY_SOURCE_AUDIT.md) and its evidence records own
artifact-specific findings. This record changes neither the licence nor the
scientific software or results.

## Intended model

- MGA is intended to follow a model similar to KOGUT: a non-commercial licence
  and a separate commercial licence.
- Pricing for the licensing arrangements is to be determined with the assigned
  technology-commercialization contact, Jeremy. No pricing is fixed by this
  record.
- The checked-in licence is Berkeley Lab's Non-Commercial Use Only License. `LICENSE` names
  no version. The "v2.0" that this page used to give is the template marker "102025 v2.0"
  that the signed PDF prints in its page footers; `LICENSE` carried that marker until
  2026-11-20 and no longer does
  ([#1717](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1717)).
  [Package metadata](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/pyproject.toml) identifies the licence as
  `LicenseRef-LBNL-NonCommercial-2.0`, a local identifier it has carried since
  [#635](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/635); the schemas and the
  licence-consistency gate took it in
  [#637](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/637). The owner kept the
  identifier and dropped the label on 2026-11-29
  ([#1782](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1782)). The curated-inputs
  notice, whose bytes are pinned, still says "v2.0". The existing licence directs
  commercial-use enquiries to Berkeley Lab; this document does not supply a commercial
  contract.
- The restriction on proprietary **third-party** code below does not negate the
  proposed commercial licensing of MGA's own code.

## Third-party distribution conditions relayed by the owner

Jean's clarification supplies the following project review policy:

| Third-party material | Relayed condition |
| --- | --- |
| Permissively licensed, non-GPL/non-AGPL code, such as MIT or BSD-3-Clause | Permitted category, subject to its applicable terms and accompanying materials. |
| A GPL library carrying the GCC exception | Conditionally permitted if that library is unmodified. |
| Other GPL or AGPL third-party software | Must not be distributed with MGA under the proposed model. |
| Proprietary third-party code | Must not be distributed with MGA under the proposed model. |

These categories are instructions for reviewing exact components, not a blanket
approval of the current candidate. A package's top-level label does not identify
all code incorporated into its binaries. Being outside GPL/AGPL also does not
by itself establish that a licence is permissive or that its conditions are met.

The conditional GCC allowance must be checked against the particular library,
its applicable grant and exception, and evidence supporting the **unmodified**
condition. A custom wheel is not by itself proof that its bundled runtime library
was modified, or proof that it was unchanged.

The audit separately records DuckDB's generated parser under a Bison exception,
and compiler/runtime materials with LLVM exceptions. Those are distinct from the
GCC exception. The new clarification does not settle their treatment; they need
an explicit component-specific disposition under this policy. Do not silently
extend the GCC allowance to them or declare them approved by analogy.

## Selected delivery and audit scope

The owner selected the retained October 14 dependency candidate, at MGA code
`8a85667ce82e3a4648c2dc5c525bcfd51d0b5702`, for Linux ARM64 and macOS ARM64 with
standard CPython 3.13. This is separate from the current development environment.
The authoritative [scope record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/audit-scope.json)
and [acquisition plan](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/license_audit/20261019/custom-acquisition-plan.md)
own the platform limits and exact artifact references.

The intended delivery is MGA plus installation instructions. Customers obtain
dependencies separately and supply Python and their operating system; a bundled
interpreter or container is not assumed.

The selected candidate contains five custom wheel artifacts: Requests shared by
both profiles; macOS SciPy; and Linux NumPy, SciPy and scikit-learn. The owner
selected **separate project-hosted downloads pinned by hash** for those artifacts.
Ordinary upstream wheels are different artifacts and cannot silently replace
them. The acquisition plan owns their exact versions and platform requirements.

That is a planning decision only. Hosting service, publishing authority, immutable
URLs, authenticated manifest and approved accompanying materials remain to be
finalized. No hosting, upload, public sharing, installation or release is
authorized by this record. Moving a dependency to a separate download does not
answer the audit's source-incorporation or licensing questions.

## Why the upstream binary audit remains open

Jean requested the upstream source-incorporation audit for the proposed
closed-source/commercial distribution. The work must inspect third-party code
inside the selected binaries, including static, generated, header-derived and
compiler/runtime contributions. Published-wheel identity and a package-level
licence list alone do not establish that incorporation inventory.

- [#1457](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1457) owns the
  source-incorporation audit. Its acceptance condition requires reviewed
  source/build/licence mappings or explicit unresolved dispositions accepted by
  the licensing reviewer for every shipped native component.
- [#1462](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1462) owns
  component-specific notices and release accompaniment.
- The technical review handoff, `provenance/license_audit/20261019/REVIEW_HANDOFF.md`, indexes
  the retained evidence and unresolved historical inputs. It is not tracked:
  `docs/RELEASE_CONTENT_POLICY_AUDIT.md` says how to restore it.

The earlier question to the owner was whether the reviewer accepts a documented
conservative scope for each remaining evidence gap, requires specific additional
evidence, or requires exclusion or replacement. Jean's clarification now supplies
the intended licensing policy. What remains is applying that policy to the exact
components, establishing the unmodified condition where required, deciding the
separate exceptions, and approving the necessary release materials.

Unknown historical inputs must remain identified as unknown. A replacement build
would create a new artifact requiring separate authorization and validation; it
would not prove an old binary's inputs. Neither a successful integrity check nor
this decision record closes the audit or authorizes distribution.

## Separate decisions and boundaries

The earlier data-licensing direction is CC BY 4.0 for eligible project data at the
planned release, with source-specific third-party exceptions retained. It is
separate from MGA's code licensing and is not a declaration that every database,
KG, reference input or quoted source can be relicensed.

One part of that direction is decided: on 2026-11-27 the owner set CC BY 4.0 for the
seventeen tracked sheet TSVs
([#1779](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1779)). The record is
the `terms` entry of
[`provenance/sheets_cmm/MANIFEST.json`](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/sheets_cmm/MANIFEST.json);
it covers those files only, and it keeps the qualifier above: names and identifiers that
some rows take from third-party sources keep their source terms (the owner's second answer
of that day, [#1822](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1822)).

Publication/deposit and applicable data-licensing arrangements remain under
[#83](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/83); public code
release arrangements remain under
[#972](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/972). Apart from the
sheet-file decision above, this record neither resolves those decisions nor changes frozen
inputs, outputs, pins or previously accepted scientific comparisons.
