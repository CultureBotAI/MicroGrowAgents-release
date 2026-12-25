# PostgreSQL notice origin recovery

Technical addendum for #1457/#1462, 2026-10-19. This narrows the PostgreSQL notice
binding left open in `technical-obligation-inventory.md`; it does not establish
exact compiler inclusion or licensing clearance.

## Recovered chain

1. The retained DuckDB 1.4.3 source archive is pinned at SHA256
   `fea43e03604c713e25a25211ada87d30cd2a044d8f27afab5deba26ac49e5268`.
   Its `external/duckdb/third_party/libpg_query/README.md` names the pganalyze
   parser and documents DuckDB's extensive changes. The README is byte-identical
   to the file at DuckDB release commit
   `d1dc88f950d456d72493df452dabdcd13aa413dd` (SHA256
   `8cd149c64ad9143762ea813de8dcd2df5bd8063a06d523c14d3424736415886d`).
2. DuckDB import commit
   [`5980014cec927393b677e018c65ba088ddadb877`](https://github.com/duckdb/duckdb/commit/5980014cec927393b677e018c65ba088ddadb877)
   records the move to PostgreSQL 10.x. The retrieved body of
   [PR 137](https://github.com/duckdb/duckdb/pull/137) explicitly identifies
   libpg_query revision `0f8ad86f7be19ed7f34c4d440a2256ab583e64bf`.
   The merge commit is immutable source history; the PR body is mutable GitHub
   metadata retrieved and hashed now. Do not describe that body as an immutable
   historical execution receipt.
3. At that exact libpg_query revision, the
   [Makefile](https://raw.githubusercontent.com/pganalyze/libpg_query/0f8ad86f7be19ed7f34c4d440a2256ab583e64bf/Makefile)
   declares `PG_VERSION = 10.5` at line 8 and the corresponding official source
   download at line 51. `pg_query.h:51-53` and
   `src/postgres/include/pg_config.h:764-776` independently declare PostgreSQL
   10.5 and version number 100005. These are source declarations, not proof that
   any particular DuckDB binary executed that generator.
4. The pinned libpg_query README's licence section distinguishes PostgreSQL server
   code under the PostgreSQL licence from other code under BSD-3-Clause. The
   official PostgreSQL `REL_10_5` tag resolves to commit
   `4191e37a9a1fb598267c445c717914012d9bc423`; that commit's `configure.in:20`
   declares 10.5. Its immutable
   [COPYRIGHT](https://raw.githubusercontent.com/postgres/postgres/4191e37a9a1fb598267c445c717914012d9bc423/COPYRIGHT)
   is 1,192 bytes, SHA256
   `24cfc70cf16b3a23242c49ffce39510683bdd48cbedb8a46fe03976ee5f5c21e`.

The recovered PostgreSQL grant permits use, copying, modification and distribution
subject to retaining its copyright notice, permission paragraph and two disclaimer
paragraphs in copies. It is a separate proposed notice entry from libpg_query's
BSD wrapper and the generated Bison parser's GPL grant with its special exception.
The BSD wrapper licence at the cited libpg_query revision has the same grant text
as the retained DuckDB copy, but differs by one trailing newline; byte equality is
not claimed.

## Disposition and limits

The PostgreSQL 10.5 COPYRIGHT can now be supplied to the release reviewer as the
source-backed notice for the documented parser-import origin. The release reviewer
still decides the actual accompanying materials and their applicability to the
selected delivery route. Do not close #1457 or #1462 from this recovery alone.

The available chain does not prove that every current DuckDB parser file derives
only from that revision, identify every subsequent borrowed change, or establish
which objects/sections survived linking. The source explicitly describes extensive
modification. The exact import-pin link depends on the retained PR metadata; the
immutable import commit names the broader 10.x family. Source-version agreement is
not substituted for source-to-object evidence.

## Retained evidence and verification

`postgresql-origin-resolution.json` binds the essential records. The retrieval helper
is `scripts/adhoc/recover_postgresql_notice_lineage_20261019.py`. Each successful
request batch has an exclusive `receipt.json` recording requested URL, resolved URL,
file hash, size and the helper hash. Fetched source files use complete commit IDs;
tag/branch resolution and PR API responses retain their metadata limitations.

The local canary scanned every regular member in the retained parser subtree directly
from the pinned archive, including content that ordinary Git searches could ignore.
Its version-like hits were historical comments, not selected-version declarations.
Canary side effects were the new receipt/member inventory and the owned worktree's
previously absent virtual environment. No dependencies or candidate software were
installed or executed. Subsequent requests used new output directories.

The first import retrieval attempted a README that the import commit had removed,
and received HTTP 404. Its partial files remain at `postgresql-import-v1/`; it is
not a complete receipt and is not used as the final binding. The corrected batch
at `postgresql-origin-records-v2/` retains the complete evidence. No command was
denied by approval review. No files under the maintainer checkout were modified.
