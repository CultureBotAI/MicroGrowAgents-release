# Correlated Debian header-package records

These records support the bounded external-header investigation under
[#1457](https://github.com/CultureBotAI/MicroGrowAgents/issues/1457).
They correlate the historical package inventory and recorded include paths with
exact Debian binary/source package identities recovered from the official
snapshot service. They do not recover the original installed header bytes.

| Recorded binary package | Binary version | Architecture | Declared source package/version | Matched external header paths |
| --- | --- | --- | --- | ---: |
| libclang-common-19-dev | 1:19.1.7-3+b1 | arm64 | llvm-toolchain-19 1:19.1.7-3 | 26 |
| libc6-dev | 2.41-12+deb13u4 | arm64 | glibc 2.41-12+deb13u4 | 175 |
| linux-libc-dev | 6.12.111-1 | all | linux 6.12.111-1 | 22 |
| libstdc++-14-dev | 14.2.0-19 | arm64 | gcc-14 14.2.0-19 | 251 |

[index.json](index.json) binds each unchanged recovery receipt and notice copy by
SHA256, byte size, source root and relative path. The copyright files retain their
exact upstream bytes. Header data, Debian binary packages and source archives
are excluded from this tracked directory. The package-wide notices are evidence
for later file-specific review; their presence does not establish that every
component they describe was incorporated or that release obligations are met.

The raw source root is `tmp/debian-header-records-v2/`, relative to the audit
worktree. Its package directories are `libclang-common-19-dev`, `libc6-dev`,
`linux-libc-dev` and `libstdcxx-14-dev`. The final directory uses the canonical
binary-package spelling `libstdc++-14-dev`; the index preserves the source mapping.
The independent inspection result is
`tmp/debian-header-records-v2-independent-review.json` in that worktree.

The checks compare retained inventory versions, downloaded binary controls,
declared source versions, source-descriptor checksum inventories, exact recovered
notice/header copies and saved download hashes. The original upstream source
archives listed by the source descriptors were **not downloaded**; their payload
hashes remain unverified. PGP signatures were **not verified**. Correlation with an
exact package version does not prove original installed-header equality, actual
historical inclusion, or surviving inline/template machine code. No historical
equality or legal-clearance claim is made.

Reproducible inspection and retention helpers:

- [Recovery and source-selection checks](../../../../scripts/adhoc/recover_debian_header_records_20261019.py)
- [Recovery tests](../../../../tests/test_debian_header_records.py)
- [Independent byte and source-descriptor review](../../../../scripts/adhoc/review_debian_header_receipts_20261019.py)
- [Exact receipt/notice retention](../../../../scripts/adhoc/retain_debian_header_records_20261019.py)
