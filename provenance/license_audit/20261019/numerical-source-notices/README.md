# Numerical source-specific grants

This supplement to [the incorporation ledgers](../incorporation/README.md)
serves [#1457](https://github.com/CultureBotAI/MicroGrowAgents/issues/1457) and
[#1462](https://github.com/CultureBotAI/MicroGrowAgents/issues/1462). It retains
literal source notices that were previously covered only by broader project
labels or incomplete nested summaries. Original ledgers, candidate binaries and
scientific artifacts are unchanged.

The [receipt](packet/receipt.json) binds source archive identities, original
source-member hashes, literal notice selections and distinct retained Linux
compile/link roles. The [producer](../../../../scripts/adhoc/build_numerical_source_notices_20261019.py)
rehashes three pinned local source archives and the pinned Linux lineage and
macOS ledger records. It checks every consumed input again before and after
writing. It does not rerun the historical build inspections or execute a
candidate binary.

| Source scope | Preserved distinction |
|---|---|
| NumPy Sun/msun math | Notice-preservation permission in the private header and generated internal-header template. |
| NumPy complex math | FreeBSD msun two-clause BSD-style notice, separate from NumPy's project notice. |
| NumPy quickselect | Attribution to a public-domain predecessor; the entire modified source is not declared public domain. |
| SciPy trlib | MIT notices in the selected C sources and headers. |
| SciPy optimal leaf ordering | MIT notice for adapted Polo code, including original attribution. |
| SciPy fast_float | Apache-2.0, MIT or Boost alternatives preserved unelected, with the available full MIT notice. |
| SciPy Ryu | Apache-2.0 or Boost alternatives preserved unelected, with the available full Boost notice. |
| SciPy task thread pool | Full inline BSD-2-Clause, MIT and Boost alternatives, without selecting one. |
| scikit-learn MurmurHash3 | The author's public-domain declaration and copyright disclaimer, with no jurisdictional conclusion. |

The Ryu source headers refer to `LICENSE-Apache`, but that exact member is absent
from the pinned SciPy source archive. The producer checks that bounded absence
against the archive. It retains the declaration and available full Boost text,
and records the missing referenced text as a delivery-review action. It neither
supplies invented text nor silently elects Boost. A complete delivery notice
requires a separate selection and review under #1462.

Linux source identity is joined to direct translation units, generated
translation-unit inputs, header dependencies and generated-header inputs.
Direct objects, candidates within submitted archives, objects outside shared-link
input lists and separately shipped static archives remain separate. An archive
candidate is not asserted to have been extracted; a dependency is not proof that
copyrightable material survived compilation. The earlier
[Linux lineage](../link-lineage/README.md) retains the complete relationship
evidence and its limits.

The macOS entries bind existing wheel/member identities and matching-release
source archives. Corresponding module names do not establish that those source
bytes were the original compiler inputs. SciPy's existing-build reuse limits
remain. The later [OpenMP supplement](../macos-publisher-lineage/README.md)
continues to own scikit-learn runtime attribution; SciPy Flang, compiler/SDK,
CPython and other external-header questions remain distinct. Existing Highway,
XSF, UNU.RAN, BiasedUrn and other component-specific notices are not replaced.

## Reproduction and integrity

Use a new output directory. The archive directory must contain the retained
`numpy-2.2.6.tar.gz`, `scipy-1.16.3.tar.gz` and
`scikit_learn-1.8.0.tar.gz` files at the hashes fixed in the producer:

```bash
uv run python scripts/adhoc/build_numerical_source_notices_20261019.py \
  --archive-dir /path/to/retained/archives \
  --output tmp/numerical-source-notices-replay
```

`--package numpy` runs the same path as a one-package canary. The committed
packet is generated from the full package selection. Source notices are read
directly from regular archive members; links, duplicate selected members,
unsafe names and mismatching source/evidence hashes refuse success. C
preprocessor directives are not treated as Python comments.

The offline integrity check requires the independently reviewed receipt digest:

```bash
uv run python scripts/adhoc/build_numerical_source_notices_20261019.py \
  --output provenance/license_audit/20261019/numerical-source-notices/packet \
  --reviewed-receipt-sha 4f66cdaef6b7b02ac6fea36be92a33d95e923b4ba998d9ef68cf430a5b5e1b82
```

That mode rechecks the reviewed receipt and exact retained payload bytes. It
does not rederive notice selections without the original archives. The
[tests](../../../../tests/test_numerical_source_notices.py) check archive and
source bindings, exact comment boundaries, role distinctions, unelected
alternatives and the committed receipt/input/helper identities.

This is a bounded technical supplement with licensing approval pending. It is
neither an exhaustive incorporation audit nor a complete distribution notice.
