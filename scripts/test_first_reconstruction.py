#!/usr/bin/env python
"""
Test first model reconstruction with CarveMe via Docker.

This script performs the complete workflow:
1. Extract genome FASTA (if needed)
2. Reconstruct metabolic model with CarveMe
3. Validate model with FBA
4. Predict growth on MP medium

Expected runtime: 15-20 minutes for full reconstruction

Usage:
    uv run python scripts/test_first_reconstruction.py
"""

import time
from pathlib import Path
from datetime import datetime


def test_genome_fasta():
    """Test that genome FASTA is available."""
    print("=" * 70)
    print("Step 1: Verify Genome FASTA")
    print("=" * 70)
    print()

    genome_id = "SAMN31331780"
    fasta_path = Path(f"data/genomes/{genome_id}/GCA_026122615.1_ASM2612261v1_genomic.fna")

    if fasta_path.exists():
        size_mb = fasta_path.stat().st_size / (1024 * 1024)
        print(f"✓ Genome FASTA found: {fasta_path}")
        print(f"✓ File size: {size_mb:.2f} MB")

        # Count contigs
        with open(fasta_path) as f:
            contig_count = sum(1 for line in f if line.startswith('>'))
        print(f"✓ Contigs: {contig_count}")

        return True, genome_id, fasta_path
    else:
        print(f"❌ Genome FASTA not found: {fasta_path}")
        print(f"\nRun: ./scripts/download_genome_fasta.sh GCA_026122615.1 {genome_id}")
        return False, None, None


def test_carveme_docker():
    """Test that CarveMe Docker is ready."""
    print("\n" + "=" * 70)
    print("Step 2: Verify CarveMe Docker")
    print("=" * 70)
    print()

    import subprocess

    try:
        result = subprocess.run(
            ["docker", "images", "wangxiugong/carveme", "--format", "{{.Repository}}:{{.Tag}}"],
            capture_output=True,
            text=True,
            timeout=10
        )

        if "wangxiugong/carveme" in result.stdout:
            print(f"✓ CarveMe Docker image: {result.stdout.strip()}")
            return True
        else:
            print("❌ CarveMe Docker image not found")
            print("   Run: docker pull wangxiugong/carveme:latest")
            return False

    except Exception as e:
        print(f"❌ Docker check failed: {e}")
        return False


def test_reconstruction(genome_id: str, fasta_path: Path):
    """Test model reconstruction with CarveMe."""
    print("\n" + "=" * 70)
    print("Step 3: Model Reconstruction with CarveMe")
    print("=" * 70)
    print()

    from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent

    # Initialize agent
    db_path = Path("data/processed/microgrow.duckdb")
    agent = GEMsemblerAgent(db_path=db_path)
    print("✓ GEMsemblerAgent initialized")
    print()

    # Run reconstruction
    print(f"Starting reconstruction for {genome_id}...")
    print(f"Genome: {fasta_path}")
    print("Tool: CarveMe (via Docker)")
    print("Gap-filling: Enabled")
    print()
    print("⚠️  This will take 15-20 minutes. Please wait...")
    print("   CarveMe is running BLAST searches and gap-filling")
    print()

    start_time = time.time()

    try:
        result = agent.reconstruct_model(
            query="First model reconstruction test",
            organism=genome_id,
            tool="carveme",
            gapfill=True
        )

        elapsed = time.time() - start_time

        if result["success"]:
            data = result["data"]
            print("\n✅ Reconstruction successful!")
            print("\nModel Statistics:")
            print(f"  Model ID: {data['model_id']}")
            print(f"  Model path: {data['model_path']}")
            print(f"  Reactions: {data['num_reactions']}")
            print(f"  Metabolites: {data['num_metabolites']}")
            print(f"  Genes: {data['num_genes']}")
            print(f"  FBA feasible: {data['fba_feasible']}")
            print(f"  Max growth rate: {data['max_growth_rate']:.3f} 1/h")
            print(f"  Reconstruction time: {elapsed/60:.1f} minutes")
            print()

            return True, data['model_id']
        else:
            error = result.get("error", "Unknown error")
            print(f"\n❌ Reconstruction failed: {error}")
            print(f"   Time elapsed: {elapsed/60:.1f} minutes")
            return False, None

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\n❌ Reconstruction error: {e}")
        print(f"   Time elapsed: {elapsed/60:.1f} minutes")
        return False, None


