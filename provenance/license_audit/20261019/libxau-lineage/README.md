# Linux Pillow libXau source-package lineage

This supplement narrows the Linux `libXau` source-package gap in the retained Pillow
12.3.0 ARM64 wheel. It is passive package/source inspection, not a new build or an
independent verification of RPM signatures.

The exact AlmaLinux `libXau-1.0.9-3.el8.aarch64.rpm` declares
`libXau-1.0.9-3.el8.src.rpm` as its source. The recovered source RPM contains one
upstream archive and its release spec. The archive matches the SHA1 in the
[immutable AlmaLinux import](https://git.almalinux.org/rpms/libXau/src/commit/8daf81a9a5d02cd0adc0c28850b84914bae771d2),
and the spec is byte-identical to that revision's spec. There are no active patch
declarations or additional source-RPM payload files. The historical `Patch0` line
and application are comments. SHA256 values bind all retained inputs and files.

The release Makefile declares eight `Au*.c` library translation units and one
public header. `Autest.c` is a test program, and the man-directory Makefile is a
build/documentation input. These are source declarations; this investigation did
not recover an executed compiler command for each unit.

The exact wheel member and the recovered RPM library differ as whole files.
Twenty-one byte-bearing ELF sections match, including `.text`, `.rodata` and
`.note.gnu.build-id`. The `.bss` section has matching metadata but no stored file
bytes. The three differing sections are `.dynamic`, `.dynstr` and `.dynsym`.
This is strong, bounded payload correspondence consistent with dynamic-linking
repair; it is not a simulated auditwheel transformation or a complete
semantic-equivalence proof. It does not establish which RPM download was used by
the historical Pillow job or prove that the recovered spec was executed.

The package metadata calls its licence `MIT`. The retained upstream `COPYING`
contains the Open Group copyright and permission text plus an explicit
name-use restriction. Retain the full notice rather than replacing it with the
short package label. Source and binary-package copies of `COPYING` are recorded
separately. No legal clearance is asserted.

The receipt records hashes, complete regular-member inventories, the source
archive inventory, exact ELF section comparisons and limitations. Acquisition
receipts identify the original and final HTTPS URLs; mutable repository indexes
only locate the retrieved packages and are not historical execution evidence.
Raw RPMs and the source archive remain in the owned audit evidence, without
installation or execution. The complete compiler/header/link environment and
original image consumption remain unresolved.
