# Applying MGA to a New Organism — Runbook

This runbook describes the isolated organism-project workflow.
The [assessment](GENERALIZATION_ASSESSMENT_MULTI_ORGANISM.md) records scope
and limits; the [input contract](ORGANISM_PROJECT_FORMAT.md) defines accepted formats.

For a real non-AM1 program, use the [managed workspace commands](ORGANISM_WORKSPACES.md).
Each program's plan, inputs and results live in its own workspace outside this repository.
The standalone examples below remain software checks; they do not supply scientific inputs.

## 1. Install and record the source revision

Use a source checkout containing the project commands shown below.

```bash
uv sync --extra analysis
uv run microgrowagents --help
git rev-parse HEAD
```

Record the revision. Add `--extra metabolic` when supplying SBML. Both console-script
spellings use the same CLI. Case commands make no LLM, metadata or private-service
requests and require neither campaign data nor `just build-db`.

## 2. Run the packaged software example

Choose new paths. These bounds and assay values test software, not cultivation.
`bacillus` supplies a second organism identity using the same synthetic composition.

```bash
uv run microgrowagents project-example --organism ecoli --out example-inputs
uv run microgrowagents init-project \
  --organism example-inputs/organism.yaml --medium example-inputs/medium.yaml \
  --constraints example-inputs/constraints.yaml --response example-inputs/response.yaml \
  --out example-case
uv run microgrowagents validate-project example-case
uv run microgrowagents recommend example-case
uv run microgrowagents design example-case --n 8 --seed 42 --run-id round1 \
  --candidates 64 --max-iterations 5 --replicates 2 --block-size 8
```

Inspect `example-case/outputs/round1`:

| File | Meaning |
|---|---|
| `candidates.csv` | Full pool in declared units, including admission flags. |
| `design.csv` | Selected candidate IDs and variable values per condition. |
| `formulations.csv` | Complete recipes including fixed ingredients. |
| `samples.csv` | Registered sample, condition, replicate and execution-block identities. |
| `factors.json` | Units and reviewed factor bounds. |
| `run.json` | Request, engine/source/dependency identities, hashes, quality and provenance session. |

The optimizer uses normalized factor coordinates. Blocks group randomized execution
samples within capacity; they are not block-optimal designs or physical well assignments.
A fixed seed reproduces scientific CSVs under the recorded engine/environment. Use
new run IDs for new executions.

For a software-only response round trip, generate synthetic scalar observations:

```bash
uv run python - <<'PY'
from pathlib import Path
import pandas as pd

samples = pd.read_csv("example-case/outputs/round1/samples.csv")
samples = samples.assign(
    instrument="synthetic_reader", assay="synthetic_assay",
    endpoint="synthetic_scalar", unit="AU", wavelength_nm=None,
    time=24, time_unit="h", value=0.5,
)
with Path("synthetic-results.csv").open("x") as handle:
    samples.to_csv(handle, index=False)
PY
uv run microgrowagents analyze-project example-case --run-id round1 \
  --results synthetic-results.csv --analysis-id software-check
```

Output contains count, mean, sample standard deviation and missingness by condition,
plus the exact received CSV. These synthetic values are not experimental observations.

## 3. Prepare real case inputs

Prepare editable sources outside a frozen case. Supply organism ID, name, strain,
conditions and the intended endpoint. Use `purpose: design` for a real design.
Declare genome and assembly IDs when supplying annotations. Do not silently substitute
a species-level proxy for a selected strain.

Medium YAML/CSV needs ingredient IDs, names, final concentrations, units, roles and
fixed/variable status. Variables need reviewed bounds in those final-concentration
units. Stock concentrations are separate. Explicit molecular weights enable mass/molar
conversion; elemental constraints also require atom counts.

Bounds are reviewed operator choices or supported by scoped local evidence. Record the
reviewer and reference. Operator choices define an experimental domain, not an optimum.
Missing or excluded evidence blocks numerical design.

```bash
uv run microgrowagents init-project \
  --organism prepared/organism.yaml --medium prepared/medium.csv \
  --evidence prepared/evidence.yaml --constraints prepared/constraints.yaml \
  --response prepared/response.yaml --out cases/my-organism
uv run microgrowagents validate-project cases/my-organism
uv run microgrowagents recommend cases/my-organism
```

Omit optional flags when unnecessary. A case lacking reviewed factor bounds can be
imported for inspection; its design capability remains blocked. Validation distinguishes
valid frozen inputs from readiness to design.

## 4. Optional annotations and models

Prepare real assembly FASTA and matching Bakta GFF3 externally. Preserve strain, assembly
accession, annotation tool/database versions and source checksums. MGA checks nucleotide
sequences, contigs, feature IDs and coordinates, then loads the exact declared genome ID.

```bash
uv run microgrowagents init-project \
  --organism prepared/organism.yaml --medium prepared/medium.yaml \
  --genome-fasta prepared/assembly.fna --gff3 prepared/annotations.gff3 \
  --out cases/annotated-organism
```

Acquisition and annotation remain external. See the official
[AllTheBacteria assembly](https://allthebacteria.org/docs/assemblies/) and
[annotation](https://allthebacteria.org/docs/annotation/) documentation, and
[Bakta input/output](https://bakta.readthedocs.io/en/latest/cli/inputoutput.html).
MGA does not manufacture placeholder sequence.

For an independently reviewed SBML model, use a new case and add
`--model prepared/model.xml --exchange-map prepared/exchanges.yaml` at initialization.
Then run `uv run microgrowagents project-fba cases/model-organism` with that case path.

The map pins the model hash and target identity and accounts for each ingredient with
an exchange or explicit omission. Uptake limits use `mmol/gDW/h`, not concentration.
Other exchange uptake is closed before GLPK optimization. Feasibility describes that
model under those limits; it does not validate growth or reconstruct a model.

## 5. Evidence and case lifecycle

Local evidence requires inspected source bytes, SHA256, locator and exact
organism/strain/conditions/endpoint/unit scope. Titles and abstracts cannot authorize
numerical cultivation bounds. Keep retrieval, inspection and reviewed admission distinct.

To select a maintained corpus, provide all three flags: `--corpus-directory`,
`--corpus-version`, `--corpus-sha256`. Use a reviewed hash from the
[corpus contract](INGREDIENT_CORPUS.md). The ledger and review dependencies are copied
into the case. Current corpus claims do not authorize numerical cultivation bounds.

`input_manifest.json` freezes input membership and bytes. Imported scientific rows
are also fingerprinted; execution provenance can be appended. Validation detects
modified/added inputs and changed scientific rows. Keep the whole case when moving it.

For revised conditions or bounds, prepare new source files, record the preceding
run/analysis as a review reference and initialize a new case. Retain both cases and
received results. Existing campaign scripts and formulation agents remain outside
this case contract.
