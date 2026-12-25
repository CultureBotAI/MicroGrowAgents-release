# Correlated Debian header link targets

This #1457 supplement retains seven header targets recovered on 2026-10-19 from
the exact archived `linux-libc-dev_6.12.111-1_all.deb`, SHA256
`b9055566f71a6fa2e818174dcc3622aa0fb5d16cdff1bc5346e52492ba27b57c`.
The package control declares source `linux` version `6.12.111-1`. This supplements
the [header crosswalk](../header-crosswalk/README.md); it does not rewrite that
packet or its original unresolved-link classification.

[review.json](review.json) binds the package, input crosswalk, Debian recovery
receipt, helper and every recovered file. Its seven source paths are under
`/usr/include/aarch64-linux-gnu/asm/`. Each archive link points to the same basename
under `usr/lib/linux/uapi/arm64/asm/` in the package: `bitsperlong.h`, `errno.h`,
`hwcap.h`, `posix_types.h`, `sigcontext.h`, `sve_context.h` and `types.h`.
The [targets](targets/) directory preserves their complete bytes, without altering
their notices or adding inferred terms.

Five targets carry the literal source marker `GPL-2.0 WITH Linux-syscall-note`.
`errno.h` and `types.h` are 31-byte wrappers containing only the corresponding
`asm-generic` include directive; this supplement assigns neither an invented
file-specific notice nor a package-level licence to those wrappers. The original
package/source notices remain in the [Debian header evidence](../debian-headers/README.md).

The status is **correlated package target bytes**. Matching the recorded package
version and archive does not prove equality with headers installed during the
historical build. Recorded include dependencies do not prove which inline code,
macros or templates survived compilation/linking. Historical installed-byte
equality and final machine-code survival remain unverified. This is not a licence
election, eligibility decision or release clearance.

The helper reads the package as an archive and resolves links only against its
member inventory. It never follows the links into the host filesystem, installs
the package or executes candidate binaries. The one-file canary resolved
`bitsperlong.h` and its saved hash before the seven-file run. The original package
and crosswalk remained unchanged.

To reproduce into a new, owned output directory, replace `/path/to/retained/`
with the location of the already retained package; the command downloads nothing:

```bash
uv run python scripts/adhoc/review_header_symlink_targets_20261019.py \
  --crosswalk provenance/license_audit/20261019/header-crosswalk/crosswalk.json.gz \
  --receipt provenance/license_audit/20261019/debian-headers/linux-libc-dev/receipt.json \
  --deb /path/to/retained/linux-libc-dev_6.12.111-1_all.deb \
  --output tmp/header-symlink-replay
```

The output directory must not already exist. Resolver regressions and the committed
receipt/target bindings can be checked without the local archive:

```bash
uv run pytest -q tests/test_header_symlink_targets.py
```
