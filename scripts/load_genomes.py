#!/usr/bin/env python3
"""
Load Bakta GFF3 files into the DuckDB database (genome_metadata + genome_annotations).

Usage:
    python scripts/load_genomes.py [--db-path PATH] [--gff3-dir DIR]
                                   [--cache-file PATH] [--limit N]

This script is the third link in the ``just build-db`` chain (#437 F9): DataLoader
feeds the media/organism tables, KGLoader the kg_* tables, and this the genome
tables the lanthanide-genes / transporter / genome-function analyses query.

Arguments are HONORED — the pre-#445 version silently ignored argv and ran its
hardcoded paths against the production database, which is exactly how a test
subprocess appended a duplicate 667,502-row block to it. Every path is explicit
argparse with the documented defaults; an absent GFF3 directory fails loudly.
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from microgrowagents.database.genome_loader import GenomeDataLoader

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

#: Where `just download` + `setup_collaborator.py --extract-only` puts the
#: bakta_annotations.tar.gz contents, and where the historical local layout
#: has them. Checked in order; the first that exists wins.
DEFAULT_GFF3_DIRS = (Path("data/bakta_cmm"), Path("data/processed/bakta_cmm"))


def resolve_gff3_dir(requested: Optional[Path]) -> Optional[Path]:
    """The GFF3 directory to load from, or None if nothing usable exists.

    An explicitly requested directory is never substituted: if it does not
    exist, that is the caller's error to hear about, not to be silently
    papered over with a default (#445).
    """
    if requested is not None:
        return requested if requested.exists() else None
    for candidate in DEFAULT_GFF3_DIRS:
        if candidate.exists():
            return candidate
    return None


def main() -> int:
    """Load genomes into the database. Returns a process exit code."""
    ap = argparse.ArgumentParser(
        description="Load Bakta GFF3 files into DuckDB (genome tables)")
    ap.add_argument("--db-path", type=Path,
                    default=Path("data/processed/microgrow.duckdb"),
                    help="DuckDB database to load into (default: %(default)s)")
    ap.add_argument("--gff3-dir", type=Path, default=None,
                    help="Directory of *.gff3 files (default: first existing of "
                         f"{', '.join(str(d) for d in DEFAULT_GFF3_DIRS)})")
    ap.add_argument("--cache-file", type=Path, default=None,
                    help="NCBI biosample cache JSON (default: the service default; "
                         "misses fall back to live NCBI eutils lookups)")
    ap.add_argument("--limit", type=int, default=None,
                    help="Load only the first N genomes (for canaries)")
    args = ap.parse_args()

    gff3_dir = resolve_gff3_dir(args.gff3_dir)

    logger.info("=" * 80)
    logger.info("LOADING BAKTA GFF3 FILES INTO DUCKDB")
    logger.info("=" * 80)
    logger.info(f"Database: {args.db_path}")
    logger.info(f"GFF3 Directory: {gff3_dir}")
    logger.info("")

    if gff3_dir is None:
        requested = args.gff3_dir or " / ".join(str(d) for d in DEFAULT_GFF3_DIRS)
        logger.error(f"GFF3 directory not found: {requested}")
        logger.error("Run `just download` first (bakta_annotations.tar.gz).")
        return 1

    gff3_files = list(gff3_dir.glob("*.gff3"))
    logger.info(f"Found {len(gff3_files)} GFF3 files")
    logger.info("")

    try:
        loader = GenomeDataLoader(db_path=args.db_path, cache_file=args.cache_file)

        logger.info("Starting genome loading...")
        stats = loader.load_all_genomes(
            gff3_dir=gff3_dir, use_cache=True, limit=args.limit
        )

        logger.info("")
        logger.info("=" * 80)
        logger.info("LOADING COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Genomes processed: {stats['genomes_processed']}")
        logger.info(f"Genomes successful: {stats['genomes_successful']}")
        logger.info(f"Genomes failed: {stats['genomes_failed']}")
        logger.info(f"Total features: {stats['total_features']:,}")
        logger.info(f"NCBI lookups successful: {stats['ncbi_lookups_successful']}")
        logger.info(f"NCBI lookups failed: {stats['ncbi_lookups_failed']}")
        logger.info("")

        logger.info("Validating loaded data...")
        validation = loader.validate_loading()

        logger.info("")
        logger.info("=" * 80)
        logger.info("VALIDATION RESULTS")
        logger.info("=" * 80)
        logger.info(f"Genomes loaded: {validation['genomes_loaded']}")
        logger.info(f"Total features: {validation['total_features']:,}")
        logger.info("")

        if "features_by_type" in validation:
            logger.info("Features by type:")
            for feature_type, count in validation["features_by_type"].items():
                logger.info(f"  {feature_type}: {count:,}")
            logger.info("")

        if "annotation_coverage" in validation:
            logger.info("Annotation coverage:")
            cov = validation["annotation_coverage"]
            logger.info(f"  Total CDS: {cov['total_cds']:,}")
            logger.info(f"  EC coverage: {cov['ec_coverage']}")
            logger.info(f"  GO coverage: {cov['go_coverage']}")
            logger.info(f"  KEGG coverage: {cov['kegg_coverage']}")
            logger.info(f"  COG coverage: {cov['cog_coverage']}")
            logger.info("")

        if "organism_linkage" in validation:
            logger.info(f"Organism linkage: {validation['organism_linkage']}")
            logger.info("")

        loader.close()

        if stats["genomes_failed"] > 0:
            logger.error(f"{stats['genomes_failed']} genome(s) failed to load")
            return 1

        logger.info("=" * 80)
        logger.info("SUCCESS: All genomes loaded and validated")
        logger.info("=" * 80)

        return 0

    except Exception as e:
        logger.error(f"Error during loading: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
