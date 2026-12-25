"""
GapMind wrapper utilities for parsing and running GapMind analyses.

Provides functions to:
- Parse GapMind TSV output files
- Run GapMind Perl scripts (if installed)
- Handle confidence scoring
- Cache management

Author: MicroGrowAgents Team
"""

import csv
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# GapMind confidence level mappings
CONFIDENCE_MAPPING = {
    "high": "high",
    "medium": "medium",
    "med": "medium",
    "low": "low",
    "gap": "gap",
    "": "gap",  # Empty confidence treated as gap
}


def parse_gapmind_tsv(tsv_file: Path) -> Dict[str, Any]:
    """
    Parse GapMind TSV output file.

    Reads GapMind's ``.rules`` table (from :func:`run_gapmind_analysis` /
    ``gapsummary.pl``): one row per organism x pathway x rule. Uses the top-level
    ``all`` rule per pathway. Relevant columns: ``pathway``, ``rule``,
    ``nHi``/``nMed``/``nLo`` (step counts by confidence), ``expandedPath`` (step ids).
    Confidence follows GapMind (see ``gaps/SETUP``): all-high -> "high"; no low steps
    -> "medium"; any low-confidence step -> "low" (a likely gap / auxotrophy).

    Args:
        tsv_file: Path to GapMind TSV output file

    Returns:
        Dict with parsed pathway data

    Example:
        >>> from pathlib import Path
        >>> tsv_file = Path("data/cache/gapmind/SAMN31331780_amino.tsv")
        >>> results = parse_gapmind_tsv(tsv_file)  # doctest: +SKIP
        >>> results["pathways"][0]["name"]  # doctest: +SKIP
        'L-arginine'
    """
    if not tsv_file.exists():
        raise FileNotFoundError(f"GapMind TSV file not found: {tsv_file}")

    pathways: list = []
    gaps: list = []

    with open(tsv_file, "r") as f:
        reader = csv.DictReader(f, delimiter="\t")

        for row in reader:
            # The "all" rule summarizes the whole pathway; skip sub-rules so we get
            # one entry per pathway.
            if (row.get("rule", "") or "").strip() != "all":
                continue

            pathway_name = (row.get("pathway", "") or "").strip()
            n_hi = int(row.get("nHi") or 0)
            n_med = int(row.get("nMed") or 0)
            n_lo = int(row.get("nLo") or 0)

            steps_total = n_hi + n_med + n_lo
            steps_complete = n_hi
            completeness = steps_complete / steps_total if steps_total > 0 else 0.0

            if n_lo == 0 and n_med == 0:
                confidence = "high"
            elif n_lo == 0:
                confidence = "medium"
            else:
                confidence = "low"

            gene_candidates = parse_genes(
                (row.get("expandedPath", "") or "").replace(" ", ",")
            )

            pathway_data = {
                "name": pathway_name,
                "confidence": confidence,
                "steps_total": steps_total,
                "steps_complete": steps_complete,
                "completeness": completeness,
                "genes": gene_candidates,
            }

            pathways.append(pathway_data)

            # A low-confidence pathway is a likely gap (potential auxotrophy).
            if confidence == "low":
                gaps.append(pathway_name)

    # Summary statistics
    summary = {
        "total_pathways": len(pathways),
        "complete": len([p for p in pathways if p["confidence"] == "high"]),
        "gaps": len(gaps),
        "completeness_avg": (
            sum(p["completeness"] for p in pathways) / len(pathways)
            if pathways
            else 0.0
        ),
    }

    return {
        "pathways": pathways,
        "gaps": gaps,
        "summary": summary,
    }


def parse_steps(steps_str: str) -> Tuple[int, int]:
    """
    Parse GapMind steps string.

    Args:
        steps_str: Steps string (e.g., "5/7", "3/3")

    Returns:
        Tuple of (steps_complete, steps_total)

    Example:
        >>> parse_steps("5/7")
        (5, 7)
        >>> parse_steps("3/3")
        (3, 3)
        >>> parse_steps("0/5")
        (0, 5)
    """
    try:
        if "/" not in steps_str:
            return 0, 0

        complete_str, total_str = steps_str.split("/")
        return int(complete_str.strip()), int(total_str.strip())
    except (ValueError, AttributeError):
        logger.warning(f"Failed to parse steps string: {steps_str}")
        return 0, 0


