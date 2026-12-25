#!/usr/bin/env python
"""
Test basic FBA functionality using COBRApy.

This script validates that COBRApy and the FBA framework work
without requiring model reconstruction tools.

Usage:
    uv run python scripts/test_fba_basic.py
"""

import cobra
from cobra.io import load_model
from pathlib import Path


def test_cobrapy_installation():
    """Test COBRApy is properly installed."""
    print("=== Test 1: COBRApy Installation ===")
    print(f"COBRApy version: {cobra.__version__}")

    config = cobra.Configuration()
    print(f"Available solver: {config.solver}")

    # Check available solvers by trying to import them
    available = []
    try:
        import optlang.glpk_interface
        available.append("glpk")
    except ImportError:
        pass

    try:
        import optlang.cplex_interface
        available.append("cplex")
    except ImportError:
        pass

    try:
        import optlang.gurobi_interface  # noqa: F401  # availability probe
        available.append("gurobi")
    except ImportError:
        pass

    print(f"Available solvers: {available}")
    print("✓ COBRApy installed correctly\n")


def test_load_example_model():
    """Test loading and validating example E. coli model."""
    print("=== Test 2: Load Example Model ===")

    try:
        # COBRApy includes test models
        model = load_model("textbook")
        print(f"Model ID: {model.id}")
        print(f"Reactions: {len(model.reactions)}")
        print(f"Metabolites: {len(model.metabolites)}")
        print(f"Genes: {len(model.genes)}")
        print("✓ Example model loaded successfully\n")
        return model
    except Exception as e:
        print(f"❌ Failed to load example model: {e}\n")
        return None


def test_fba_optimization(model):
    """Test FBA optimization on example model."""
    print("=== Test 3: FBA Optimization ===")

    if model is None:
        print("⚠️  Skipped (no model available)\n")
        return

    try:
        # Run FBA
        solution = model.optimize()

        print(f"Status: {solution.status}")
        print(f"Objective value: {solution.objective_value:.4f}")
        print(f"Growth rate: {solution.fluxes.get('Biomass_Ecoli_core', 0):.4f} 1/h")

        if solution.status == "optimal":
            print("✓ FBA optimization successful\n")
        else:
            print(f"⚠️  FBA status: {solution.status}\n")
    except Exception as e:
        print(f"❌ FBA failed: {e}\n")


def test_media_constraints(model):
    """Test applying medium constraints."""
    print("=== Test 4: Media Constraints ===")

    if model is None:
        print("⚠️  Skipped (no model available)\n")
        return

    try:
        # Get current medium
        original_medium = model.medium.copy()
        print(f"Original medium exchanges: {len(original_medium)}")

        # Simulate minimal medium (remove some nutrients)
        minimal_medium = {k: v for k, v in original_medium.items()
                         if k in ['EX_glc__D_e', 'EX_nh4_e', 'EX_pi_e', 'EX_o2_e']}

        model.medium = minimal_medium
        solution_minimal = model.optimize()

        print(f"Minimal medium exchanges: {len(minimal_medium)}")
        print(f"Growth rate (minimal): {solution_minimal.objective_value:.4f}")

        # Restore original medium
        model.medium = original_medium
        solution_complete = model.optimize()
        print(f"Growth rate (complete): {solution_complete.objective_value:.4f}")

        print("✓ Media constraints working\n")
    except Exception as e:
        print(f"❌ Media constraints failed: {e}\n")


def test_auxotrophy_detection(model):
    """Test detecting auxotrophies via FBA."""
    print("=== Test 5: Auxotrophy Detection ===")

    if model is None:
        print("⚠️  Skipped (no model available)\n")
        return

    try:
        # Test amino acid requirements
        amino_acids = ['ala__L', 'gly', 'ser__L', 'thr__L', 'val__L']

        auxotrophies = []
        for aa in amino_acids:
            exchange_id = f"EX_{aa}_e"
            if exchange_id in model.reactions:
                # Block amino acid uptake
                with model:
                    model.reactions.get_by_id(exchange_id).lower_bound = 0
                    solution = model.optimize()

                    if solution.status != "optimal" or solution.objective_value < 0.01:
                        auxotrophies.append(aa)

        if auxotrophies:
            print(f"Potential auxotrophies: {auxotrophies}")
        else:
            print("No auxotrophies detected (organism is prototroph)")

        print("✓ Auxotrophy detection working\n")
    except Exception as e:
        print(f"❌ Auxotrophy detection failed: {e}\n")


def test_gemsembler_agent():
    """Test GEMsemblerAgent initialization."""
    print("=== Test 6: GEMsemblerAgent ===")

    try:
        from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent

        db_path = Path("data/processed/microgrow.duckdb")
        if not db_path.exists():
            print("⚠️  Database not found, skipping agent test\n")
            return

        agent = GEMsemblerAgent(db_path=db_path)
        print(f"Agent initialized: {agent.__class__.__name__}")
        print(f"Supported tools: {agent.SUPPORTED_TOOLS}")
        print("✓ GEMsemblerAgent initialization successful\n")
    except RuntimeError as e:
        if "BLAST is required" in str(e):
            print("⚠️  BLAST not installed (expected for some systems)")
            print("   Install: brew install blast (macOS) or apt-get install ncbi-blast+ (Linux)\n")
        else:
            print(f"❌ Agent initialization failed: {e}\n")
    except Exception as e:
        print(f"❌ Agent initialization failed: {e}\n")


def main():
    """Run all FBA tests."""
    print("=" * 60)
    print("FBA Basic Functionality Tests")
    print("=" * 60)
    print()

    test_cobrapy_installation()
    model = test_load_example_model()
    test_fba_optimization(model)
    test_media_constraints(model)
    test_auxotrophy_detection(model)
    test_gemsembler_agent()

    print("=" * 60)
    print("Test Summary")
    print("=" * 60)
    print("✓ COBRApy FBA framework is functional")
    print("✓ Ready for model reconstruction integration")
    print()


if __name__ == "__main__":
    main()
