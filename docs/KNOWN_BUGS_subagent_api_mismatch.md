# Known bugs: skill → subagent API mismatches (silently masked)

Surfaced while typing the lazy-init subagent attributes (mypy PR series). Several
skills call subagent methods that **don't exist** or with the **wrong signature**.
Every one of these calls sits inside a broad `try/except Exception`, so instead of
crashing they are **silently swallowed** — the affected analysis always returns
`'unknown'` / an `error` field and **has never actually run**.

These are real functional defects, not type noise. Fixing them changes behavior
and needs test coverage (the genome/FBA tests are data-gated), so they are
documented here rather than guessed at in a type-cleanup pass. The lazy-init
annotations were intentionally **not** applied to these files (they'd just add
`union-attr`/`call-arg` noise on top of the real bug).

## ✅ `skills/core/genome/analyze_genome.py` — FIXED
`GenomeFunctionAgent`'s methods are `def <m>(self, query: str, organism=None, …)`
— `query` was a **required positional** the skill omitted (the other kwargs were
all valid via each method's `**kwargs`). Fixed by passing `query` (defaulted to a
description) to all 5 calls: `find_enzymes`, `detect_auxotrophies`,
`find_transporters`, `find_cofactor_requirements`, `check_pathway_completeness`.

## ⛔ `skills/core/genome/compare_auxotrophy_methods.py` — BLOCKED (needs agent work)
Cannot be correctly fixed against the current agents; not a signature tweak:
- L122 `genome_agent.check_pathway_completeness(organism=…, pathway=…, gff3_path=…)`
  — missing `query`; should pass `pathway_id=` not `pathway=` (fixable, but see below).
- L134 `gapmind_agent.analyze_gaps(organism=…, target=compound, …)` — **no such
  method**, and there is no per-compound equivalent: `GapMindAgent` only does
  *bulk* `analyze_amino_acid_pathways(organism)`. Needs a redesign that calls the
  bulk method once and extracts per-compound gaps.
- L146 `gemsembler_agent.test_auxotrophy(…)` — the intended target
  `GEMsemblerAgent.detect_auxotrophies` is an **unimplemented stub** that returns
  `{"success": False, "error": "Method not yet implemented. Implement in Phase 5."}`.

⇒ The GapMind and FBA branches depend on agent functionality that doesn't exist
yet. Left as-is (dead-but-masked) until the agents provide per-compound gap /
auxotrophy APIs. Fixing just `check_pathway_completeness` in isolation would leave
the skill half-working, so it's deferred as a unit.

## ✅ `skills/analysis/experimental/growth_prediction_dashboard.py` — FIXED
- L130 `growthcodon_agent.predict_max_growth(…)` — **no such method.** Fixed to
  `predict_growth_cub(organism, temperature=…)` and corrected the result parsing
  (the value is nested under `result["data"]`, not flat).
- The GEMsembler `predict_growth` call is valid; added narrowing asserts in the
  helper methods (the agents are initialized in `execute()` but used in helpers).

## Suggested remediation (separate, tested effort)
1. Decide each skill's intent and call the real agent method with the right
   signature (usually: pass a `query` string + `organism`, drop the invented
   kwargs), or route through the agent's `run(query, …)` entrypoint.
2. **Narrow the `except`** — catching bare `Exception` is what hid these. Catch
   the specific expected errors so `AttributeError`/`TypeError` surface in tests.
3. Add a smoke test per skill that asserts a real (non-`'unknown'`) result on
   sample data, so the dead path can't silently return again.
