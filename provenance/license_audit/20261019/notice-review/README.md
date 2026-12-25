# Source-notice review packet

This packet narrows evidence gaps under [#1457](https://github.com/CultureBotAI/MicroGrowAgents/issues/1457)
and prepares technical material for [#1462](https://github.com/CultureBotAI/MicroGrowAgents/issues/1462).
It is not an approved accompanying-notice collection or a compatibility determination.

- [Technical obligation inventory](technical-obligation-inventory.md): ten component
  entries, bound to the retained sources and wheels by [evidence records](evidence-bindings.json).
- [PostgreSQL origin recovery](postgresql-origin-recovery.md): immutable source history,
  retrieved mutable metadata and exact release declarations remain distinct.
- [Machine-readable source chain](postgresql-origin-resolution.json) and the exact
  [PostgreSQL 10.5 COPYRIGHT](PostgreSQL-10.5-COPYRIGHT.txt).
- [Technical reviewer decisions](reviewer-decisions.md): separates historical
  reconstruction, incorporation ambiguity and notice/delivery choices across the
  selected packages, without deciding compatibility.

The copyrighted notice is preserved unchanged. Its SHA256 is
`24cfc70cf16b3a23242c49ffce39510683bdd48cbedb8a46fe03976ee5f5c21e`.
It does not replace the libpg_query wrapper notice or the generated Bison parser's
grant and exception. Source-specific exceptions and unresolved selections remain
for the designated licensing reviewer.

Raw request receipts and source downloads are retained under
`tmp/notice-review-1462/` in the owned audit worktree and move with the audit's
retained handoff evidence on cleanup. Relative paths inside the JSON records name
that evidence root; they are not claims that those downloads ship with MGA.
The helper is `scripts/adhoc/recover_postgresql_notice_lineage_20261019.py`.
No software from the candidate was executed or redistributed for this recovery.
