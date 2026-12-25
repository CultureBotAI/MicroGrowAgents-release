"""Build consensus AM1 GEM by merging CarveMe + ModelSEED + gapseq.

Uses the standalone `gemsembler` library (v0.8.9) since the project's
GEMsemblerAgent.assemble_consensus is a Phase-4 placeholder.

Inputs (all must exist before running):
    data/processed/models/carveme/SAMN02604258_AM1.xml
    data/processed/models/modelseed/SAMN02604258_AM1.xml
    data/processed/models/gapseq/SAMN02604258_AM1.xml

Output:
    data/processed/models/consensus/SAMN02604258_AM1_consensus.xml

Usage:
    uv run python scripts/build_am1_consensus.py
"""
import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

from gemsembler import GatheredModels
from gemsembler.anticreation import (
    get_model_of_interest,
    get_models_with_all_confidence_levels,
)
from cobra.io import write_sbml_model

GENOME = Path("data/raw/genomes/SAMN02604258/GCF_000022685.1_ASM2268v1_protein.faa").resolve()
DNA_GENOME = Path("data/raw/genomes/SAMN02604258/GCF_000022685.1_ASM2268v1_genomic.fna").resolve()

INPUTS = [
    ("AM1_carveme", "data/processed/models/carveme/SAMN02604258_AM1.xml", "carveme"),
    ("AM1_modelseed", "data/processed/models/modelseed/SAMN02604258_AM1.xml", "modelseed"),
    ("AM1_gapseq", "data/processed/models/gapseq/SAMN02604258_AM1.xml", "gapseq"),
]

OUT_DIR = Path("data/processed/models/consensus")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    available = []
    for model_id, path, kind in INPUTS:
        if Path(path).exists():
            available.append((model_id, str(Path(path).resolve()), kind))
            print(f"  OK   {kind:10s} {path}")
        else:
            print(f"  MISS {kind:10s} {path}  (skipped)")
    if len(available) < 2:
        raise SystemExit("need >= 2 models for consensus; aborting")

    gm = GatheredModels()
    for model_id, path, kind in available:
        gm.add_model(
            model_id=model_id,
            path_to_model=path,
            model_type=kind,
            path_to_genome=str(GENOME),
        )

    print(f"\nrunning gemsembler.run() over {len(available)} models...")
    gm.run()
    print("  done")

    out_assembly_dir = OUT_DIR / "SAMN02604258_AM1_consensus"
    out_assembly_dir.mkdir(parents=True, exist_ok=True)
    print("\nassembling supermodel (gene conversion via blast over both genomes)...")
    supermodel = gm.assemble_supermodel(
        output_folder=str(out_assembly_dir.resolve()),
        path_final_genome_nt=str(DNA_GENOME),
        path_final_genome_aa=str(GENOME),
    )
    if supermodel is None:
        raise SystemExit("assemble_supermodel returned None")
    print("  supermodel built")

    # Pre-compute the confidence-level lattice (core1/2/3 = present in >= N sources).
    # `get_model_of_interest` and `get_models_with_all_confidence_levels` rely on
    # this having been computed first.
    print("\ncomputing all confidence levels (core1, core2, core3)...")
    supermodel.get_all_confident_levels()

    # Write one consensus model per confidence level (1 = present in any one source,
    # 2 = at least 2 sources, 3 = present in all 3). For a multi-tool consensus,
    # level 2 (majority) is usually the most useful default.
    print("\nwriting consensus SBMLs at every confidence level...")
    get_models_with_all_confidence_levels(supermodel, output_dir=str(out_assembly_dir.resolve()))

    # Also write a primary "majority" consensus at the conventional path.
    majority = get_model_of_interest(
        supermodel,
        interest_level="core2",  # present in >= 2 of 3
    )
    primary_path = OUT_DIR / "SAMN02604258_AM1_consensus.xml"
    write_sbml_model(majority, str(primary_path))

    # Summary
    stats = {
        "sources": [(m, k) for m, _, k in available],
        "primary_path": str(primary_path),
        "primary_reactions": len(majority.reactions),
        "primary_metabolites": len(majority.metabolites),
        "primary_genes": len(majority.genes),
    }
    print(f"\nprimary consensus (majority): {primary_path}")
    print(f"  reactions={stats['primary_reactions']}  metabolites={stats['primary_metabolites']}  genes={stats['primary_genes']}")
    (OUT_DIR / "build_summary.json").write_text(json.dumps(stats, indent=2))

    print("\nconsensus artifact tree:")
    for f in sorted(out_assembly_dir.rglob("*")):
        if f.is_file():
            sz = f.stat().st_size
            print(f"  {f.relative_to(out_assembly_dir.parent)}  ({sz} bytes)")


if __name__ == "__main__":
    main()