def parse_genes(genes_str: str) -> List[str]:
    """
    Parse GapMind genes string.

    Args:
        genes_str: Comma-separated gene IDs

    Returns:
        List of gene IDs

    Example:
        >>> parse_genes("gene1, gene2, gene3")
        ['gene1', 'gene2', 'gene3']
        >>> parse_genes("")
        []
    """
    if not genes_str:
        return []

    return [g.strip() for g in genes_str.split(",") if g.strip()]


def run_gapmind_analysis(
    genome_fasta: Path,
    analysis_type: str = "amino",
    gapmind_dir: Optional[Path] = None,
    output_dir: Optional[Path] = None,
    n_cpu: int = 4,
) -> Path:
    """
    Run GapMind pathway analysis on a genome's protein FASTA.

    GapMind's CLI is a multi-step pipeline (see ``<gapmind_dir>/gaps/SETUP``), not a
    single script — this runs, in order:
      1. ``bin/buildorgs.pl``   — wrap the protein FASTA as an "orgs" directory,
      2. ``bin/gapsearch.pl``   — search proteins vs the curated database,
      3. ``bin/gaprevsearch.pl``— reverse search for better-scoring hits,
      4. ``bin/gapsummary.pl``  — score steps/rules into ``<out>.rules`` / ``.steps``.

    Requirements (installed separately — GapMind is heavy):
      * a GapMind/PaperBLAST checkout (``just setup-gapmind``);
      * the phase-3 **reference databases** at ``<gapmind_dir>/tmp/path.<set>/``
        (``curated.faa``, ``curated.db``, ``steps.db`` + HMMs), downloaded from
        https://papers.genomics.lbl.gov/tmp/path.<set>/ (see ``gaps/SETUP``);
      * ``perl``, HMMer 3, and ``diamond`` (preferred) or ``usearch`` on ``PATH``
        or in ``<gapmind_dir>/bin``.

    Args:
        genome_fasta: Protein FASTA (.faa) of the genome to analyze.
        analysis_type: "amino" (amino-acid biosynthesis) or "carbon" (carbon usage).
        gapmind_dir: GapMind/PaperBLAST checkout; auto-detected if omitted.
        output_dir: Where to write intermediate + summary files.
        n_cpu: CPUs for the search step.

    Returns:
        Path to the GapMind ``<stem>_<set>.sum.rules`` table (one row per
        organism x pathway x rule); parse it with :func:`parse_gapmind_tsv`.

    Raises:
        RuntimeError: if GapMind or its reference databases aren't installed, or a
            pipeline step fails.
        ValueError: for an invalid ``analysis_type``.

    Example:
        >>> from pathlib import Path
        >>> genome = Path("data/genomes/SAMN31331780_protein.faa")
        >>> rules = run_gapmind_analysis(genome, "amino")  # doctest: +SKIP
        >>> rules.name.endswith(".rules")  # doctest: +SKIP
        True
    """
    # GapMind analyzes one pathway "set" at a time.
    set_name = {"amino": "aa", "carbon": "carbon"}.get(analysis_type)
    if set_name is None:
        raise ValueError(
            f"Invalid analysis_type: {analysis_type!r} (expected 'amino' or 'carbon')"
        )

    if gapmind_dir is None:
        gapmind_dir = find_gapmind_installation()
        if not gapmind_dir:
            raise RuntimeError(
                "GapMind not found. Run `just setup-gapmind` or pass gapmind_dir."
            )

    if output_dir is None:
        output_dir = Path("data/cache/gapmind")
    output_dir.mkdir(parents=True, exist_ok=True)

    bin_dir = gapmind_dir / "bin"
    for name in ("buildorgs.pl", "gapsearch.pl", "gaprevsearch.pl", "gapsummary.pl"):
        if not (bin_dir / name).exists():
            raise RuntimeError(
                f"GapMind script {name} not found under {bin_dir}. Run "
                f"`just setup-gapmind` or point gapmind_dir at a PaperBLAST checkout."
            )

    # Phase-3 reference databases (large; downloaded separately per gaps/SETUP).
    ref_dir = gapmind_dir / "tmp" / f"path.{set_name}"
    curated_faa = ref_dir / "curated.faa"
    if not curated_faa.exists():
        raise RuntimeError(
            f"GapMind reference database missing at {ref_dir} (need curated.faa, "
            f"curated.db, steps.db + HMMs). Download from "
            f"https://papers.genomics.lbl.gov/tmp/path.{set_name}/ and complete the "
            f"phase-3 setup described in {gapmind_dir}/gaps/SETUP."
        )

    # Search back-end: prefer diamond (fast, freely licensed); else usearch.
    use_diamond = (
        shutil.which("diamond") is not None or (bin_dir / "diamond").exists()
    )

    stem = genome_fasta.stem
    org_prefix = output_dir / f"{stem}_orgs"
    hits = output_dir / f"{stem}_{set_name}.hits"
    revhits = output_dir / f"{stem}_{set_name}.revhits"
    summary_prefix = output_dir / f"{stem}_{set_name}.sum"

    pipeline: List[List[str]] = [
        ["perl", str(bin_dir / "buildorgs.pl"), "-out", str(org_prefix),
         "-orgs", f"file:{genome_fasta}:{stem}"],
        ["perl", str(bin_dir / "gapsearch.pl"), "-orgs", str(org_prefix),
         "-set", set_name, "-out", str(hits), "-nCPU", str(n_cpu)]
        + (["-diamond"] if use_diamond else []),
        ["perl", str(bin_dir / "gaprevsearch.pl"), "-hits", str(hits),
         "-orgs", str(org_prefix), "-curated", str(curated_faa), "-out", str(revhits)],
        ["perl", str(bin_dir / "gapsummary.pl"), "-set", set_name,
         "-orgs", str(org_prefix), "-hits", str(hits), "-rev", str(revhits),
         "-out", str(summary_prefix)],
    ]

    for cmd in pipeline:
        logger.info("Running GapMind step: %s", " ".join(cmd))
        try:
            subprocess.run(
                cmd,
                cwd=str(gapmind_dir),  # gapsearch defaults -dir to ./tmp/path.<set>
                capture_output=True,
                text=True,
                check=True,
                timeout=1800,  # 30 min — the search step can be slow
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(
                f"GapMind step failed ({Path(cmd[1]).name}): {e.stderr}"
            ) from e
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(
                f"GapMind step timed out ({Path(cmd[1]).name})"
            ) from e

    rules_file = Path(f"{summary_prefix}.rules")
    logger.info("GapMind analysis complete: %s", rules_file)
    return rules_file


def find_gapmind_installation() -> Optional[Path]:
    """
    Find GapMind installation directory.

    Searches common locations:
    - external_tools/gapmind/PaperBLAST (from `just setup-gapmind`)
    - $GAPMIND_DIR environment variable
    - ~/GapMind
    - /opt/GapMind
    - /usr/local/GapMind

    Returns:
        Path to GapMind directory if found, None otherwise

    Example:
        >>> gapmind_dir = find_gapmind_installation()  # doctest: +SKIP
        >>> gapmind_dir  # doctest: +SKIP
        PosixPath('/home/user/GapMind')
    """
    import os

    # Check environment variable
    if "GAPMIND_DIR" in os.environ:
        gapmind_dir = Path(os.environ["GAPMIND_DIR"])
        if gapmind_dir.exists():
            return gapmind_dir

    # Check common locations
    common_locations = [
        # In-repo pinned snapshot fetched by `just setup-gapmind`.
        Path("external_tools/gapmind/PaperBLAST"),
        Path.home() / "GapMind",
        Path("/opt/GapMind"),
        Path("/usr/local/GapMind"),
    ]

    for loc in common_locations:
        # A GapMind/PaperBLAST checkout has gaps/ (pathway defs) + bin/gapsearch.pl.
        if loc.exists() and (loc / "gaps").is_dir() and (loc / "bin" / "gapsearch.pl").exists():
            return loc

    return None


def check_gapmind_installed() -> bool:
    """
    Check if GapMind is installed.

    Returns:
        True if GapMind is installed, False otherwise

    Example:
        >>> check_gapmind_installed()  # doctest: +SKIP
        True
    """
    return find_gapmind_installation() is not None


def assign_confidence_level(
    steps_complete: int, steps_total: int
) -> str:
    """
    Assign confidence level based on pathway completeness.

    Rules (based on GapMind paper):
    - high: All steps complete (100%)
    - medium: ≥80% steps complete
    - low: 50-79% steps complete
    - gap: <50% steps complete

    Args:
        steps_complete: Number of completed steps
        steps_total: Total number of steps

    Returns:
        Confidence level string

    Example:
        >>> assign_confidence_level(7, 7)
        'high'
        >>> assign_confidence_level(6, 7)
        'medium'
        >>> assign_confidence_level(4, 7)
        'low'
        >>> assign_confidence_level(2, 7)
        'gap'
    """
    if steps_total == 0:
        return "gap"

    completeness = steps_complete / steps_total

    if completeness >= 1.0:
        return "high"
    elif completeness >= 0.8:
        return "medium"
    elif completeness >= 0.5:
        return "low"
    else:
        return "gap"
