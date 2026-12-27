# Retained Linux build and wheel lineage

This supplementary inspection serves [#1457](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1457)
and the argument-classification correction in
[#1463](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1463).
It passively joins the retained Linux ARM64 build records to the scientifically
tested candidate wheels. It does not rebuild, install or execute those candidates.

The compressed reports preserve the exact serialized bytes of the new inspection
outputs. [index.json](index.json) records compressed and expanded SHA256 values,
unchanged source-receipt hashes, and analysis and retention helper fingerprints.
Each package directory contains its compressed report and original inspection
receipt. A receipt's `.json` result name denotes the expanded report bytes.

| Package | Shared targets | Static archives inspected | Compiled objects | Objects named in shared-link recipes | Objects outside those input lists |
| --- | ---: | ---: | ---: | ---: | ---: |
| NumPy | 19 | 27 | 173 | 173 | 0 |
| SciPy | 114 | 22 | 1,153 | 978 | 175 |
| scikit-learn | 69 | 2 | 73 | 73 | 0 |

The join checks exact normalized Meson/Ninja target identities, source and
generated-input hashes, compilation records, object bytes, actual regular/thin
archive members, retained final targets, raw-wheel members and repaired/candidate
member identities. Duplicate archive names remain distinct by ordinal and hash;
identical duplicates do not acquire invented unique source-path attribution.
All 175 SciPy objects outside the final shared-link input lists remain recorded.

Ninja implicit and order-only prerequisites are separate from compiler-driver
arguments. The report interprets the retained supported link-rule templates,
including their response-file form, and records non-object option operands
separately. An archive appearing only as a prerequisite or rpath value does not
become a submitted archive. Unsupported rule or argument forms refuse success.

These records establish retained-byte and historical-recipe relationships. They
do not establish which archive members the linker extracted, which sections or
inline/template code survived, or the original contents of external system and
compiler headers. The local records are not signed build attestations. Recorded
auditwheel stages bind exact payload hashes; the transformations were not rerun.
NumPy's two distributed static archives are explicitly marked as absent from the
older native-member audit, while their full-wheel and complete-inventory bindings
are verified independently.

The implementation and tests are retained with this evidence:

- [Lineage inspector](../../../../scripts/adhoc/join_linux_link_lineage_20261019.py)
- [Lineage tests](../../../../tests/test_linux_link_lineage.py)
- [Exact-byte retention helper](../../../../scripts/adhoc/retain_linux_link_lineage_20261019.py)
- [Retention tests](../../../../tests/test_retain_linux_link_lineage.py)

Raw build trees and intermediate reports remain local. This directory extends
the evidence under `../incorporation/`; it does not replace that package inventory
or assert legal clearance or exhaustive incorporated-source closure.
