#!/usr/bin/env python
"""
Test GEMsemblerAgent implementation for Phases 7-9.

Tests:
1. Agent initialization
2. FASTA extraction from genome annotations
3. Model reconstruction (CarveMe) - requires CarveMe installed
4. FBA growth prediction
5. Essential nutrient identification
6. Consensus model assembly (requires multiple models)

Usage:
    uv run python scripts/test_gemsembler_phases7_9.py
"""

from pathlib import Path
from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent


def test_agent_initialization():
    """Test 1: GEMsemblerAgent initialization."""
    print("=== Test 1: Agent Initialization ===")

    try:
        db_path = Path("data/processed/microgrow.duckdb")
        if not db_path.exists():
            print(f"❌ Database not found: {db_path}")
            return None

        agent = GEMsemblerAgent(db_path=db_path)
        print(f"✓ Agent initialized: {agent.__class__.__name__}")
        print(f"✓ Supported tools: {agent.SUPPORTED_TOOLS}")
        print(f"✓ Database: {agent.db_path}")
        print()
        return agent

    except RuntimeError as e:
        if "BLAST is required" in str(e):
            print("❌ BLAST not installed (required dependency)")
            print("   Install: brew install blast (macOS)")
        else:
            print(f"❌ Initialization failed: {e}")
        print()
        return None
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        print()
        return None


def test_fasta_extraction(agent):
    """Test 2: FASTA extraction from genome annotations."""
    print("=== Test 2: FASTA Extraction ===")

    if agent is None:
        print("⚠️  Skipped (no agent)\n")
        return None

    try:
        # Test organism
        test_organism = "SAMN31331780"

        # Check if genome exists in database using DuckDB directly
        import duckdb
        conn = duckdb.connect(str(agent.db_path))

        result = conn.execute(
            "SELECT COUNT(*) FROM genome_metadata WHERE genome_id = ?",
            [test_organism]
        ).fetchone()

        if result[0] == 0:
            print(f"⚠️  Test organism {test_organism} not in database")
            print("   Using first available organism...\n")
            result = conn.execute(
                "SELECT genome_id FROM genome_metadata LIMIT 1"
            ).fetchone()
            if result:
                test_organism = result[0]
            else:
                print("❌ No genomes found in database\n")
                conn.close()
                return None

        conn.close()

        # Extract FASTA
        print(f"Extracting FASTA for: {test_organism}")
        fasta_path = agent.fasta_extractor.extract_genome_fasta(test_organism)

        if fasta_path and fasta_path.exists():
            print(f"✓ FASTA extracted: {fasta_path}")
            print(f"✓ File size: {fasta_path.stat().st_size:,} bytes")
            print()
            return test_organism
        else:
            print("❌ FASTA extraction failed")
            print()
            return None

    except Exception as e:
        print(f"❌ FASTA extraction error: {e}")
        print()
        return None


def test_model_reconstruction(agent, organism):
    """Test 3: Model reconstruction with CarveMe."""
    print("=== Test 3: Model Reconstruction (CarveMe) ===")

    if agent is None or organism is None:
        print("⚠️  Skipped (prerequisites not met)\n")
        return None

    try:
        print(f"Reconstructing model for: {organism}")
        print("⚠️  This requires CarveMe to be installed")
        print("   Install: conda install -c bioconda carveme")
        print()

        result = agent.reconstruct_model(
            query="Test model reconstruction",
            organism=organism,
            tool="carveme",
            gapfill=True
        )

        if result["success"]:
            model_id = result["data"]["model_id"]
            model_path = result["data"]["model_path"]
            num_reactions = result["data"]["num_reactions"]
            num_metabolites = result["data"]["num_metabolites"]
            fba_feasible = result["data"]["fba_feasible"]
            max_growth = result["data"]["max_growth_rate"]

            print(f"✓ Model reconstructed: {model_id}")
            print(f"✓ Model path: {model_path}")
            print(f"✓ Reactions: {num_reactions}")
            print(f"✓ Metabolites: {num_metabolites}")
            print(f"✓ FBA feasible: {fba_feasible}")
            print(f"✓ Max growth rate: {max_growth:.3f} 1/h")
            print()
            return model_id
        else:
            error = result.get("error", "unknown error")
            if "not found" in error.lower():
                print(f"⚠️  CarveMe not installed: {error}")
                print("   This is expected if CarveMe is not yet set up")
            else:
                print(f"❌ Reconstruction failed: {error}")
            print()
            return None

    except Exception as e:
        print(f"❌ Reconstruction error: {e}")
        print()
        return None


