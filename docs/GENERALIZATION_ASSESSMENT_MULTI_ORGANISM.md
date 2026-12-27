# MGA Multi-Organism Generalization — Strategy Assessment

**Assessment baseline:** the 2026-09-20 assessment
of `3d0b08e7a36946647dd7a60b6fd2535de016db20`.
**Scope:** one explicitly identified organism and one submitted starting medium per case.

MGA implements an organism-independent case workflow: arbitrary medium import,
reviewed bounds, isolated state, numerical designs and declared scalar response summaries.
Optional adapters load supplied bacterial annotations or evaluate a supplied metabolic
model. These capabilities do not establish growth or infer an optimum from annotations.

Use the [runbook](APPLY_MGA_TO_NEW_ORGANISM.md) and [input contract](ORGANISM_PROJECT_FORMAT.md).
Evaluate each new-organism workflow within its own case. The original July
assessment remains in [PR #67](https://github.com/CultureBotAI/MicroGrowAgents-dev/pull/67).

The [organism/program namespaces](ORGANISM_WORKSPACES.md) add
explicit protected legacy roots and case ownership checks. Each non-AM1 program owns its
scientific intake and validation sequence in its own workspace outside this repository.
These storage additions do not supply a validated medium, metabolic model or fermentation
controller for any organism.

## Work incorporated since July

| Existing work | How this implementation uses it |
|---|---|
| Packaged CLI, optional extras and release checks (#613, #618, #629) | Extends the existing Click application; lazy numerical/model imports; packaged examples. |
| Database construction and reload fixes (#436, #450, #453, #454, #510) | Reuses the schema and annotation loader with a private database per case. |
| Provenance execution and migration (#482, #487, #488, #699, #702) | Case-local design, response and model sessions; dependency capture migrated to `importlib.metadata` for the locked environment. |
| Failure reporting and capability classification (#619, #787, #806) | Explicit unavailable capabilities; no bounds or results from held-back agents. |
| Reviewed ingredient corpus (#921, #924, #941) | Pins ledger/version/hash and copies review dependencies. Current corpus claims authorize no numerical cultivation bounds. |
| Assay contracts, candidate archives and frozen-baseline checks | Full candidate membership, input checksums and explicit response semantics; no inherited AM1 thresholds. |

## Implementation against the plan

| Priority | Implemented behavior | Boundary or remaining work |
|---|---|---|
| 1. Input contracts | Strict typed YAML/CSV loaders; explicit strain, conditions, units, fixed/variable factors, reviews and optional assembly identity. `ProjectContext` confines paths and freezes inputs. | Chemical/source applicability remains operator review; a reviewer string is not authentication. |
| 2. Identity and isolation | Exact genome IDs precede name lookup; unknown, empty and ambiguous names fail. Skill preflight honors its database. Bulk filename collisions fail before writes. Scientific rows and inputs are fingerprinted. | Legacy interfaces retain campaign defaults; use case commands for this isolation contract. |
| 3. Medium import | Submitted compositions populate standard tables. Role/cofactor coverage derives from submitted components. YAML and CSV supported. | No automatic chemical-name resolution, essentiality inference or missing-ingredient recommendation. |
| 4. Evidence admission | Case recommendation, formulation output and constraints share reviewed factor bounds. Local evidence requires inspected bytes, hash, locator, endpoint and exact identity/condition/unit scope. Excluded/missing evidence blocks design. | Legacy formulation, cofactor and metabolic-source agents are not migrated or invoked by case commands. |
| 5. Design | Existing MaxPro engine on normalized factors; linear and elemental-ratio filters; archived candidates, exclusions, selected IDs, recipes, replicates, seed, quality, source hashes and versions. | Execution blocks are randomized groupings, not block-optimal designs. No biological performance prediction. |
| 6. Optional inputs | Real FASTA plus matching Bakta GFF3 and explicit genome ID; supplied SBML plus complete exchange/omission map; no metadata lookup or shared cache. | Supplied assembly provenance is checksummed, not authenticated. Acquisition, reconstruction, literature review and held-back agents remain external work. |
| 7. Responses/iteration | Scalar adapter checks identities, instrument, assay, endpoint, channel, time, units, missingness and declared blank correction; retains received bytes and provenance. | No curve fitting, Bayesian next-round selection or implicit quality filter. Revised conditions/bounds require a new case. |
| 8. CLI/examples | Packaged examples for two non-AM1 identities run without campaign data, private services or model APIs. Validation reports capability readiness. | Software fixtures are not cultivation protocols or biological validation. |

## Supported commands

```text
microgrowagents project-example --organism ecoli --out example-inputs
microgrowagents init-project --organism organism.yaml --medium medium.yaml --out case
microgrowagents validate-project case
microgrowagents recommend case
microgrowagents design case --n 16 --seed 42 --run-id round1
microgrowagents analyze-project case --run-id round1 --results results.csv --analysis-id observed
microgrowagents project-fba case
```

`recommend` reports an admissible design domain and supplied composition coverage.
It does not rank media by predicted growth. FBA evaluates a supplied model under
reviewed uptake limits; flux bounds are not inferred from concentrations.

## Validation and further evaluation

Tests exercise two isolated databases, exact genome resolution, custom skill preflight,
strict provenance, unit conversions, evidence exclusion, candidate membership, annotation
import, supplied-model feasibility, scalar response joins and both packaged examples.
Fixtures use real small files/databases and a deliberately minimal model.

Scientific evaluation still needs a real strain, independently reviewed starting medium
and applicable bounds, relevant annotation/model evidence, and observed outcomes under
a declared assay. This is distinct from software validation. Organism-specific modules
remain explicitly applicable extensions; frozen campaign inputs stay intact for replay.

References: [agent inventory](architecture/agent_inventory.md),
[ingredient evidence](INGREDIENT_CORPUS.md), [failure reporting](EXCEPTION_HANDLING.md),
[provenance](PROVENANCE_MANIFEST.md), [instrument/assay map](INSTRUMENT_ASSAY_MAP.md).
