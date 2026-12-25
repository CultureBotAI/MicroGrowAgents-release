# Organism project input and output contract

For managed multi-organism storage and case ownership, see
[organism workspaces](ORGANISM_WORKSPACES.md). Its optional `workspace` object in frozen
`project.json` binds a case to its workspace UUID, organism, program and case directory;
the organism/medium/assay contracts below still apply.

The typed loaders in `microgrowagents.projects` implement the version-1 contract.
Unknown fields, duplicate YAML keys, nonfinite numbers, unsupported units and incomplete
required inputs fail. See the [runbook](APPLY_MGA_TO_NEW_ORGANISM.md) for examples.

## Organism profile

| Field | Requirement |
|---|---|
| `id`, `name`, `strain` | Required nonempty strings. Portable IDs begin with a letter/digit and contain letters, digits, underscore, dot, colon or hyphen. Quote numeric strain names. |
| `conditions` | Required nonempty mapping of strings or finite numbers. Numeric `ph`, if present, lies in [0, 14]. |
| `purpose` | `design` (default) or `software_verification`. |
| `endpoint` | Optional response definition; required for numerical literature-evidence admission. |
| `taxon_id` | Optional `NCBITaxon:<digits>`. |
| `genome_id`, `assembly_accession` | Required together for annotations. The case loader uses the genome ID exactly, including dots. |
| `biosample` | Optional sample identity; no online metadata lookup. |

The profile asserts identity. Sequence/annotation checks establish internal consistency,
not independent strain authentication.

## Starting medium

YAML requires `id`, `name` and a nonempty `components` list. Component IDs and
case-insensitive names must be unique.
Variable ingredient IDs cannot be `candidate_id`, `condition_id` or `admissible`,
which are reserved columns in the design archive.

| Component field | Requirement |
|---|---|
| `id`, `name` | Required stable ID and name. ChEBI IDs are accepted; names are not automatically resolved. |
| `concentration`, `unit` | Required finite nonnegative final concentration. Units: M, mM, uM, nM, g/L, mg/L, ug/L, %w/v. Micro symbols normalize to u. |
| `roles` | Required nonempty unique list: carbon_source, nitrogen_source, phosphorus_source, sulfur_source, energy_source, buffer, salt, trace_element, metal, vitamin, cofactor, water, other. |
| `fixed` | Required boolean. Fixed components cannot have variable bounds. |
| `bounds` | Variables need min, max, basis, reference, reviewed_by for design. Require 0 ≤ min < max and starting concentration inside the interval. Missing bounds block design. |
| `molecular_weight` | Optional positive g/mol; required for mass/molar conversions. |
| `stock_concentration`, `stock_unit` | Optional pair. Converted stock concentration must reach the requested final maximum. No dispensing-volume or combined stock-volume calculation is implied. |
| `elements` | Optional element-to-nonnegative-integer atom counts. Required for every ingredient in elemental constraints. Declare the correct salt/hydrate formula. |
| `cofactors` | Optional unique nonempty identifiers; supplied coverage is not biological sufficiency. |

Bound basis is `operator`, `evidence` or `corpus`. Operator choices need a reference
and reviewer. Evidence references a record ID below. Current corpus claims do not
support numerical cultivation bounds; that basis remains blocked.

CSV columns are:

```text
id,name,concentration,unit,roles,fixed,min,max,basis,reference,reviewed_by,molecular_weight,stock_concentration,stock_unit,elements,cofactors
```

Optional columns may be omitted. Use lowercase true/false, `|` between roles/cofactors,
and a JSON object in a quoted CSV cell for elements. The medium ID/name is the filename
stem. Both exact source bytes and canonical YAML are preserved.

## Scoped local evidence

Evidence YAML requires integer `schema_version: 1` and a `records` list. Each record
has these fields (numbers below illustrate syntax, not cultivation advice):

```yaml
schema_version: 1
records:
  - id: reviewed_range
    ingredient_id: YOUR_INGREDIENT_ID
    min: 0.5
    max: 2.0
    status: approved
    reviewed_by: reviewer identifier
    permitted_use: cultivation_bound
    scope:
      organism_id: YOUR_ORGANISM_ID
      strain: YOUR_STRAIN
      conditions: {temperature_c: 30, oxygen: aerobic}
      endpoint: YOUR_ENDPOINT
      unit: mM
      concentration_basis: final
    source:
      id: source identifier or DOI
      extent: primary_full_text
      locator: table/page/protocol location
      file: sources/inspected.txt
      sha256: REPLACE_WITH_SHA256
```

