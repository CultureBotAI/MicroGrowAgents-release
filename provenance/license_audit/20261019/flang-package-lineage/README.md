# Flang package and repaired runtime correspondence

This #1457 supplement recovers the exact cached Homebrew Flang 23.1.3 bottle
named in the retained macOS SciPy compiler-acquisition receipt. The
[inspection receipt](receipt.json) binds its complete archive hash, the selected
SciPy wheel, the unchanged [macOS SciPy ledger](../incorporation/scipy-macos.json),
the inspection code and the selected members. All inputs were rehashed before
and after inspection. No package was installed, built, imported or executed.

## What this recovery establishes

The recovered bottle has the independently recorded SHA256
`db8f5bba7c53468f87e62998bb8c7f7983d54ce918923d9f26df1b0555a705b1`.
Its runtime member is now available for comparison with the selected SciPy wheel's
`scipy/.dylibs/libflang_rt.runtime.dylib`. The
[passive comparison](runtime-comparison.json) preserves whole-file hashes,
every section record and changed load-command types:

- All nine file-backed sections match, including their bytes and recorded layout.
- Whole files differ. Differing bytes occur only within the Mach-O header/load-command
  or code-signature regions; no differing bytes occur outside those regions.
- Changed load-command types are `LC_ID_DYLIB`, `LC_SEGMENT_64` and
  `LC_CODE_SIGNATURE`. The comparison records both original layouts and names;
  it does not patch either file or assert cryptographic signature validity.
- The bottle's full [LLVM notice](LICENSE.TXT) is byte-identical to the
  [notice already shipped inside the selected wheel](wheel-LLVM-Flang-LICENSE.TXT).

The bottle's static runtime archive is also inventoried by exact member hash.
It is a package member, not an assertion that SciPy ships or links that static
archive. Selected binary members remain in local inspection evidence and are
not included in this portable packet.

This is later evidence for `compiler_runtime_components[0].limit` in the original
ledger. It supersedes only the earlier statement that the pre-repair package
runtime had not been recovered: the exact acquired bottle and its runtime are
now bound, with the above correspondence to the repaired wheel. It does not
rewrite original receipts or establish the complete historical source/object
mapping, every repair action or original build execution.

## Formula and compiler-dependency scope

The bottle's [complete formula](flang.rb) declares the LLVM 23.1.3 source archive
and its hash, as well as shared/static runtime build flags. These are literal
recipe declarations; Ruby was not evaluated, and neither declared source nor
patch inputs were newly downloaded.

Two separately pinned compiler-acquisition records supply additional evidence:

| Recorded dependency | Retained material | Scope |
| --- | --- | --- |
| LLVM 23.1.3_1 | [Formula](compiler-dependencies/llvm/formula.rb), [full notice](compiler-dependencies/llvm/NOTICE.txt) | The cached bottle matches the original acquisition hash. Its formula declares the same LLVM source release and an additional `Patches/llvm/pull-111397.diff` input. The patch and complete build inputs remain unrecovered here. |
| Z3 5.1.0 | [Formula](compiler-dependencies/z3/formula.rb), [full notice](compiler-dependencies/z3/NOTICE.txt) | The cached bottle matches its original acquisition hash and declares a pinned Z3 source archive. This is compiler-dependency evidence, not proof of Z3 incorporation into the SciPy wheel. |

These records do not replace the existing Apple Clang 21 / ld64 attribution for
SciPy's C/C++ build. Acquisition of LLVM 23 does not establish selection of its
C/C++ compiler, inclusion of all compiler tools, or redistribution of those tools.
Preserve all source-specific notice terms; this packet makes no licence election.

## Reproduction and integrity

The [helper](../../../../scripts/adhoc/recover_flang_package_lineage_20261019.py)
requires the exact retained bottle, wheel and ledger identities. It uses the
previously reviewed bounded archive reader and ARM64 Mach-O parser, checks
positive section coverage and overlapping ranges, and refuses changed pins,
ambiguous/linked selected members and existing destinations. The
[tests](../../../../tests/test_flang_package_lineage.py) cover those refusal paths,
changed runtime bytes, host/target distinctions and the committed packet.

Run the one-notice canary first, into a new owned directory:

```bash
uv run --no-sync python scripts/adhoc/recover_flang_package_lineage_20261019.py \
  --bottle /path/to/retained/flang-bottle.tar.gz \
  --wheel /path/to/retained/scipy-1.16.3+mga.flang1-cp313-cp313-macosx_26_0_arm64.whl \
  --output tmp/flang-notice-canary --canary
```

Then inspect the selected runtime members and optional compiler-acquisition
records through the same bounded archive-selection path:

```bash
uv run --no-sync python scripts/adhoc/recover_flang_package_lineage_20261019.py \
  --bottle /path/to/retained/flang-bottle.tar.gz \
  --wheel /path/to/retained/scipy-1.16.3+mga.flang1-cp313-cp313-macosx_26_0_arm64.whl \
  --llvm-bottle /path/to/retained/llvm-bottle.tar.gz \
  --z3-bottle /path/to/retained/z3-bottle.tar.gz \
  --output tmp/flang-full-replay --packet tmp/flang-portable-replay
```

The retained run used `tmp/flang-notice-canary-v2` followed by `tmp/flang-full-v2`;
both report unchanged input hashes. The canary's side effects were confined to
new notice/receipt files. The full run added only the selected raw members and
the portable packet. Original archives and selected candidate identities remain
unchanged.

The offline mode checks an independently reviewed receipt and retained material
bytes without reopening the original archives:

```bash
uv run --no-sync python scripts/adhoc/recover_flang_package_lineage_20261019.py \
  --verify-packet provenance/license_audit/20261019/flang-package-lineage \
  --reviewed-receipt-sha 6065973d8ec6ee72a412619cd0bbb13f5c13792f0e45f8d29ac2309377e41f48
```

`README.md` is the human-maintained exception to the generated payload set.
Receipt verification is recorded-byte integrity, not independent reconstruction
of extraction or original compilation. Original source/generated files, external
headers/SDKs, final source-to-object participation, publisher authentication and
delivery/licensing decisions remain separate. #1457 remains open.