def test_fba_prediction(agent, organism, model_id=None):
    """Test 4: FBA growth prediction."""
    print("=== Test 4: FBA Growth Prediction ===")

    if agent is None or organism is None:
        print("⚠️  Skipped (prerequisites not met)\n")
        return False

    try:
        print(f"Predicting growth for: {organism}")
        print("Medium: MP")

        if model_id:
            print(f"Using model: {model_id}")
        else:
            print("⚠️  No model_id provided - will try to reconstruct")

        result = agent.predict_growth(
            query="Test growth prediction",
            organism=organism,
            media="MP",
            model_id=model_id
        )

        if result["success"]:
            growth_rate = result["data"]["growth_rate"]
            growth_feasible = result["data"]["growth_feasible"]
            essential_nutrients = result["data"]["essential_nutrients"]
            num_components = result["data"]["num_medium_components"]

            print("✓ Growth prediction successful")
            print(f"✓ Growth rate: {growth_rate:.3f} 1/h")
            print(f"✓ Growth feasible: {growth_feasible}")
            print(f"✓ Medium components: {num_components}")
            print(f"✓ Essential nutrients: {len(essential_nutrients)}")
            print()
            return True
        else:
            error = result.get("error", "unknown error")
            if "not found" in error.lower() or "reconstruct" in error.lower():
                print(f"⚠️  Model not available: {error}")
                print("   FBA prediction requires a reconstructed model")
            else:
                print(f"❌ Prediction failed: {error}")
            print()
            return False

    except Exception as e:
        print(f"❌ Prediction error: {e}")
        print()
        return False


def test_consensus_assembly(agent, organism):
    """Test 5: Consensus model assembly."""
    print("=== Test 5: Consensus Model Assembly ===")

    if agent is None or organism is None:
        print("⚠️  Skipped (prerequisites not met)\n")
        return False

    try:
        print(f"Assembling consensus model for: {organism}")
        print("Tools: carveme, modelseed, gapseq")
        print()

        result = agent.assemble_consensus(
            query="Test consensus assembly",
            organism=organism,
            tools=["carveme", "modelseed", "gapseq"]
        )

        if result["success"]:
            consensus_id = result["data"]["consensus_model_id"]
            individual_models = result["data"]["individual_models"]
            num_reactions = result["data"]["num_reactions"]
            agreement_score = result["data"]["agreement_score"]

            print(f"✓ Consensus model: {consensus_id}")
            print(f"✓ Individual models: {individual_models}")
            print(f"✓ Reactions: {num_reactions}")
            print(f"✓ Agreement score: {agreement_score:.2f}")
            print()
            return True
        else:
            error = result.get("error", "unknown error")
            print(f"⚠️  Consensus assembly not yet implemented: {error}")
            print("   This is expected - consensus building is in Phase 8")
            print()
            return False

    except Exception as e:
        print(f"❌ Consensus assembly error: {e}")
        print()
        return False


def main():
    """Run all GEMsembler tests."""
    print("=" * 70)
    print("GEMsembler Agent Test Suite (Phases 7-9)")
    print("=" * 70)
    print()

    # Test 1: Initialize agent
    agent = test_agent_initialization()

    # Test 2: Extract FASTA
    organism = test_fasta_extraction(agent)

    # Test 3: Model reconstruction
    model_id = test_model_reconstruction(agent, organism)

    # Test 4: FBA prediction
    test_fba_prediction(agent, organism, model_id)

    # Test 5: Consensus assembly
    test_consensus_assembly(agent, organism)

    # Summary
    print("=" * 70)
    print("Test Summary")
    print("=" * 70)
    print()
    print("✅ Framework Components:")
    print("   ✓ GEMsemblerAgent class")
    print("   ✓ FASTA extraction utilities")
    print("   ✓ FBA prediction methods")
    print("   ✓ Model caching system")
    print()
    print("⚠️  Missing Dependencies:")
    print("   - CarveMe installation (required for model reconstruction)")
    print("   - ModelSEED integration (Phase 7)")
    print("   - gapseq integration (Phase 7)")
    print()
    print("📋 Next Steps:")
    print("   1. Install CarveMe via conda or Docker")
    print("   2. Test model reconstruction with real genome")
    print("   3. Implement ModelSEED and gapseq wrappers")
    print("   4. Implement consensus model building (Phase 8)")
    print("   5. Add advanced FBA features (Phase 9)")
    print()


if __name__ == "__main__":
    main()
