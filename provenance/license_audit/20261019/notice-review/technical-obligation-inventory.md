# Technical notice inventory for reviewer disposition

Prepared 2026-10-19 for #1457/#1462 from committed records at
`d031f6326f3ce23855ab6dd7acebb56f7cbc5353`. Read-only source inspection; no candidate
execution, redistribution, upload, upstream contact or licence election occurred.
This is a draft reviewer packet, not a notice bundle or a compatibility conclusion.
Exact archive, member and record bindings are in [evidence-bindings.json](evidence-bindings.json).

## Delivery boundary

The recorded proposal supplies MGA and installation instructions; customers obtain
dependencies and provide Python/OS. It does not establish that MGA currently
redistributes the inspected Matplotlib/DuckDB wheels. The record also does not settle
how customers will obtain the custom numerical wheels in the accepted candidate.
Hosting, mirroring, packaging or supplying those custom wheels would be a different
delivery path requiring its own artifact and notice inventory. Merely instructing a
customer to download dependencies does not establish combined-software compatibility.

Two distinct actions can proceed now: preserve exact source notices and record their
conditions; prepare a proposed notice collection for any future distribution. The
release reviewer must decide which conditions attach to the final delivery contract
and where the approved materials must accompany it. Do not describe the current audit
as having distributed or cleared that collection.

## Source-backed conditions that can already be recorded

| Component / evidence | Concrete condition in retained notice | Technical packet action | Reviewer boundary |
|---|---|---|---|
| Matplotlib core, E1 | Preserve the licence and copyright; the derivative-distribution condition requires a brief summary of changes. | Preserve existing wheel licence; identify any MGA packaging modifications separately. | Determine whether any changed artifact is actually distributed. This is not a replacement for nested notices. |
| AGG 2.4, E2/E3 | The permissive source grant requires its copyright notice in all copies; preserve its permission and warranty text. | Include the retained 2.4 notice with a source/member binding if distributing code containing it. | Preserve the 2.4 identity; later GPL AGG versions do not determine this source's terms. Exact historical linker selection remains incomplete. |
| FreeType 2.6.1 FTL route, E4/E5 | Source redistribution keeps FTL unaltered, original copyright notices, and documentation of changes. Binary redistribution requires a distribution-documentation acknowledgment of the FreeType Team's work. Promotional use of the other parties' names requires permission. | Prepare the FTL text, version-specific attribution and the recorded Matplotlib patch inventory. Preserve separately licensed gzip/zlib and other applicable source notices. | FTL is the audit's proposed route, not a final distributor election. Confirm applicable file exceptions and the acknowledgment's placement. Do not substitute Pillow's FreeType 2.14.3 notice. |
| Qhull 8.0.2, E6 | Keep copyright intact; distribute COPYING with copies or products containing Qhull; identify modifications by responsible person, date and reason; provide the original-source availability notice. | Preserve COPYING and the Matplotlib Meson overlay; document whether it changes Qhull itself. | A Qhull marker already occurs in the wheel licence, but compare the complete required text and modification/source notices before marking satisfied. |
| Tcl/Tk copied header, E7 | Keep existing copyright notices; include the copied notice verbatim in distributions. Different terms on modifications must be clearly identified where applicable. | Preserve the complete notice block from `_tkmini.h`, including disclaimers. | Header excerpts are already part of the source recipe; external Tcl/Tk runtime acquisition is a separate boundary. Do not infer runtime redistribution from dynamic lookup. |
| DuckDB libpg_query wrapper, E8 | BSD-3-Clause requires source notice retention and binary documentation/materials containing copyright, conditions and disclaimer; names may not be used for endorsement without permission. | Preserve the exact wrapper notice in a proposed binary notice collection. | It does not replace PostgreSQL-origin notices or the generated parser exception. |
| DuckDB generated Bison parser, E9 | The retained header states GPL-2.0-or-later with the Bison 2.2 special exception. The exception permits a larger work under chosen terms, subject to the parser-generator limitation; it can be removed for modified/redistributed skeletons. | Preserve the original copyright, grant and exception together; propose the matching licence text for review rather than dropping the exception or substituting a GCC exemption. | Reviewer must confirm applicability to the actual larger work and the chosen distribution form. The excerpt is not a blanket exception for other GPL components and does not itself establish CSS eligibility. |
| PostgreSQL-origin parser portions, E9 header and libpg_query source headers | Copyright attribution is present in retained derived files. E8's BSD wrapper licence is not the complete upstream PostgreSQL grant. | Preserve source-specific copyrights and the separately recovered [PostgreSQL 10.5 COPYRIGHT](PostgreSQL-10.5-COPYRIGHT.txt). | The [origin recovery](postgresql-origin-recovery.md) binds this notice to the documented parser-import source family. Later imports, exact compiled selection and delivery applicability remain open. |
| jemalloc, E10 | Subject to file-specific exceptions, BSD-2-Clause requires source copyright/conditions/disclaimer retention and reproduction in binary distribution documentation/materials. | Preserve the exact notice for the Linux wheel route. | Linux recipe and symbol evidence support inclusion; macOS release recipe excludes jemalloc. Do not apply the Linux inclusion finding to macOS solely because both wheels lack a notice marker. |
| ICU and nested data/software, E11 | ICU's main grant permits its notice with copies or associated documentation and restricts promotional name use. Its combined file also contains earlier ICU, dictionary, IPADIC/ICOT, timezone and double-conversion notices with their own terms. | Preserve the entire combined notice as a conservative proposed packet, rather than only the Unicode heading or a binary string. Record nested conditions for review. | Decide the exact included subset, any IPADIC/ICOT terms needing disposition, and whether the proposed full notice is adequate for the actual delivery route. A binary copyright hit is not complete notice coverage. |

## Existing wheel observations and unresolved decisions

The committed all-member scans inspect every non-directory wheel member, independent
of filenames and gitignore rules. Matplotlib's project and Qhull markers occur; the
tested AGG permission, FTL-title and Tcl-notice markers do not. DuckDB's tested Bison,
jemalloc and libpg_query markers do not occur; ICU copyright does occur in each native
binary. These are exact-marker observations within the four bound wheel archives,
not claims that alternative wording or external publisher documentation is absent.

The designated release reviewer still needs to decide:

1. The actual installation and custom-wheel delivery route, including the party
   supplying any altered or mirrored binary.
2. Licence alternatives and exceptions, especially FTL and Bison, without extending
   their scope to unrelated components.
3. Whether existing publisher materials plus a proposed supplemental collection
   satisfy the applicable conditions; exact pybind11 header provenance, later
   PostgreSQL-origin changes, full ICU content selection and historical object selection remain
   unresolved.
4. The final accompanying-document format and testable packaging contract. A future
   check can bind approved notice files to the selected wheel/source hashes and fail
   on missing files; it cannot prove legal sufficiency.

This focused inventory is not exhaustive for Matplotlib/DuckDB or the eighteen-package
candidate. Preserve the existing font/data licences and all other component notices.
The accepted candidate and scientific results are unchanged.

## Method and limits

Read the two committed component ledgers, their recorded complete-wheel scans, the
exact retained source notices and #1462. The source tree search for PostgreSQL grant
locators used `rg --no-ignore --hidden` and `find`, including ignored files, within
the retained DuckDB 1.4.3 source tree. It found derived copyright headers and the
wrapper licence; this packet makes no global absence claim about other repositories
or external upstream records. No new source interpretation is substituted for the
retained licence bytes. The separate PostgreSQL recovery uses the retained passive
helper; no candidate runtime behavior was changed.