def test_growth_prediction(genome_id: str, model_id: str):
    """Test FBA growth prediction."""
    print("\n" + "=" * 70)
    print("Step 4: FBA Growth Prediction")
    print("=" * 70)
    print()

    from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent

    agent = GEMsemblerAgent(db_path=Path("data/processed/microgrow.duckdb"))

    print(f"Predicting growth for {genome_id} on MP medium...")
    print()

    try:
        result = agent.predict_growth(
            query="Test growth prediction on MP medium",
            organism=genome_id,
            media="MP",
            model_id=model_id
        )

        if result["success"]:
            data = result["data"]
            print("✅ Growth prediction successful!")
            print("\nResults:")
            print(f"  Growth rate: {data['growth_rate']:.4f} 1/h")
            print(f"  Doubling time: {(0.693 / data['growth_rate']) if data['growth_rate'] > 0 else float('inf'):.2f} hours")
            print(f"  Growth feasible: {data['growth_feasible']}")
            print(f"  Essential nutrients: {len(data['essential_nutrients'])}")
            print(f"  Medium components: {data['num_medium_components']}")

            if data['essential_nutrients']:
                print("\n  Top essential nutrients (first 5):")
                for nutrient in data['essential_nutrients'][:5]:
                    print(f"    - {nutrient}")

            print()
            return True
        else:
            error = result.get("error", "Unknown error")
            print(f"❌ Growth prediction failed: {error}")
            return False

    except Exception as e:
        print(f"❌ Growth prediction error: {e}")
        return False


def main():
    """Run complete test workflow."""
    print("=" * 70)
    print("First Model Reconstruction Test")
    print("=" * 70)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    overall_start = time.time()

    # Step 1: Verify genome FASTA
    fasta_ok, genome_id, fasta_path = test_genome_fasta()
    if not fasta_ok:
        print("\n❌ Test aborted: Genome FASTA not available")
        return

    # Step 2: Verify CarveMe Docker
    docker_ok = test_carveme_docker()
    if not docker_ok:
        print("\n❌ Test aborted: CarveMe Docker not available")
        return

    # Step 3: Run reconstruction
    print("\n" + "⏱️  " * 20)
    print("Starting long-running reconstruction... (~15-20 min)")
    print("⏱️  " * 20)
    recon_ok, model_id = test_reconstruction(genome_id, fasta_path)

    if not recon_ok:
        print("\n❌ Test failed at reconstruction step")
        return

    # Step 4: Test growth prediction
    growth_ok = test_growth_prediction(genome_id, model_id)

    # Summary
    elapsed = time.time() - overall_start

    print("\n" + "=" * 70)
    print("Test Summary")
    print("=" * 70)
    print(f"Total time: {elapsed/60:.1f} minutes")
    print()
    print(f"{'✓ PASS' if fasta_ok else '❌ FAIL'}  - Genome FASTA verification")
    print(f"{'✓ PASS' if docker_ok else '❌ FAIL'}  - CarveMe Docker verification")
    print(f"{'✓ PASS' if recon_ok else '❌ FAIL'}  - Model reconstruction")
    print(f"{'✓ PASS' if growth_ok else '❌ FAIL'}  - FBA growth prediction")
    print()

    if all([fasta_ok, docker_ok, recon_ok, growth_ok]):
        print("✅ All tests passed! GEMsembler Agent is fully functional.")
        print()
        print("Next steps:")
        print("1. Test with more genomes (3-5 organisms)")
        print("2. Benchmark performance across different genome sizes")
        print("3. Compare with experimental growth data")
        print("4. Add ModelSEED and gapseq integrations")
    else:
        print("⚠️  Some tests failed. Review output above for details.")

    print()
    print(f"Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)


if __name__ == "__main__":
    main()
