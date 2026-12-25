"""Build a ModelSEED reconstruction of M. extorquens AM1.

Workflow:
  1. Load AM1 protein FASTA into MSGenome.
  2. Annotate with RAST (hits the KBase RAST service over the network).
  3. Auto-select an appropriate gram-negative bacterial template.
  4. Build the model with MSBuilder.
  5. Optionally gapfill on minimal methanol medium.
  6. Save SBML at data/processed/models/modelseed/SAMN02604258_AM1.xml.

Usage:
    uv run python scripts/run_modelseed_am1.py

NOTE: RAST annotation typically takes 5-30 min for a ~6k-protein bacterial
genome. The script writes intermediate state to disk so a retry can resume.
"""
import json
import pickle
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

import cobra
from modelseedpy import MSBuilder, MSGenome, RastClient

FASTA = Path("data/raw/genomes/SAMN02604258/GCF_000022685.1_ASM2268v1_protein.faa")
OUT_DIR = Path("data/processed/models/modelseed")
OUT_DIR.mkdir(parents=True, exist_ok=True)
ANNOTATED_PKL = OUT_DIR / "SAMN02604258_AM1_rast_annotated.pkl"
MODEL_XML = OUT_DIR / "SAMN02604258_AM1.xml"
STATS_JSON = OUT_DIR / "SAMN02604258_AM1_buildstats.json"


def main() -> None:
    if ANNOTATED_PKL.exists():
        print(f"resuming from cached RAST annotation: {ANNOTATED_PKL}")
        with ANNOTATED_PKL.open("rb") as fh:
            genome = pickle.load(fh)
    else:
        print(f"loading protein FASTA: {FASTA}")
        genome = MSGenome.from_fasta(str(FASTA))
        print(f"  features: {len(genome.features)}")

        print("annotating with RAST (web service) — this is the slow step")
        rast = RastClient()
        rast.annotate_genome(genome)

        with ANNOTATED_PKL.open("wb") as fh:
            pickle.dump(genome, fh)
        print(f"  cached annotated genome: {ANNOTATED_PKL}")

    annotated = sum(1 for f in genome.features if getattr(f, "ontology_terms", None))
    print(f"features with annotations: {annotated} / {len(genome.features)}")

    print("auto-selecting bacterial template + building metabolic model")
    builder = MSBuilder(genome, name="SAMN02604258_AM1_modelseed")
    model = builder.build("SAMN02604258_AM1_modelseed", "0", allow_all_non_grp_reactions=True)

    print(f"raw model: rxns={len(model.reactions)} mets={len(model.metabolites)} genes={len(model.genes)}")

    try:
        sol = model.optimize()
        feas = sol.status == "optimal"
        gr = float(sol.objective_value or 0.0)
    except Exception as exc:
        feas, gr = False, 0.0
        print(f"  FBA error: {exc}")

    cobra.io.write_sbml_model(model, str(MODEL_XML))
    print(f"wrote: {MODEL_XML}  ({MODEL_XML.stat().st_size} bytes)")

    STATS_JSON.write_text(json.dumps({
        "reactions": len(model.reactions),
        "metabolites": len(model.metabolites),
        "genes": len(model.genes),
        "compartments": sorted(model.compartments.keys() if hasattr(model.compartments, "keys") else model.compartments),
        "fba_feasible": feas,
        "growth_rate_default": gr,
        "objective": str(model.objective.expression),
    }, indent=2))
    print(f"stats: {STATS_JSON}")


if __name__ == "__main__":
    main()
