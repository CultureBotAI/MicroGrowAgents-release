# Versioned ingredient evidence

The current bundle is
[2026-09-19.1](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/corpus/ingredient_properties/2026-09-19.1/manifest.json).
It separates historical annotations from prospectively usable evidence, preserves
all 403 historical assertion IDs including failed ingredient-name matches, and is
Codex/OpenAI-assisted source curation, not independent human validation.

[2026-09-17.1](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/corpus/ingredient_properties/2026-09-17.1/manifest.json)
and its 388-row original-component gap register remain unchanged. The follow-up
adds 49 scoped descriptions, bringing the total to 231 claims across the same
403 historical rows. It retains seven conflicts, three unsupported assertions,
16 unresolved original properties and two confirmations of existing scoped claims.
The 77 reviewed rows are not a count of resolved component gaps. Only row 45's
specific first/second phosphoric-acid dissociation observations close its prior
gap; the amended register contains 387 rows. No numerical constraint is authorized.

[2026-09-16.1](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/corpus/ingredient_properties/2026-09-16.1/manifest.json)
is preserved as first published. It differs only in the gap register: see
[What a gap records](#what-a-gap-records).

The bundle contains:

| File | Ownership and purpose |
| --- | --- |
| `historical.csv` | Exact historical input, SHA-256 `67e0fe413ac879005eb878f49879e54b1673ec8299dba729bb3bed184918804e`; never regenerate |
| `historical_rows.json` | Extracted full assertions, original citations/lexical labels, prior source review, logical frozen-input hashes |
| `source_records.json` | Original and replacement identities, access limitations, retained-source artifact names and hashes |
| `curation.json` | Explicit new decisions, component accounting, located paraphrases, scope, permitted use and evidence gaps |
| `followup_review.json` | Portable dated review records for 77 rows, including source identities, actual extents, locators, paraphrases and remaining needs |
| `conversion_checks.json` | Hydrate/elemental-mass arithmetic and its assumptions |
| `ledger.json` | Generated join of originals, sources and new decisions; the selected input to consumers |
| `overlay.json` | Generated prospective retrieval view, preserving exclusions and row IDs |
| `remaining_evidence.json` | Generated row-level missing evidence and search/access account |
| `manifest.json` | Generated input/output hashes, counts and transition table |

**Who wrote the historical notes.** The notes in `historical.csv` appear to have been drafted by
an AI model, and many of their citations do not support them. The
[label of 2026-12-04](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/ingredient_tables_label_2026-12-04.json)
says so and lists the identical copies of the table.

**Citation updates (2026-12-04).** The tables keep their bytes. Their
[citation updates](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/deposit/ingredient_citation_updates_2026-12-04/README.md)
are published beside them. For each cited statement they say whether its DOI exists, list any
notice Crossref gives for it, and say whether this review used the cited paper, another paper or
none. They cover this table and the original sheet. A different paper is only a candidate until a
person has checked it.

The separate [validation record](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/provenance/corpus/ingredient_properties/validation_2026-09-16.json)
records executed checks, frozen-input verification and environment-dependent gate
limitations **for 2026-09-16.1**; its `version` and `command` fields name that bundle.
No separate validation record exists for 2026-09-17.1, whose amendment is covered by
`tests/test_ingredient_corpus.py` and by deterministic `--check` regeneration.
The new follow-up is covered by `tests/test_ingredient_corpus_followup.py`, including
producer, check and runtime rejection of inconsistent review dependencies.

Source hashes identify retained evidence; they do not imply that copyrighted full
texts are redistributed here. Every adopted claim includes a primary identifier,
title/URL through its source record, actual evidence extent, locator, paraphrase,
and explicit scope. Unknown scope is recorded as unknown. Bibliographic metadata,
retrieval success and the old lexical `SUPPORTED` label are not scientific support.
Counterexamples remain distinct from supporting citations. Prior review statements
are preserved as prior review, including proposals not adopted in this version.

The new curation pins `followup_review.json` and the prior version's `curation.json`
as review dependencies. Each amended row resolves to the same prior historical row
and a follow-up record by canonical SHA-256. Historical access attempts remain in
the pinned prior curation; current access attempts are recorded on the amended row.
Source links must resolve to the associated reviewed rows and bibliographic identity.
Supporting paraphrases are stored on adopted claims; separate review-only evidence
retains the unadopted context and counterexamples. The review sidecar preserves the
full dated follow-up records without duplicating them into every generated row.
Separate adoption bindings in that sidecar retain each claim's complete reviewed
evidence tuple, including its inspected extent, locator, paraphrase and access
qualification. All consumers enforce the exact row-specific binding; an abstract
cannot become full-text evidence by changing a curation field. These explicit
adoption judgments preserve the dated raw review fields, and are not inferred
from access-narrative keywords or source-wide aggregate extents.
Build, check and runtime selection all enforce these links, parse their JSON, and
reject malformed, missing, duplicated or inconsistent references. Relative paths
must remain inside the selected corpus family; arbitrary external workspaces are
not dependencies. These checks enforce provenance, not scientific correctness.

## What a gap records

`evidence_gaps` describes **what remains unestablished about the original
assertion**, not only about the narrower claim adopted in its place (#923). A row
can therefore retain an annotation at its supported scope and still report a
residual gap, and rows in that position do appear in `remaining_evidence.json`.

A gap is recorded when the adopted evidence does not establish the assertion **as
stated**, in one of three ways:

| failure | example |
| --- | --- |
| a named component is unaddressed | row 277 names tungsten-specific enzymes; the retained abstract establishes tungsten-dependent systems but not whether each enzyme can substitute molybdenum |
| the compound tested differs from the one annotated | row 180 annotates `FeSO₄·7H₂O` as a trace element; the evidence used ferric iron supplied as Fe(III) oxalate |
| a medium role remains broader than the tested organism-dependent evidence | row 202 annotates `Trace Element (Mo)`; molybdenum is established as a cofactor for particular *E. coli* enzyme systems, and no medium-level growth requirement follows |

An assertion that is organism-independent chemistry, established by
organism-independent evidence, records **no** gap even when its adopted claim
carries a scope hedge of its own. `pH Buffer` (row 1) and `Vitamin/Cofactor
Precursor` (rows 303, 322) are established as stated. A claim's hedge is a
statement about the evidence, not a component of the annotation, and must not be
read back into the annotation.

The same rule protects other supported qualitative annotations. Row 134 names
CitM/CitH substrate specificities; it does not assert identical transport by every
CitMHS-family protein or transfer to AM1. Row 280 identifies a TunR family in
sulfate-reducing bacteria. Its [primary abstract](https://pubmed.ncbi.nlm.nih.gov/23913324/)
reports comparative reconstruction of 40 family members alongside direct assays
in *D. vulgaris*; it is not single-organism-only evidence. Row 296's methanol
oxidation and growth evidence already addresses its qualitative C1-metabolism
component. None of these annotations asserts universal functional validation or
a complete pathway account, so none receives a gap for those stronger claims.
Their adopted scopes and exclusion from numerical constraints remain unchanged.

Every gap text is grounded in the row's own `prior_audit.supported_revision`, so
no gap contradicts what that row's audit already established. All 20
`retain_scoped` rows carry `prior_audit.outcome` `VERIFIED`; recording a gap
narrows the scope of what was verified, it does not withdraw the verification.

Applying the rule moved 5 retained rows into the register, which holds 388 rows in
2026-09-17.1 against 383 in 2026-09-16.1. Nothing else changed: dispositions,
adopted claims and `constraint_admissible_rows` are identical between the two
versions, and the frozen inputs are byte-identical. An amendment that also
re-adjudicated a row would have to say so.

## Admissibility

Schema 1 permits primary descriptions and observations at their exact recorded
scope. Secondary material permits background only. Applying an observation requires
every recorded scope dimension: element, chemical form, organism, strain, genotype,
endpoint, concentration basis, units and conditions. Unknown fields do not act as
wildcards. Descriptive retrieval includes scope and must not be interpreted as
permission to transfer an observation to another organism or condition.

This version authorizes **no numeric constraints**, factor exclusion rules or growth
optima. A recipe dose, tested condition, purified-protein dissociation constant,
intracellular quota, or bactericidal assay cannot silently become an allowable
growth range. Future authorization of bounds requires a separately reviewed schema
and version with bound-specific evidence. Scientific gaps and software exclusions
are different outcomes: excluding an assertion does not make it false or close its
evidence gap.

Specific corrections include WtpA affinity versus culture tungsten, ferric-iron
studies misapplied to methanol, La versus Nd responses, nitrate versus chloride
formulations, nanoparticle versus dissolved-salt toxicity, and primary attribution
for transport experiments. The cobalt SL-10 source specifies 190 mg/L hydrate stock
and a 1 mL addition; the inspected paragraph does not explicitly specify final
make-up volume. The approximately 0.79857 uM calculation is conditional on 1 L final
volume and is not adopted as a verified working concentration. The rare-earth MBC
conversions retain nominal elemental mass, nitrate hydrate, organism, 24-hour
exposure, 2% NaCl and the colony-formation endpoint.

## Selecting and rebuilding

`CorpusSelection` in [corpus.py](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/src/microgrowagents/corpus.py) requires a directory,
version and expected ledger hash. Obtain the expected hash from the reviewed,
version-controlled manifest. A missing file, version mismatch or altered ledger
raises; there is no fallback to an uncorrected file or cache.

The existing concentration consumer accepts the same selection through its
`corpus_selection` constructor argument. The CLI exposes it explicitly:

```bash
uv run microgrowagents gen-media-conc Methanol --mode ingredients --format json \
  --corpus-directory provenance/corpus/ingredient_properties/2026-09-19.1 \
  --corpus-version 2026-09-19.1 --corpus-sha256 EXPECTED_LEDGER_SHA256
```

An exclusion returns nonzero status and structured diagnostics, null bounds, row
IDs, reasons, version and hash. It uses `report_degraded_operation()`;
`MGA_STRICT_FAILURES=1` raises with the evidence exclusion as its cause. This path
does not open the historical DuckDB database or call prediction fallbacks.
Only explicit ingredient mode is supported; unmigrated medium expansion is rejected.
Names must match exactly; unmatched names produce a diagnostic, never a guessed
chemical match.

Rebuild only the new version's generated views after reviewing its scientific
inputs. Do not run historical enrichment, database or evidence-freeze generators:

```bash
uv run python scripts/provenance/build_ingredient_corpus.py \
  provenance/corpus/ingredient_properties/2026-09-19.1
uv run python scripts/provenance/build_ingredient_corpus.py \
  provenance/corpus/ingredient_properties/2026-09-19.1 --check
uv run pytest -q tests/test_ingredient_corpus.py tests/test_ingredient_corpus_followup.py
```

Generation is deterministic and performs no retrieval, model calls or scoring.
The checked-in extracted originals and explicit curation records are sufficient;
generation does not require an external workspace. Amendments should create a new
version and preserve this version's ledger and original bytes. Historical replay
can obtain hash-checked bytes with `CuratedCorpus.historical_bytes()`; the existing
loader's behavior and defaults remain unchanged.

## Dependency boundary

The following paths were traced in source and an ignored/hidden-inclusive local
artifact inventory. A CSV correction alone would not update them.

| Producer / consumer | Data path and effect | Prospective status |
| --- | --- | --- |
| `scripts/schema/add_role_columns.py` | Raw properties CSV to processed CSV with roles | Historical input retained; not regenerated |
| `database/loader.py::_load_mp_medium_template` | Raw CSV to DuckDB `ingredient_effects`; parses Lower/Upper Bound into numeric columns and includes toxicity and cellular roles | Existing database is historical; selected corpus bypasses it |
| `GenMediaConcAgent` | `ingredient_effects` to ranges, then heuristic/transport adjustment and recommendations | Explicit selection integrated; exclusions prevent all legacy range and default paths |
| `cli.py::gen_media_conc` | Concentration output to users and sensitivity pipeline | Explicit selection integrated; nonzero excluded result prevents successful pipeline input |
| `MediaFormulationAgent` | Concentration agent plus raw CSV precipitation/antagonism compatibility notes and other validators | Legacy workflow unchanged; requires separate prospective migration before curated formulation use |
| `MetabolicSourceAgent` | Raw CSV metabolic roles select carbon/nitrogen/sulfur/phosphate factors | Legacy workflow unchanged; no claim of curated factor selection |
| `MediaPhCalculator` | Separate hard-coded pKa constants and prediction-supplied pKa feed pH estimates; no direct properties-CSV dependency found | Constants unchanged; curated concentration path never reaches this calculation |
| `SQLAgent` | Direct `ingredient_effects` and `chemical_properties` queries | Historical database access; not a curated constraint API |
| `scripts/export/export_tsv_tables.py` | Raw CSV to normalized property/range TSVs and prediction exports | Would need distinct versioned outputs; not regenerated |
| `scripts/export/export_organism_tables.py` | DuckDB effects joined into organism exports | Would need a separate curated database/export version |
| `scripts/generate_ingredient_cofactor_mapping.py` | Raw CSV to `data/processed/ingredient_cofactor_mapping.csv` | Historical classification artifact; not regenerated |
| `scripts/prereg/freeze_evidence.py` and preregistered consumers | Raw/processed properties to frozen evidence snapshot and completed analyses | Frozen; not rerun, rescored or changed |

The local database `data/processed/microgrow.duckdb`, alternate-ingredient tables,
cofactor mapping, and ingredient embedding caches were found in the canonical
checkout. The `data/cache/embeddings/combined_ingredients.npz`, ChEBI and MediaDive
embedding files do not become curated evidence by sharing ingredient identities.
No property-assertion index dependency was found in the searched service/utility
source, including ignored files; these caches were not independently validated or
rebuilt. The new overlay is the only prospective derived retrieval artifact needed
for the integrated path. Other consumers must migrate explicitly, with separate
artifact versions, before claiming to use this corpus.