Status may be approved or excluded. Admission requires cultivation_bound,
primary_full_text or primary_protocol, matching ingredient and exact scope, and
proposed bounds contained in the reviewed interval. Source paths must stay beneath the
evidence YAML directory; copied artifacts are hash-verified. Review labels do not
authenticate a reviewer's identity.

Optional maintained corpus selection pins directory, version and ledger SHA256.
Invalid versions/hashes fail; the ledger and declared review dependencies travel with
the case. It cannot silently substitute legacy CSV ranges.

## Constraints

Constraint YAML requires integer `schema_version: 1` and `constraints`. Every rule
has unique id, kind, min, max, reference and reviewed_by.

- `linear`: add `coefficients` mapping exact ingredient IDs to numeric weights,
  and a concentration `unit`. Convert to that unit before summing.
- `element_ratio`: add `numerator` and `denominator` element names. Sum molar
  concentration × atom count over all ingredients, including fixed salts. Nonpositive
  denominators exclude candidates. This is supplied elemental amount, not assimilation.

All constraints apply together. Excluded candidates remain archived; too few valid
candidates stops design. Missing molecular weights or elemental declarations fail
instead of invoking ingredient-name heuristics.

## Optional annotations and model

FASTA and GFF3 must be supplied together. FASTA needs unique nonempty contigs of
nucleotide IUPAC characters. GFF3 needs valid nine-column rows, unique feature IDs,
matching contigs and coordinates within the sequence. The case uses the explicit
genome ID; the legacy bulk loader derives IDs before the first filename dot and rejects
collisions before writes.

SBML and exchange YAML must be supplied together with the metabolic extra installed.
The map requires:

| Field | Meaning |
|---|---|
| `schema_version` | Integer 1. |
| `organism_id`, `strain` | Exact profile identity. |
| `model_sha256` | Hash of supplied SBML bytes. |
| `reviewed_by`, `reference` | Reviewer and applicability reference. |
| `flux_unit` | Exactly mmol/gDW/h. |
| `objective` | Existing model reaction ID to maximize. |
| `exchanges` | Records with ingredient_id, exchange reaction_id and nonnegative max_uptake; no duplicated ingredient/reaction. |
| `omitted_components` | Every unmapped ingredient ID with an explicit omission reason; empty mapping if none. |

Every component must be mapped or omitted. The operator reviews limits for the declared
conditions; the adapter does not model pH/temperature or concentration-to-flux kinetics.
It replaces the medium before GLPK optimization and records case provenance. See
[COBRApy medium semantics](https://cobrapy.readthedocs.io/en/0.26.3/media.html).

## Scalar response contract

Response YAML requires integer schema_version 1 and instrument, assay, endpoint, unit,
wavelength_nm (number or null), time, time_unit, control_correction, missing_policy
and inclusion_rule. The inclusion rule is exactly `all_declared_scalar_observations`.

Results CSV requires sample_id, condition_id, block_id, role, value and every
instrument/assay/endpoint/unit/wavelength/time field. Use exact registered identities
and metadata. Empty wavelength cells match null. There is one scalar value per sample.
Unknown/duplicate samples, changed sample membership or incompatible assay metadata
fail. Optional replicate and organism_id columns are also checked when supplied.

- `missing_policy: error` rejects absent samples/values; `record` records missingness.
  Missing values do not become zeros.
- `control_correction: none` summarizes measured values.
- `plate_mean_blank` subtracts the finite blank mean per execution block. Design needs
  `--blank-controls`. These controls are uninoculated starting medium, not blanks
  matched to each varied composition. Every measured block requires a finite blank;
  the operator must review the correction's applicability.

No curve fit, quality threshold or extra exclusion is inferred. Summaries contain
observed/planned/missing counts, mean and sample standard deviation. Standard deviation
is undefined for one observation. Original bytes, adjusted values, contract and hashes
remain together.

## Lifecycle and provenance

```text
case/
  project.json
  input_manifest.json
  inputs/                  # frozen scientific inputs and imported-row fingerprint
  state/case.duckdb         # standard tables plus execution provenance
  cache/
  provenance/
  outputs/<run_id>/         # candidates, design, formulations, samples, factors, run.json
    analyses/<analysis_id>/
```

Case/run/analysis creation refuses existing destinations. Consumers verify inputs and
scientific database rows; successful designs/analyses verify again before publication.
Revised inputs require a new case. Hashes check integrity, not an authenticated signature.
Keep the complete directory and recorded environment for replay.

Automatic acquisition, literature curation, reconstruction and adaptive next-round
optimization are not case capabilities. Legacy organism-specific agents keep their
documented assumptions.
